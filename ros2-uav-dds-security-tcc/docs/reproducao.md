# Roteiro de reprodução e lacunas

1. VM: Ubuntu 22.04, PX4 commit `6464c1cf1d`, Gazebo Sim 8.11.0, `make px4_sitl gz_x500`.
2. Raspberry: Ubuntu Server 22.04, ROS 2 Humble, Micro XRCE-DDS Agent v2.4.2 com perfil de segurança ON.
3. Rede direta: VM `192.168.50.10/24` e Raspberry `192.168.50.20/24` no ambiente original.
4. Confirmar versão de `px4_msgs`, dependências e comandos de compilação.
5. Gerar keystore local e documentar as permissões, sem publicar material privado.
6. Executar scripts de `experiments/` somente após ajustar caminhos fixos.
7. Aplicar `taskset` ao PID correto do PX4 nos ensaios com afinidade restrita, verificando com `taskset -apc "$PX4_PID"`.
8. Executar scripts em `analysis/` com os CSVs originais; documentar seleção de voos válidos.

**Não confundir:** `frozen_config/offboard_node_frozen.py` era uma versão anterior de trajetória quadrada/yaw; a versão `src/offboard_control/offboard_control/offboard_node.py` coincide com a figura 8 preservada em `final_experiment/frozen`.
