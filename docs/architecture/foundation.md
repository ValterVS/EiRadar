# Arquitetura da fundação

A aplicação usa um monólito modular em FastAPI, com domínio de contas em `apps/api/eiradar/accounts`. A interface Next.js usa App Router e guarda as responsabilidades de apresentação e mediação HTTP. O PostgreSQL 17 concentra transações, sessões e auditoria. A futura execução assíncrona poderá usar outro processo com os mesmos módulos de domínio. Os limites deverão ser revistos quando os fluxos de coleta e evidências forem definidos.

```mermaid
flowchart LR
  Browser[Navegador] --> Next[Next.js]
  Next -->|API interna| FastAPI[FastAPI]
  FastAPI --> DB[(PostgreSQL 17)]
  Alembic --> DB
```

- **Interface.** Node 24 LTS, React 19, TypeScript 5.9 estrito, Tailwind 4 e Next 16. CSS com tokens centralizados, Geist e Geist Mono locais, e componentes nativos para navegação e formulários. A escolha por dicionários tipados, rotas localizadas explícitas e `Intl` evita uma dependência extra para dois idiomas. Reavaliar ao introduzir pluralização e conteúdo regional mais amplo.
- **API.** Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, psycopg 3 e Alembic, com versões concretas no `uv.lock`. O navegador usa `/api` na mesma origem. A passagem HTTP autoriza caminhos e métodos conhecidos, limita o corpo e encaminha os cabeçalhos necessários. O workspace consulta a sessão no servidor. A API decide a autorização.
- **Dados.** UUID para usuários e auditoria, e hash SHA-256 como chave de sessão. A tabela `users` incorpora perfil e preferências para evitar dependências artificiais de um-para-um. Unicidade de e-mail em minúsculas, enums restringidos no banco, FKs com deleção em cascata, datas em `timestamptz` e conexões em UTC. Índices atendem unicidade, consulta por conta e expiração. Busca textual poderá usar `tsvector` e GIN quando houver corpus e avaliação. Busca semântica depende de necessidades mensuradas e revisão de retenção.
- **Validação.** GitHub Actions usa PostgreSQL real, ciclo Alembic, verificação de paridade dos contratos, testes, build, E2E e auditoria. Recomenda-se configurar posteriormente proteção de `main` com revisão de PR, check Quality obrigatório e bloqueio de force push.

## Contratos

```text
apps/api/eiradar/accounts/schemas.py → packages/contracts/openapi.json → packages/contracts/api.d.ts
```

Depois de alterar as rotas ou schemas, em `apps/api` execute `uv run python export_contract.py` e salve a saída UTF-8 em `packages/contracts/openapi.json`. Em `apps/web`, execute `npm run contracts`. No Windows PowerShell 5.1, redirecione no `cmd.exe` para evitar o padrão UTF-16. No PowerShell 7, use `Out-File -Encoding utf8`. Atualize e versione os dois arquivos gerados.

## Referências oficiais consultadas

- Next.js App Router, instalação e TypeScript. [Documentação oficial](https://nextjs.org/docs/app/getting-started/installation)
- FastAPI, módulos e roteadores. [Documentação oficial](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- PostgreSQL 17 e datas com fuso. [Documentação oficial](https://www.postgresql.org/docs/17/datatype-datetime.html)
- Alembic, revisão de migrações geradas e detecção de divergências. [Documentação oficial](https://alembic.sqlalchemy.org/en/latest/autogenerate.html)
- Compose, dependências e condições de saúde. [Especificação oficial](https://github.com/compose-spec/compose-spec/blob/main/05-services.md)
