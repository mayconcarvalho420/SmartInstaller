# Teste de campo 005 — Aiwa Smart TV

Data: 02/12/2026. Modelo e plataforma exatos ainda não confirmados.

- v0.7: TV ausente do resultado; SSDP/mDNS retornaram erro genérico. Ping manual respondeu 4/4.
- v0.8: teste direcionado confirmou resposta ICMP de 5,7 ms, sem identidade por API.
- v0.8: varredura geral consultou 253 endereços, encontrou quatro hosts por ICMP, incluindo o IP da Aiwa confirmado presencialmente, latência de 9,4 ms. Nenhuma identidade via API/UPnP/SSDP.
- SSDP e mDNS registraram EHOSTUNREACH (errno 65); causa não comprovada. Não impede ICMP unicast.
- Resultado: descoberta automática do endereço da TV validada em iOS/a-Shell; marca/modelo não identificados pelo scanner. Compatibilidade e reprodução SKY+ não testadas.
- v0.9: tentativa de hostname via mDNS unicast e DNS local opcional; classificação conservadora e relatório JSON para importação na interface mobile. Pendentes testes de execução e de campo.

Sem endereços IP, MAC, fotos ou dados pessoais.
