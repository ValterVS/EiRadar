# Preparação da homologação real das fontes

A atividade começou no commit `b1f3e18`, com checkout limpo e o [PR #2](https://github.com/ValterVS/EiRadar/pull/2) aberto em rascunho sobre `feat/product-foundation`. O Quality desse commit estava aprovado. O trabalho continua na mesma branch e no mesmo PR.

## Resultado

A [revisão documental](../sources/review.md) identifica as referências oficiais fornecidas pela liderança, as tentativas diretas e os direitos ainda condicionais. TED é a primeira candidata. O reuso comercial em seu aviso legal e a política de dados abertos do PNCP fundamentam investigações delimitadas. Find a Tender ainda exige confirmar a incidência da OGL no conjunto e o contrato de continuação. Nenhuma aprovação operacional foi gravada pelo agente.

O Cloud não resolveu os três hosts oficiais localmente. Os pedidos ao proxy retornaram HTTP 403 no CONNECT, antes de atingir as APIs. Todas as fontes registram zero requisições de coleta, respostas válidas, registros recebidos, persistidos, normalizados, duplicidades e rejeições reais. Não há cobertura observada ou avaliação de utilidade do corpus. Houve zero chamadas pagas.

## Correções delimitadas

- O TED conserva títulos em todos os idiomas disponíveis no campo atual. O padrão de apresentação é explícito e a origem linguística fica desconhecida quando não comprovada. Os nomes adicionais de campos permanecem pendentes de cotejo e resposta real.
- O PNCP guarda o valor total homologado como homologado. A URL de proveniência só aceita referência institucional HTTPS recebida do próprio PNCP. Sem referência assim identificada, preserva o número de controle e registra a URL como desconhecida. A modalidade e a cobertura são provisórias.
- A continuação de Find a Tender permanece bloqueada. O worker jamais usa um destino retornado pelo provedor.
- A CLI e o worker compartilhados suportam um piloto de um dia, uma requisição e uma entrada. A fila geral não consome tarefas de piloto. A operação preserva teto cumulativo, histórico, revisão de política e relatório sanitizado. A execução local é descrita no [procedimento PowerShell](../sources/pilot-windows.md).

## Validação e classificação

No Cloud Linux passaram 38 testes Pytest com PostgreSQL 17, as migrações entre `0002` e `0003`, a verificação de paridade e quatro testes Vitest. O cenário dirigido mede a reserva, a resposta simulada, os efeitos persistidos, a retenção privada, a cobertura parcial e os limites cumulativos. Os cinco fluxos Playwright existentes e a rejeição operacional em PowerShell fazem parte dos [checks do PR](https://github.com/ValterVS/EiRadar/pull/2/checks). A disponibilidade das APIs externas é independente do CI. A execução no Windows e a conexão com fontes reais continuam sem validação.

| Dimensão | Classificação | Justificativa |
| --- | --- | --- |
| Implementação complementar | APPROVED_WITH_RESERVATIONS | Fluxo controlado e testes locais entregues. Execução Windows e acesso externo ainda pendentes. |
| Permissões documentais | APPROVED_WITH_RESERVATIONS | Fundamentos fornecidos para TED e PNCP. Direitos por campo, exceções, retenção e aplicabilidade ao Find a Tender precisam de confirmação operacional. |
| Integrações reais | BLOCKED | Proxy Cloud rejeita os hosts. Nenhuma carga real atravessou o pipeline. |
| Qualidade do corpus | BLOCKED | Nenhum registro real recebido ou armazenado. |
| Prontidão para a Etapa 03 | BLOCKED | Falta corpus autorizado com cobertura e utilidade observadas. |
| Prontidão comercial | BLOCKED | Faltam homologações de dados e operação, além das pendências de conta já registradas na fundação. |
