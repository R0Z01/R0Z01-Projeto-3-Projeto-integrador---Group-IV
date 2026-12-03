# Projeto Integrador — Group IV

Projeto de análise dos dados públicos de Síndrome Respiratória Aguda Grave (SRAG) do Ministério da Saúde, utilizando uma arquitetura Medallion e um dashboard interativo.

## Organização do trabalho

- As sprints são definidas e acompanhadas em um quadro Kanban no Trello.
- O código, a documentação e os contratos de dados são versionados neste repositório.

## Tecnologias

- Python 3.14
- Pandas
- PyArrow
- Jupyter Notebook
- Streamlit e Altair

## Arquitetura

O pipeline é dividido em três camadas:

- **Bronze:** coleta e armazenamento dos dados originais.
- **Silver:** limpeza, padronização e validação dos registros.
- **Gold:** agregação dos dados e construção dos indicadores.

## Origem dos dados

A camada Bronze obtém os arquivos CSV públicos de SRAG do Ministério da Saúde e os preserva localmente em `data/bronze/`, gerando metadados de integridade e diagnóstico em `metadata/`.

- **Fonte:** [Portal de Dados Abertos do SUS (OpenDataSUS)](https://dadosabertos.saude.gov.br/dataset/srag-2019-a-2026), para o período de 2019 a 2026.
- **Coleta:** `notebooks/01_bronze.ipynb` utiliza URLs diretas verificadas manualmente, hospedadas no armazenamento S3 do Ministério da Saúde.
- **Atualizações:** o pipeline não consulta automaticamente a API CKAN; novas URLs anuais precisam ser atualizadas manualmente em `FONTES_REFERENCIA`.

## Instalação

Clone o repositório:

```bash
git clone https://github.com/R0Z01/R0Z01-Projeto-3-Projeto-integrador---Group-IV.git
cd R0Z01-Projeto-3-Projeto-integrador---Group-IV
```

Crie o ambiente virtual utilizando Python 3.14:

```bash
python -m venv .venv
```

Ative o ambiente de acordo com seu sistema:

| Sistema | Comando |
|---|---|
| Linux (Bash) | `source .venv/bin/activate` |
| Linux (Fish) | `source .venv/bin/activate.fish` |
| Windows (PowerShell) | `.venv\Scripts\Activate.ps1` |

Instale as dependências:

```bash
python -m pip install -r requirements.txt
```

O ambiente utilizado durante o desenvolvimento possui Python 3.14.10.

## Execução

Selecione o ambiente virtual como kernel do Jupyter e execute os notebooks na seguinte ordem:

1. `notebooks/01_bronze.ipynb`
2. `notebooks/02_silver.ipynb`
3. `notebooks/03_gold.ipynb`

Os dados são produzidos localmente e não são distribuídos pelo GitHub. O download inicial da Bronze requer autorização explícita no notebook.

A camada Gold e o dashboard encontram-se em desenvolvimento.

## Documentação

- [Documentação técnica da Silver](docs/silver.md)
- [Pendências e melhorias](TODO.md)
- [Fonte dos dados — Ministério da Saúde](https://opendatasus.saude.gov.br/)
