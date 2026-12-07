from pathlib import Path
import pandas as pd
import plotly.express as px
import requests
import streamlit as st

from pipeline import ANOS_DISPONIVEIS, atualizar_pipeline, obter_versao_ativa

# Configuração da página minimalista
st.set_page_config(
    page_title="Dashboard SRAG — Projeto Integrador Group IV",
    page_icon="🏥",
    layout="wide",
)

UFS_BRASIL = {
    "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO",
    "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR",
    "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO",
}

ORDEM_FAIXAS_ETARIAS = [
    "Menor de 1 ano",
    "1 a 4 anos",
    "5 a 11 anos",
    "12 a 17 anos",
    "18 a 29 anos",
    "30 a 39 anos",
    "40 a 49 anos",
    "50 a 59 anos",
    "60 a 69 anos",
    "70 a 79 anos",
    "80 anos ou mais",
    "Desconhecido",
]

GEOJSON_URL = (
    "https://raw.githubusercontent.com/codeforamerica/click_that_hood/master/public/data/brazil-states.geojson"
)


# ==============================================================================
# CARREGAMENTO COM CACHE
# ==============================================================================
@st.cache_data(show_spinner=False)
def carregar_geojson_brasil() -> dict:
    resp = requests.get(GEOJSON_URL, timeout=15)
    resp.raise_for_status()
    return resp.json()


@st.cache_data(show_spinner=False)
def carregar_gold(base: str, referencia: str) -> pd.DataFrame:
    diretorio = Path(base) / "data/gold/multidimensional"
    arquivos = [diretorio / f"gold_{ano}.parquet" for ano in ANOS_DISPONIVEIS]
    arquivos_existentes = [arq for arq in arquivos if arq.exists()]

    if not arquivos_existentes:
        return pd.DataFrame()

    df = pd.concat(
        [
            pd.read_parquet(
                arquivo,
                filters=[("tipo_referencia", "=", referencia)],
            )
            for arquivo in arquivos_existentes
        ],
        ignore_index=True,
    )
    df["data_referencia"] = pd.to_datetime(df["data_referencia"])
    return df


# ==============================================================================
# BARRA LATERAL: ATUALIZAÇÃO & FILTROS COMBINADOS
# ==============================================================================
st.sidebar.header("⚙️ Base de Dados")

if st.sidebar.button("Atualizar dados", width="stretch"):
    try:
        with st.spinner("Atualizando base SRAG (Bronze → Silver → Gold)..."):
            resultado = atualizar_pipeline()

        if resultado["status"] == "atualizado":
            st.sidebar.success(f"Dados atualizados: {resultado.get('anos_atualizados', [])}")
        elif resultado["status"] == "sem_atualizacoes":
            st.sidebar.info("A base já está atualizada.")
    except Exception as erro:
        st.sidebar.error("Não foi possível atualizar os dados.")
        st.sidebar.caption(str(erro))

st.sidebar.divider()
st.sidebar.header("🔎 Filtros Analíticos")

# 1. Referência Temporal (anti-duplicidade)
referencia = st.sidebar.radio(
    "Referência Temporal:",
    options=["Notificação", "Sintomas"],
    index=0,
    help="Selecionar uma única referência evita contagem duplicada das fichas.",
)

# 2. Agrupamento Temporal
agrupamento = st.sidebar.radio(
    "Agrupamento Temporal:",
    options=["Mensal", "Anual"],
    index=0,
    horizontal=True,
)

base_ativa = obter_versao_ativa()
df_gold = carregar_gold(str(base_ativa), referencia)

if df_gold.empty:
    st.warning(
        f"Nenhum arquivo `gold_ANO.parquet` encontrado em `{base_ativa / 'data/gold/multidimensional'}`."
    )
    st.stop()

# Padronização explícita de desconhecidos antes de popular os filtros
df_gold["classificacao_final"] = (
    df_gold["classificacao_final"].fillna("Desconhecido").replace("", "Desconhecido")
)
df_gold["faixa_etaria"] = (
    df_gold["faixa_etaria"].fillna("Desconhecido").replace("", "Desconhecido")
)
df_gold["uf_limpa"] = (
    df_gold["uf_notificacao"]
    .fillna("Desconhecido")
    .astype(str)
    .str.strip()
    .str.upper()
    .apply(lambda u: u if u in UFS_BRASIL else "Desconhecido")
)

# 3. Filtro de Período
data_min = df_gold["data_referencia"].min().date()
data_max = df_gold["data_referencia"].max().date()

periodo = st.sidebar.date_input(
    "Período:",
    value=(data_min, data_max),
    min_value=data_min,
    max_value=data_max,
)

# 4. Filtro de Etiologia
etiologias_opcoes = sorted(df_gold["classificacao_final"].unique().tolist())
etiologias_sel = st.sidebar.multiselect(
    "Etiologia (Classificação Final):",
    options=etiologias_opcoes,
    default=etiologias_opcoes,
)

# 5. Filtro de UF
ufs_opcoes = sorted([u for u in df_gold["uf_limpa"].unique() if u != "Desconhecido"]) + (
    ["Desconhecido"] if "Desconhecido" in df_gold["uf_limpa"].values else []
)
ufs_sel = st.sidebar.multiselect(
    "UF de Notificação:",
    options=ufs_opcoes,
    default=ufs_opcoes,
)

# 6. Filtro de Idade (Faixa Etária)
idades_presentes = df_gold["faixa_etaria"].unique().tolist()
idades_opcoes = [f for f in ORDEM_FAIXAS_ETARIAS if f in idades_presentes] + [
    f for f in sorted(idades_presentes) if f not in ORDEM_FAIXAS_ETARIAS
]
idades_sel = st.sidebar.multiselect(
    "Faixa Etária:",
    options=idades_opcoes,
    default=idades_opcoes,
)

# Aplicação consistente dos filtros combinados
df_filtrado = df_gold.copy()

if isinstance(periodo, tuple) and len(periodo) == 2:
    inicio, fim = pd.to_datetime(periodo[0]), pd.to_datetime(periodo[1])
    df_filtrado = df_filtrado[
        (df_filtrado["data_referencia"] >= inicio) & (df_filtrado["data_referencia"] <= fim)
    ]

if etiologias_sel:
    df_filtrado = df_filtrado[df_filtrado["classificacao_final"].isin(etiologias_sel)]
if ufs_sel:
    df_filtrado = df_filtrado[df_filtrado["uf_limpa"].isin(ufs_sel)]
if idades_sel:
    df_filtrado = df_filtrado[df_filtrado["faixa_etaria"].isin(idades_sel)]

if df_filtrado.empty:
    st.info("Nenhum registro encontrado para a combinação de filtros selecionada.")
    st.stop()

# ==============================================================================
# CABEÇALHO & QUATRO KPIS PRINCIPAIS
# ==============================================================================
st.title("🏥 Vigilância Epidemiológica SRAG")
st.caption(
    f"Referência temporal: **{referencia}** | Agrupamento: **{agrupamento}** | "
    "⚠️ *Registros representam fichas de notificação (não indivíduos únicos). Dados de 2026 são parciais.*"
)

total_registros = int(df_filtrado["total_registros"].sum())
total_hosp = int(df_filtrado["total_hospitalizacoes"].sum())
total_uti = int(df_filtrado["total_uti"].sum())
total_obitos = int(df_filtrado["total_obitos"].sum())

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total de Registros", f"{total_registros:,}".replace(",", "."))
k2.metric("Hospitalizações (Sim)", f"{total_hosp:,}".replace(",", "."))
k3.metric("Internações UTI (Sim)", f"{total_uti:,}".replace(",", "."))
k4.metric("Óbitos por SRAG", f"{total_obitos:,}".replace(",", "."))

st.divider()

# ==============================================================================
# GRÁFICO 1: COMPARAÇÃO TEMPORAL SIMULTÂNEA DAS ETIOLOGIAS
# ==============================================================================
st.subheader("📈 Evolução Temporal por Etiologia")

df_tempo = df_filtrado.copy()
if agrupamento == "Anual":
    df_tempo["periodo_plot"] = df_tempo["data_referencia"].dt.to_period("Y").dt.to_timestamp()
    formato_x = "%Y"
else:
    df_tempo["periodo_plot"] = df_tempo["data_referencia"].dt.to_period("M").dt.to_timestamp()
    formato_x = "%m/%Y"

df_serie_etiologia = (
    df_tempo.groupby(["periodo_plot", "classificacao_final"], as_index=False)["total_registros"]
    .sum()
    .sort_values("periodo_plot")
)

fig_tempo = px.line(
    df_serie_etiologia,
    x="periodo_plot",
    y="total_registros",
    color="classificacao_final",
    markers=(agrupamento == "Anual"),
    labels={
        "periodo_plot": "Período",
        "total_registros": "Registros Notificados",
        "classificacao_final": "Etiologia",
    },
)
fig_tempo.update_xaxes(tickformat=formato_x)
fig_tempo.update_layout(
    height=380,
    margin={"r": 10, "t": 10, "l": 10, "b": 10},
    legend_title_text="Etiologia",
    hovermode="x unified",
)
st.plotly_chart(fig_tempo, width="stretch")

st.divider()

# ==============================================================================
# GRÁFICO 2 (ETÁRIO) + GRÁFICO 3 (MAPA UF DE NOTIFICAÇÃO)
# ==============================================================================
col_esq, col_dir = st.columns([1.1, 1.3])

with col_esq:
    st.subheader("👥 Distribuição por Faixa Etária")
    df_idade = (
        df_filtrado.groupby("faixa_etaria", as_index=False)["total_registros"]
        .sum()
    )
    # Ordena seguindo a ordem cronológica das faixas etárias (com Desconhecido ao final)
    df_idade["ordem"] = df_idade["faixa_etaria"].apply(
        lambda x: ORDEM_FAIXAS_ETARIAS.index(x) if x in ORDEM_FAIXAS_ETARIAS else 99
    )
    df_idade = df_idade.sort_values("ordem")

    fig_idade = px.bar(
        df_idade,
        x="total_registros",
        y="faixa_etaria",
        orientation="h",
        text_auto=".2s",
        labels={
            "total_registros": "Registros Notificados",
            "faixa_etaria": "Faixa Etária",
        },
        color_discrete_sequence=["#2B5C8F"],
    )
    fig_idade.update_yaxes(autorange="reversed")
    fig_idade.update_layout(
        height=440,
        margin={"r": 10, "t": 10, "l": 10, "b": 10},
        showlegend=False,
    )
    st.plotly_chart(fig_idade, width="stretch")

with col_dir:
    st.subheader("🗺️ Distribuição por UF de Notificação")
    st.caption("⚠️ Refere-se à **UF de notificação** (não residência).")

    mask_uf_valida = df_filtrado["uf_limpa"].isin(UFS_BRASIL)
    df_ufs_validas = (
        df_filtrado[mask_uf_valida]
        .groupby("uf_limpa", as_index=False)["total_registros"]
        .sum()
    )

    df_27_ufs = pd.DataFrame({"uf_limpa": sorted(UFS_BRASIL)}).merge(
        df_ufs_validas, on="uf_limpa", how="left"
    )
    df_27_ufs["total_registros"] = df_27_ufs["total_registros"].fillna(0).astype(int)

    reg_desconhecido = int(df_filtrado.loc[~mask_uf_valida, "total_registros"].sum())
    reg_mapeado = int(df_27_ufs["total_registros"].sum())

    try:
        geojson_br = carregar_geojson_brasil()
        fig_mapa = px.choropleth(
            df_27_ufs,
            geojson=geojson_br,
            locations="uf_limpa",
            featureidkey="properties.sigla",
            color="total_registros",
            color_continuous_scale="YlOrRd",
            labels={
                "uf_limpa": "UF de Notificação",
                "total_registros": "Registros",
            },
            hover_name="uf_limpa",
            hover_data={"uf_limpa": False, "total_registros": ":,"},
        )
        fig_mapa.update_geos(fitbounds="locations", visible=False)
        fig_mapa.update_layout(
            margin={"r": 0, "t": 0, "l": 0, "b": 0},
            coloraxis_colorbar_title="Registros",
            height=350,
        )
        st.plotly_chart(fig_mapa, width="stretch")
    except Exception as e:
        st.error(f"Erro ao carregar GeoJSON: {e}")

    r1, r2, r3 = st.columns(3)
    r1.metric("Mapeados (27 UFs)", f"{reg_mapeado:,}".replace(",", "."))
    r2.metric("UF Desconhecida", f"{reg_desconhecido:,}".replace(",", "."))
    r3.metric(
        "Total Reconciliado",
        f"{reg_mapeado + reg_desconhecido:,}".replace(",", "."),
    )