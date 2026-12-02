# SmartInstaller v0.12 — procedimento de operação (piloto)

## Objetivo
Reduzir tempo de atendimento sem prometer instalação em aparelhos incompatíveis. Uso interno em piloto supervisionado; ainda não homologado para toda a equipe.

## Atendimento
1. Confirmar autorização do cliente para diagnóstico de rede e instalação, conferir TV/modelo e rede atual. Sem autorização, não escanear.
2. Executar scanner v0.12 pelo Atalho ou a-Shell; importar smartinstaller-results.json no mobile.html. Resultado de rede não substitui conferência física. Caso a TV não apareça, conferir IP no menu e usar --target, ou preencher identificação manualmente. Não alterar roteador ou firmware para tentar descobrir a TV.
3. Preparar instalação na seção de aceite. Confirmar plataforma e modelo; consultar loja oficial para o modelo e região. Roku: usar controle e loja oficial; não enviar ECP de terceiros. LG/Samsung/Fire TV: loja do fabricante. Sistemas proprietários: verificar modelo; se sem método oficial, encaminhar para box compatível. Não instalar APK Android em sistemas não Android.
4. Android TV certificado: no computador com Android SDK e aparelho previamente autorizado, usar python android_tools.py devices, depois diagnose --serial ID_DO_APARELHO. O fluxo workflow --serial ID_DO_APARELHO --certified abre a loja, pede confirmação de instalação e verifica presença do pacote e abertura. Se app já instalado, solicita abertura. --certified é declaração de conferência presencial, não teste automático. Para APK único, somente com autorização de distribuição e hash/certificado oficiais do parceiro, adicionar --apk CAMINHO --sha256 HASH --cert-sha256 PIN. Não usar APK aleatório, não sobrescrever nem contornar DRM/certificação. No iPhone o ADB não é executado pela página.
5. Cliente realiza login/ativação pelo canal oficial, sem entregar senha ao técnico. Testar canal ao vivo, áudio, imagem e estabilidade por pelo menos cinco minutos (critério de piloto, não requisito oficial SKY).
6. Registrar método, aceite e motivo de pendência. Só concluir após o checklist presencial. Se app não disponível, orientar alternativa oficialmente compatível, sem vender como garantia.
7. Encerrar sessão e depuração autorizada conforme orientações do fabricante. Não publicar IP, MAC, serial, nomes, senhas ou dados de assinantes. Relatório de campo omite IP; revisar observações livres antes de compartilhar.

## Critérios de liberação
- Self-tests do scanner e Android devem passar; validar importação JSON e aceite no Safari/iOS.
- Regressão de descoberta: Roku (SSDP unicast), Aiwa (ICMP), LG, Samsung, Android TV certificado, TV Box inconsistente, HQ e SEMP; repetir com rede autorizada de laboratório.
- Validar instalação/abertura e reprodução reais nas plataformas que serão oferecidas. Registrar resultados por modelo e versão. Testar cancelamento, app ausente, dispositivo desligado, falta de permissão, perda de rede e falha de instalação.
- Obter confirmação do parceiro SKY+ sobre variantes oficiais Android TV, distribuição APK, hash/certificado e regras de uso. Até então a opção APK permanece experimental e bloqueada sem entradas oficiais.
- Piloto com responsável técnico; medir tempo de atendimento, taxa de identificação confirmada, instalações concluídas e pendências. Não confundir ausência de resposta com incompatibilidade. Manter fallback manual e a v0.11 como referência de descoberta.
- Só liberar versão 1.0 após critérios aprovados pela operação. Não existe promessa de 100% de cobertura de televisores.

## Links oficiais
https://www.skymais.com.br/home/faq
https://www.skymais.com.br/ativar
https://developer.android.com/tools/adb
https://developer.roku.com/dev/docs/external-control-api
