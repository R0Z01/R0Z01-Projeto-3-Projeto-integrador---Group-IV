# Documentação Técnica — Camada Silver

## 1. Identificação

- **Projeto:** Projeto Integrador — Group IV
- **Arquitetura:** Medallion
- **Camada:** Silver
- **Sprint:** 02
- **Contrato de dados:** versão 1.1
- **Período:** 2019–2026
- **Implementação:** `notebooks/02_silver.ipynb`
- **Referência normativa:** Dicionário de Dados SIVEP-Gripe / OpenDataSUS (SRAG 2019–2026)
- **Status:** validado tecnicamente, sujeito à ratificação da equipe.

## 2. Objetivo

Transformar os dados brutos provenientes da camada Bronze em registros estruturados, tipados e padronizados, garantindo qualidade, integridade, rastreabilidade e eficiência de armazenamento para o consumo analítico da camada Gold.

## 3. Contrato de dados

A seleção de colunas da camada Bronze prioriza as variáveis essenciais para os indicadores epidemiológicos de perfil demográfico, gravidade clínica, hospitalização, etiologia e série temporal na camada Gold, reduzindo o volume bruto para 14 atributos padronizados.

| Coluna Bronze | Coluna Silver | Tipo PyArrow | Justificativa de seleção |
|---|---|---|---|
| `DT_NOTIFIC` | `data_notificacao` | `date32` | Eixo temporal principal de notificação e particionamento anual. |
| `DT_SIN_PRI` | `data_primeiros_sintomas` | `date32` | Referência epidemiológica real do início do quadro clínico. |
| `SG_UF_NOT` | `uf_notificacao` | `string` | Dimensão geográfica para agregação estadual. |
| `CS_SEXO` | `sexo` | `string` | Estratificação demográfica básica. |
| `NU_IDADE_N` | `idade` | `int16` | Valor numérico bruto validado da idade na notificação. |
| `TP_IDADE` | `unidade_idade` | `string` | Unidade de medida da idade (dias, meses ou anos). |
| `CLASSI_FIN` | `classificacao_final` | `string` | Diagnóstico etiológico final do caso (Influenza, COVID-19, etc.). |
| `HOSPITAL` | `hospitalizacao` | `string` | Indicador de gravidade e demanda hospitalar. |
| `UTI` | `internacao_uti` | `string` | Indicador de gravidade crítica e ocupação de leitos intensivos. |
| `EVOLUCAO` | `evolucao` | `string` | Desfecho clínico do paciente (cura ou óbito) para cálculo de letalidade. |
| *Derivada* | `idade_anos` | `float64` | Idade normalizada em anos contínuos para análises estatísticas homogêneas. |
| *Derivada* | `qualidade_idade` | `string` | Auditoria granular de anomalias e padronização etária. |
| *Metadados* | `ano_fonte` | `int16` | Rastreabilidade do ano de referência do lote de origem. |
| *Metadados* | `arquivo_origem` | `string` | Rastreabilidade exata do arquivo CSV bruto da camada Bronze. |

As colunas `qualidade_idade`, `ano_fonte` e `arquivo_origem` não admitem valores nulos.

## 4. Regras de transformação e taxonomia de qualidade

### 4.1. Distinção entre Ausente, Ignorado e Inválido

Para preservar a fidedignidade epidemiológica sem introduzir vieses de preenchimento, os valores não conformes ou omissos são classificados e tratados em três categorias distintas:

| Classificação | Definição conceitual | Exemplos no SRAG | Tratamento na Silver | Justificativa |
|---|---|---|---|---|
| **Ausente** | Campo vazio (`NaN`, `null`, string vazia) na ficha de origem por falta de preenchimento ou não aplicabilidade ao fluxo do caso. | `UTI` vazio quando `HOSPITAL = 2` (Não); `DT_SIN_PRI` em branco. | Representado como `null` (nulo nativo PyArrow). Não há imputação. | Imputar valores clínicos ou datas distorceria taxas reais de cobertura e gravidade. |
| **Ignorado** | Valor explicitamente registrado pelo notificante indicando desconhecimento da informação no momento da investigação. | Código `9` em `HOSPITAL`, `UTI` ou `EVOLUCAO`; código `I` em `CS_SEXO`. | Mapeado para a categoria explícita `"Ignorado"`, mantida separada de `null`. | Em vigilância epidemiológica, o desconhecimento declarado é um indicador de qualidade da investigação distinto da omissão de campo. |
| **Inválido** | Valor preenchido na origem, porém fora do domínio oficial do dicionário SIVEP-Gripe, malformado ou fora dos limites operacionais. | `CLASSI_FIN = 8`; `EVOLUCAO = 5`; `CS_SEXO = "X"`; `NU_IDADE_N < 0` ou `> 150`; data `"32/13/2020"`. | Convertido para `null` (e sinalizado em `qualidade_idade` quando aplicável). | Impede que erros de digitação ou corrupção de encoding contaminem agregações e filtros na Gold. |

### 4.2. Datas

As datas são convertidas para o tipo `date32`, removendo informações de horário e preservando a data correspondente em UTC.

- **Formatos aceitos:**
  - `DD/MM/AAAA`
  - `AAAA-MM-DD`
  - Timestamp ISO 8601 no formato `AAAA-MM-DDTHH:MM:SS.sssZ`
- **Justificativa:** Os arquivos anuais do OpenDataSUS alternam entre formatos brasileiros e padrões ISO dependendo do ano de extração e da ferramenta de exportação do Ministério da Saúde.
- **Exemplos de transformação:**
  - `"23/03/2026"` $\rightarrow$ `2026-03-23` (válida)
  - `"2021-05-10T00:00:00.000Z"` $\rightarrow$ `2021-05-10` (válida)
  - `"2020-11-15"` $\rightarrow$ `2020-11-15` (válida)
  - `"31/02/2022"` ou `""` $\rightarrow$ `null` (inválida ou ausente)

### 4.3. Variáveis categóricas

Os valores textuais são padronizados mediante remoção de espaços excedentes (`strip`) e conversão para letras maiúsculas (`upper`) antes do mapeamento. Códigos numéricos lidos como ponto flutuante (devido à presença de `NaN` na coluna bruta em pandas) são normalizados para inteiros antes da consulta ao dicionário.

- **Justificativa:** Evita falhas de correspondência causadas por inferência de tipo `float64` em colunas parcialmente nulas ou sujeira de digitação nos CSVs originais.
- **Exemplos de transformação:**
  - `1.0` em `HOSPITAL` $\rightarrow$ `"1"` $\rightarrow$ `"Sim"`
  - `" f "` em `CS_SEXO` $\rightarrow$ `"F"` $\rightarrow$ `"Feminino"`
  - `"9"` em `EVOLUCAO` $\rightarrow$ `"Ignorado"`
  - `"7"` em `CLASSI_FIN` $\rightarrow$ `null` (código inexistente no dicionário oficial — **Inválido**)
  - `NaN` em `UTI` $\rightarrow$ `null` (**Ausente**)

### 4.4. Mapeamentos oficiais (Dicionário SIVEP-Gripe)

#### Sexo (`CS_SEXO` $\rightarrow$ `sexo`)

| Código | Categoria | Classificação |
|---|---|---|
| `M` | Masculino | Válido |
| `F` | Feminino | Válido |
| `I` | Ignorado | Ignorado |

#### Unidade de idade (`TP_IDADE` $\rightarrow$ `unidade_idade`)

| Código | Categoria | Classificação |
|---|---|---|
| `1` | Dias | Válido |
| `2` | Meses | Válido |
| `3` | Anos | Válido |

#### Classificação final (`CLASSI_FIN` $\rightarrow$ `classificacao_final`)

| Código | Categoria | Classificação |
|---|---|---|
| `1` | Influenza | Válido |
| `2` | Outros vírus respiratórios | Válido |
| `3` | Outros agentes etiológicos | Válido |
| `4` | SRAG não especificada | Válido |
| `5` | COVID-19 | Válido |

#### Hospitalização e internação em UTI (`HOSPITAL` / `UTI`)

| Código | Categoria | Classificação |
|---|---|---|
| `1` | Sim | Válido |
| `2` | Não | Válido |
| `9` | Ignorado | Ignorado |

#### Evolução clínica (`EVOLUCAO` $\rightarrow$ `evolucao`)

| Código | Categoria | Classificação |
|---|---|---|
| `1` | Cura | Válido |
| `2` | Óbito | Válido |
| `3` | Óbito por outras causas | Válido |
| `9` | Ignorado | Ignorado |

### 4.5. Normalização das idades

As idades são convertidas para uma unidade comum em anos (`idade_anos`) a partir do cruzamento entre `NU_IDADE_N` e `TP_IDADE`:

- **Dias (`1`):** valor original dividido por `365,25` (considerando anos bissextos).
- **Meses (`2`):** valor original dividido por `12`.
- **Anos (`3`):** valor original.

**Regras de limite e preservação:**
- O intervalo numérico admitido pelo pipeline é de `0` a `150`.
- Foi estabelecido um limite analítico de `120` anos. Idades superiores a esse limite (`121` a `150`), mas dentro do intervalo numérico permitido, são preservadas na coluna `idade`, enquanto `idade_anos` recebe `null`.
- Idades negativas (`< 0`), superiores a `150` e valores não conversíveis são invalidados (`idade = null` e `idade_anos = null`).
- Os limites estabelecidos são decisões operacionais do projeto para conter erros de digitação (como anos de nascimento digitados no campo idade) e não representam necessariamente limites oficiais de validade epidemiológica.

### 4.6. Qualidade das idades (`qualidade_idade`)

A classificação de qualidade registra um motivo principal por registro:

| Categoria | Descrição | Exemplo prático (`NU_IDADE_N`, `TP_IDADE`) | Resultado (`idade`, `idade_anos`) |
|---|---|---|---|
| `valida` | Idade dentro dos critérios estabelecidos | `(15, "1")` ou `(42, "3")` | `(15, 0.041)` ou `(42, 42.0)` |
| `ausente` | Idade não informada na origem | `(NaN, "3")` | `(null, null)` |
| `invalida` | Valor numérico negativo, `> 150` ou não numérico | `(-5, "3")` ou `(2020, "3")` | `(null, null)` |
| `acima_limite_analitico` | Idade entre `121` e `150` anos | `(130, "3")` | `(130, null)` |
| `unidade_nao_padronizada` | Idade interpretável, mas fora da convenção de escala (`> 30` dias, `> 11` meses, `0` meses ou `0` anos) | `(45, "1")` ou `(18, "2")` | `(45, 0.123)` ou `(18, 1.5)` |
| `unidade_ausente` | Unidade não informada (`TP_IDADE` vazio) com idade preenchida | `(30, NaN)` | `(30, null)` |
| `unidade_invalida` | Unidade desconhecida (fora de `1`, `2`, `3`) | `(10, "9")` | `(10, null)` |

- **Justificativa para `unidade_nao_padronizada`:** Na ficha do SIVEP-Gripe, recém-nascidos com mais de 30 dias devem ser registrados em meses, e crianças com 12 meses ou mais devem ser registradas em anos. Manter o cálculo em `idade_anos` preserva o dado para análises etárias sem ocultar a inconsistência de preenchimento.

### 4.7. Variações e inconsistências observadas por ano (2019–2026)

Durante o mapeamento dos lotes anuais da Bronze contra o dicionário oficial, destacam-se os seguintes comportamentos históricos:

- **2019:** Base pré-pandêmica com volume reduzido (`48.941` registros) e ausência do código `5` (COVID-19) em `CLASSI_FIN`, introduzido apenas na revisão da ficha em 2020.
- **2020–2021:** Pico expressivo de notificações (`1,20M` e `1,74M` registros), concentrando a maior parte dos casos de `unidade_nao_padronizada` (recém-nascidos e lactentes registrados em dias/meses acima do limite padrão) e variações de formatação de data (`DD/MM/AAAA` vs. timestamps ISO).
- **2022–2025:** Estabilização do esquema e consolidação do preenchimento das cinco categorias de `CLASSI_FIN`.
- **2026:** Lote parcial referente ao ano epidemiológico em curso (`248.899` registros na base original), sujeito a revisões retrospectivas de `CLASSI_FIN` e `EVOLUCAO` nas atualizações semanais do OpenDataSUS.

### 4.8. Preservação dos registros

Nenhum registro é descartado durante o processamento da Silver. Campos inválidos são tratados individualmente, permitindo que os demais atributos válidos do mesmo paciente continuem disponíveis para análise. Os arquivos CSV originais permanecem intactos na camada Bronze.

## 5. Processamento em blocos e atualização incremental

O processamento utiliza blocos (*chunks*) de até `100.000` registros. Cada bloco passa pelas etapas de leitura, transformação, conversão para PyArrow, gravação em Parquet e acumulação das métricas de qualidade. Os arquivos são inicialmente gravados em diretórios temporários e disponibilizados após a validação integral do ano.

O processamento em blocos limita o consumo de memória. Já a atualização incremental por ano é coordenada pelo `pipeline.py`: apenas os anos alterados na Bronze são selecionados para transformação; os arquivos e metadados dos demais anos são preservados na nova versão. Os relatórios globais são reconstruídos e a versão completa é validada antes de sua ativação por manifesto. Consulte [a documentação do orquestrador](pipeline.md).

## 6. Armazenamento

Os arquivos são armazenados em `data/silver/`, relativamente à raiz da base original ou da versão ativa, seguindo o padrão `srag_ANO.parquet`:

- **Formato:** Apache Parquet
- **Compressão:** Snappy
- **Organização:** arquivos anuais (`2019` a `2026`)
- **Esquema:** 14 colunas padronizadas
- **Total de row groups:** 51 na base original (referência histórica)

## 7. Metadados

| Arquivo | Finalidade |
|---|---|
| `perfil_silver.json` | Diagnóstico anterior às transformações |
| `silver_ANO.json` | Métricas e rastreabilidade anuais |
| `silver_consolidado.json` | Consolidação das métricas e validações |

Os metadados incluem hashes SHA-256, contagens de registros, tamanho dos arquivos, duração do processamento e indicadores de qualidade.

## 8. Resultados

### 8.1. Base original

As tabelas abaixo documentam a base anterior à primeira atualização incremental, não os valores da versão ativa.

| Ano | Registros | Tamanho Silver (MiB) |
|---|---:|---:|
| 2019 | 48.941 | 0,30 |
| 2020 | 1.206.920 | 7,49 |
| 2021 | 1.745.672 | 10,73 |
| 2022 | 560.577 | 3,48 |
| 2023 | 279.453 | 1,71 |
| 2024 | 267.986 | 1,65 |
| 2025 | 336.435 | 2,07 |
| 2026 | 248.899 | 1,55 |
| **Total** | **4.694.883** | **29,00** |

### Qualidade consolidada das idades (base original)

| Categoria | Registros |
|---|---:|
| `valida` | 4.685.873 |
| `unidade_nao_padronizada` | 8.971 |
| `acima_limite_analitico` | 18 |
| `invalida` | 21 |

### 8.2. Primeira atualização incremental

Em 5 de dezembro de 2026, foram reprocessados os arquivos de 2025 e 2026, com versões oficiais de 30/11/2026. Os anos de 2019 a 2024 foram preservados, com hashes SHA-256 correspondentes aos da base original. O total consolidado passou de **4.694.883 para 4.703.866 registros** (+8.983). A integridade física e a coerência das contagens foram verificadas antes da publicação.

Os tamanhos anuais, os row groups e a distribuição de qualidade das idades apresentados na seção 8.1 são históricos. Para consultar os valores de uma versão publicada, utilize seus metadados `silver_ANO.json` e `silver_consolidado.json`.

## 9. Limitações e pendências

- Os valores ausentes não são imputados.
- A validade estrutural não garante a veracidade epidemiológica das informações na origem.
- A categoria `Ignorado` deve ser considerada separadamente na elaboração dos indicadores da camada Gold.
- Os registros não foram submetidos à deduplicação de casos; cada linha representa uma ficha notificada.
- Os arquivos de 2026 representam um ano epidemiológico ainda incompleto.
- A atualização de arquivos Bronze exige reprocessamento dos anos afetados na Silver, automatizado pelo orquestrador sob demanda.
- Os arquivos Parquet são produzidos localmente e não são distribuídos pelo GitHub.
- Metadados versionados sem os respectivos arquivos Parquet locais exigem tratamento antes da regeneração.
- A regeneração da Silver foi validada para 2019 em ambiente Linux.
- A compatibilidade com Windows permanece pendente de validação.
- A ratificação do contrato de dados e os testes independentes da equipe permanecem pendentes.
- A execução incremental da Silver foi validada com dados oficiais de 2025 e 2026. A reprodução integral em clone independente e a ratificação final pela dupla permanecem pendentes.

## 10. Integração com a camada Gold

A camada Gold utiliza exclusivamente os arquivos Parquet tratados da Silver como fonte para a construção de agregações, indicadores epidemiológicos e estruturas destinadas ao dashboard Streamlit.

## 11. Reexecução e validação

### 11.1. Reexecução e regeneração

Na execução do notebook, o pipeline verifica a existência dos arquivos Parquet e seus respectivos metadados antes do processamento.

Arquivos existentes e íntegros são reutilizados, evitando processamento redundante. Quando existem metadados, mas o Parquet correspondente está ausente, os dados são regenerados a partir da Bronze.

Arquivos Parquet sem metadados ou com falhas de integridade exigem verificação manual. Na atualização incremental, a geração dos anos selecionados ocorre em um workspace isolado, sem substituir a base ativa durante o processamento.

### 11.2. Validação da quantidade de registros

A quantidade esperada de registros é obtida dinamicamente dos relatórios `metadata/qualidade_ANO.json`, eliminando a dependência de contagens fixas no código.

As contagens anuais e consolidadas são comparadas com os resultados do perfilamento da Silver.
