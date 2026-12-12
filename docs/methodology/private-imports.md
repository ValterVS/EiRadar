# Importação privada

A área Importações aceita cadastro estruturado e CSV UTF-8 separado por vírgulas, com até 64 KiB e 200 linhas. A conta pode manter até 5.000 evidências privadas e dez lotes ativos. O autor declara direito de uso e recorda o fundamento, licença ou consentimento. Esse fundamento permanece privado. Não existe publicação global nem processamento por IA.

Cabeçalhos obrigatórios são `original_id` e `origin_label`. Cada linha também precisa de `title` ou `description`. Campos aceitos:

```csv
original_id,origin_label,title,description,url,kind,language,country,region,published_on,event_on,category,amount,currency,meaning,reference_on,contract_id
```

Use datas ISO `AAAA-MM-DD`, código de país maiúsculo de duas letras, código de moeda de três letras e ponto decimal. Campos financeiros opcionais exigem `amount`, `currency` e `meaning` juntos. Significados aceitos: `estimated`, `budget`, `awarded`, `contract` e `paid`. Tipos seguem o OpenAPI e preservam a distinção entre observação, alegação, opinião e hipótese.

A validação identifica erros por linha e rejeita células com marcadores de fórmula. A confirmação revalida inteiramente o conteúdo. Se houver erros, é necessário consentir explicitamente com o processamento parcial. Lotes persistem durante a execução e mantêm o histórico e os contadores após a remoção do conteúdo temporário. Um ID de idempotência evita duplicar o lote quando a mesma confirmação é retransmitida. Repetir o ID de origem com conteúdo idêntico mantém a mesma revisão. Alterá-lo cria uma revisão da mesma evidência.

Pode-se cancelar um lote pendente. Registros já processados permanecem disponíveis e podem ser excluídos na página de detalhes. Nenhum arquivo executável, PDF, documento Office ou anexo é aceito.
