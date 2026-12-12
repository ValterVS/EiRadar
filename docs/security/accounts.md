# Contas e segurança

Senhas usam Argon2id. O cadastro aplica 12 a 128 caracteres. A resposta de login agrupa conta ausente e senha incorreta e executa Argon2id nos dois casos. O cadastro tem mensagem genérica para duplicidade. Como cadastro válido cria sessão imediatamente, ainda é possível inferir diferenças de resultado. Antes de um lançamento público, adote verificação de endereço, recuperação com comprovante de posse e política de abuso.

O cookie HttpOnly carrega um segredo aleatório de 256 bits. O banco guarda seu hash. O fluxo cria uma sessão no cadastro, gira a sessão atual no login e revoga todas as sessões da conta ao alterar a senha, emitindo nova sessão para o navegador atual. Logout revoga a sessão apresentada. A validade é absoluta, configurada em 168 horas ou menos. HTTPS ativa Secure e prefixo `__Host-`, sem `Domain`. O ambiente de produção exige HTTPS e rejeita credenciais de configuração evidentemente fracas.

Mutações exigem JSON e `Origin` exato igual a `PUBLIC_ORIGIN`. A API é interna por padrão e funciona sem CORS. O proxy web encaminha apenas os cabeçalhos e endpoints usados. Configure a origem exatamente como aparece no navegador. O escopo da conta vem da sessão, sem parâmetros de ID fornecidos pelo usuário. Alterações críticas concorrem sob bloqueio da linha da conta. Senhas, cookies, corpo e query string ficam fora dos logs de aplicação.

O limite usa incrementos atômicos no PostgreSQL em janelas fixas de cinco minutos. Cadastro usa 5 tentativas por e-mail normalizado e 60 compartilhadas. Login usa 8 e 240, respectivamente. Alteração de senha usa 5 por conta. IDs do limitador derivados de e-mail recebem HMAC com chave de configuração. Os limites compartilhados podem afetar usuários legítimos durante abuso. A operação pública precisa de proteção adicional no perímetro, com IP obtido de proxy confiável, monitoramento e revisão de capacidade.

Auditoria registra cadastro, login, logout e alteração de senha, com ID de conta, tipo e data. Use `python -m eiradar.maintenance` diariamente em operação assistida para excluir sessões vencidas, limites antigos e eventos com mais de 90 dias. A fundação não inclui um agendador. Antes da homologação comercial, revise minimização, atendimento a solicitações de titulares, backup e restauração, gestão de incidentes, retenção e política de privacidade.

Verificação de e-mail, recuperação de senha e login social estão desabilitados. O ambiente local oferece somente acesso de desenvolvimento. O exemplo usa HTTPS apenas quando se configura terminação TLS e a origem correspondente.
