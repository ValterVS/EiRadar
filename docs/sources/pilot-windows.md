# Piloto controlado em Windows

Use PowerShell 7, Docker Desktop com contêineres Linux e uma rede autorizada a alcançar diretamente o host oficial em HTTPS. O transporte verifica o IP público e o nome TLS. Se sua organização exigir proxy, coordene com a administração da rede antes do piloto. A configuração padrão não faz coleta e não contém permissões prontas para ativação.

## Preparar e revisar

Na raiz do EiRadar, prepare `.env` conforme o [README](../../README.md) somente se o arquivo ainda não existir. O piloto usa o projeto Compose separado `eiradar-source-pilots` e mantém seu volume para garantir a contagem cumulativa. Nunca troque o projeto ou o volume para repetir um orçamento. Traga para o procedimento o mesmo banco de homologação usado por tentativas anteriores. O Cloud registrou zero tentativas em todos os portais.

Prepare TED primeiro. Confirme os termos vigentes, a atribuição, o direito de coletar e guardar os campos do piloto e a ausência de cobranças. Registre a janela, a versão dos termos, quem revisou, a retenção e as exceções de dados pessoais. A coleta inicial do TED é de um aviso em um dia UTC. Ela apenas testa o contrato mínimo. Não usa anexos nem pretende selecionar demanda de software.

```powershell
docker compose -p eiradar-source-pilots build api
docker compose -p eiradar-source-pilots up -d --wait db
docker compose -p eiradar-source-pilots run --rm -T --no-deps migrate
New-Item -ItemType Directory -Force artifacts | Out-Null
if (-not (Test-Path -LiteralPath artifacts/ted-review.json)) {
    Copy-Item docs/sources/pilot-review.example.json artifacts/ted-review.json
}
```

O modelo permanece condicional e desabilitado. O responsável operacional só muda a cópia para `governance=authorized`, `operation=ready` e as permissões de coleta, uso comercial e armazenamento após a avaliação documentada. Preencha licença, atribuição, URL dos termos, pessoa e referência da revisão. Mantenha `share=false`, `interval_hours=null`, `request_limit=1`, `record_limit=1` e a qualificação efetivamente comprovada. Nenhuma dessas operações concede aprovação jurídica ou aprova publicação.

Registre a revisão separadamente. O arquivo é lido pela CLI via stdin e pode ficar fora do Git.

```powershell
$previousEncoding = $OutputEncoding
try {
    $OutputEncoding = [System.Text.UTF8Encoding]::new($false)
    Get-Content -LiteralPath artifacts/ted-review.json -Raw -Encoding utf8 |
        docker compose -p eiradar-source-pilots run --rm -T --no-deps worker python -m eiradar.evidence.admin review ted -
} finally {
    $OutputEncoding = $previousEncoding
}
```

## Executar o primeiro piloto

Substitua a data por um dia UTC concluído identificado na documentação do portal. Mantenha o escopo por fonte. Para PNCP e Find a Tender, aplique suas próprias revisões antes de substituir `ted` pelo respectivo identificador.

```powershell
pwsh -NoProfile -File scripts/Invoke-SourcePilot.ps1 -Source ted -Date 2026-12-01
```

O script verifica a configuração, inicia o banco, migra e pede à CLI que enfileire um único trabalho. A CLI valida a política. Somente o contêiner transitório de execução recebe `EXTERNAL_COLLECTIONS=true`, com `EXTERNAL_SCHEDULE=false`. O worker usa o pipeline existente e só pode tomar a tarefa indicada. O limite é uma requisição e uma entrada, sem retentativa HTTP no piloto inicial. A reserva conta nos tetos cumulativos de 20 requisições e 200 registros por fonte. Uma solicitação em curso pode terminar durante o cancelamento.

Use Ctrl+C para solicitar cancelamento. Se o terminal for encerrado abruptamente, copie o UUID impresso e execute a seguir. O estado permanece no banco. O projeto contém apenas o PostgreSQL persistente após a execução. `down` para os contêineres preservando o histórico.

```powershell
$pilotJob = '<UUID impresso>'
docker compose -p eiradar-source-pilots run --rm -T --no-deps worker python -m eiradar.evidence.admin cancel $pilotJob
docker compose -p eiradar-source-pilots run --rm -T --no-deps worker python -m eiradar.evidence.admin inspect $pilotJob
docker compose -p eiradar-source-pilots down
```

## Ler o relatório

O arquivo `artifacts/pilots/<fonte>-<UUID>.json` contém a janela, a versão da política e do conector, as requisições reservadas, as respostas válidas, as páginas, os registros recebidos, normalizados, deduplicados, rejeitados, escritos e ainda retidos. Há contadores agregados de referências, compradores e famílias conhecidos entre as revisões retidas. Uma reserva sem resposta fica explícita. O relatório exclui corpos, títulos, descrições e credenciais.

```powershell
$latest = Get-ChildItem artifacts/pilots -Filter 'ted-*.json' |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
Get-Content -LiteralPath $latest.FullName -Raw | ConvertFrom-Json |
    Select-Object state, complete, requests_reserved, valid_responses, received,
        normalized, persisted_writes, retained_revisions, retained_references, duplicates, rejected
```

Um piloto de dados só fica apto para homologação se os termos e o escopo tiverem fundamento, houver resposta real válida, a revisão estiver persistida e a referência oficial for conferida. Se só houver duplicatas, vincule o relatório à revisão anteriormente persistida. Páginas incompletas, ausência de registros, campos de identidade insuficientes ou rejeições ficam explícitos. Um HTTP 200 com histórico parcial não valida paginação nem utilidade do corpus.

Se a revisão permitir inspeção de conteúdo, consulte somente as revisões retidas da tarefa no banco interno. O exemplo abaixo não habilita compartilhamento. A referência retornada deve ser conferida no portal. Evite redirecionar essa saída para o Git ou para logs compartilhados.

```powershell
$pilotJob = ([guid]$pilotJob).ToString()
@'
SELECT e.original_id, r.url, r.published_on, r.title, r.localized_titles,
       r.category, r.country, r.buyer_id, e.family_key
FROM evidence_revisions r JOIN evidence e ON e.id = r.evidence_id
WHERE r.job_id = :'pilot_job'::uuid
  AND (r.expires_at IS NULL OR r.expires_at > now())
ORDER BY e.original_id, r.number
LIMIT 10;
'@ | docker compose -p eiradar-source-pilots exec -T db psql -X -U eiradar -d eiradar -v "pilot_job=$pilotJob"
```

A avaliação humana futura deve registrar fonte, janela, filtros, cobertura e restrições. Quando os campos forem confirmados, prefira CPV e outros filtros oficiais que identifiquem software, integração, automação, digitalização, gestão e infraestrutura. Confira uma amostra de necessidades explícitas, descrições insuficientes, valores, vínculos, atualizações e irrelevância para o público do EiRadar. Preserve apenas registros autorizados fora do Git. A primeira página e a amostra de contratações públicas não sustentam representatividade generalizada.

O script usa comandos Docker e PowerShell comuns a Windows e Linux. O CI executa a rejeição da política inicial em PowerShell 7 no Linux, com PostgreSQL real e nenhuma requisição de coleta. A validação do worker com provedor simulado é separada. A execução no Windows e a conectividade real permanecem sem verificação neste ambiente.
