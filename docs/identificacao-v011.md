# SmartInstaller v0.11 — identificação híbrida

Somente redes e equipamentos com autorização prévia. Nenhum pareamento, instalação, comando ECP, tentativa de senha ou alteração de configuração nesta versão.

## Uso normal

`python3 scanner.py --self-test`

`python3 scanner.py --report`

O motor preserva ICMP, SSDP, mDNS e APIs anteriores; repete ICMP nos IPs sem evidência, consulta NetBIOS NBSTAT nos hosts que responderam, verifica portas LG webOS 3000/3001 e SMB 445 sem enviar comandos a esses serviços. Porta aberta e hostname são indícios, não identificação confirmada. Multicast continua sujeito às permissões do iOS.

## Inventário DHCP e OUI (opcionais)

Exporte ou monte uma lista autorizada de clientes conectados do roteador pelo painel oficial. Salve como `clientes.csv`, com cabeçalho `ip,hostname,mac,vendor` (somente `ip` é obrigatório). Não use listas de outra rede ou listas antigas sem conferência. O código não tenta autenticar ou baixar a tabela do roteador automaticamente.

Para cruzar fabricante da interface MAC, disponibilize CSV oficial IEEE com colunas `Assignment,Organization Name`, por exemplo `oui.csv`. MAC local/aleatório não recebe atribuição OUI. O fabricante da interface não prova a marca ou modelo final da TV. O MAC integral não é incluído pelo módulo de inventário no relatório.

`python3 scanner.py --report --inventory clientes.csv --oui oui.csv`

DNS reverso opcional, somente se o servidor local for autorizado e confirmado: `python3 scanner.py --report --dns-server 192.168.1.1`. O DNS pode encaminhar consultas PTR.

Registros apenas do inventário são separados dos hosts que responderam. Nenhum método garante cobertura total; os resultados não demonstram compatibilidade SKY+.

## Validação

34 verificações internas incluídas; executar `--self-test` e validar em rede de laboratório antes de liberar para a equipe. A interface mobile importa o JSON manualmente; nenhum upload automático.

Referências: Apple TN3179 (privacidade de rede local); RFC 1002 (NBSTAT); documentação Home Assistant webostv (TCP 3000/3001); IEEE Registration Authority (OUI).
