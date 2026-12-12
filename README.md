# EiRadar

Descubra o que vale a pena construir antes de investir tempo e dinheiro. O EiRadar é uma plataforma independente de inteligência comercial baseada em evidências, criada por Valter da Silva.

Esta fundação oferece uma página pública em português brasileiro e inglês, cadastro, login, perfil, preferências e workspace. A análise de mercado terá implantação nas próximas macroetapas.

## Iniciar localmente

Use Docker Engine com Compose v2 ou Docker Desktop com contêineres Linux. Execute os comandos na raiz deste repositório.

**Linux e macOS**, com OpenSSL:

```bash
sed '/^POSTGRES_PASSWORD=$/d; /^AUTH_RATE_SECRET=$/d' .env.example > .env
printf 'POSTGRES_PASSWORD=%s\nAUTH_RATE_SECRET=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" >> .env
docker compose up --build --wait
```

**Windows PowerShell**, com Docker Desktop:

```powershell
function New-EiRadarSecret([int]$Length) {
  $Bytes = New-Object byte[] $Length
  $Rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  try { $Rng.GetBytes($Bytes) } finally { $Rng.Dispose() }
  ([BitConverter]::ToString($Bytes) -replace '-', '').ToLowerInvariant()
}
$EiRadarEnv = Get-Content .env.example | Where-Object { $_ -notmatch '^(POSTGRES_PASSWORD|AUTH_RATE_SECRET)=$' }
$EiRadarEnv + @(
  "POSTGRES_PASSWORD=$(New-EiRadarSecret 24)"
  "AUTH_RATE_SECRET=$(New-EiRadarSecret 32)"
) | Set-Content -Encoding ascii .env
docker compose up --build --wait
```

Abra [EiRadar](http://localhost:3000). Rotas públicas incluem `/pt-BR`, `/en`, `/pt-BR/login` e `/pt-BR/register`. O workspace fica em `/pt-BR/workspace` ou `/en/workspace`. A prontidão conjunta pode ser consultada em [`/api/ready`](http://localhost:3000/api/ready). A API usa 8100 e o PostgreSQL usa 5432 na rede privada do Compose. Somente a web é publicada, em loopback. Cadastre sua própria conta.

Guarde o `.env` entre execuções para preservar os segredos associados ao volume. Para mudar a porta, ajuste `WEB_PORT` e `PUBLIC_ORIGIN` juntos, incluindo o host exato. `http://localhost:3000` e `http://127.0.0.1:3000` são origens diferentes.

```bash
docker compose ps -a
docker compose logs --tail 80 db migrate api web
docker compose run --rm migrate alembic current
docker compose run --rm migrate alembic upgrade head
docker compose exec api python -m eiradar.maintenance
docker compose down
```

`down` preserva o volume. Uma falha de senha ao reutilizar o volume indica que o `.env` deve corresponder à senha utilizada na inicialização do banco. Para iniciar com um banco dedicado e vazio sem afetar o volume principal, use outro nome de projeto via `docker compose -p` e ajuste a porta. Para verificar um erro de origem, abra a URL exata definida em `PUBLIC_ORIGIN`.

## Desenvolvimento e testes

Use Node 24, Python 3.12, uv e um PostgreSQL 17 dedicado. O workflow [Quality](.github/workflows/quality.yml) documenta a execução completa, incluindo um banco `eiradar_test` e a criação e reversão da migração em bancos descartáveis. Passe ao processo `DATABASE_URL`, `PUBLIC_ORIGIN`, `AUTH_RATE_SECRET` e `ENVIRONMENT=test` para a suíte Python. Os testes limpam as tabelas da aplicação no banco com sufixo `_test`.

```bash
cd apps/api
uv sync --locked
uv run alembic upgrade head
uv run alembic check
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

```bash
cd apps/web
npm ci
npm run lint
npm run typecheck
npm test
npm run build
npx playwright install chromium
npm run e2e
```

O Playwright espera a aplicação e o banco descartável em execução, por padrão em `http://localhost:3000`. Para executar com Docker, mantenha o ambiente Compose em execução a partir da raiz e rode os comandos web em outro terminal. O teste cadastra contas de avaliação. Use `EIRADAR_TEST_URL` para indicar outra origem e `EIRADAR_SCREENSHOTS` para armazenar as capturas. Em PowerShell, defina variáveis com `$env:NOME = 'valor'`. O CI registra as capturas como artefato.

## Documentação

- [Visão, metodologia e fases](docs/methodology/product.md)
- [Arquitetura e contratos](docs/architecture/foundation.md)
- [Segurança e operação de contas](docs/security/accounts.md)
- [Governança de fontes](docs/sources/governance.md)

A identidade visual é uma proposta para avaliação do proprietário. Verificação de e-mail e recuperação de senha serão necessárias para a homologação comercial.

## Evidências e worker

O Compose também inicia o worker de evidências. Consulte `/pt-BR/workspace/evidence`, `/pt-BR/workspace/sources` e `/pt-BR/workspace/imports` após entrar. A instância vem sem registros de mercado, com as coletas externas desabilitadas. A importação privada funciona com o mesmo comando de inicialização no Linux, macOS e PowerShell.

- [Arquitetura de aquisição e ledger](docs/architecture/evidence.md)
- [Revisão e estado dos conectores](docs/sources/review.md)
- [Operação e controles do worker](docs/security/acquisition.md)
- [Contrato de importação privada](docs/methodology/private-imports.md)

O piloto mínimo de fonte externa usa um projeto Compose separado e revisão explícita de política. [Procedimento de homologação no Windows](docs/sources/pilot-windows.md).
