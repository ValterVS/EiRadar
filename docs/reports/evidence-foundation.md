# Fundação de dados e evidências

## Base e escopo

A branch `feat/evidence-foundation` parte de `177e98e`, então o último commit de `feat/product-foundation`. O checkout estava limpo e o PR #1 continuava aberto e em rascunho. O [PR #2](https://github.com/ValterVS/EiRadar/pull/2) usa a branch da fundação como base e preserva o PR anterior.

A entrega inclui registro auditável de permissões e estados, ledger de evidências com revisões, busca textual, histórico privado, normalização determinística, valores decimais, cadastro manual, importação CSV e worker PostgreSQL. A interface preserva o design Editorial Intelligence e a navegação autenticada em português brasileiro e inglês. O projeto roda sem credenciais de IA.

## Evidência de validação

A regressão local aprovou 33 testes Pytest, quatro Vitest e cinco Playwright. A transição `0001 → 0002`, a instalação a partir de banco vazio e a paridade Alembic foram exercitadas em PostgreSQL 17. As verificações abrangem permissões negadas por padrão, concorrência, retomada de checkpoint e lease, cancelamento, deduplicação, revogação, respostas HTTP simuladas e isolamento privado. Os cenários sintéticos permanecem separados dos dados do produto. Entre eles estão um lote com uma linha aceita, uma duplicada e uma rejeitada, e a retomada de uma coleta simulada com duas páginas, uma retentativa e uma repetição de registro.

A página de importação foi ajustada após a revisão para localizar o seletor de arquivos e manter a validação de tema no fluxo de preferências. A captura da listagem passou a aguardar a renderização da rota. A revisão de política agora persiste a versão antes de vincular tarefas no mesmo contexto transacional. O artefato de revisão reúne workspace, lista, detalhe, fontes, prévia, histórico, tema escuro e mobile. [Checks do PR](https://github.com/ValterVS/EiRadar/pull/2/checks).

O Compose publica somente `http://localhost:3000`. A API usa 8100 e o PostgreSQL 5432 na rede privada. O worker não publica porta. A validação nativa no Cloud usou `http://localhost:3200`, API em 8200 e um PostgreSQL 17 de teste em 55432. O ambiente Cloud já apresentava pouco espaço e o build completo da stack é atribuído ao CI. A sequência PowerShell foi documentada e não executada no Linux Cloud.

## Limites da homologação

| Dimensão | Classificação | Justificativa |
| --- | --- | --- |
| Implementação | APPROVED_WITH_RESERVATIONS | Base técnica e fluxos privados exercitados, com integrações externas condicionais e identidade em revisão. |
| Integrações reais | BLOCKED | Autoridades de uso não confirmadas. Os hosts de documentação retornaram 403 no proxy Cloud. Zero fontes homologadas ao vivo. |
| Qualidade e disponibilidade de dados | BLOCKED | Nenhum corpus real coletado. Os testes sintéticos validam a mecânica do ledger e a cobertura parcial. |
| Prontidão para a Etapa 03 | BLOCKED | O motor precisará de um conjunto real, autorizado e representativo para avaliação. |
| Lançamento público | BLOCKED | Direitos, controles de saída e proteção operacional precisam de homologação. Verificação de e-mail, recuperação de senha e aprovação visual continuam pendentes. |

Todos os contadores de coleta real são zero, inclusive requisições, registros recebidos, normalizados, rejeitados e deduplicados. O custo de API foi zero. A tentativa documental, a cobertura e a situação de cada fonte constam da [revisão de fontes](../sources/review.md). [Arquitetura](../architecture/evidence.md) · [Controles e operação](../security/acquisition.md) · [Importação](../methodology/private-imports.md).
