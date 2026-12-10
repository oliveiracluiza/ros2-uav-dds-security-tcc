# Políticas DDS Security / SROS2

Os quatro XMLs em `policies/` foram reconstruídos do texto copiado do terminal da Raspberry. Preservam as regras, os padrões de tópicos, identidades e datas informadas; não se afirma identidade byte a byte com os arquivos originais.

- Domínio DDS 0; participantes não autenticados desabilitados.
- Proteção de descoberta, liveliness, dados e metadados por ENCRYPT; RTPS por SIGN.
- Controle de acesso para leitura e escrita; política padrão DENY.
- Enclaves `/offboard_control`, `/px4_logger` e `/px4_participant`.
- As três permissões incluem padrões amplos, como `rt/*`; não constituem lista mínima de tópicos.

**Segurança:** não publicar `keystore/`, `key.pem`, chaves de CA, certificados privados, assinaturas `.p7s` ou `agent.refs` reais. Para reprodução, criar novas credenciais e assinar as políticas localmente. Conferir validade temporal e identidade dos certificados gerados.
