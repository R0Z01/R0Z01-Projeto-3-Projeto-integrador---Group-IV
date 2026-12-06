# Guia de integração — Dashboard SRAG

**Projeto Integrador — Group IV**

## 1. Objetivo

Integrar o dashboard Streamlit ao pipeline de atualização incremental dos dados de SRAG, permitindo:

- Carregar automaticamente a versão ativa dos dados.
- Solicitar atualizações pela interface.
- Evitar o reprocessamento de dados inalterados.
- Manter os dados anteriores disponíveis em caso de falha.
- Invalidar o cache quando uma nova versão for publicada.

## 2. Funções disponibilizadas

O arquivo `pipeline.py`, localizado na raiz do repositório, disponibiliza duas funções principais:

```python
from pipeline import obter_versao_ativa
from pipeline import atualizar_pipeline
```

### `obter_versao_ativa()`

Retorna um objeto `Path` contendo o diretório da versão atualmente publicada.

Caso nenhuma atualização tenha sido realizada, retorna a raiz original do projeto.

```python
base = obter_versao_ativa()
```

### `atualizar_pipeline()`

Executa automaticamente todo o processo de atualização:

1. Consulta as fontes oficiais.
2. Identifica os anos modificados.
3. Executa Bronze, Silver e Gold.
4. Preserva os anos inalterados.
5. Consolida os metadados.
6. Valida a integridade dos arquivos.
7. Publica a nova versão.

A função retorna um dicionário contendo o resultado da operação.

Possíveis valores do campo `status`:

| Status | Significado |
|---|---|
| `atualizado` | Uma nova versão foi publicada. |
| `sem_atualizacoes` | A versão atual já corresponde às fontes consultadas. |

Em caso de falha, a função lança uma exceção.

## 3. Localização dos dados

Anteriormente, o dashboard poderia utilizar um caminho fixo:

```python
GOLD = Path("data/gold/multidimensional")
```

Esse caminho deve ser substituído por:

```python
base = obter_versao_ativa()

GOLD = base / "data/gold/multidimensional"
METADATA = base / "metadata"
```

A estrutura interna dos arquivos permanece a mesma.

```text
base/
├── data/
│   └── gold/
│       └── multidimensional/
│           ├── gold_2019.parquet
│           ├── gold_2020.parquet
│           ├── gold_2021.parquet
│           ├── gold_2022.parquet
│           ├── gold_2023.parquet
│           ├── gold_2024.parquet
│           ├── gold_2025.parquet
│           └── gold_2026.parquet
└── metadata/
    └── gold_consolidado.json
```

Não é necessário interpretar manualmente o manifesto `active.json`.

## 4. Carregamento dos dados e cache

O caminho da versão ativa deve ser recebido como argumento da função responsável pelo carregamento dos dados.

Exemplo:

```python
import pandas as pd
import streamlit as st

from pathlib import Path
from pipeline import (
    obter_versao_ativa,
    ANOS_DISPONIVEIS
)


@st.cache_data(show_spinner=False)
def carregar_gold(base, referencia):

    diretorio = (
        Path(base)
        / "data/gold/multidimensional"
    )

    arquivos = [
        diretorio / f"gold_{ano}.parquet"
        for ano in ANOS_DISPONIVEIS
    ]

    return pd.concat(
        [
            pd.read_parquet(
                arquivo,
                filters=[
                    (
                        "tipo_referencia",
                        "=",
                        referencia
                    )
                ]
            )
            for arquivo in arquivos
        ],
        ignore_index=True
    )


base = obter_versao_ativa()

df = carregar_gold(str(base), "Sintomas")
```

Quando uma atualização for publicada, o caminho da versão será diferente. Consequentemente, o Streamlit utilizará uma nova chave de cache e carregará os dados atualizados.

Não se deve resolver a versão ativa exclusivamente dentro da função decorada com `@st.cache_data`, pois isso pode resultar na reutilização de dados desatualizados.

## 5. Botão de atualização

Adicionar o botão de atualização à barra lateral do dashboard, antes do carregamento dos dados.

```python
from pipeline import atualizar_pipeline

if st.sidebar.button("Atualizar dados"):

    try:

        with st.spinner("Atualizando base SRAG..."):

            resultado = atualizar_pipeline()

        if resultado["status"] == "atualizado":

            anos = resultado["anos_atualizados"]

            st.sidebar.success(
                f"Dados atualizados: {anos}"
            )

        elif resultado["status"] == "sem_atualizacoes":

            st.sidebar.info(
                "A base já está atualizada."
            )

    except Exception as erro:

        st.sidebar.error(
            "Não foi possível atualizar os dados."
        )

        st.sidebar.caption(str(erro))
```

Após esse bloco, o dashboard deve resolver a versão ativa e carregar os arquivos.

```python
base = obter_versao_ativa()

df = carregar_gold(
    str(base),
    referencia
)
```

A atualização deve ocorrer apenas quando solicitada pelo usuário, e não automaticamente a cada interação com os filtros.

## 6. Contrato dos dados Gold

A estrutura das colunas permanece inalterada.

### Dimensões

| Coluna | Descrição |
|---|---|
| `data_referencia` | Data utilizada na análise |
| `tipo_referencia` | Sintomas ou Notificação |
| `uf_notificacao` | Unidade federativa |
| `classificacao_final` | Classificação do caso |
| `faixa_etaria` | Agrupamento etário |
| `sexo` | Sexo registrado |
| `ano_fonte` | Ano do arquivo original |

### Métricas

| Coluna | Descrição |
|---|---|
| `total_registros` | Quantidade de registros |
| `total_hospitalizacoes` | Hospitalizações |
| `total_uti` | Internações em UTI |
| `total_obitos` | Óbitos |

### Atenção à referência temporal

A camada Gold possui duas referências:

- `Sintomas`
- `Notificação`

Os mesmos registros são representados nas duas referências temporais. Portanto, deve-se selecionar uma delas antes de calcular os indicadores.

Somar ambas provocará duplicidade nas métricas.

## 7. Indicadores do dashboard

Após aplicar os filtros selecionados pelo usuário:

```python
total_registros = df["total_registros"].sum()

hospitalizacoes = df["total_hospitalizacoes"].sum()

uti = df["total_uti"].sum()

obitos = df["total_obitos"].sum()
```

Não utilizar `len(df)` para calcular o total de registros, pois cada linha da Gold representa uma agregação de múltiplos registros.

## 8. Execução local

Após a incorporação da branch de atualização incremental ao projeto, instalar as dependências:

```bash
python -m pip install -r requirements.txt
```

Executar o dashboard a partir da raiz do repositório:

```bash
python -m streamlit run app.py
```

Os dados e as versões operacionais são armazenados localmente e não são enviados ao GitHub.

Caso não exista uma base inicial completa na máquina, será necessário executar os notebooks na ordem Bronze, Silver e Gold antes de utilizar a atualização incremental.

## 9. Resultados de referência

A atualização real realizada em 5 de dezembro de 2026 apresentou os seguintes resultados:

| Indicador | Base anterior | Base atualizada |
|---|---:|---:|
| Registros | 4.694.883 | 4.703.866 |
| Hospitalizações | 4.461.948 | 4.470.308 |
| Internações em UTI | 1.325.980 | 1.328.344 |
| Óbitos | 937.415 | 937.823 |

Esses valores podem ser utilizados para validar o dashboard sem filtros adicionais, utilizando uma única referência temporal e a mesma versão da base.

## 10. Critérios de aceitação

- [ ] Dashboard carrega a base original na ausência de manifesto.
- [ ] Dashboard identifica automaticamente a versão ativa.
- [ ] Botão de atualização funciona.
- [ ] Ausência de atualizações é informada corretamente.
- [ ] Falhas são tratadas sem interromper desnecessariamente o dashboard.
- [ ] Indicadores são atualizados após uma nova publicação.
- [ ] Cache não mantém dados da versão anterior após a atualização.
- [ ] Filtros e gráficos existentes permanecem funcionais.
- [ ] Indicadores não apresentam duplicidade por referência temporal.

## 11. Limitações conhecidas

A atualização é síncrona, portanto o usuário que a solicitou deverá aguardar a conclusão do processamento.

As versões anteriores são preservadas localmente, aumentando o consumo de armazenamento.

O pipeline impede atualizações concorrentes por meio de um arquivo de bloqueio.

Não é necessário modificar os notebooks ou o orquestrador para realizar a integração proposta.