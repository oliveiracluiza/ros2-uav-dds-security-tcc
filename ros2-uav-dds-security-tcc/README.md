# Segurança da comunicação DDS e desempenho do controle de UAV com ROS 2

**Repositório acadêmico em preparação**, associado ao Trabalho de Conclusão de Curso de Luiza Oliveira, na Universidade Federal de Itajubá (UNIFEI), sob orientação do Prof. Jeremias Barbosa Machado. O projeto investiga os efeitos da segurança DDS no controle de um UAV simulado com PX4 SITL/Gazebo e nós ROS 2 executados em Raspberry Pi.

> **Atenção:** esta é uma organização preliminar dos arquivos fornecidos. Não foi testada em hardware ou em ambiente ROS 2. Os scripts de execução e os nós foram preservados sem alterações funcionais. Não é ainda uma reprodução pronta com um único comando.

## Identificação acadêmica

- **Autora:** Luiza Oliveira
- **Instituição:** Universidade Federal de Itajubá (UNIFEI)
- **Orientador:** Prof. Jeremias Barbosa Machado

## Arquitetura

- **VM Ubuntu 22.04:** PX4 SITL (commit `6464c1cf1d`, descrição Git `v1.17.0-alpha1-1616-g6464c1cf1d`) e Gazebo Sim 8.11.0. Início: `cd ~/PX4-Autopilot && make px4_sitl gz_x500`.
- **Raspberry Pi 4:** Ubuntu Server 22.04, ROS 2 Humble, pacotes `offboard_control` e `px4_logger`, Micro XRCE-DDS Agent v2.4.2.
- **Ethernet direta:** VM `192.168.50.10/24`, Raspberry `192.168.50.20/24` (endereços do ambiente original; ajustar em outros ambientes).
- **DDS:** domínio 0. Os testes com segurança usam SROS2/DDS Security; os inseguros não habilitam essas opções.

## Organização

- `raspberry-pi/src/`: pacotes Python ROS 2 do Offboard e Logger.
- `experiments/`: scripts originais de execução `run_secure_test.sh` e `run_insecure_test.sh`.
- `analysis/`: scripts originais de extração e agregação de métricas.
- `security/`: descrição das políticas e dos cuidados com credenciais.
- `docs/`: roteiro de reprodução e pendências.

## Configuração e execução (referência do ambiente original)

1. Instalar ROS 2 Humble e dependências `rclpy`, `px4_msgs` compatível com o PX4 usado. Revisão de `px4_msgs`: `4fe7bba5b37c30efb747fbef7ef8d8cf62d6a5d6` (árvore de trabalho limpa no momento da verificação).
2. Obter PX4 na revisão identificada e preparar Gazebo Sim 8.11.0 na VM.
3. Compilar o Micro XRCE-DDS Agent v2.4.2 com `UAGENT_SECURITY_PROFILE=ON`, `UAGENT_USE_SYSTEM_FASTDDS=ON` e `UAGENT_USE_SYSTEM_FASTCDR=ON`, entre as opções confirmadas.
4. Configurar a rede VM ↔ Raspberry e iniciar PX4 SITL/Gazebo na VM.
5. Na Raspberry, compilar o workspace ROS 2 e gerar as credenciais SROS2 **localmente** antes dos testes seguros. Não reutilizar chaves privadas de experimentos anteriores.
6. Examinar os caminhos fixos dos scripts (`$HOME/px4_ros2_ws`, localização do Agent e keystore). Em seguida, executar, por exemplo, `./run_insecure_test.sh slow 10 01` ou `./run_secure_test.sh slow 10 01` a partir do ambiente preparado.

Os scripts acima foram preservados como fornecidos, e **não foram executados nem verificados em ambiente limpo**.

## Ensaios e análise

Os scripts suportam perfis `slow`/`fast`, taxas 10/50/100 Hz e repetições identificadas. Os scripts de análise principais resumem condições de 10/50 Hz, enquanto o conjunto de 100 Hz e a condição complementar requerem documentação separada. Os resultados brutos não estão incluídos neste pacote.

## Restrições de CPU

No cenário com restrição do PX4, foi utilizada afinidade de CPU com `taskset` após obter o PID, tipicamente `sudo taskset -apc 0,1,2 "$PX4_PID"`. Isso restringe os núcleos lógicos permitidos, **não** limita uma porcentagem de CPU. O uso exato por conjunto de voos ainda deve ser conferido nos registros.

## Segurança e divulgação

Não versionar `keystore/`, `key.pem`, certificados de identidade nem `agent.refs` reais. Consulte `security/README.md`. As quatro políticas XML foram reconstruídas a partir do conteúdo compartilhado pela autora e precisam ser comparadas com os arquivos originais antes de gerar assinaturas. Não estão incluídos artefatos assinados ou credenciais.

## Antes de publicar

- Conferir os dois `setup.py`/`package.xml`: os metadados do Logger foram reconstituídos e precisam ser comparados aos originais da Raspberry antes de uma declaração de reprodutibilidade.
- As dependências `rclpy` e `px4_msgs` foram adicionadas ao manifesto do Offboard; validar em ROS 2 Humble.
- Testar a compilação com `colcon build` usando a revisão registrada de `px4_msgs`.
- Confirmar a procedência dos códigos com os SHA256 da Raspberry; o Offboard do workspace coincide com `final_experiment/frozen`, mas difere de `frozen_config`.
- Revisar licença, autoria, credenciais, dados experimentais e políticas de segurança antes de tornar público.

## Resultados disponibilizados

As planilhas originais foram preservadas em `results/`: `resultados.xlsx` (80 ensaios principais e 10 ensaios de restrição complementar) e `resultados_com_100hz.xlsx` (inclui adicionalmente 10 ensaios a 100 Hz). A segunda planilha repete grande parte da primeira; não somar as linhas duplicadas como novos voos. Consulte `results/README.md`.

## Autoria e metadados pendentes

Autora e mantenedora indicada: **Luiza Oliveira**. E-mail de manutenção: `luiza.obc@gmail.com`. Não foi concedida licença de reutilização: os metadados indicam `All rights reserved`, sem arquivo LICENSE.

## Estado da validação

Verificações estáticas de sintaxe Python, XML e Shell realizadas. **Não foi possível executar `colcon build` nem testes de voo neste ambiente**. Os arquivos dos nós mantêm caminhos absolutos da Raspberry original; ajustar antes de reproduzir.
