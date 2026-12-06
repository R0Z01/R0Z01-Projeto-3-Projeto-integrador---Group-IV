# Camada Gold

## 1. Objetivo

A camada Gold é responsável pelo enriquecimento analítico e pela agregação dos dados tratados na camada Silver, disponibilizando informações estruturadas para o dashboard interativo.

O objetivo é demonstrar conceitos de engenharia de dados, priorizando integridade, rastreabilidade, eficiência e reprodutibilidade.

## 2. Arquitetura

A Gold utiliza uma tabela multidimensional agregada como estrutura analítica principal. Agregações específicas para consultas frequentes são uma possibilidade futura, condicionada à identificação de gargalos no dashboard.

Os arquivos são armazenados no formato Parquet, separados por ano de origem.

## 3. Contrato de dados

| Coluna | Tipo | Categoria |
|---|---|---|
| data_referencia | date32 | Dimensão |
| tipo_referencia | string | Dimensão |
| uf_notificacao | string | Dimensão |
| classificacao_final | string | Dimensão |
| faixa_etaria | string | Dimensão |
| sexo | string | Dimensão |
| ano_fonte | int16 | Dimensão |
| total_registros | int64 | Métrica |
| total_hospitalizacoes | int64 | Métrica |
| total_uti | int64 | Métrica |
| total_obitos | int64 | Métrica |

## 4. Dimensão temporal

A granularidade da Gold é diária, permitindo agrupamentos diários, mensais e anuais no dashboard.

O usuário poderá alternar entre a data dos primeiros sintomas e a data de notificação.

As duas referências temporais são agregadas separadamente. Suas métricas não deverão ser somadas entre si, evitando a dupla contagem dos registros.

O ano de origem do arquivo é preservado independentemente do ano da data de referência.

## 5. Faixas etárias

As faixas são derivadas da coluna idade_anos da Silver.

| Faixa etária | Intervalo |
|---|---|
| Menores de 1 ano | 0 ≤ idade < 1 |
| 1–4 anos | 1 ≤ idade < 5 |
| 5–9 anos | 5 ≤ idade < 10 |
| 10–19 anos | 10 ≤ idade < 20 |
| 20–39 anos | 20 ≤ idade < 40 |
| 40–59 anos | 40 ≤ idade < 60 |
| 60–79 anos | 60 ≤ idade < 80 |
| 80 anos ou mais | idade ≥ 80 |

Registros sem idade analítica válida são preservados em uma categoria explícita de informação desconhecida.

## 6. Métricas e indicadores

- Total de registros: contagem dos registros da Silver.
- Hospitalizações: registros com hospitalizacao igual a Sim.
- Internações em UTI: registros com internacao_uti igual a Sim.
- Óbitos registrados: registros com evolucao igual a Óbito, excluindo óbitos por outras causas.
- Proporção de hospitalizações: total de hospitalizações dividido pelo total de registros filtrados, multiplicado por 100.
- Distribuição etiológica: total de registros por classificação final.
- Distribuição etária: total de registros por faixa etária.
- Distribuição geográfica: total de registros por UF de notificação.

As proporções devem ser calculadas após a aplicação dos filtros no dashboard.

## 7. Tratamento de informações desconhecidas

Valores ausentes, ignorados ou inválidos são preservados conforme as informações disponíveis na Silver.

Informações desconhecidas não são interpretadas como respostas negativas. Nenhum registro é descartado exclusivamente pela ausência de uma dimensão analítica.

## 8. Organização dos arquivos

A estrutura implementada, relativa à raiz da base original ou da versão ativa, é:

```text
data/gold/
└── multidimensional/
    ├── gold_2019.parquet
    ├── ...
    └── gold_2026.parquet
metadata/
├── gold_2019.json
├── ...
├── gold_2026.json
└── gold_consolidado.json
```

Os arquivos são separados por ano de origem. Não há dependência de tabelas específicas temporais, etiológicas, geográficas ou etárias: essas consultas utilizam a tabela multidimensional. A criação de agregações adicionais permanece condicionada aos resultados dos testes do dashboard.

## 9. Estratégia de processamento

O processamento é realizado no notebook `03_gold.ipynb`, utilizando os arquivos Parquet e os metadados produzidos pela Silver.

São utilizados Pandas e PyArrow para leitura, enriquecimento, agregação, validação e armazenamento dos dados.

## 10. Validação

A validação da implementação considera:

- Integridade dos arquivos de entrada.
- Compatibilidade com o contrato da Silver.
- Preservação das contagens para cada referência temporal.
- Consistência das métricas agregadas.
- Validade das dimensões.
- Preservação da rastreabilidade.
- Compatibilidade com o esquema da Gold.

A equivalência com agregações específicas deverá ser verificada caso sejam implementadas futuramente.

## 11. Atualização incremental

O orquestrador `pipeline.py` identifica alterações nas fontes oficiais e seleciona os anos afetados para processamento nas três camadas. A Gold agrega somente as saídas Silver desses anos. Os demais arquivos são preservados na nova versão, e os metadados consolidados são reconstruídos.

O processamento ocorre em um workspace isolado. Após a validação física dos arquivos e das contagens, o manifesto `active.json` é substituído atomicamente para ativar a nova versão. A versão anterior permanece disponível. A integração do mecanismo de atualização sob demanda ao dashboard ainda está pendente de validação. Consulte [a documentação do orquestrador](pipeline.md).

## 12. Resultados e desempenho

Os resultados de geração e os benchmarks abaixo referem-se à base original, anterior à atualização incremental.

O processamento multidimensional foi realizado sobre
os oito arquivos anuais da camada Silver, abrangendo
o período de 2019 a 2026.

| Indicador | Resultado |
|---|---:|
| Arquivos processados | 8 |
| Registros de entrada | 4.694.883 |
| Linhas agregadas | 2.210.092 |
| Dimensões | 7 |
| Métricas | 4 |
| Armazenamento Silver | 29,00 MiB |
| Armazenamento Gold | 10,50 MiB |
| Redução de armazenamento | 63,80% |
| Redução de linhas após agregação | 76,46% |
| Tempo acumulado de geração | 7,3963 s |

A redução de linhas considera as duas referências
temporais antes da agregação.

### 12.1. Desempenho das consultas

Cada cenário foi executado cinco vezes sobre os dados
carregados em memória.

| Cenário | Tempo mediano |
|---|---:|
| Agrupamento diário | 115,64 ms |
| Agrupamento mensal | 113,26 ms |
| Agrupamento anual | 103,34 ms |
| Filtros combinados | 35,09 ms |

Os testes demonstraram desempenho satisfatório da
tabela multidimensional nos cenários avaliados.

As medições não incluem a renderização dos gráficos
nem o tempo de resposta completo do Streamlit.

### 12.2. Decisão arquitetural

Com base nos resultados experimentais, optou-se pela
utilização inicial da tabela multidimensional como
estrutura analítica principal.

A implementação de agregações específicas ficou
condicionada à identificação de gargalos durante
os testes de desempenho do dashboard.

Essa decisão reduz a complexidade do pipeline,
evita redundância e facilita a atualização incremental.

### 12.3. Primeira atualização incremental

A execução real em 5 de dezembro de 2026 reprocessou os anos de 2025 e 2026 e preservou 2019 a 2024. Os indicadores consolidados, considerando a referência temporal `Sintomas`, foram:

| Indicador | Base original | Base atualizada | Diferença |
|---|---:|---:|---:|
| Registros | 4.694.883 | 4.703.866 | +8.983 |
| Hospitalizações | 4.461.948 | 4.470.308 | +8.360 |
| Internações em UTI | 1.325.980 | 1.328.344 | +2.364 |
| Óbitos por SRAG (evolução `Óbito`) | 937.415 | 937.823 | +408 |

As diferenças são alterações entre versões dos arquivos, não contagens de eventos necessariamente ocorridos entre as coletas. A nova consulta às fontes não identificou outras alterações.

O volume de coleta incremental informado pelo inventário HTTP foi de 640,57 MiB, contra aproximadamente 4,70 GiB para uma coleta integral (economia estimada de 86,7% na transferência dos CSVs). Seis dos oito anos dispensaram reprocessamento.

Os benchmarks da base original não foram reaproveitados como medições da nova versão. O relatório `gold_consolidado.json` da versão publicada sinaliza que não foram executados novos benchmarks. Os valores atuais de armazenamento, quantidade de linhas agregadas e duração de geração devem ser consultados nos metadados da versão ativa.

## 13. Limitações

Os indicadores representam registros de SRAG, não necessariamente indivíduos únicos.

A dimensão geográfica representa a UF de notificação, não necessariamente a UF de residência.

Os dados do ano corrente podem estar incompletos.

A atualização depende da disponibilização dos arquivos pela fonte oficial e não caracteriza um sistema de monitoramento em tempo real.
