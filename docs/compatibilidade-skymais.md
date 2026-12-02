# SmartInstaller v0.6 LAB — compatibilidade SKY+
Pesquisa e registro: 02/12/2026. Projeto independente, para atendimento autorizado. Não é homologação da SKY nem promessa de funcionamento.

## Fontes oficiais e limites
- [SKY+ — dispositivos](https://www.skymais.com.br/assine): lista Android TV, Roku, Samsung, LG, Apple TV, Amazon Fire, Elsys, Chromecast, desktop e dispositivos móveis. Não fornece uma lista exaustiva de modelos ou requisitos DRM.
- [FAQ SKY para clientes de TV por assinatura](https://cms.sky.com.br/web/sky/skymais): lista histórica de Samsung 2017–2019 (SO 3.0+), LG webOS 4+, Android TV, Roku, Smarty Elsys, Fire TV e outros. É uma página com conteúdo de migração de 2021; usar como indício, não como limite atual nem garantia de disponibilidade. O requisito de Android móvel não deve ser reaproveitado como requisito Android TV.
- [Google Play oficial](https://play.google.com/store/apps/details?id=br.com.skymais): identificador público br.com.skymais; verificar se a variante de TV fornecida pelo parceiro usa esse mesmo identificador. A página não comprova disponibilidade em uma TV específica.
- [Filtros Google Play](https://developer.android.com/google/play/filters): modelo, manifesto, SDK, recursos e distribuição podem limitar a disponibilidade. [Certificação Play Protect](https://support.google.com/android/answer/7165974?hl=pt-BR): não confundir com presença da Play Store ou proteção antimalware.
- [ADB oficial](https://developer.android.com/tools/adb): diagnóstico/instalação em aparelho explicitamente autorizado; pareamento sem fio conforme versão e suporte. Nunca habilitar depuração remotamente, conectar automaticamente a aparelhos descobertos ou expor portas à internet.
- [Roku ECP](https://developer.roku.com/dev/docs/external-control-api): documentação restringe comandos de plataformas de terceiros e descreve SSDP. A v0.6 desativa consultas ECP diretas e usa anúncios SSDP. Consultar loja Roku no próprio aparelho; não ativar modo de desenvolvedor para instalar SKY+.
- [Samsung](https://developer.samsung.com/tv-seller-office/guides/overview.html) e [LG](https://webostv.developer.lge.com/distribute/app-approval-process): distribuição oficial por ecossistema de cada fabricante; APK Android não serve nesses sistemas.
- [Apple — privacidade de rede local](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy): multicast/broadcast em iOS exige entitlement; a-Shell pode não permitir, consultas TCP continuam limitadas a respostas disponíveis. Mesmo /24 não garante comunicação; verificar SSID, isolamento, VLAN, IP e estado do aparelho.
- [AOSP — builds](https://source.android.com/docs/setup/reference/build-numbers): NRD91N corresponde a Android 7.0. Build e propriedades podem ser alteradas; nem getprop é prova independente de versão autêntica.
- [MediaDrm](https://developer.android.com/reference/android/media/MediaDrm): capacidade e nível de DRM não comprovam autorização do serviço, licença, decodificação, HDCP nem reprodução. Não há requisito Widevine L1/L3 específico do SKY+ confirmado nesta pesquisa. Não alterar DRM.
- [Verificação de APK](https://developer.android.com/tools/apksigner) e [AAPT2](https://developer.android.com/tools/aapt2): assinatura, certificado, manifesto, min SDK, ABI e atividade Leanback.
- [Ativação oficial](https://www.skymais.com.br/ativar): cliente ativa com sua conta e provedor quando aplicável. Não coletar credenciais.

## Fluxo operacional
1. Confirmar autorização do cliente e conectar à rede local, sem VPN. Scanner de leitura restrito à faixa privada /24 ou menor, com opção de alvo único. Não alterar roteador, firmware ou DNS.
2. Descoberta: SSDP/UPnP/DIAL, anúncios Roku, mDNS (Cast, Android TV, ADB), HTTP Philips/Samsung e evidência TCP. Porta aberta ou anúncio de serviço é indício, não identidade. Recusas isoladas não são mostradas como host confirmado. Sem resposta não significa ausência de TV.
3. Classificação: modelo/sistema quando anunciado; senão candidato ou não identificado. Casos Philips e SEMP apenas se correspondência específica; nunca generalizar por marca.
4. Android: usar ferramenta ADB do SDK em computador, dispositivo escolhido e previamente autorizado. Obter SDK, release, ABI, build, patch, recursos TV, presença da loja/pacote. Indícios de firmware inconsistente bloqueiam automação de instalação por política conservadora. Certificação e DRM ainda requerem verificação presencial. Dispositivos com Fire OS usam loja Amazon.
5. Instalação: preferir loja oficial. Ação store abre ficha oficial no dispositivo, cliente confirma. Ação install aceita APK único local e somente com hash e pin de certificado entregues por fonte oficial autorizada, pacote br.com.skymais, requisitos verificáveis e confirmação explícita. Não inclui APK, pin ou distribuição de arquivos de terceiros; não contorna restrições de loja, DRM, certificação ou autenticação. Se variante oficial tiver identificador diferente, revisar antes de usar. Split APKs não suportados. Não sobrescrever app existente.
6. Testar ativação e reprodução com conta do cliente, inclusive canal ao vivo, áudio, tela cheia e estabilidade. Se houver falha, diferenciar rede, app, DRM/HDCP, disponibilidade, assinatura e dispositivo. Não inferir erro DRM pela tela branca ou app ausente. Não alterar MTU como regra geral.
7. Registrar apenas modelo, software e resultado anonimizado. Nunca publicar IPs de clientes, MAC, serial, credenciais, fotos ou listas de dispositivos.

## Comandos de campo — iPhone (a-Shell)
Executar separadamente:
```sh
curl -fL https://raw.githubusercontent.com/mayconcarvalho420/SmartInstaller/main/scanner.py -o scanner.py
python3 scanner.py --self-test
python3 scanner.py
```
Alvo específico: python3 scanner.py --target IP_DA_TV (substituir pelo IPv4 atual da TV dentro da rede autorizada).
A v0.4 validou descoberta de Roku por ECP, mas os novos métodos da v0.6 ainda não foram executados em iOS neste ambiente. A retirada dos comandos ECP é intencional, pode reduzir identificação de Roku quando multicast estiver bloqueado.

## Módulo Android — computador com Python e Android SDK
Baixar android_tools.py e instalar Platform Tools (adb) e Build Tools (apksigner/aapt2) oficiais no PATH.
```sh
python android_tools.py self-test
python android_tools.py devices
python android_tools.py diagnose --serial ID_DO_APARELHO
python android_tools.py store --serial ID_DO_APARELHO --certified
```
--certified significa que o técnico conferiu presencialmente a certificação; não é um teste automático. O cliente precisa autorizar e confirmar a instalação na loja.
A opção install está implementada, mas não está liberada operacionalmente sem APK e pins oficiais do parceiro. Consultar python android_tools.py install --help. Não baixar APK de site aleatório, não remover proteção. Encerrar depuração após atendimento conforme autorização e orientação do fabricante.

## Pendências de validação
- Executar self-tests incluídos, testes físicos e regressão Roku/Philips/Samsung, SEMP, Android TV certificado e box genérica.
- Validar multicast a-Shell e desenvolver app nativo iOS com Bonjour/permissões adequadas; navegador não é scanner completo.
- Confirmar catálogo e versões mínimas Android TV, variante oficial APK, certificado SHA-256 e regras de distribuição com SKY/parceiro.
- DRM: futuro módulo local via MediaDrm; por ora manual. Sem requisito específico confirmado.
- Instalação e reprodução ainda não validadas. Não prometer compatibilidade com todos os aparelhos.
