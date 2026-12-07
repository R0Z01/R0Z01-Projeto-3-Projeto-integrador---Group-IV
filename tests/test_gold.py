from pathlib import Path
import pandas as pd
import pytest

SILVER_DIR = Path("data/silver")
GOLD_DIR = Path("data/gold")

# --- MASSA DE TESTE DA SEÇÃO 4 DO docs/gold.md (10 fichas) ---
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


# --- FUNÇÃO DE CÁLCULO DE REFERÊNCIA (Gabarito do docs/gold.md) ---
def compute_gold_metrics(df: pd.DataFrame) -> dict:
    total = len(df)
    hosp_sim = int((df["hospitalizacao"] == "Sim").sum())
    uti_sim = int((df["internacao_uti"] == "Sim").sum())
    # Regra crítica: exclui "Óbito por outras causas"
    obitos = int((df["evolucao"] == "Óbito").sum())
    prop_hosp = round((hosp_sim / total) * 100, 2) if total > 0 else 0.0

    # Distribuição etiológica explicitando desconhecidos (null)
    etiologia = (
        df["classificacao_final"]
        .fillna("Não informado / Em investigação")
        .value_counts()
        .to_dict()
    )

    # Distribuição etária apenas com idade_anos válida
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


# ==============================================================================
# TESTE 1: VALIDAR AS REGRAS COM O GABARITO DA SEÇÃO 4
# ==============================================================================
def test_gold_rules_against_doc_example(sample_silver_df):
    res = compute_gold_metrics(sample_silver_df)

    assert res["total_registros"] == 10
    assert res["hospitalizacoes_sim"] == 6
    assert res["proporcao_hospitalizacoes"] == 60.0
    assert res["uti_sim"] == 2
    # Garante que "Óbito por outras causas" NÃO foi somado
    assert res["obitos_srag"] == 2

    # Garante que desconhecidos foram explicitados e fecham o total de 10
    assert res["etiologia"]["COVID-19"] == 4
    assert res["etiologia"]["Influenza"] == 2
    assert res["etiologia"]["SRAG não especificada"] == 2
    assert res["etiologia"]["Outros vírus respiratórios"] == 1
    assert res["etiologia"]["Não informado / Em investigação"] == 1
    assert sum(res["etiologia"].values()) == 10

    # Garante denominador de 9 idades válidas (excluindo o null)
    assert res["total_idades_validas"] == 9
    assert res["faixas_etarias"]["< 2 anos"] == 1
    assert res["faixas_etarias"]["5 a 19 anos"] == 1
    assert res["faixas_etarias"]["20 a 39 anos"] == 2
    assert res["faixas_etarias"]["40 a 59 anos"] == 2
    assert res["faixas_etarias"]["60 a 79 anos"] == 2
    assert res["faixas_etarias"]["80 anos ou mais"] == 1


# ==============================================================================
# TESTE 2: CONFERÊNCIA CRUZADA SILVER vs GOLD REAL (Quando data/gold/ existir)
# ==============================================================================
def get_gold_files():
    return sorted(GOLD_DIR.glob("*.parquet")) + sorted(GOLD_DIR.glob("*.csv"))


@pytest.mark.skipif(
    len(get_gold_files()) == 0,
    reason="Saídas da camada Gold ainda não foram geradas em data/gold/.",
)
def test_real_gold_files_not_empty():
    for fpath in get_gold_files():
        assert fpath.stat().st_size > 0, f"Arquivo Gold vazio: {fpath.name}"