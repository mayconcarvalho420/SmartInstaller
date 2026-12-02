# SmartInstaller v0.14 — piloto
Mantém o fluxo técnico e gerencial da v0.13 (docs/operacao-v013.md). A atualização amplia a descoberta e adiciona o assistente Android em computador.

## iPhone
Execute no a-Shell, em Documents, separadamente:
curl -fL https://raw.githubusercontent.com/mayconcarvalho420/SmartInstaller/454eef85e16988b5dbebd7064a13b645572e6ede/scanner.py -o scanner.py
python3 scanner.py --version
python3 scanner.py --self-test

Atalho existente: python3 ~/Documents/scanner.py --shortcut-authorized --report
Manter alerta de autorização com opção Cancelar; In App. Não executar sem autorização. Importe smartinstaller-results.json na página atualizada v0.14. Busca adicional pode demorar mais; não garante cobertura. A classificação Android TV Remote é indício, não confirma versão nem certificação.

## Android em computador
Instalar Platform Tools oficiais e Python. Baixar android_tools.py da revisão bdea17fe734b21aa172920f12e100798d13ba33f. Executar python android_tools.py self-test e python android_tools.py wizard. O assistente lista apenas aparelhos já autorizados pelo ADB; selecionar presencialmente e conferir autorização, diagnóstico e certificação Play Protect. Depuração sem fio por pareamento oficial em TVs Android 13+ quando suportada (https://developer.android.com/tools/adb); outros modelos dependem do procedimento oficial do fabricante. Não ativar ADB aberto nem conectar a aparelhos não autorizados. O assistente abre a ficha oficial SKY+ (br.com.skymais) e, após instalação na loja, verifica pacote e abertura. APK opcional somente oficial/autorizado, com hash e certificado fornecidos pelo parceiro; não há APK incluído. Firmware inconsistente ou não certificado bloqueia automação. Não coletar CPF/login. Roku, LG, Samsung e Fire TV continuam com procedimento assistido na loja.

## Validação
Testes unitários de recuperação e lógica operacional adicionados, execução ainda não confirmada. Testar em laboratório e em Android TV certificado antes de liberar para equipes. A Box NRD91N permanece bloqueada até comprovação de suporte e segurança. Não considerar instalação, ativação e reprodução equivalentes.
