# Segurança da Comunicação DDS e Desempenho do Controle de UAVs com ROS 2

Repositório acadêmico desenvolvido como parte do Trabalho de Conclusão de Curso de **Luiza Oliveira Barbosa Chagas**, na Universidade Federal de Itajubá (UNIFEI), sob orientação do **Prof. Dr. Jeremias Barbosa Machado**.

O projeto investiga os efeitos da utilização do *DDS Security* sobre o desempenho de controle, o comportamento da comunicação e o custo computacional de um Veículo Aéreo Não Tripulado (UAV), utilizando ROS 2, PX4 SITL, Gazebo e Raspberry Pi.

O estudo compreende **100 voos experimentais**, comparando cenários com e sem segurança de comunicação, diferentes perfis de trajetória, frequências de publicação e condições computacionais.

---

## 📚 Publicação Acadêmica

**Título:** Análise do Impacto da Segurança de Comunicação no Desempenho de Controle de UAVs Utilizando ROS2

- **Autora:** Luiza Oliveira Barbosa Chagas
- **Orientador:** Prof. Dr. Jeremias Barbosa Machado
- **Instituição:** Universidade Federal de Itajubá (UNIFEI)
- **Curso:** Engenharia de Controle e Automação
- **Ano:** 2026

📄 **[Acessar o artigo completo (PDF)](docs/TCC_LuizaOliveiraBarbosaChagas.pdf)**

O artigo apresenta a fundamentação teórica, a arquitetura experimental, a metodologia, os resultados e as conclusões da pesquisa.

---

## 🎯 Objetivo do Projeto

Avaliar o impacto da segurança de comunicação implementada por meio do SROS2 e do padrão *DDS Security* sobre o desempenho de um sistema de controle de UAV.

A análise considera três dimensões:

1. **Desempenho de controle:** rastreamento da trajetória e erros de posição.
2. **Comportamento da comunicação:** intervalos entre recepções consecutivas de mensagens.
3. **Custo computacional:** utilização de CPU e memória dos processos monitorados.

---

## 🖥️ Arquitetura Experimental

O ambiente experimental foi dividido em dois sistemas conectados por uma rede Ethernet dedicada.

### Máquina Virtual

Responsável pela simulação física e pelo controle de voo.

| Componente | Versão |
|---|---|
| Sistema operacional | Ubuntu 22.04 LTS |
| PX4 SITL | `6464c1cf1d` |
| Gazebo Sim | 8.11.0 |

Inicialização da simulação:

`cd ~/PX4-Autopilot && make px4_sitl gz_x500`

### Raspberry Pi 4

Responsável pela execução dos nós ROS2, comunicação DDS e aquisição de dados.

| Componente | Versão |
|---|---|
| Sistema operacional | Ubuntu Server 22.04 |
| ROS 2 | Humble |
| Micro XRCE-DDS Agent | v2.4.2 |
| px4_msgs | `4fe7bba5b37c30efb747fbef7ef8d8cf62d6a5d6` |

**Principais componentes:**

- `offboard_control`: geração e publicação das referências de trajetória.
- `px4_logger`: aquisição e registro dos dados experimentais.
- Micro XRCE-DDS Agent: integração entre a comunicação µXRCE-DDS do PX4 e o domínio DDS utilizado pelo ROS2.

### Comunicação entre os ambientes

A VM e a Raspberry Pi foram conectadas diretamente por Ethernet.

| Dispositivo | Endereço IP |
|---|---|
| Máquina virtual | `192.168.50.10/24` |
| Raspberry Pi | `192.168.50.20/24` |

Os endereços correspondem ao ambiente original e podem ser adaptados durante a reprodução dos experimentos.

---

## 🔐 Segurança da Comunicação

Os mecanismos de segurança foram implementados utilizando SROS2 e *DDS Security*.

Foram avaliados dois cenários:

- **Inseguro:** comunicação DDS sem os mecanismos de segurança habilitados.
- **Seguro:** comunicação DDS com autenticação, controle de acesso e proteção criptográfica das mensagens.

A configuração utiliza três enclaves:

- `/offboard_control`
- `/px4_logger`
- `/px4_participant`

A política de governança estabelece proteção criptográfica para dados, metadados, descoberta e liveliness, além de proteção RTPS por assinatura.

**Importante:** os mecanismos de segurança avaliados protegem o domínio DDS/ROS2 entre o Agent e os nós ROS2. Não representam proteção fim a fim de toda a comunicação entre o PX4 e os nós.

As políticas XML estão disponíveis no diretório `security/`.

Por segurança, não são disponibilizadas chaves privadas, credenciais ou arquivos de identidade utilizados nos experimentos.

---

## 🚁 Planejamento Experimental

O experimento principal considerou quatro fatores:

| Fator | Condições |
|---|---|
| Segurança | Seguro / Inseguro |
| Trajetória | Lenta / Rápida |
| Frequência de publicação | 10 Hz / 50 Hz |
| Condição computacional do PX4 | Normal / Limitada |

Foram realizadas cinco repetições para cada uma das 16 combinações, totalizando **80 voos válidos**.

### Experimentos complementares

Foram realizados outros 20 voos:

**Restrição computacional adicional**
- Perfil rápido.
- Frequência de 50 Hz.
- PX4 SITL com afinidade de CPU restrita.
- Processos da Raspberry Pi restritos a um núcleo.
- Cinco repetições por cenário de segurança.

**Frequência de 100 Hz**
- Perfil rápido.
- PX4 e Raspberry sem restrições adicionais.
- Cinco repetições por cenário de segurança.

**Total geral: 100 voos válidos.**

---

## ⚙️ Restrição Computacional

A condição computacional limitada do PX4 SITL foi implementada utilizando `taskset`.

Após identificar o PID do processo PX4, sua afinidade foi restringida aos núcleos lógicos 0, 1 e 2.

Comando utilizado:

`sudo taskset -apc 0,1,2 "$PX4_PID"`

Essa configuração restringe os núcleos disponíveis para execução, não representando uma limitação percentual direta de CPU.

---

## 📊 Resultados Experimentais

Os resultados estão disponíveis no diretório `results/`.

**Arquivos principais:**

- `resultados.xlsx`: resultados do experimento principal e da condição complementar com restrição computacional.
- `resultados_com_100hz.xlsx`: conjunto completo, incluindo os experimentos de 100 Hz.

As planilhas apresentam métricas individuais, resultados consolidados e gráficos.

### Principais conclusões

**Desempenho de controle**

Não foi observada degradação sistemática do rastreamento da trajetória associada à utilização do *DDS Security*.

O perfil rápido e a restrição computacional do PX4 apresentaram maior influência sobre os erros de rastreamento.

**Comportamento da comunicação**

A segurança não apresentou tendência consistente de aumento dos intervalos entre recepções consecutivas.

A restrição computacional do PX4 provocou alterações mais evidentes nesses intervalos.

**Custo computacional**

O modo seguro apresentou maior utilização de CPU e memória em todas as condições avaliadas.

Esse aumento representa o principal efeito associado à ativação dos mecanismos de segurança no ambiente experimental.

Os resultados completos e suas discussões estão disponíveis no artigo acadêmico.

---

## 📁 Organização do Repositório

| Diretório | Conteúdo |
|---|---|
| `raspberry-pi/src/` | Pacotes ROS2 Offboard e Logger |
| `experiments/` | Scripts de execução dos experimentos |
| `analysis/` | Scripts de processamento e análise |
| `security/` | Políticas e documentação de segurança |
| `results/` | Resultados experimentais e gráficos |
| `docs/` | Artigo acadêmico e documentação técnica |

---

## 🔧 Configuração e Execução

Para reproduzir o ambiente experimental:

1. Instalar Ubuntu 22.04 e ROS 2 Humble.
2. Preparar PX4 SITL e Gazebo nas versões utilizadas.
3. Configurar o workspace ROS2 com a revisão correspondente de `px4_msgs`.
4. Compilar o Micro XRCE-DDS Agent com suporte à segurança.
5. Configurar a comunicação Ethernet entre a VM e a Raspberry Pi.
6. Compilar os pacotes ROS2.
7. Gerar localmente as credenciais SROS2 para os experimentos seguros.
8. Ajustar os caminhos dos scripts de execução conforme o ambiente.

### Compilação dos pacotes ROS2

Na Raspberry Pi:

`cd ~/px4_ros2_ws`

`source /opt/ros/humble/setup.bash`

`colcon build --packages-select offboard_control px4_logger`

`source install/setup.bash`

### Validação

Os pacotes `offboard_control` e `px4_logger` foram compilados com sucesso na Raspberry Pi utilizada no projeto.

Os executáveis foram identificados pelo ROS2:

- `offboard_control offboard_node`
- `px4_logger logger_node`

**Observação:** a compilação foi validada no ambiente original. A reprodução integral dos experimentos em uma instalação independente ainda não foi verificada.

---

## 📌 Scripts Experimentais

Os scripts de execução estão disponíveis em `experiments/`:

- `run_secure_test.sh`
- `run_insecure_test.sh`

Eles permitem configurar o perfil de trajetória, a frequência de publicação e o número da repetição.

Exemplos:

**Ensaio inseguro:** `./run_insecure_test.sh slow 10 01`

**Ensaio seguro:** `./run_secure_test.sh slow 10 01`

Os scripts utilizam caminhos específicos do ambiente original, que devem ser revisados antes da execução em outros computadores.

---

## 📖 Referência Acadêmica

CHAGAS, Luiza Oliveira Barbosa. **Análise do Impacto da Segurança de Comunicação no Desempenho de Controle de UAVs Utilizando ROS2**. Trabalho de Conclusão de Curso, Engenharia de Controle e Automação, Universidade Federal de Itajubá, 2026.

**Orientador:** Prof. Dr. Jeremias Barbosa Machado.

---

## 👩‍💻 Autoria

**Luiza Oliveira Barbosa Chagas**

Universidade Federal de Itajubá (UNIFEI)

Engenharia de Controle e Automação

Contato: luiza.obc@gmail.com

**Direitos autorais:** todos os direitos reservados. Nenhuma licença de reutilização foi concedida neste repositório.
