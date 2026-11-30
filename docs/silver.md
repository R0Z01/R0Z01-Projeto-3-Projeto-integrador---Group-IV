# Documentação Técnica — Camada Silver

## 1. Identificação

- Projeto: Projeto Integrador — Group IV
- Arquitetura: Medallion
- Camada: Silver
- Sprint: 02
- Contrato de dados: versão 1.1
- Período: 2019–2026
- Implementação: `notebooks/02_silver.ipynb`
- Status: validado tecnicamente, sujeito à ratificação da equipe.

## 2. Objetivo

Transformar os dados brutos provenientes da camada Bronze em registros estruturados e padronizados, garantindo qualidade, integridade, rastreabilidade e eficiência de armazenamento.

## 3. Contrato de dados

| Coluna Bronze | Coluna Silver | Tipo PyArrow |
|---|---|---|
| DT_NOTIFIC | data_notificacao | date32 |
| DT_SIN_PRI | data_primeiros_sintomas | date32 |
| SG_UF_NOT | uf_notificacao | string |
| CS_SEXO | sexo | string |
| NU_IDADE_N | idade | int16 |
| TP_IDADE | unidade_idade | string |
| CLASSI_FIN | classificacao_final | string |
| HOSPITAL | hospitalizacao | string |
| UTI | internacao_uti | string |
| EVOLUCAO | evolucao | string |
| Derivada | idade_anos | float64 |
| Derivada | qualidade_idade | string |
| Metadados | ano_fonte | int16 |
| Metadados | arquivo_origem | string |

As colunas `qualidade_idade`, `ano_fonte` e `arquivo_origem` não admitem valores nulos.

## 4. Regras de transformação

### 4.1. Datas

As datas são convertidas para o tipo date32, removendo informações de horário e preservando a data correspondente em UTC.

São aceitos os formatos:

- DD/MM/AAAA
- AAAA-MM-DD
- Timestamp ISO 8601 no formato AAAA-MM-DDTHH:MM:SS.sssZ

Datas inválidas ou ausentes são representadas como valores nulos.

### 4.2. Variáveis categóricas

Os valores textuais são padronizados mediante remoção de espaços excedentes e conversão para letras maiúsculas antes do mapeamento.

Códigos numéricos representados por decimais equivalentes a números inteiros são normalizados.

Exemplo: `1.0` é convertido para `1`.

Valores ausentes e códigos inválidos são representados como nulos. A categoria Ignorado permanece distinta dos valores ausentes.

### 4.3. Mapeamentos

#### Sexo

| Código | Categoria |
|---|---|
| M | Masculino |
| F | Feminino |
| I | Ignorado |

#### Unidade de idade

| Código | Categoria |
|---|---|
| 1 | Dias |
| 2 | Meses |
| 3 | Anos |

#### Classificação final

| Código | Categoria |
|---|---|
| 1 | Influenza |
| 2 | Outros vírus respiratórios |
| 3 | Outros agentes etiológicos |
| 4 | SRAG não especificada |
| 5 | COVID-19 |

#### Hospitalização e internação em UTI

| Código | Categoria |
|---|---|
| 1 | Sim |
| 2 | Não |
| 9 | Ignorado |

#### Evolução clínica

| Código | Categoria |
|---|---|
| 1 | Cura |
| 2 | Óbito |
| 3 | Óbito por outras causas |
| 9 | Ignorado |

### 4.4. Normalização das idades

As idades são convertidas para uma unidade comum em anos.

- Dias: valor original dividido por 365,25.
- Meses: valor original dividido por 12.
- Anos: valor original.

O intervalo numérico admitido pelo pipeline é de 0 a 150.

Foi estabelecido um limite analítico de 120 anos. Idades superiores a esse limite, mas dentro do intervalo numérico permitido, são preservadas na coluna idade, enquanto idade_anos recebe um valor nulo.

Idades negativas e valores não conversíveis são invalidados.

Os limites estabelecidos são decisões operacionais do projeto e não representam necessariamente limites oficiais de validade epidemiológica.

### 4.5. Qualidade das idades

| Categoria | Descrição |
|---|---|
| valida | Idade dentro dos critérios estabelecidos |
| ausente | Idade não informada |
| invalida | Valor numérico inválido |
| acima_limite_analitico | Idade superior ao limite analítico |
| unidade_nao_padronizada | Idade interpretável, mas com representação não padronizada |
| unidade_ausente | Unidade não informada |
| unidade_invalida | Unidade desconhecida |

São sinalizadas como não padronizadas as idades superiores a 30 dias, superiores a 11 meses, iguais a zero meses ou iguais a zero anos.

A classificação de qualidade registra um motivo principal por registro.

### 4.6. Preservação dos registros

Nenhum registro é descartado durante o processamento da Silver.

Campos inválidos são tratados individualmente, permitindo que os demais atributos continuem disponíveis para análise.

Os arquivos originais permanecem preservados na camada Bronze.

## 5. Processamento incremental

O processamento utiliza blocos de até 100.000 registros.

Cada bloco passa pelas etapas de leitura, transformação, conversão para PyArrow, gravação em Parquet e acumulação das métricas de qualidade.

Os arquivos são inicialmente gravados em diretórios temporários e publicados após a validação.

## 6. Armazenamento

Os arquivos são armazenados em `data/silver/`, seguindo o padrão:

`srag_ANO.parquet`

Características:

- Formato: Apache Parquet.
- Compressão: Snappy.
- Organização: arquivos anuais.
- Esquema: 14 colunas padronizadas.
- Total de row groups: 51 na versão processada.

## 7. Metadados

| Arquivo | Finalidade |
|---|---|
| perfil_silver.json | Diagnóstico anterior às transformações |
| silver_ANO.json | Métricas e rastreabilidade anuais |
| silver_consolidado.json | Consolidação das métricas e validações |

Os metadados incluem hashes SHA-256, contagens de registros, tamanho dos arquivos, duração do processamento e indicadores de qualidade.

## 8. Resultados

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
| Total | 4.694.883 | 29,00 |

### Qualidade consolidada das idades

| Categoria | Registros |
|---|---:|
| valida | 4.685.873 |
| unidade_nao_padronizada | 8.971 |
| acima_limite_analitico | 18 |
| invalida | 21 |
## 9. Limitações e pendências

- Os valores ausentes não são imputados.
- A validade estrutural não garante a veracidade epidemiológica das informações.
- A categoria Ignorado deve ser considerada separadamente na elaboração dos indicadores.
- Os registros não foram submetidos à deduplicação de casos.
- Os arquivos de 2026 representam um ano incompleto.
- A atualização da Bronze exige reprocessamento deliberado.
- Os arquivos de dados são produzidos localmente e não são distribuídos pelo GitHub.
- A regeneração da Silver foi validada para 2019 em ambiente Linux.
- A compatibilidade com Windows permanece pendente de validação.
- A ratificação do contrato de dados e os testes independentes da equipe permanecem pendentes.

## 10. Integração com a camada Gold

A camada Gold utilizará exclusivamente os dados tratados da Silver como fonte para a construção de agregações, indicadores epidemiológicos e estruturas destinadas ao dashboard Streamlit.
### 5.1. Reexecução e regeneração

O pipeline verifica a existência dos arquivos Parquet e seus respectivos metadados antes do processamento.

Arquivos existentes e íntegros são reutilizados, evitando processamento redundante. Quando existem metadados, mas o Parquet correspondente está ausente, os dados são regenerados a partir da Bronze.

Arquivos Parquet sem metadados ou com falhas de integridade exigem verificação manual.

### 5.2. Validação da quantidade de registros

A quantidade esperada de registros é obtida dinamicamente dos relatórios `metadata/qualidade_ANO.json`, eliminando a dependência de contagens fixas no código.

As contagens anuais e consolidadas são comparadas com os resultados do perfilamento da Silver.