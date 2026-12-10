import csv
import os
import time

import rclpy
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from rclpy.qos import (
    QoSProfile,
    ReliabilityPolicy,
    DurabilityPolicy,
    HistoryPolicy,
)

from px4_msgs.msg import VehicleLocalPosition
from px4_msgs.msg import VehicleStatus


class PX4Logger(Node):

    def __init__(self):
        super().__init__('px4_logger')

        # =====================================================
        # PARÂMETRO DE SAÍDA
        # =====================================================

        self.declare_parameter(
            'output_dir',
            '/home/ubuntu/px4_ros2_ws/test_runs/manual'
        )

        self.output_dir = (
            self.get_parameter('output_dir')
            .get_parameter_value()
            .string_value
        )

        os.makedirs(
            self.output_dir,
            exist_ok=True
        )

        # =====================================================
        # ARQUIVOS
        # =====================================================

        self.flight_path = os.path.join(
            self.output_dir,
            'flight_log.csv'
        )

        self.status_path = os.path.join(
            self.output_dir,
            'status_log.csv'
        )

        self.flight_file = open(
            self.flight_path,
            'w',
            newline=''
        )

        self.status_file = open(
            self.status_path,
            'w',
            newline=''
        )

        self.flight_writer = csv.writer(
            self.flight_file
        )

        self.status_writer = csv.writer(
            self.status_file
        )

        # =====================================================
        # CABEÇALHO DO FLIGHT LOG
        # =====================================================

        self.flight_writer.writerow([
            'recv_monotonic_ns',
            'recv_ros_ns',
            'px4_timestamp_us',
            'px4_timestamp_sample_us',

            'x',
            'y',
            'z',

            'vx',
            'vy',
            'vz',

            'ax',
            'ay',
            'az',

            'heading',

            'xy_valid',
            'z_valid',
            'v_xy_valid',
            'v_z_valid',

            'arming_state',
            'nav_state',
        ])

        # =====================================================
        # CABEÇALHO DO STATUS LOG
        # =====================================================

        self.status_writer.writerow([
            'recv_monotonic_ns',
            'recv_ros_ns',

            'px4_timestamp_us',
            'nav_state_timestamp_us',
            'armed_time_us',
            'takeoff_time_us',

            'arming_state',
            'nav_state',

            'accepts_offboard_setpoints',
            'failsafe',
            'pre_flight_checks_pass',
        ])

        self.flight_file.flush()
        self.status_file.flush()

        # =====================================================
        # ESTADO MAIS RECENTE DO VEÍCULO
        #
        # None evita registrar falsamente estado 0 antes do
        # primeiro VehicleStatus recebido.
        # =====================================================

        self.arming_state = None
        self.nav_state = None

        # =====================================================
        # CONTADORES
        # =====================================================

        self.position_count = 0
        self.status_count = 0

        # =====================================================
        # QoS PX4
        #
        # Mantido:
        # BEST_EFFORT + TRANSIENT_LOCAL + KEEP_LAST depth 1
        # =====================================================

        px4_qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            history=HistoryPolicy.KEEP_LAST,
            depth=1
        )

        # =====================================================
        # SUBSCRIPTIONS
        # =====================================================

        self.position_subscription = self.create_subscription(
            VehicleLocalPosition,
            '/fmu/out/vehicle_local_position_v1',
            self.vehicle_local_position_callback,
            px4_qos
        )

        self.status_subscription = self.create_subscription(
            VehicleStatus,
            '/fmu/out/vehicle_status_v4',
            self.vehicle_status_callback,
            px4_qos
        )

        # =====================================================
        # FLUSH PERIÓDICO
        #
        # Evita flush em toda mensagem, reduzindo I/O.
        # =====================================================

        self.flush_timer = self.create_timer(
            1.0,
            self.flush_files
        )

        self.get_logger().info(
            f'PX4 Logger iniciado | output_dir={self.output_dir}'
        )

    # =========================================================
    # TEMPOS DE RECEPÇÃO
    # =========================================================

    def get_receive_timestamps(self):

        recv_monotonic_ns = time.monotonic_ns()

        recv_ros_ns = (
            self.get_clock()
            .now()
            .nanoseconds
        )

        return (
            recv_monotonic_ns,
            recv_ros_ns
        )

    # =========================================================
    # VEHICLE LOCAL POSITION
    # =========================================================

    def vehicle_local_position_callback(self, msg):

        (
            recv_monotonic_ns,
            recv_ros_ns
        ) = self.get_receive_timestamps()

        self.flight_writer.writerow([
            recv_monotonic_ns,
            recv_ros_ns,

            int(msg.timestamp),
            int(msg.timestamp_sample),

            float(msg.x),
            float(msg.y),
            float(msg.z),

            float(msg.vx),
            float(msg.vy),
            float(msg.vz),

            float(msg.ax),
            float(msg.ay),
            float(msg.az),

            float(msg.heading),

            bool(msg.xy_valid),
            bool(msg.z_valid),
            bool(msg.v_xy_valid),
            bool(msg.v_z_valid),

            self.arming_state
            if self.arming_state is not None
            else '',

            self.nav_state
            if self.nav_state is not None
            else '',
        ])

        self.position_count += 1

    # =========================================================
    # VEHICLE STATUS
    # =========================================================

    def vehicle_status_callback(self, msg):

        (
            recv_monotonic_ns,
            recv_ros_ns
        ) = self.get_receive_timestamps()

        # Atualiza estado usado também no flight_log
        self.arming_state = int(
            msg.arming_state
        )

        self.nav_state = int(
            msg.nav_state
        )

        self.status_writer.writerow([
            recv_monotonic_ns,
            recv_ros_ns,

            int(msg.timestamp),
            int(msg.nav_state_timestamp),
            int(msg.armed_time),
            int(msg.takeoff_time),

            int(msg.arming_state),
            int(msg.nav_state),

            bool(msg.accepts_offboard_setpoints),
            bool(msg.failsafe),
            bool(msg.pre_flight_checks_pass),
        ])

        self.status_count += 1

    # =========================================================
    # FLUSH
    # =========================================================

    def flush_files(self):

        if (
            hasattr(self, 'flight_file')
            and
            not self.flight_file.closed
        ):
            self.flight_file.flush()

        if (
            hasattr(self, 'status_file')
            and
            not self.status_file.closed
        ):
            self.status_file.flush()

    # =========================================================
    # ENCERRAMENTO
    # =========================================================

    def destroy_node(self):

        self.flush_files()

        if not self.flight_file.closed:
            self.flight_file.close()

        if not self.status_file.closed:
            self.status_file.close()

        print(
            f'PX4 Logger encerrado | '
            f'posições={self.position_count} | '
            f'status={self.status_count}'
        )

        super().destroy_node()


def main(args=None):

    rclpy.init(args=args)

    node = PX4Logger()

    try:
        rclpy.spin(node)

    except (KeyboardInterrupt, ExternalShutdownException):
        pass

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
