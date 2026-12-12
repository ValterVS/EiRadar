# Aquisição e ledger de evidências

O domínio `eiradar.evidence` vive no mesmo monólito que as contas. A API autentica e valida entradas. Um processo independente adquire e processa trabalhos em PostgreSQL. O frontend continua na mesma origem e o proxy autoriza métodos e caminhos específicos, com limites de corpo por rota. Configuração administrativa passa pelo comando operacional interno.

## Fluxo de dados

1. Fontes possuem um ID fixo, revisão de política, homologação técnica independente e estado operacional. A alimentação de testes mantém todas as candidatas em estado condicional e desabilitado.
2. A fila registra tipo, escopo, estado, tentativas, lease e contador de páginas ou linhas. Cada chamada externa reserva uma entrada de auditoria antes da rede, inclusive quando a execução é interrompida.
3. O adaptador traduz o formato do fornecedor em um registro normalizado. A etapa só guarda campos normalizados. O corpo bruto e os anexos ficam fora do ledger.
4. A identidade usa conta ou fonte e ID original, com unicidade PostgreSQL `NULLS NOT DISTINCT`. Um hash SHA-256 de campos processados diferencia uma repetição de uma alteração. A versão corrente e a revisão são gravadas sob o mesmo bloqueio transacional. Revisões guardam alterações, hash, data, política e execução quando aplicáveis.
5. Famílias agrupam identificadores institucionais verificáveis, como OCID. Uma URL igual pode indicar uma possível duplicidade, que a interface apresenta como relação. Nenhum texto semelhante causa fusão. O processamento separa registro novo, revisão, duplicado e rejeição.
6. Políticas regem a visibilidade de registros públicos e históricos. Revogação, retirada do direito de armazenamento ou redução de retenção removem registros no comando operacional. A manutenção elimina revisões vencidas. O conteúdo privado fica fechado na conta e pode ser excluído junto com o histórico.

Datas explícitas ficam separadas da observação operacional. O timestamp original preserva o fuso quando declarado. Campo desconhecido fica nulo. Textos passam por NFC, extração de texto de HTML e remoção de controles. Datas, tipos e tamanhos são validados. O GIN de `tsvector` usa `simple` para consulta multilingue básica. A busca encontra palavras normalizadas pelo PostgreSQL. Semântica, idioma regional e correções ortográficas permanecem para etapas futuras.

Valores monetários usam `NUMERIC(24,6)`, com significado, moeda, data de referência e contrato quando disponíveis. A interface formata os decimais originais sem converter moeda ou agregar valores. Valor de contrato, pagamento e estimativa representam eventos diferentes.

## Contagem e cobertura

Os contadores descrevem a execução, com êxitos parciais visíveis. Uma página não validada não avança o checkpoint. Filtragem, limites e intervalos delimitam cobertura observada. O candidato PNCP abrange apenas pregão eletrônico no adaptador inicial. TED e Find a Tender têm contratos provisórios. As fontes institucionais têm diversidade geográfica dentro da mesma categoria de demanda pública.

Métricas iniciais para a próxima etapa incluem proporção de campos presentes, rejeições por registro recebido, duplicados por ID e hash, revisões por identidade e rastreabilidade por origem, política e execução. Compare a cobertura declarada com páginas processadas e interrupções. Esses indicadores medem integridade operacional e completude, enquanto a veracidade e a representatividade exigem validação independente.
