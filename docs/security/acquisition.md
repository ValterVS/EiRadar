# Segurança e operação da aquisição

## Controles de acesso

A autorização externa requer (1) revisão versionada com coleta, uso comercial e armazenamento, (2) estado operacional pronto, (3) qualificação técnica compatível, (4) versão de conector esperada e (5) `EXTERNAL_COLLECTIONS=true`. Publicação entre contas também exige compartilhamento na revisão de ingestão e na atual. Nenhuma entrada do usuário concede permissões globais. A API autentica cada operação, exige origem nas mutações e deriva a conta da sessão. Históricos, cancelamento e exclusão de registros privados seguem o mesmo escopo.

Alterações de fonte usam credenciais operacionais do banco e CLI. O arquivo JSON de revisão inclui `governance`, `operation`, `qualification`, `terms_url`, `license`, `attribution`, `review_reference`, `reviewed_by`, `collect`, `commercial`, `store`, `share`, `retention_days`, `request_limit` e `record_limit`. O último intervalo periódico opcional é `interval_hours`, mínimo de 24 horas. Uma política nova interrompe trabalhos versionados anteriores. Operadores devem registrar apenas informações de direitos revisadas e referências aptas a aparecer na área de fontes.

## Rede

O worker usa destinos HTTPS fixos no código, com caminhos gerados de filtros tipados. Rejeita redirecionamentos, endereços privados, especiais e multicast, usa o IP resolvido na conexão e verifica o nome original em TLS. O transporte pede JSON sem compressão, limita respostas a 512 KiB e verifica o tempo da chamada. O resolver e as operações TCP são dependências do SO. Restrinja a saída do worker aos hosts autorizados no ambiente real e use timeouts no resolvedor. O transporte requer conectividade direta autorizada. Redes com proxy obrigatório ficam sem coletas até homologar um transporte compatível. URLs de referência fornecidas pelo usuário são dados e jamais são chamadas pelo worker.

O contrato de continuação de Find a Tender permanece por homologar. Se a primeira página referenciar uma continuação, a página recebida é preservada e a execução fica incompleta. O worker não segue URLs recebidas de fornecedores. Curtos períodos de Retry-After numéricos são respeitados. Valores longos ou em data exigem operação assistida.

## Fila e operação

A entrega é pelo menos uma vez com efeitos idempotentes. `FOR UPDATE SKIP LOCKED` distribui trabalhos. Leases de 90 segundos, renovados entre passos, e UUID de posse protegem contra gravações atrasadas. A transação fecha antes de rede externa. Efeitos de uma página, contadores e checkpoint confirmam juntos. Interrupção depois de reservar uma chamada pode consumir orçamento sem resposta observável. A auditoria preserva a reserva e o estado indeterminado. Cancelamento é cooperativo. Uma requisição já reservada pode terminar durante a alteração de política ou pedido de cancelamento. O worker revalida a regra antes de persistir.

O limite inicial é uma coleta ativa por fonte e um intervalo mínimo de 15 minutos entre coletas. Cada trabalho permite até 20 requisições e 200 registros conforme política. Um piloto autorizado de fonte validada offline usa um teto cumulativo por fonte antes da homologação, sem agendamento periódico. Cada coleta tem janela máxima de sete dias e três tentativas. A aquisição periódica exige `EXTERNAL_SCHEDULE=true`. A limpeza de contas e retenção de evidências é agendada diariamente sem acesso externo.

```bash
docker compose logs --tail 100 worker
docker compose exec worker python -m eiradar.evidence.worker --health
docker compose exec worker python -m eiradar.evidence.admin review pncp /caminho/interno/revisao.json
docker compose exec worker python -m eiradar.evidence.admin enqueue pncp 2026-12-01 2026-12-01
docker compose exec worker python -m eiradar.evidence.admin inspect <id-da-tarefa>
docker compose exec worker python -m eiradar.evidence.admin cancel <id-da-tarefa>
```

Os comandos de revisão e coleta pressupõem submissão dos termos verificados e configuração deliberada. A configuração padrão mantém todas as candidatas desabilitadas. A saída de diagnóstico enumera contadores, tentativas e páginas, sem corpos de respostas ou credenciais. O health check usa heartbeat local do processo. Alterações de rede para lançamento pedem validação independente.

## Piloto sem agendamento

Use o [procedimento de homologação local](../sources/pilot-windows.md) para revisar explicitamente a política antes de criar uma tarefa `enqueue --pilot`. Um worker iniciado com `--pilot-job` só pode tomar a tarefa de piloto indicada. A fila geral deixa essas tarefas para o operador. O piloto exige um dia, limita uma requisição e uma entrada e usa o teto cumulativo por fonte mesmo se a qualificação técnica tiver sido alterada. A saída de `inspect` informa reservas, respostas válidas e gravações efetivamente retidas sem incluir conteúdo de evidências.

O TED preserva o conjunto de títulos e usa uma preferência explícita de idioma para exibição. O idioma original fica indefinido quando o contrato oferece apenas traduções. O PNCP preserva valor homologado separadamente e aceita como referência de origem apenas links HTTPS do próprio portal. Links individuais ausentes ficam nulos até a rota canônica ser confirmada.
