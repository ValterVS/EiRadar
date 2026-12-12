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

## Revisão complementar de 12/12/2026

A liderança técnica forneceu os resultados documentais abaixo. A equipe neste ambiente tentou acessar diretamente o aviso legal e o guia de busca do TED, a página de dados abertos do PNCP e a documentação OCDS do Find a Tender. O proxy recusou cada túnel com HTTP 403. A documentação primária não foi lida diretamente pelo Cloud. As afirmações da liderança orientam a revisão de escopo de cada campo.

| Fonte | Fundamento fornecido | Escopo a confirmar antes de habilitar |
| --- | --- | --- |
| TED | O aviso legal admite reuso comercial e não comercial dos avisos do suplemento do JOUE, sujeito a exceções. A Search API dispensa autenticação e a documentação contempla serviços comerciais de valor agregado. [Aviso legal](https://ted.europa.eu/en/legal-notice) · [Search API](https://docs.ted.europa.eu/api/latest/search.html) · [Reuso da API](https://docs.ted.europa.eu/ODS/latest/reuse/search-api.html) · [Guia para reutilizadores](https://ted.europa.eu/en/simap/developers-corner-for-reusers) · [Ajuda sobre reuso](https://ted.europa.eu/en/help/data-reuse) | Confirmar exceções, atribuição e retenção para número, data e títulos de avisos específicos. Ampliar para descrição, CPV, comprador institucional, procedimento e valores depois de conferir os nomes, os formatos e os direitos desses campos. O mapa de títulos indica idiomas disponíveis, sem identificar por si o idioma original. |
| PNCP | O órgão prevê reuso de dados abertos e manipulação em aplicações externas. O Decreto nº 8.777/2016 estabelece a política federal aplicável. A API de consulta tem escopo distinto das APIs de publicação. [Dados abertos](https://www.gov.br/pncp/pt-br/acesso-a-informacao/copy_of_dados-abertos) · [Perguntas e respostas](https://www.gov.br/pncp/pt-br/pncp/perguntas-e-respostas/) · [Decreto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) · [Swagger oficial](https://pncp.gov.br/api/consulta/swagger-ui/index.html) · [Manual](https://pncp.gov.br/manual/pt-br/latest/singlehtml/) | Validar modalidade, data, paginação e URL individual a partir do número de controle. Valor total homologado conserva esse significado. Confirmar direitos dos campos estruturados separadamente de anexos e conteúdo de terceiros. |
| Find a Tender | O governo britânico confirma API oficial OCDS. A OGL 3.0 prevê reuso comercial para materiais abrangidos, com exceções para dados pessoais e determinados direitos de terceiros. [Política de open contracting](https://www.gov.uk/government/publications/open-contracting) · [Endpoint OCDS](https://www.find-tender.service.gov.uk/apidocumentation/1.0/GET-ocdsReleasePackages) · [Licença](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) · [Exceções](https://www.nationalarchives.gov.uk/information-management/re-using-public-sector-information/uk-government-licensing-framework/open-government-licence/exceptions-to-ogl/) · [Ficha OCDS](https://data.open-contracting.org/en/publication/41) | A aplicabilidade da OGL aos releases escolhidos ainda requer comprovação específica. Confirmar filtros temporais, referência oficial do aviso, semântica das datas e do valor de contratos e formato da continuação. |

### Política de campo

- Autorizar primeiro identificadores de aviso e processo, datas e categorias institucionais. Admitir título e descrição somente quando a aplicação dos termos e o tratamento de possíveis dados pessoais em texto livre estiverem documentados. O adaptador seleciona campos conhecidos e limpa HTML, mas essa limpeza não equivale a anonimização.
- Autorizar valores apenas com semântica e moeda originais identificadas. Restringir o comprador a uma organização institucional, após confirmação do contrato. Excluir nomes e contatos individuais, endereços particulares, identificadores pessoais, respostas brutas e anexos.
- Usar atribuição da fonte e URL oficial quando verificável. Manter retenção curta e explicitamente revisada para o piloto. Por padrão, conservar a revisão de coleta sem compartilhamento. Em retirada, revogar a política e usar a remoção já implementada no ledger. Processamento externo por IA permanece desabilitado.
- O fundamento documental de TED e PNCP permite priorizar a revisão de escopo. Find a Tender depende ainda da licença específica e da continuação. Nenhuma dessas constatações registra uma aprovação jurídica do proprietário, ativa fonte ou confirma contrato ao vivo.

### Diagnóstico direto e contadores

Em 12/12/2026, a política Cloud estava atual, restrita e aplicada, sem os hosts das fontes na lista efetiva. Consultas DNS locais aos três hosts de coleta não retornaram endereços. Testes HTTPS com `HEAD /` em cada host oficial retornaram `CONNECT 403`, sem resposta HTTP do destino ou negociação TLS. O transporte existente liga-se diretamente ao IP público validado e verifica o nome oficial em TLS. Ele é incompatível com este ambiente restrito. Nenhum bloqueio foi contornado.

Os testes de conectividade e de leitura documental ficaram no proxy. TED, PNCP e Find a Tender registram, cada um, zero requisições de coleta, respostas válidas, registros recebidos, normalizados, persistidos, rejeições ou duplicidades. Sem corpus real, ainda não há medida de cobertura, utilidade, diversidade de compradores ou famílias.
