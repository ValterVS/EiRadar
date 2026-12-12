# Revisão inicial das fontes de contratação

Consulta em 12/12/2026. O proxy Cloud recusou o acesso aos cinco hosts de documentação com HTTP 403 no túnel CONNECT. As URLs abaixo identificam os pontos de consulta. A revisão documental permanece pendente e o registro começa desabilitado. Foram feitas zero requisições a endpoints de coleta, com zero registros recebidos ou processados e custo zero.

| Fonte | Publicador e cobertura | Referência de consulta | Governança inicial |
| --- | --- | --- | --- |
| PNCP | Portal Nacional de Contratações Públicas, Brasil | [Manuais do PNCP](https://www.gov.br/pncp/pt-br/central-de-conteudo/manuais) | Condicional. Confirmar licença de reutilização comercial, registro e redistribuição, retenção e tratamento de dados pessoais. |
| TED | Serviço das Publicações da União Europeia | [TED Search API](https://docs.ted.europa.eu/api/latest/index.html) | Condicional. Confirmar condições de reutilização para campos e avisos, atribuição, exceções e efeitos de retirada. |
| Find a Tender | Serviço de contratação do Reino Unido | [Informações do serviço](https://www.find-tender.service.gov.uk/Info/Information) · [Open Government Licence](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) | Condicional. Confirmar aplicabilidade da licença aos campos usados, atribuição e exceções de dados pessoais e terceiros. |
| USAspending | Departamento do Tesouro dos Estados Unidos | [API oficial](https://api.usaspending.gov/docs/endpoints) | Alternativa investigada com acesso documental bloqueado. Nenhum conector planejado nesta entrega. |

Os contratos offline representam hipóteses de integração. PNCP usa o número de controle e consulta paginada. TED usa o número de publicação e pesquisa paginada. Find a Tender usa releases OCDS com `ocid` e `id` distintos. Esses formatos e URLs precisam ser comparados à documentação atual e a um piloto antes da homologação real.

Preencha no registro de revisão os termos e a licença aplicáveis ao conteúdo, direitos de coleta, uso comercial, armazenamento, compartilhamento e atribuição. Documente retenção, retirada, tratamento de dados pessoais e eventual processamento por IA, que começa desabilitado. Confirme autenticação, custo, cotas, atualização, filtros, limites de paginação, identificadores, dependências e datas de revisão antes de autorizar. A licença de um SDK ou de uma especificação nunca substitui a licença dos registros.

As três fontes prioritárias representam contratações públicas. Cada portal oferece cobertura institucional própria. Sobreposições e republicações devem preservar a cadeia de proveniência. Essa cobertura não permite extrapolar demanda privada.

| Fonte | Contrato candidato testado localmente | Limitação decisiva |
| --- | --- | --- |
| PNCP | `GET https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao` | Consulta provisória de pregão eletrônico. Modalidade, significado de valor homologado e cobertura precisam de cotejo oficial. |
| TED | `POST https://api.ted.europa.eu/v3/notices/search` | Campos mínimos de aviso. Revisar sintaxe, unidade de data, mapa de idiomas e paginação contra documentação e resposta reais. |
| Find a Tender | `GET https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages` | O contrato de continuação não foi confirmado. O worker guarda registros permitidos da página recebida e marca a execução incompleta. |
