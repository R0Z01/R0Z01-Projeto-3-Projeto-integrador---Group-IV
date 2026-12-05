# Camada Gold

## 1. Objetivo

A camada Gold é responsável pelo enriquecimento analítico e pela agregação dos dados tratados na camada Silver, disponibilizando informações estruturadas para o dashboard interativo.

O objetivo é demonstrar conceitos de engenharia de dados, priorizando integridade, rastreabilidade, eficiência e reprodutibilidade.

## 2. Arquitetura

A Gold utilizará uma arquitetura híbrida, composta por uma tabela multidimensional agregada e, conforme a necessidade identificada nos testes de desempenho, agregações específicas para consultas frequentes.

Os arquivos serão armazenados no formato Parquet, separados por ano de origem.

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

A granularidade da Gold será diária, permitindo agrupamentos diários, mensais e anuais no dashboard.

O usuário poderá alternar entre a data dos primeiros sintomas e a data de notificação.

As duas referências temporais serão agregadas separadamente. Suas métricas não deverão ser somadas entre si, evitando a dupla contagem dos registros.

O ano de origem do arquivo será preservado independentemente do ano da data de referência.

## 5. Faixas etárias

As faixas serão derivadas da coluna idade_anos da Silver.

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

Registros sem idade analítica válida serão preservados em uma categoria explícita de informação desconhecida.

## 6. Métricas e indicadores

- Total de registros: contagem dos registros da Silver.
- Hospitalizações: registros com hospitalizacao igual a Sim.
- Internações em UTI: registros com internacao_uti igual a Sim.
- Óbitos registrados: registros com evolucao igual a Óbito, excluindo óbitos por outras causas.
- Proporção de hospitalizações: total de hospitalizações dividido pelo total de registros filtrados, multiplicado por 100.
- Distribuição etiológica: total de registros por classificação final.
- Distribuição etária: total de registros por faixa etária.
- Distribuição geográfica: total de registros por UF de notificação.

As proporções serão calculadas após a aplicação dos filtros.

## 7. Tratamento de informações desconhecidas

Valores ausentes, ignorados ou inválidos serão preservados conforme as informações disponíveis na Silver.

Informações desconhecidas não serão interpretadas como respostas negativas. Nenhum registro será descartado exclusivamente pela ausência de uma dimensão analítica.

## 8. Organização dos arquivos

A estrutura prevista para a camada Gold é:

```text
data/gold/
├── multidimensional/
├── temporal/
├── etiologica/
├── geografica/
└── etaria/
```

Os arquivos de cada agregação serão separados por ano de origem.

A implementação das agregações específicas será orientada pelos resultados dos testes de desempenho da tabela multidimensional.

## 9. Estratégia de processamento

O processamento será realizado no notebook 03_gold.ipynb, utilizando os arquivos Parquet e os metadados produzidos pela Silver.

Serão utilizados Pandas e PyArrow para leitura, enriquecimento, agregação, validação e armazenamento dos dados.

## 10. Validação

A validação deverá verificar:

- Integridade dos arquivos de entrada.
- Compatibilidade com o contrato da Silver.
- Preservação das contagens para cada referência temporal.
- Consistência das métricas agregadas.
- Validade das dimensões.
- Preservação da rastreabilidade.
- Compatibilidade com o esquema da Gold.
- Equivalência entre agregações específicas e multidimensionais, quando aplicável.

## 11. Atualização incremental

O dashboard deverá disponibilizar um mecanismo de atualização que identifique alterações na fonte oficial e reprocesse somente os anos afetados.

O processamento deverá ocorrer em uma área temporária, preservando a versão anterior até que todas as etapas sejam validadas.

## 12. Resultados e desempenho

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

## 13. Limitações

Os indicadores representam registros de SRAG, não necessariamente indivíduos únicos.

A dimensão geográfica representa a UF de notificação, não necessariamente a UF de residência.

Os dados do ano corrente podem estar incompletos.

A atualização depende da disponibilização dos arquivos pela fonte oficial e não caracteriza um sistema de monitoramento em tempo real.