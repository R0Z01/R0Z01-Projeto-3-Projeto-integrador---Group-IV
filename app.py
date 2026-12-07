from pathlib import Path
import pandas as pd
import plotly.express as px
import requests
import streamlit as st

from pipeline import ANOS_DISPONIVEIS, atualizar_pipeline, obter_versao_ativa

# Configuração da página
st.set_page_config(
    page_title="Dashboard SRAG — Projeto Integrador Group IV",
    page_icon="🏥",
    layout="wide",
)

# Lista oficial das 27 UFs brasileiras
UFS_BRASIL = {
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO",
    "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR",
    "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO",
}

GEOJSON_URL = (
    "https://raw.githubusercontent.com/codeforamerica/click_that_hood/master/public/data/brazil-states.geojson"
)


# ==============================================================================
# CARREGAMENTO COM CACHE (Seguindo o Guia de Integração)
# ==============================================================================
@st.cache_data(show_spinner=False)
def carregar_geojson_brasil() -> dict:
    """Carrega os limites reais das 27 UFs brasileiras."""
    resp = requests.get(GEOJSON_URL, timeout=15)
    resp.raise_for_status()
    return resp.json()


@st.cache_data(show_spinner=False)
def carregar_gold(base: str, referencia: str) -> pd.DataFrame:
    """Carrega os arquivos da camada Gold filtrando uma única referência temporal."""
    diretorio = Path(base) / "data/gold/multidimensional"
    arquivos = [diretorio / f"gold_{ano}.parquet" for ano in ANOS_DISPONIVEIS]
    arquivos_existentes = [arq for arq in arquivos if arq.exists()]

    if not arquivos_existentes:
        return pd.DataFrame()

    return pd.concat(
        [
            pd.read_parquet(
                arquivo,
                filters=[("tipo_referencia", "=", referencia)],
            )
            for arquivo in arquivos_existentes
        ],
        ignore_index=True,
    )


def gerar_dados_demonstracao(referencia: str) -> pd.DataFrame:
    """Gera massa sintética compatível com o contrato Gold para validação visual."""
    return pd.DataFrame({
        "data_referencia": pd.to_datetime(["2025-05-01"] * 7),
        "tipo_referencia": [referencia] * 7,
        "uf_notificacao": ["SP", "RJ", "MG", "RS", "AM", None, "XX"],
        "classificacao_final": [
            "COVID-19",
            "Influenza",
            "COVID-19",
            "SRAG não especificada",
            "Influenza",
            "COVID-19",
            None,
        ],
        "faixa_etaria": ["60 a 79 anos"] * 7,
        "sexo": ["Masculino", "Feminino", "Masculino", "Feminino", "Masculino", "Ignorado", "Feminino"],
        "ano_fonte": [2025, 2025, 2025, 2024, 2026, 2025, 2025],
        "total_registros": [1500, 820, 640, 410, 290, 35, 15],
        "total_hospitalizacoes": [1400, 750, 600, 380, 260, 30, 10],
        "total_uti": [420, 210, 180, 110, 85, 8, 2],
        "total_obitos": [280, 140, 115, 70, 50, 5, 1],
    })


# ==============================================================================
# BARRA LATERAL: ATUALIZAÇÃO INCREMENTAL & FILTROS
# ==============================================================================
st.sidebar.header("⚙️ Atualização da Base")

if st.sidebar.button("Atualizar dados", use_container_width=True):
    try:
        with st.spinner("Atualizando base SRAG (Bronze → Silver → Gold)..."):
            resultado = atualizar_pipeline()

        if resultado["status"] == "atualizado":
            anos = resultado.get("anos_atualizados", [])
            st.sidebar.success(f"Dados atualizados: {anos}")
        elif resultado["status"] == "sem_atualizacoes":
            st.sidebar.info("A base já está atualizada.")
    except Exception as erro:
        st.sidebar.error("Não foi possível atualizar os dados.")
        st.sidebar.caption(str(erro))

st.sidebar.divider()
st.sidebar.header("🔎 Filtros Analíticos")

# Regra anti-duplicidade: escolha obrigatória de uma única referência temporal
referencia = st.sidebar.radio(
    "Referência Temporal:",
    options=["Notificação", "Sintomas"],
    index=0,
    help="Cada registro existe sob duas datas. Selecionar apenas uma evita duplicidade.",
)

# Resolve a versão ativa FORA da função cacheada
base_ativa = obter_versao_ativa()
df_gold = carregar_gold(str(base_ativa), referencia)

if df_gold.empty:
    st.info(
        f"ℹ️ Nenhum arquivo `gold_ANO.parquet` encontrado localmente em "
        f"`{base_ativa / 'data/gold/multidimensional'}`. "
        "Exibindo **dados sintéticos de validação** para demonstração do mapa e reconciliação."
    )
    df_gold = gerar_dados_demonstracao(referencia)

# Filtros dinâmicos coerentes
anos_disponiveis = sorted(df_gold["ano_fonte"].dropna().unique().tolist())
anos_selecionados = st.sidebar.multiselect(
    "Ano de Referência (`ano_fonte`):",
    options=anos_disponiveis,
    default=anos_disponiveis,
)

etiologias_disponiveis = sorted(
    df_gold["classificacao_final"].fillna("Não informado / Em investigação").unique().tolist()
)
etiologias_selecionadas = st.sidebar.multiselect(
    "Classificação Final (Etiologia):",
    options=etiologias_disponiveis,
    default=etiologias_disponiveis,
)

# Aplicação dos filtros
df_filtrado = df_gold.copy()
df_filtrado["classificacao_final"] = df_filtrado["classificacao_final"].fillna(
    "Não informado / Em investigação"
)

if anos_selecionados:
    df_filtrado = df_filtrado[df_filtrado["ano_fonte"].isin(anos_selecionados)]
if etiologias_selecionadas:
    df_filtrado = df_filtrado[df_filtrado["classificacao_final"].isin(etiologias_selecionadas)]

# ==============================================================================
# CABEÇALHO E INDICADORES GERAIS (KPIS)
# ==============================================================================
st.title("🏥 Vigilância Epidemiológica SRAG (2019–2026)")
st.caption(
    f"Referência temporal ativa: **{referencia}** | "
    "⚠️ *Registros representam fichas de notificação (não indivíduos únicos). "
    "Dados de 2026 são parciais.*"
)

total_registros = int(df_filtrado["total_registros"].sum())
total_hosp = int(df_filtrado["total_hospitalizacoes"].sum())
total_uti = int(df_filtrado["total_uti"].sum())
total_obitos = int(df_filtrado["total_obitos"].sum())
prop_hosp = (total_hosp / total_registros * 100) if total_registros > 0 else 0.0

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Total de Registros", f"{total_registros:,}".replace(",", "."))
col2.metric("Hospitalizações (Sim)", f"{total_hosp:,}".replace(",", "."))
col3.metric("Proporção Hosp.", f"{prop_hosp:.2f}%".replace(".", ","))
col4.metric("Internações UTI (Sim)", f"{total_uti:,}".replace(",", "."))
col5.metric("Óbitos por SRAG", f"{total_obitos:,}".replace(",", "."))

st.divider()

# ==============================================================================
# SEÇÃO DO MAPA GEOGRÁFICO POR UF DE NOTIFICAÇÃO (SPRINT 3 - TAREFA PJ)
# ==============================================================================
st.subheader("🗺️ Distribuição Geográfica por UF de Notificação")
st.info(
    "**Nota metodológica:** Este mapa representa a **UF onde o caso foi notificado** "
    "(`uf_notificacao`), **não** a UF de residência do paciente."
)

# Normalização e separação entre as 27 UFs válidas e desconhecidos
df_uf_raw = df_filtrado.copy()
df_uf_raw["uf_clean"] = df_uf_raw["uf_notificacao"].astype(str).str.strip().str.upper()

mask_uf_valida = df_uf_raw["uf_clean"].isin(UFS_BRASIL)

df_ufs_validas = (
    df_uf_raw[mask_uf_valida]
    .groupby("uf_clean", as_index=False)["total_registros"]
    .sum()
)

# Garante que todas as 27 UFs apareçam no mapa (mesmo que tenham 0 registros no filtro)
df_27_ufs = pd.DataFrame({"uf_clean": sorted(UFS_BRASIL)}).merge(
    df_ufs_validas, on="uf_clean", how="left"
)
df_27_ufs["total_registros"] = df_27_ufs["total_registros"].fillna(0).astype(int)

# Contagem separada de UF desconhecida / inválida / nula
registros_uf_desconhecida = int(df_uf_raw.loc[~mask_uf_valida, "total_registros"].sum())
registros_mapeados_27_ufs = int(df_27_ufs["total_registros"].sum())

col_mapa, col_reconciliacao = st.columns([3, 1])

with col_mapa:
    try:
        geojson_br = carregar_geojson_brasil()
        fig_mapa = px.choropleth(
            df_27_ufs,
            geojson=geojson_br,
            locations="uf_clean",
            featureidkey="properties.sigla",
            color="total_registros",
            color_continuous_scale="YlOrRd",
            labels={
                "uf_clean": "UF de Notificação",
                "total_registros": "Registros Notificados",
            },
            hover_name="uf_clean",
            hover_data={"uf_clean": False, "total_registros": ":,"},
        )
        fig_mapa.update_geos(fitbounds="locations", visible=False)
        fig_mapa.update_layout(
            margin={"r": 0, "t": 10, "l": 0, "b": 0},
            coloraxis_colorbar_title="Notificações",
            height=500,
        )
        st.plotly_chart(fig_mapa, use_container_width=True)
    except Exception as e:
        st.error(f"Não foi possível carregar os limites geográficos (GeoJSON): {e}")

with col_reconciliacao:
    st.markdown("### 📊 Reconciliação das Contagens")
    st.metric(
        "Mapeados nas 27 UFs",
        f"{registros_mapeados_27_ufs:,}".replace(",", "."),
    )
    st.metric(
        "UF Desconhecida / Não Informada",
        f"{registros_uf_desconhecida:,}".replace(",", "."),
        help="Registros com uf_notificacao nula, vazia ou fora das 27 siglas oficiais.",
    )
    soma_reconciliada = registros_mapeados_27_ufs + registros_uf_desconhecida
    st.metric(
        "Total Reconciliado",
        f"{soma_reconciliada:,}".replace(",", "."),
        delta="OK — Bate com Total Filtrado" if soma_reconciliada == total_registros else "Divergência!",
    )

    with st.expander("Ver tabela das 27 UFs"):
        st.dataframe(
            df_27_ufs.sort_values("total_registros", ascending=False).rename(
                columns={"uf_clean": "UF de Notificação", "total_registros": "Registros"}
            ),
            hide_index=True,
            use_container_width=True,
        )