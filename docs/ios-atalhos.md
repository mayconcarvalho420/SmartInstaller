# SmartInstaller v0.13 — integração com Atalhos do iOS

## Objetivo
Usar o botão **Buscar TVs na rede** do SmartInstaller Mobile para iniciar o motor Python local, sem digitar comandos ou preencher IP/máscara a cada atendimento. Requer a-Shell instalado, o scanner atualizado e um atalho configurado pelo técnico. Não é app nativo nem varredura executada pelo navegador.

## Configuração única
1. No a-Shell, execute separadamente:
   `curl -fL https://raw.githubusercontent.com/mayconcarvalho420/SmartInstaller/0bc4560974f130730d72076ec89fcb696320300a/scanner.py -o scanner.py`
   `python3 scanner.py --self-test`
2. Abra o app Atalhos no iPhone, toque em + e nomeie o atalho exatamente **SmartInstaller Scan**.
3. Adicione **Mostrar Alerta** com botão Cancelar habilitado. Mensagem: "Possuo autorização do cliente para escanear a rede Wi-Fi atual. Confirmar?" Cancelar deve encerrar a execução.
4. Adicione **Execute Command** do a-Shell. Escolha **In App** (No App), não In Extension. Com o scanner salvo em Documents, coloque o comando abaixo em um único campo de texto, em uma única linha. Não separe os argumentos em comandos independentes. Não aceite comandos de entrada do link.
   
   ```sh
   python3 scanner.py --shortcut-authorized --report
   ```
   
   Se o terminal estiver em outra pasta, execute `cd` separadamente antes do teste. Se aparecer `--report: command not found`, o argumento foi enviado como comando separado; remova a quebra de linha ou o item separado no Atalho.
5. Salve. Pode adicionar o atalho à tela inicial. Na [página mobile](https://mayconcarvalho420.github.io/SmartInstaller/mobile.html), toque **Escanear rede agora**. O iOS pode solicitar autorização para abrir Atalhos e para rede local.

## Resultado
O modo automático usa IP e máscara do Wi-Fi detectado, limita a faixa a IPv4 privada /24 ou menor, e cancela se não detectar Wi-Fi. A opção --shortcut-authorized pressupõe que o técnico confirmou o alerta a cada execução; nunca use em uma automação disparada sem confirmação. O scanner continua somente leitura. O a-Shell pode abrir durante a execução. A opção --report grava smartinstaller-report.txt ao lado do scanner, sobrescrevendo o anterior. Pode usar Get File do a-Shell e Visualização Rápida no Atalhos para exibir esse arquivo se a versão do app permitir. Não publicar o relatório bruto: contém endereços locais e dados de equipamentos. Não é enviado ao site. O JSON `smartinstaller-results.json` pode ser importado ou colado na interface v0.13 após a busca. A transferência automática ainda não está implementada.
   
## Fallback
No a-Shell: `python3 scanner.py` (modo interativo anterior). Se o link web falhar, execute o atalho diretamente em Atalhos. Se o atalho não executar, confira se o scanner está em Documents e se a ação foi configurada In App. A Apple não permite ao site conceder permissões de rede local ou instalar um atalho silenciosamente. A capacidade de descoberta multicast depende do iOS e do ambiente.

## Validação
O scanner anterior foi executado em iPhone e detectou Roku no teste 002 (v0.4). A v0.11 identificou Roku por SSDP unicast em iPhone. A configuração de uma linha do Atalho e a v0.13 precisam ser validadas no aparelho. O aplicativo nativo independente de a-Shell permanece como evolução futura; requer projeto iOS, compilação/assinatura e distribuição.

Fontes:
- https://github.com/holzschu/a-shell#shortcuts
- https://support.apple.com/guide/shortcuts/run-a-shortcut-using-a-url-scheme-apd624386f42/ios
- https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy
