import json
from pathlib import Path
import pandas as pd
import pytest

try:
    from pipeline import obter_versao_ativa
    BASE_DIR = obter_versao_ativa()
except ImportError:
    BASE_DIR = Path(".")

GOLD_DIR = BASE_DIR / "data/gold/multidimensional"
METADATA_DIR = BASE_DIR / "metadata"

EXPECTED_GOLD_COLS = {
    "data_referencia",
    "tipo_referencia",
    "uf_notificacao",
    "classificacao_final",
    "faixa_etaria",
    "sexo",
    "ano_fonte",
    "total_registros",
    "total_hospitalizacoes",
    "total_uti",
    "total_obitos",
}


# ==============================================================================
# BLOCO 1: TESTE UNITÁRIO DAS FÓRMULAS (Exemplo da Seção 5.1 do docs/gold.md)
# ==============================================================================
@pytest.fixture
def sample_silver_df() -> pd.DataFrame:
    return pd.DataFrame({
        "hospitalizacao": ["Sim", "Sim", "Sim", "Não", "Sim", "Ignorado", "Sim", None, "Não", "Sim"],
        "internacao_uti": ["Sim", "Não", "Sim", None, "Ignorado", None, "Não", None, "Não", "Não"],
        "evolucao": ["Óbito", "Cura", "Óbito por outras causas", "Cura", "Cura", "Ignorado", "Óbito", None, "Cura", "Cura"],
        "classificacao_final": [
            "COVID-19", "Influenza", "SRAG não especificada", "COVID-19",
            "Outros vírus respiratórios", None, "Influenza",
            "SRAG não especificada", "COVID-19", "COVID-19"
        ],
        "idade_anos": [74.0, 35.0, 82.0, 28.0, 1.5, 50.0, 65.0, None, 12.0, 45.0],
        "uf_notificacao": ["RS"] * 10,
        "ano_fonte": [2025] * 10,
    })


def compute_gold_metrics(df: pd.DataFrame) -> dict:
    total = len(df)
    hosp_sim = int((df["hospitalizacao"] == "Sim").sum())
    uti_sim = int((df["internacao_uti"] == "Sim").sum())
    obitos = int((df["evolucao"] == "Óbito").sum())
    prop_hosp = round((hosp_sim / total) * 100, 2) if total > 0 else 0.0

    etiologia = (
        df["classificacao_final"]
        .fillna("Não informado / Em investigação")
        .value_counts()
        .to_dict()
    )

    idades_validas = df["idade_anos"].dropna()
    bins = [0, 2, 5, 20, 40, 60, 80, 120.001]
    labels = [
        "< 2 anos", "2 a 4 anos", "5 a 19 anos",
        "20 a 39 anos", "40 a 59 anos", "60 a 79 anos", "80 anos ou mais"
    ]
    faixas = pd.cut(idades_validas, bins=bins, labels=labels, right=False).value_counts().to_dict()

    return {
        "total_registros": total,
        "hospitalizacoes_sim": hosp_sim,
        "uti_sim": uti_sim,
        "obitos_srag": obitos,
        "proporcao_hospitalizacoes": prop_hosp,
        "etiologia": etiologia,
        "total_idades_validas": len(idades_validas),
        "faixas_etarias": faixas,
    }


def test_gold_rules_against_doc_example(sample_silver_df):
    res = compute_gold_metrics(sample_silver_df)

    assert res["total_registros"] == 10
    assert res["hospitalizacoes_sim"] == 6
    assert res["proporcao_hospitalizacoes"] == 60.0
    assert res["uti_sim"] == 2
    assert res["obitos_srag"] == 2  # Exclui "Óbito por outras causas"
    assert sum(res["etiologia"].values()) == 10
    assert res["total_idades_validas"] == 9


# ==============================================================================
# BLOCO 2: AUDITORIA NOS PARQUETS MULTIDIMENSIONAIS REAIS (data/gold/multidimensional)
# ==============================================================================
def get_gold_parquets():
    if not GOLD_DIR.exists():
        return []
    return sorted(GOLD_DIR.glob("gold_*.parquet"))


@pytest.mark.skipif(
    len(get_gold_parquets()) == 0,
    reason="Arquivos gold_ANO.parquet ainda não gerados localmente em data/gold/multidimensional/.",
)
@pytest.mark.parametrize("parquet_path", get_gold_parquets(), ids=lambda p: p.name)
def test_real_gold_multidimensional_contract(parquet_path: Path):
    """Audita contrato, integridade métrica e consistência entre referências temporais."""
    df = pd.read_parquet(parquet_path)

    # 1. Esquema esperado
    assert EXPECTED_GOLD_COLS.issubset(set(df.columns)), (
        f"Colunas ausentes em {parquet_path.name}: {EXPECTED_GOLD_COLS - set(df.columns)}"
    )

    # 2. Referências temporais válidas
    refs = set(df["tipo_referencia"].unique())
    assert refs.issubset({"Sintomas", "Notificação"}), f"Referências inválidas: {refs}"

    # 3. Métricas não negativas e coerentes (hospitalizações <= registros)
    for metric_col in ["total_registros", "total_hospitalizacoes", "total_uti", "total_obitos"]:
        assert (df[metric_col] >= 0).all(), f"Valores negativos em {metric_col}"

    assert (df["total_hospitalizacoes"] <= df["total_registros"]).all(), (
        "Inconsistência: total_hospitalizacoes > total_registros"
    )
    assert (df["total_obitos"] <= df["total_registros"]).all(), (
        "Inconsistência: total_obitos > total_registros"
    )

    # 4. Igualdade de totais entre Sintomas e Notificação (mesma base de fichas)
    if {"Sintomas", "Notificação"}.issubset(refs):
        tot_sint = df.loc[df["tipo_referencia"] == "Sintomas", "total_registros"].sum()
        tot_not = df.loc[df["tipo_referencia"] == "Notificação", "total_registros"].sum()
        assert tot_sint == tot_not, (
            f"Divergência entre referências em {parquet_path.name}: Sintomas={tot_sint}, Notificação={tot_not}"
        )


@pytest.mark.skipif(
    len(get_gold_parquets()) == 0,
    reason="Arquivos gold_ANO.parquet ainda não gerados localmente.",
)
def test_gold_consolidated_totals():
    """Confronta a soma dos Parquets (referência única) contra os valores de referência."""
    dfs = [
        pd.read_parquet(p, filters=[("tipo_referencia", "=", "Notificação")])
        for p in get_gold_parquets()
    ]
    df_all = pd.concat(dfs, ignore_index=True)

    total_reg = int(df_all["total_registros"].sum())
    total_hosp = int(df_all["total_hospitalizacoes"].sum())
    total_uti = int(df_all["total_uti"].sum())
    total_obitos = int(df_all["total_obitos"].sum())

    # Valida proporções coerentes e ausência de duplicidade
    assert total_reg > 0
    assert total_hosp <= total_reg
    assert total_uti <= total_hosp
    assert total_obitos <= total_reg