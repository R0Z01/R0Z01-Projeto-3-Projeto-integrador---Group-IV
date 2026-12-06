# Projeto Integrador — Group IV

Projeto de análise de dados públicos de Síndrome Respiratória Aguda Grave (SRAG) do Ministério da Saúde, utilizando a arquitetura Medallion e um dashboard interativo. O recorte contempla os arquivos anuais de 2019 a 2026.

## Organização do trabalho

- As sprints são definidas e acompanhadas em um quadro Kanban no Trello.
- O código, a documentação e os contratos de dados são versionados neste repositório.
- O pipeline incremental foi incorporado à `main` pelo Pull Request #3. A integração com o dashboard está pendente de validação conjunta.

## Tecnologias

- Python 3.14 (ambiente de desenvolvimento: 3.14.10)
- Pandas e PyArrow
- Jupyter Notebook
- Streamlit e Altair

## Arquitetura

| Camada | Responsabilidade | Saída |
|---|---|---|
| Bronze | Coleta, preservação e verificação dos arquivos originais | CSV e metadados anuais |
| Silver | Limpeza, padronização e validação de registros | Parquet anual e relatórios de qualidade |
| Gold | Agregação multidimensional para análise e visualização | Parquet anual e indicadores consolidados |

O arquivo `pipeline.py` coordena a atualização incremental, identifica os anos modificados, executa as três camadas e publica uma versão completa somente após a validação dos arquivos. Os anos inalterados são preservados sem novo download ou transformação.

```mermaid
flowchart LR
    A[OpenDataSUS] --> B[Bronze: CSV]
    B --> C[Silver: Parquet]
    C --> D[Gold: Parquet agregado]
    D --> E[Validação e publicação]
    E --> F[Dashboard Streamlit]
    G[pipeline.py] -. orquestração .-> B
    G -. orquestração .-> C
    G -. orquestração .-> D
```

## Origem dos dados

- Fonte: [Portal de Dados Abertos do SUS — SRAG 2019 a 2026](https://dadosabertos.saude.gov.br/dataset/srag-2019-a-2026).
- Os CSVs são disponibilizados no armazenamento S3 do Ministério da Saúde.
- Na execução incremental, a Bronze descobre os links oficiais pelo portal e consulta os metadados HTTP dos arquivos. A identificação de mudanças utiliza URL, tamanho, ETag e Last-Modified. Não depende da API CKAN.
- O modo manual permanece disponível para a geração inicial da base pelos notebooks, com autorização explícita de download.

A atualização é sob demanda e depende da publicação de novas versões pela fonte; não se trata de um fluxo epidemiológico em tempo real.

## Instalação

Clone o repositório:

```bash
git clone https://github.com/R0Z01/R0Z01-Projeto-3-Projeto-integrador---Group-IV.git
cd R0Z01-Projeto-3-Projeto-integrador---Group-IV
```

Crie o ambiente virtual com Python 3.14:

```bash
python -m venv .venv
```

Ative o ambiente:

| Sistema | Comando |
|---|---|
| Linux (Bash) | `source .venv/bin/activate` |
| Linux (Fish) | `source .venv/bin/activate.fish` |
| Windows (PowerShell) | `.venv\Scripts\Activate.ps1` |

Instale as dependências:

```bash
python -m pip install -r requirements.txt
```

A execução integral do orquestrador foi validada no ambiente Linux de desenvolvimento. A reprodução completa em Windows ainda deve ser confirmada.

## Execução

### 1. Geração inicial da base

Em uma máquina sem os arquivos locais, selecione o ambiente virtual como kernel do Jupyter e execute os notebooks na ordem abaixo:

1. `notebooks/01_bronze.ipynb`
2. `notebooks/02_silver.ipynb`
3. `notebooks/03_gold.ipynb`

Execute em modo manual, com os oito anos selecionados. Confira as URLs de referência, autorize explicitamente a coleta na configuração da Bronze e respeite as verificações de integridade e as autorizações de gravação ou regeneração dos notebooks. A base inicial deve conter todos os CSVs, Parquets e metadados anuais e consolidados correspondentes.

Os dados são gerados localmente e não são distribuídos pelo GitHub. Reserve espaço para a base original, as versões adicionais e a margem de segurança de 30 GiB exigida pelo pipeline.

### 2. Consultar atualizações sem baixar dados

Na raiz do repositório, com o ambiente virtual ativo:

```bash
python -c "import pipeline; p = pipeline.planejar_atualizacao(pipeline.obter_versao_ativa()); print(p['anos_atualizar'], p['bloqueado'])"
```

A consulta realiza a descoberta dos links e o inventário HTTP, sem iniciar o download dos CSVs.

### 3. Atualizar os dados

Com a base inicial completa e validada:

```bash
python -u -c "import pipeline; print(pipeline.atualizar_pipeline())"
```

Esse comando autoriza a coleta e a publicação local de uma nova versão quando houver alterações. Se não houver mudanças, a versão ativa é mantida. Caso o planejamento seja indeterminado ou uma etapa falhe, a atualização é interrompida.

As versões completas ficam em `data/.pipeline/versions/`, e `data/.pipeline/active.json` identifica a versão publicada. Na ausência do manifesto, a base original é utilizada. O diretório operacional é ignorado pelo Git.

### 4. Dashboard

Após a integração do `app.py` ao orquestrador:

```bash
python -m streamlit run app.py
```

O dashboard deverá resolver a base ativa por `obter_versao_ativa()` e solicitar atualizações por `atualizar_pipeline()`. Os indicadores devem ser calculados utilizando uma única referência temporal da Gold (Sintomas ou Notificação), para evitar contagem duplicada.

## Resultados da validação incremental

No teste realizado em 05/12/2026, foram identificadas novas versões dos CSVs de 2025 e 2026, datadas de 30/11/2026. Os arquivos de 2019 a 2024 foram preservados, com hashes correspondentes aos originais nas três camadas.

| Indicador | Base anterior | Base atualizada |
|---|---:|---:|
| Registros | 4.694.883 | 4.703.866 |
| Hospitalizações | 4.461.948 | 4.470.308 |
| Internações em UTI | 1.325.980 | 1.328.344 |
| Óbitos | 937.415 | 937.823 |

A coleta seletiva demandou um volume previsto de 640,57 MiB, em comparação com aproximadamente 4,70 GiB de coleta integral (economia estimada de 86,7%). Seis dos oito anos dispensaram reprocessamento. Uma nova consulta às fontes após a publicação não identificou outras alterações.

Os valores são referências do teste, não constantes de validação. As diferenças entre versões podem incluir revisões e notificações retroativas, não apenas novos eventos epidemiológicos.

## Documentação

- [Camada Silver — contrato e processamento](docs/silver.md)
- [Camada Gold — modelo e agregações](docs/gold.md)
- [Atualização incremental — arquitetura, execução e validação](docs/pipeline.md)
- [Pendências e melhorias](TODO.md)
- [Fonte dos dados — Ministério da Saúde](https://opendatasus.saude.gov.br/)
