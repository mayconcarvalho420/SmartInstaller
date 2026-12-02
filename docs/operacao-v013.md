# SmartInstaller v0.13 — piloto
## Técnico
1. Identifique-se uma vez em Configuração (ex. TEC01), informe referência interna da OS quando disponível.
2. Buscar TVs na rede autorizada abre o Atalho existente. Ao terminar, importe smartinstaller-results.json ou cole seu conteúdo. A página exige versão 0.13, conclusão e data recente. Se a TV não for descoberta, use seleção manual.
3. Selecione a TV e confirme aparelho, autorização e plataforma. O catálogo informa casos conhecidos. Instalar SKY+ apresenta a rota suportada pela loja oficial. A página não instala remotamente. Android: módulo ADB no computador autorizado, com verificação de certificação, APK oficial e assinatura quando aplicável.
4. Após a instalação, marque que o app está instalado e abriu na TV correta. O aceite NÃO exige login, CPF, ativação, liberação do produto ou reprodução. Registre pendência se não concluir.
## Gestão
manager.html mostra histórico local, filtros por técnico e OS, instalações e pendências. Exporte e importe JSON por canal corporativo autorizado. Não há login de gerente, banco central, sincronização ou controle de acesso nesta fase. Não armazene CPF, nome, IP, MAC ou credenciais. Limpar dados do navegador pode apagar registros; exporte para backup. Não usar como registro oficial único.
## Integração
A referência interna da OS integra o esquema smartinstaller.jobs.v1. A futura API do provedor (GESPREV, nome/fornecedor e API a confirmar) deverá autenticar técnicos e gerentes, validar permissões e OS, registrar idempotência, auditoria, retenção e sincronização. Não há credenciais/API fornecidas; nenhum envio para o sistema do provedor é implementado.
## Versões
release.json indica a versão de piloto e commits imutáveis dos módulos. Página consulta sem cache e rejeita relatório de versão diferente. Atualização do scanner ainda exige comando no a-Shell; implantação central e atualização nativa dependem de infraestrutura futura. Não executar código de URLs não aprovadas.
## iOS nativo
ios/SmartInstallerApp.swift e ios/Info.plist iniciam protótipo independente do a-Shell. Em macOS/Xcode, crie projeto iOS SwiftUI (iOS 16+), substitua arquivo App pelo Swift fornecido e acrescente chaves de privacidade ao Info.plist do alvo; assine com conta Apple e teste em iPhone. Usa Network.framework/NWBrowser, solicita autorização do usuário e lista anúncios Bonjour. Não resolve todos os IPs, não tem paridade ICMP/SSDP, não instala SKY+ automaticamente. Não compilado, assinado ou distribuído nesta entrega. Apple: https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy.
## Liberação
Somente piloto até aprovação de testes de regressão, testes físicos e instalação nas plataformas suportadas. A v0.11 foi validada para identificação Roku, não instalação. A integração real exige API e ambiente de testes. A automação direta por APK exige distribuição oficial do parceiro e assinatura validada. Nunca coletar login ou CPF do assinante.
