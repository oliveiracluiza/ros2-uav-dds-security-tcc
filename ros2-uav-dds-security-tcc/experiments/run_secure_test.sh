#!/usr/bin/env bash
set -e

# ============================================================
# CONFIGURAÇÃO
# ============================================================

WS="$HOME/px4_ros2_ws"
AGENT_DIR="$HOME/Micro-XRCE-DDS-Agent-v2.4.2/build_security_humble"
AGENT_BIN="$AGENT_DIR/MicroXRCEAgent"

PROFILE="${1:-}"
RATE="${2:-}"
REP="${3:-}"
CLEANUP_DONE=0
AGENT_PID=""
LOGGER_PID=""
METRICS_PID=""
RUN_DIR=""

# ============================================================
# ARGUMENTOS
# ============================================================

if [[ -z "$PROFILE" || -z "$RATE" || -z "$REP" ]]; then
    echo "Uso:"
    echo "  $0 <slow|fast> <10|50|100> <repeticao>"
    echo
    echo "Exemplo:"
    echo "  $0 slow 10 01"
    exit 1
fi

if [[ "$PROFILE" != "slow" && "$PROFILE" != "fast" ]]; then
    echo "ERRO: perfil deve ser slow ou fast."
    exit 1
fi

if [[ "$RATE" != "10" && "$RATE" != "50" && "$RATE" != "100" ]]; then
    echo "ERRO: frequência deve ser 10, 100 ou 50 Hz."
    exit 1
fi

# ============================================================
# ROS 2 / DDS SECURITY
# ============================================================

source /opt/ros/humble/setup.bash
source "$WS/install/setup.bash"

export ROS_SECURITY_ENABLE=true
export ROS_SECURITY_STRATEGY=Enforce
export ROS_SECURITY_KEYSTORE="$WS/security/keystore"

unset ROS_SECURITY_ENCLAVE_OVERRIDE

# ============================================================
# DIRETÓRIO
# ============================================================

TIMESTAMP=$(date +%Y%m%d_%H%M%S)

RUN_DIR="$WS/test_runs/secure_${PROFILE}_${RATE}hz_rep${REP}_${TIMESTAMP}"

mkdir -p "$RUN_DIR"

# ============================================================
# CLEANUP
# ============================================================

cleanup()

{
    if [[ "$CLEANUP_DONE" -eq 1 ]]; then
        return
    fi

    CLEANUP_DONE=1
    set +e

    echo
    echo "Encerrando processos..."

    if [[ -n "$LOGGER_PID" ]] && kill -0 "$LOGGER_PID" 2>/dev/null; then
        kill -INT "$LOGGER_PID" 2>/dev/null
        sleep 1
    fi

    if [[ -n "$METRICS_PID" ]] && kill -0 "$METRICS_PID" 2>/dev/null; then
        kill -TERM "$METRICS_PID" 2>/dev/null
    fi

    if [[ -n "$AGENT_PID" ]] && kill -0 "$AGENT_PID" 2>/dev/null; then
        kill -TERM "$AGENT_PID" 2>/dev/null
    fi

    if [[ -n "$RUN_DIR" && -d "$RUN_DIR" ]]; then
        echo "end=$(date --iso-8601=seconds)" >> "$RUN_DIR/metadata.txt"
    fi

    echo
    echo "Ensaio finalizado."
    echo "Dados salvos em:"
    echo "$RUN_DIR"
}

trap cleanup EXIT INT TERM

# ============================================================
# METADATA
# ============================================================

{
    echo "experiment_mode=secure"
    echo "trajectory_profile=$PROFILE"
    echo "update_rate_hz=$RATE"
    echo "repetition=$REP"
    echo "cpu_condition=normal"
    echo "start=$(date --iso-8601=seconds)"
} > "$RUN_DIR/metadata.txt"

echo
echo "============================================================"
echo " SECURE | $PROFILE | ${RATE} Hz | REP $REP | CPU NORMAL"
echo "============================================================"
echo
echo "Pasta:"
echo "$RUN_DIR"
echo

# ============================================================
# VERIFICA PORTA
# ============================================================

if ss -lun | grep -q ':8888'; then
    echo "ERRO: porta UDP 8888 já está em uso."
    echo "Verifique se existe outro Agent rodando."
    exit 1
fi

# ============================================================
# AGENT SEGURO
# ============================================================

echo "Iniciando Agent SEGURO..."

"$AGENT_BIN" udp4 -p 8888 \
    -r "$WS/security/agent/agent.refs" \
    > "$RUN_DIR/agent.log" 2>&1 &

AGENT_PID=$!

sleep 2

if ! kill -0 "$AGENT_PID" 2>/dev/null; then
    echo "ERRO: Agent não iniciou."
    cat "$RUN_DIR/agent.log"
    exit 1
fi

echo "Agent iniciado. PID=$AGENT_PID"

echo
echo "Na VM confirme:"
echo
echo "  UXRCE_DDS_PTCFG = 2"
echo "  uxrce_dds_client conectado em 192.168.50.20:8888"
echo
echo "Comandos:"
echo "  param show UXRCE_DDS_PTCFG"
echo "  uxrce_dds_client status"
echo

read -r -p "Tudo correto? Pressione ENTER para iniciar o ensaio..."

# ============================================================
# LOGGER SEGURO
# ============================================================

echo
echo "Iniciando logger seguro..."

ros2 run px4_logger logger_node --ros-args \
    --enclave /px4_logger \
    -p output_dir:="$RUN_DIR" \
    > "$RUN_DIR/logger.log" 2>&1 &

LOGGER_PID=$!

sleep 2

if ! kill -0 "$LOGGER_PID" 2>/dev/null; then
    echo "ERRO: logger não iniciou."
    cat "$RUN_DIR/logger.log"
    exit 1
fi

echo "Logger iniciado. PID=$LOGGER_PID"

# ============================================================
# MÉTRICAS
# ============================================================

echo
echo "Iniciando coleta de métricas..."

echo \
"timestamp_local,epoch_ns,cpu_temp_mC,cpu_freq_kHz,mem_total_kB,mem_available_kB,load_1min,agent_cpu_percent,agent_rss_kB,logger_cpu_percent,logger_rss_kB,offboard_cpu_percent,offboard_rss_kB" \
> "$RUN_DIR/system_metrics.csv"

(
    while true; do

        NOW=$(date +"%Y-%m-%dT%H:%M:%S%z")
        EPOCH=$(date +%s%N)

        TEMP=$(cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null || true)

        FREQ=$(
            cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq \
            2>/dev/null || true
        )

        MEM_TOTAL=$(awk '/MemTotal/ {print $2}' /proc/meminfo)
        MEM_AVAIL=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)

        LOAD=$(awk '{print $1}' /proc/loadavg)

        AGENT_CPU=$(ps -p "$AGENT_PID" -o %cpu= 2>/dev/null | xargs)
        AGENT_RSS=$(ps -p "$AGENT_PID" -o rss= 2>/dev/null | xargs)

        LOGGER_CPU=$(ps -p "$LOGGER_PID" -o %cpu= 2>/dev/null | xargs)
        LOGGER_RSS=$(ps -p "$LOGGER_PID" -o rss= 2>/dev/null | xargs)

        OFF_PID=$(pgrep -n -f 'offboard_control.*offboard_node' || true)

        if [[ -n "$OFF_PID" ]]; then
            OFF_CPU=$(ps -p "$OFF_PID" -o %cpu= 2>/dev/null | xargs)
            OFF_RSS=$(ps -p "$OFF_PID" -o rss= 2>/dev/null | xargs)
        else
            OFF_CPU=""
            OFF_RSS=""
        fi

        echo \
"$NOW,$EPOCH,$TEMP,$FREQ,$MEM_TOTAL,$MEM_AVAIL,$LOAD,$AGENT_CPU,$AGENT_RSS,$LOGGER_CPU,$LOGGER_RSS,$OFF_CPU,$OFF_RSS" \
        >> "$RUN_DIR/system_metrics.csv"

        sleep 1

    done
) &

METRICS_PID=$!

echo "Métricas iniciadas. PID=$METRICS_PID"

# ============================================================
# BASELINE
# ============================================================

echo
echo "Baseline de 5 segundos..."

sleep 5

# ============================================================
# OFFBOARD SEGURO
# ============================================================

echo
echo "============================================================"
echo " INICIANDO VOO"
echo " SECURE | $PROFILE | ${RATE} Hz | REP $REP"
echo "============================================================"
echo

ros2 run offboard_control offboard_node --ros-args \
    --enclave /offboard_control \
    -p update_rate_hz:="${RATE}.0" \
    -p trajectory_profile:="$PROFILE" \
    -p output_dir:="$RUN_DIR" \
    2>&1 | tee "$RUN_DIR/offboard.log"

echo
echo "Offboard finalizado."
