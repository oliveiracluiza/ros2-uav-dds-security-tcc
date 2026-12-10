import csv
import math
import os
import time

import rclpy
from rclpy.node import Node

from rclpy.qos import (
    QoSProfile,
    ReliabilityPolicy,
    DurabilityPolicy,
    HistoryPolicy,
)

from px4_msgs.msg import OffboardControlMode
from px4_msgs.msg import TrajectorySetpoint
from px4_msgs.msg import VehicleCommand
from px4_msgs.msg import VehicleCommandAck
from px4_msgs.msg import VehicleStatus


class OffboardControl(Node):

    # =========================================================
    # ESTADOS PRINCIPAIS
    # =========================================================

    STATE_WARMUP = 0
    STATE_WAIT_OFFBOARD = 1
    STATE_WAIT_ARM = 2
    STATE_FLYING = 3
    STATE_WAIT_LAND = 4
    STATE_LANDING = 5
    STATE_FINISHED = 6

    # =========================================================
    # ESTADOS DA TRAJETÓRIA
    # =========================================================

    TRAJ_TAKEOFF = 0
    TRAJ_FIGURE8 = 1
    TRAJ_FINAL_HOLD = 2
    TRAJ_COMPLETE = 3

    def __init__(self):
        super().__init__('offboard_control')

	# =====================================================
    # PARÂMETROS EXPERIMENTAIS
    # =====================================================

        self.declare_parameter('update_rate_hz', 10.0)
        self.declare_parameter('trajectory_profile', 'slow')
        self.declare_parameter(
            'output_dir',
            '/home/ubuntu/px4_ros2_ws/test_runs/manual'
        )

        self.update_rate_hz = float(
            self.get_parameter('update_rate_hz').value
        )

        self.trajectory_profile = str(
            self.get_parameter('trajectory_profile').value
        ).lower()

        self.output_dir = str(
            self.get_parameter('output_dir').value
        )

        if self.update_rate_hz <= 0.0:
            raise ValueError(
                'update_rate_hz deve ser maior que zero'
            )

        valid_profiles = ('slow', 'medium', 'fast')

        if self.trajectory_profile not in valid_profiles:
            raise ValueError(
                'trajectory_profile deve ser: '
                'slow, medium ou fast'
            )

        self.control_period_s = 1.0 / self.update_rate_hz

        self.get_logger().info(
            'Experimental configuration: '
            f'profile={self.trajectory_profile} | '
            f'update_rate={self.update_rate_hz:.1f} Hz | '
            f'period={self.control_period_s * 1000.0:.3f} ms'
        )

        # =====================================================
        # REFERENCE LOG
        #
        # Registra localmente cada referência publicada pelo
        # controlador. Nenhum tópico ROS2 adicional é criado.
        # =====================================================

        os.makedirs(
            self.output_dir,
            exist_ok=True
        )

        self.reference_log_path = os.path.join(
            self.output_dir,
            'reference_log.csv'
        )

        self.reference_log_file = open(
            self.reference_log_path,
            'w',
            newline=''
        )

        self.reference_log_writer = csv.writer(
            self.reference_log_file
        )

        self.reference_log_writer.writerow([
            'publish_monotonic_ns',
            'publish_ros_ns',
            'control_state',
            'trajectory_phase',
            'trajectory_profile',
            'update_rate_hz',
            'x_ref',
            'y_ref',
            'z_ref',
            'yaw_ref',
        ])

        self.reference_log_file.flush()

        self.reference_log_last_flush_ns = (
            self.monotonic_ns()
        )

        self.get_logger().info(
            f'Reference log: {self.reference_log_path}'
        )

        # =====================================================
        # PUBLISHERS
        # =====================================================

        self.offboard_control_mode_publisher = self.create_publisher(
            OffboardControlMode,
            '/fmu/in/offboard_control_mode',
            10
        )

        self.trajectory_setpoint_publisher = self.create_publisher(
            TrajectorySetpoint,
            '/fmu/in/trajectory_setpoint',
            10
        )

        self.vehicle_command_publisher = self.create_publisher(
            VehicleCommand,
            '/fmu/in/vehicle_command',
            10
        )

        # =====================================================
        # QoS PARA TÓPICOS PUBLICADOS PELO PX4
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

        self.vehicle_command_ack_subscription = self.create_subscription(
            VehicleCommandAck,
            '/fmu/out/vehicle_command_ack_v1',
            self.vehicle_command_ack_callback,
            px4_qos
        )

        self.vehicle_status_subscription = self.create_subscription(
            VehicleStatus,
            '/fmu/out/vehicle_status_v4',
            self.vehicle_status_callback,
            px4_qos
        )

        # =====================================================
        # TIMER DE CONTROLE
        # =====================================================

        self.timer = self.create_timer(
            self.control_period_s,
            self.timer_callback
        )

        # =====================================================
        # CONTROLE DE TEMPO
        # =====================================================

        self.start_time_ns = self.get_clock().now().nanoseconds

        # =====================================================
        # MÁQUINA DE ESTADOS PRINCIPAL
        # =====================================================

        self.state = self.STATE_WARMUP

        # Último VehicleStatus recebido
        self.last_nav_state = None
        self.last_arming_state = None

        # =====================================================
        # FLAGS DE CONFIRMAÇÃO
        # =====================================================

        self.offboard_ack_received = False
        self.arm_ack_received = False
        self.land_ack_received = False

        self.offboard_confirmed = False
        self.arm_confirmed = False
        self.land_confirmed = False
        self.disarm_confirmed = False

        # =====================================================
        # CONTROLE DAS TENTATIVAS
        # =====================================================

        self.offboard_attempts = 0
        self.arm_attempts = 0
        self.land_attempts = 0

        self.max_attempts = 2

        # Timeout antes de permitir retry
        self.command_timeout = 2.0

        self.offboard_send_time = None
        self.arm_send_time = None
        self.land_send_time = None

        # Controle do registro dos ACKs
        self.offboard_ack_logged = False
        self.arm_ack_logged = False
        self.land_ack_logged = False

        # =====================================================
        # TRAJETÓRIA EXPERIMENTAL - FIGURA 8
        # =====================================================

        self.setpoint_x = 0.0
        self.setpoint_y = 0.0
        self.setpoint_z = -2.0
        self.setpoint_yaw = 0.0

        self.trajectory_state = self.TRAJ_TAKEOFF
        self.trajectory_started = False
        self.trajectory_phase_start_ns = None

        # Geometria da figura 8
        self.figure8_x_amplitude = 2.0
        self.figure8_y_amplitude = 1.0

        # Estabilização antes da trajetória
        self.takeoff_hold_s = 5.0

        # Um ciclo completo da figura 8.
        # A geometria é idêntica; muda apenas o tempo de percurso.
        profile_periods = {
            'slow': 24.0,
            'medium': 16.0,
            'fast': 10.0,
        }

        self.figure8_period_s = profile_periods[
            self.trajectory_profile
        ]

        # Estabilização antes do LAND
        self.final_hold_s = 5.0

        self.get_logger().info(
            'Figure-8 configuration: '
            f'profile={self.trajectory_profile} | '
            f'cycle_period={self.figure8_period_s:.1f} s | '
            f'Ax={self.figure8_x_amplitude:.1f} m | '
            f'Ay={self.figure8_y_amplitude:.1f} m'
        )

    # =========================================================
    # TEMPO
    # =========================================================

    def elapsed_time(self):

        now_ns = self.get_clock().now().nanoseconds

        return (now_ns - self.start_time_ns) / 1e9

    def timestamp_us(self):

        return int(
            self.get_clock().now().nanoseconds / 1000
        )

    def monotonic_ns(self):

        return time.monotonic_ns()

    # =========================================================
    # OFFBOARD CONTROL MODE
    # =========================================================

    def publish_offboard_control_mode(self):

        msg = OffboardControlMode()

        msg.position = True
        msg.velocity = False
        msg.acceleration = False
        msg.attitude = False
        msg.body_rate = False

        msg.timestamp = self.timestamp_us()

        self.offboard_control_mode_publisher.publish(msg)

    # =========================================================
    # TRAJECTORY SETPOINT
    # =========================================================

    def control_state_name(self):

        names = {
            self.STATE_WARMUP: 'WARMUP',
            self.STATE_WAIT_OFFBOARD: 'WAIT_OFFBOARD',
            self.STATE_WAIT_ARM: 'WAIT_ARM',
            self.STATE_FLYING: 'FLYING',
            self.STATE_WAIT_LAND: 'WAIT_LAND',
            self.STATE_LANDING: 'LANDING',
            self.STATE_FINISHED: 'FINISHED',
        }

        return names.get(
            self.state,
            'UNKNOWN'
        )

    def trajectory_state_name(self):

        names = {
            self.TRAJ_TAKEOFF: 'TAKEOFF',
            self.TRAJ_FIGURE8: 'FIGURE8',
            self.TRAJ_FINAL_HOLD: 'FINAL_HOLD',
            self.TRAJ_COMPLETE: 'COMPLETE',
        }

        return names.get(
            self.trajectory_state,
            'UNKNOWN'
        )

    def publish_trajectory_setpoint(self):

        msg = TrajectorySetpoint()

        # Sistema NED:
        #
        # x positivo = frente / norte
        # y positivo = direita / leste
        # z negativo = sobe

        msg.position = [
            self.setpoint_x,
            self.setpoint_y,
            self.setpoint_z
        ]

        msg.yaw = self.setpoint_yaw

        msg.timestamp = self.timestamp_us()

        self.trajectory_setpoint_publisher.publish(msg)

        # -----------------------------------------------------
        # REGISTRO LOCAL DA REFERÊNCIA PUBLICADA
        # -----------------------------------------------------

        publish_monotonic_ns = self.monotonic_ns()
        publish_ros_ns = self.get_clock().now().nanoseconds

        self.reference_log_writer.writerow([
            publish_monotonic_ns,
            publish_ros_ns,
            self.control_state_name(),
            self.trajectory_state_name(),
            self.trajectory_profile,
            f'{self.update_rate_hz:.6f}',
            f'{self.setpoint_x:.9f}',
            f'{self.setpoint_y:.9f}',
            f'{self.setpoint_z:.9f}',
            f'{self.setpoint_yaw:.9f}',
        ])

        # Flush aproximadamente uma vez por segundo.
        # Evita flush a cada amostra e reduz I/O durante o teste.
        if (
            publish_monotonic_ns -
            self.reference_log_last_flush_ns
            >= 1_000_000_000
        ):
            self.reference_log_file.flush()

            self.reference_log_last_flush_ns = (
                publish_monotonic_ns
            )

    # =========================================================
    # VEHICLE COMMAND GENÉRICO
    # =========================================================

    def publish_vehicle_command(
        self,
        command,
        param1=0.0,
        param2=0.0
    ):

        msg = VehicleCommand()

        msg.command = command

        msg.param1 = param1
        msg.param2 = param2

        msg.target_system = 1
        msg.target_component = 1

        msg.source_system = 1
        msg.source_component = 1

        msg.from_external = True

        msg.timestamp = self.timestamp_us()

        self.vehicle_command_publisher.publish(msg)

    # =========================================================
    # COMANDO OFFBOARD
    # =========================================================

    def send_offboard_command(self):

        self.offboard_attempts += 1

        self.publish_vehicle_command(
            VehicleCommand.VEHICLE_CMD_DO_SET_MODE,
            param1=1.0,
            param2=6.0
        )

        self.offboard_send_time = self.elapsed_time()

        self.get_logger().info(
            f'[{self.offboard_send_time:.3f} s] '
            f'OFFBOARD command sent '
            f'(attempt {self.offboard_attempts})'
        )

    # =========================================================
    # COMANDO ARM
    # =========================================================

    def send_arm_command(self):

        self.arm_attempts += 1

        self.publish_vehicle_command(
            VehicleCommand.VEHICLE_CMD_COMPONENT_ARM_DISARM,
            param1=1.0
        )

        self.arm_send_time = self.elapsed_time()

        self.get_logger().info(
            f'[{self.arm_send_time:.3f} s] '
            f'ARM command sent '
            f'(attempt {self.arm_attempts})'
        )

    # =========================================================
    # COMANDO LAND
    # =========================================================

    def send_land_command(self):

        self.land_attempts += 1

        self.publish_vehicle_command(
            VehicleCommand.VEHICLE_CMD_NAV_LAND
        )

        self.land_send_time = self.elapsed_time()

        self.get_logger().info(
            f'[{self.land_send_time:.3f} s] '
            f'LAND command sent '
            f'(attempt {self.land_attempts})'
        )

    # =========================================================
    # TRADUÇÃO DO RESULTADO DOS ACKs
    # =========================================================

    def ack_result_to_string(self, result):

        results = {
            VehicleCommandAck.VEHICLE_CMD_RESULT_ACCEPTED:
                'ACCEPTED',

            VehicleCommandAck.VEHICLE_CMD_RESULT_TEMPORARILY_REJECTED:
                'TEMPORARILY_REJECTED',

            VehicleCommandAck.VEHICLE_CMD_RESULT_DENIED:
                'DENIED',

            VehicleCommandAck.VEHICLE_CMD_RESULT_UNSUPPORTED:
                'UNSUPPORTED',

            VehicleCommandAck.VEHICLE_CMD_RESULT_FAILED:
                'FAILED',

            VehicleCommandAck.VEHICLE_CMD_RESULT_IN_PROGRESS:
                'IN_PROGRESS',

            VehicleCommandAck.VEHICLE_CMD_RESULT_CANCELLED:
                'CANCELLED',

            VehicleCommandAck.VEHICLE_CMD_RESULT_COMMAND_LONG_ONLY:
                'COMMAND_LONG_ONLY',

            VehicleCommandAck.VEHICLE_CMD_RESULT_COMMAND_INT_ONLY:
                'COMMAND_INT_ONLY',

            VehicleCommandAck.VEHICLE_CMD_RESULT_UNSUPPORTED_MAV_FRAME:
                'UNSUPPORTED_MAV_FRAME'
        }

        return results.get(
            result,
            f'UNKNOWN({result})'
        )

    # =========================================================
    # CALLBACK DOS ACKs
    # =========================================================

    def vehicle_command_ack_callback(self, msg):

        now = self.elapsed_time()

        result_text = self.ack_result_to_string(
            msg.result
        )

        # -----------------------------------------------------
        # ACK OFFBOARD
        # -----------------------------------------------------

        if (
            msg.command ==
            VehicleCommand.VEHICLE_CMD_DO_SET_MODE
        ):

            if not self.offboard_ack_logged:

                latency_ms = 0.0

                if self.offboard_send_time is not None:
                    latency_ms = (
                        now -
                        self.offboard_send_time
                    ) * 1000.0

                self.get_logger().info(
                    f'[{now:.3f} s] '
                    f'ACK OFFBOARD: {result_text} | '
                    f'latency={latency_ms:.2f} ms'
                )

                self.offboard_ack_logged = True

            if (
                msg.result ==
                VehicleCommandAck.VEHICLE_CMD_RESULT_ACCEPTED
            ):
                self.offboard_ack_received = True

        # -----------------------------------------------------
        # ACK ARM
        # -----------------------------------------------------

        elif (
            msg.command ==
            VehicleCommand.VEHICLE_CMD_COMPONENT_ARM_DISARM
        ):

            if not self.arm_ack_logged:

                latency_ms = 0.0

                if self.arm_send_time is not None:
                    latency_ms = (
                        now -
                        self.arm_send_time
                    ) * 1000.0

                self.get_logger().info(
                    f'[{now:.3f} s] '
                    f'ACK ARM: {result_text} | '
                    f'latency={latency_ms:.2f} ms'
                )

                self.arm_ack_logged = True

            if (
                msg.result ==
                VehicleCommandAck.VEHICLE_CMD_RESULT_ACCEPTED
            ):
                self.arm_ack_received = True

        # -----------------------------------------------------
        # ACK LAND
        # -----------------------------------------------------

        elif (
            msg.command ==
            VehicleCommand.VEHICLE_CMD_NAV_LAND
        ):

            if not self.land_ack_logged:

                latency_ms = 0.0

                if self.land_send_time is not None:
                    latency_ms = (
                        now -
                        self.land_send_time
                    ) * 1000.0

                self.get_logger().info(
                    f'[{now:.3f} s] '
                    f'ACK LAND: {result_text} | '
                    f'latency={latency_ms:.2f} ms'
                )

                self.land_ack_logged = True

            if (
                msg.result ==
                VehicleCommandAck.VEHICLE_CMD_RESULT_ACCEPTED
            ):
                self.land_ack_received = True

    # =========================================================
    # CALLBACK VEHICLE STATUS
    # =========================================================

    def vehicle_status_callback(self, msg):

        now = self.elapsed_time()

        # -----------------------------------------------------
        # Alteração no NAV_STATE
        # -----------------------------------------------------

        if msg.nav_state != self.last_nav_state:

            self.get_logger().info(
                f'[{now:.3f} s] '
                f'NAV_STATE changed to {msg.nav_state}'
            )

            self.last_nav_state = msg.nav_state

        # -----------------------------------------------------
        # Confirma OFFBOARD
        # -----------------------------------------------------

        if (
            msg.nav_state ==
            VehicleStatus.NAVIGATION_STATE_OFFBOARD
            and
            not self.offboard_confirmed
        ):

            self.offboard_confirmed = True

            self.get_logger().info(
                f'[{now:.3f} s] '
                'VehicleStatus: OFFBOARD CONFIRMED'
            )

        # -----------------------------------------------------
        # Confirma AUTO LAND
        # -----------------------------------------------------

        if (
            msg.nav_state ==
            VehicleStatus.NAVIGATION_STATE_AUTO_LAND
            and
            not self.land_confirmed
        ):

            self.land_confirmed = True

            self.get_logger().info(
                f'[{now:.3f} s] '
                'VehicleStatus: AUTO_LAND CONFIRMED'
            )

        # -----------------------------------------------------
        # Alteração ARM / DISARM
        # -----------------------------------------------------

        if msg.arming_state != self.last_arming_state:

            self.get_logger().info(
                f'[{now:.3f} s] '
                f'ARMING_STATE changed to '
                f'{msg.arming_state}'
            )

            self.last_arming_state = msg.arming_state

        # -----------------------------------------------------
        # Confirma ARM
        # -----------------------------------------------------

        if (
            msg.arming_state ==
            VehicleStatus.ARMING_STATE_ARMED
            and
            not self.arm_confirmed
        ):

            self.arm_confirmed = True

            self.get_logger().info(
                f'[{now:.3f} s] '
                'VehicleStatus: ARMED CONFIRMED'
            )

        # -----------------------------------------------------
        # Confirma DISARM depois do LAND
        # -----------------------------------------------------

        if (
            self.state >= self.STATE_WAIT_LAND
            and
            msg.arming_state ==
            VehicleStatus.ARMING_STATE_DISARMED
            and
            self.arm_confirmed
            and
            not self.disarm_confirmed
        ):

            self.disarm_confirmed = True

            self.get_logger().info(
                f'[{now:.3f} s] '
                'VehicleStatus: DISARMED CONFIRMED'
            )

    # =========================================================
    # FUNÇÕES DA TRAJETÓRIA
    # =========================================================

    def trajectory_phase_elapsed(self):

        if self.trajectory_phase_start_ns is None:
            return 0.0

        return (
            self.monotonic_ns() -
            self.trajectory_phase_start_ns
        ) / 1e9

    def log_trajectory_event(self, name):

        mono_ns = self.monotonic_ns()
        ros_ns = self.get_clock().now().nanoseconds

        self.get_logger().info(
            f'[TRAJECTORY] '
            f'event={name} | '
            f'monotonic_ns={mono_ns} | '
            f'ros_ns={ros_ns} | '
            f'x={self.setpoint_x:.3f} | '
            f'y={self.setpoint_y:.3f} | '
            f'z={self.setpoint_z:.3f} | '
            f'yaw={self.setpoint_yaw:.6f}'
        )

    def start_trajectory_phase(
        self,
        state,
        name,
        x,
        y,
        z,
        yaw
    ):

        # Atualiza a referência
        self.trajectory_state = state

        self.setpoint_x = x
        self.setpoint_y = y
        self.setpoint_z = z
        self.setpoint_yaw = yaw

        # Marca o início da nova etapa
        self.trajectory_phase_start_ns = self.monotonic_ns()

        # Registra exatamente qual referência foi comandada
        self.log_trajectory_event(name)

        # Publica imediatamente a nova referência.
        #
        # Depois disso, o timer continua publicando normalmente
        # a 10 Hz.
        self.publish_trajectory_setpoint()

    # =========================================================
    # MÁQUINA DE TRAJETÓRIA
    # =========================================================

    def update_trajectory(self):

        # -----------------------------------------------------
        # INÍCIO DA TRAJETÓRIA
        # -----------------------------------------------------

        if not self.trajectory_started:

            self.trajectory_started = True
            self.trajectory_state = self.TRAJ_TAKEOFF
            self.trajectory_phase_start_ns = self.monotonic_ns()

            self.setpoint_x = 0.0
            self.setpoint_y = 0.0
            self.setpoint_z = -2.0
            self.setpoint_yaw = 0.0

            self.log_trajectory_event('TAKEOFF_START')

            return

        phase_time = self.trajectory_phase_elapsed()

        # -----------------------------------------------------
        # 1 - DECOLAGEM / ESTABILIZAÇÃO
        # -----------------------------------------------------

        if self.trajectory_state == self.TRAJ_TAKEOFF:

            self.setpoint_x = 0.0
            self.setpoint_y = 0.0
            self.setpoint_z = -2.0
            self.setpoint_yaw = 0.0

            if phase_time >= self.takeoff_hold_s:

                self.trajectory_state = self.TRAJ_FIGURE8
                self.trajectory_phase_start_ns = self.monotonic_ns()

                self.log_trajectory_event('FIGURE8_START')

            return

        # -----------------------------------------------------
        # 2 - FIGURA 8 CONTÍNUA
        #
        # x(t) = A_x * sin(2*pi*t/T)
        # y(t) = A_y * sin(4*pi*t/T)
        #
        # Um ciclo completo dura T segundos.
        # -----------------------------------------------------

        if self.trajectory_state == self.TRAJ_FIGURE8:

            progress = min(
                phase_time / self.figure8_period_s,
                1.0
            )

            phase = 2.0 * math.pi * progress

            self.setpoint_x = (
                self.figure8_x_amplitude *
                math.sin(phase)
            )

            self.setpoint_y = (
                self.figure8_y_amplitude *
                math.sin(2.0 * phase)
            )

            self.setpoint_z = -2.0
            self.setpoint_yaw = 0.0

            if progress >= 1.0:

                # A figura 8 termina exatamente na origem.
                self.setpoint_x = 0.0
                self.setpoint_y = 0.0

                self.trajectory_state = self.TRAJ_FINAL_HOLD
                self.trajectory_phase_start_ns = self.monotonic_ns()

                self.log_trajectory_event('FIGURE8_COMPLETE')

            return

        # -----------------------------------------------------
        # 3 - ESTABILIZAÇÃO FINAL
        # -----------------------------------------------------

        if self.trajectory_state == self.TRAJ_FINAL_HOLD:

            self.setpoint_x = 0.0
            self.setpoint_y = 0.0
            self.setpoint_z = -2.0
            self.setpoint_yaw = 0.0

            if phase_time >= self.final_hold_s:

                self.trajectory_state = self.TRAJ_COMPLETE

                self.log_trajectory_event(
                    'TRAJECTORY_COMPLETE'
                )

            return

    # =========================================================
    # TIMER PRINCIPAL
    # =========================================================

    def timer_callback(self):

        now = self.elapsed_time()

        # -----------------------------------------------------
        # ATUALIZAÇÃO DA REFERÊNCIA
        #
        # Durante STATE_FLYING, calcula primeiro a referência
        # correspondente ao instante atual.
        # -----------------------------------------------------

        if self.state == self.STATE_FLYING:
            self.update_trajectory()

        # -----------------------------------------------------
        # PUBLICAÇÃO OFFBOARD
        #
        # A publicação ocorre somente pelo timer principal.
        # Assim, update_rate_hz define a cadência nominal de
        # heartbeat e TrajectorySetpoint.
        # -----------------------------------------------------

        if self.state < self.STATE_WAIT_LAND:

            self.publish_offboard_control_mode()
            self.publish_trajectory_setpoint()

        # =====================================================
        # ESTADO 1 - WARMUP
        # =====================================================

        if self.state == self.STATE_WARMUP:

            if now >= 5.0:

                self.send_offboard_command()

                self.state = self.STATE_WAIT_OFFBOARD

            return

        # =====================================================
        # ESTADO 2 - AGUARDA OFFBOARD
        # =====================================================

        if self.state == self.STATE_WAIT_OFFBOARD:

            # VehicleStatus é a confirmação definitiva
            if self.offboard_confirmed:

                self.get_logger().info(
                    f'[{now:.3f} s] '
                    'OFFBOARD transition completed'
                )

                self.state = self.STATE_WAIT_ARM

                return

            # -------------------------------------------------
            # Retry controlado
            # -------------------------------------------------

            if (
                self.offboard_send_time is not None
                and
                now - self.offboard_send_time
                >= self.command_timeout
            ):

                if self.offboard_attempts < self.max_attempts:

                    self.get_logger().warning(
                        f'[{now:.3f} s] '
                        'OFFBOARD not confirmed - '
                        'performing one retry'
                    )

                    self.offboard_ack_logged = False

                    self.send_offboard_command()

                else:

                    self.get_logger().error(
                        f'[{now:.3f} s] '
                        'OFFBOARD FAILED after 2 attempts'
                    )

                    self.state = self.STATE_FINISHED

            return

        # =====================================================
        # ESTADO 3 - ENVIA / AGUARDA ARM
        # =====================================================

        if self.state == self.STATE_WAIT_ARM:

            # ARM não é enviado antes de 7 segundos
            if self.arm_attempts == 0:

                if now >= 7.0:

                    self.send_arm_command()

                return

            # -------------------------------------------------
            # Confirmação definitiva via VehicleStatus
            # -------------------------------------------------

            if self.arm_confirmed:

                self.get_logger().info(
                    f'[{now:.3f} s] '
                    'ARM transition completed'
                )

                self.state = self.STATE_FLYING

                return

            # -------------------------------------------------
            # Retry controlado
            # -------------------------------------------------

            if (
                self.arm_send_time is not None
                and
                now - self.arm_send_time
                >= self.command_timeout
            ):

                if self.arm_attempts < self.max_attempts:

                    self.get_logger().warning(
                        f'[{now:.3f} s] '
                        'ARM not confirmed - '
                        'performing one retry'
                    )

                    self.arm_ack_logged = False

                    self.send_arm_command()

                else:

                    self.get_logger().error(
                        f'[{now:.3f} s] '
                        'ARM FAILED after 2 attempts'
                    )

                    self.state = self.STATE_FINISHED

            return

        # =====================================================
        # ESTADO 4 - VOANDO / TRAJETÓRIA EXPERIMENTAL
        # =====================================================

        if self.state == self.STATE_FLYING:

            # Quando todas as etapas forem concluídas,
            # inicia o pouso.

            if (
                self.trajectory_state ==
                self.TRAJ_COMPLETE
            ):

                self.send_land_command()

                self.state = self.STATE_WAIT_LAND

            return

        # =====================================================
        # ESTADO 5 - AGUARDA CONFIRMAÇÃO DO LAND
        # =====================================================

        if self.state == self.STATE_WAIT_LAND:

            # AUTO_LAND confirmado
            if self.land_confirmed:

                self.get_logger().info(
                    f'[{now:.3f} s] '
                    'LAND transition completed'
                )

                self.state = self.STATE_LANDING

                return

            # Caso o veículo já tenha desarmado
            if self.disarm_confirmed:

                self.state = self.STATE_FINISHED

                self.get_logger().info(
                    f'[{now:.3f} s] '
                    'Flight sequence completed'
                )

                return

            # -------------------------------------------------
            # Retry controlado
            # -------------------------------------------------

            if (
                self.land_send_time is not None
                and
                now - self.land_send_time
                >= self.command_timeout
            ):

                if self.land_attempts < self.max_attempts:

                    self.get_logger().warning(
                        f'[{now:.3f} s] '
                        'LAND not confirmed - '
                        'performing one retry'
                    )

                    self.land_ack_logged = False

                    self.send_land_command()

                else:

                    self.get_logger().error(
                        f'[{now:.3f} s] '
                        'LAND FAILED after 2 attempts'
                    )

                    self.state = self.STATE_FINISHED

            return

        # =====================================================
        # ESTADO 6 - POUSANDO
        # =====================================================

        if self.state == self.STATE_LANDING:

            if self.disarm_confirmed:

                self.state = self.STATE_FINISHED

                self.get_logger().info(
                    f'[{now:.3f} s] '
                    'Flight sequence completed successfully'
                )

            return

        # =====================================================
        # ESTADO 7 - FINALIZADO
        # =====================================================

        if self.state == self.STATE_FINISHED:

            return

    def destroy_node(self):

        if hasattr(self, 'reference_log_file'):

            try:
                self.reference_log_file.flush()
                self.reference_log_file.close()

            except Exception:
                pass

        return super().destroy_node()

def main(args=None):

    rclpy.init(args=args)

    node = OffboardControl()

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
