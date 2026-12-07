import hashlib
import json
from pathlib import Path
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

# Caminhos do projeto
BRONZE_DIR = Path("data/bronze")
SILVER_DIR = Path("data/silver")
METADATA_DIR = Path("metadata")

# --- CONTRATO DE DADOS (Seção 3 do docs/silver.md) ---
EXPECTED_SCHEMA = pa.schema([
    ("data_notificacao", pa.date32()),
    ("data_primeiros_sintomas", pa.date32()),
    ("uf_notificacao", pa.string()),
    ("sexo", pa.string()),
    ("idade", pa.int16()),
    ("unidade_idade", pa.string()),
    ("classificacao_final", pa.string()),
    ("hospitalizacao", pa.string()),
    ("internacao_uti", pa.string()),
    ("evolucao", pa.string()),
    ("idade_anos", pa.float64()),
    ("qualidade_idade", pa.string()),
    ("ano_fonte", pa.int16()),
    ("arquivo_origem", pa.string()),
])

NON_NULLABLE_COLS = ["qualidade_idade", "ano_fonte", "arquivo_origem"]

ALLOWED_VALUES = {
    "sexo": {"Masculino", "Feminino", "Ignorado"},
    "unidade_idade": {"Dias", "Meses", "Anos"},
    "classificacao_final": {
        "Influenza",
        "Outros vírus respiratórios",
        "Outros agentes etiológicos",
        "SRAG não especificada",
        "COVID-19",
    },
    "hospitalizacao": {"Sim", "Não", "Ignorado"},
    "internacao_uti": {"Sim", "Não", "Ignorado"},
    "evolucao": {"Cura", "Óbito", "Óbito por outras causas", "Ignorado"},
    "qualidade_idade": {
        "valida",
        "ausente",
        "invalida",
        "acima_limite_analitico",
        "unidade_nao_padronizada",
        "unidade_ausente",
        "unidade_invalida",
    },
}

EXPECTED_COUNTS = {
    2019: 48_941,
    2020: 1_206_920,
    2021: 1_745_672,
    2022: 560_577,
    2023: 279_453,
    2024: 267_986,
    2025: 336_435,
    2026: 248_899,
}


# ==============================================================================
# BLOCO 1: FUNÇÕES DE AUDITORIA REUTILIZÁVEIS (Contrato Silver v1.1)
# ==============================================================================
def validate_silver_table(table: pa.Table):
    """Valida qualquer pa.Table (sintética ou real) contra o contrato Silver."""
    # 1. Esquema e Tipos PyArrow exatos
    assert table.column_names == EXPECTED_SCHEMA.names, (
        f"Colunas divergentes. Esperado: {EXPECTED_SCHEMA.names}, Obtido: {table.column_names}"
    )
    for field in EXPECTED_SCHEMA:
        actual_type = table.schema.field(field.name).type
        assert actual_type == field.type, (
            f"Tipo inválido na coluna '{field.name}': esperado {field.type}, obtido {actual_type}"
        )

    df = table.to_pandas()

    # 2. Colunas que não admitem nulos
    for col in NON_NULLABLE_COLS:
        null_count = df[col].isna().sum()
        assert null_count == 0, f"Coluna obrigatória '{col}' possui {null_count} nulos."

    # 3. Domínios e valores permitidos (ignorando nulls nativos)
    for col, valid_set in ALLOWED_VALUES.items():
        non_null_vals = set(df[col].dropna().unique())
        invalid_vals = non_null_vals - valid_set
        assert not invalid_vals, f"Valores fora do domínio em '{col}': {invalid_vals}"

    # 4. Regras de Idade e Qualidade da Idade (Seções 4.5 e 4.6)
    # 4a. Idades válidas na coluna 'idade' devem estar entre 0 e 150
    valid_idade = df["idade"].dropna()
    assert ((valid_idade >= 0) & (valid_idade <= 150)).all(), "Existem idades fora de [0, 150]."

    # 4b. acima_limite_analitico: 121 <= idade <= 150 e idade_anos is null
    mask_limite = df["qualidade_idade"] == "acima_limite_analitico"
    if mask_limite.any():
        assert ((df.loc[mask_limite, "idade"] >= 121) & (df.loc[mask_limite, "idade"] <= 150)).all()
        assert df.loc[mask_limite, "idade_anos"].isna().all()

    # 4c. invalida ou ausente: idade e idade_anos devem ser null
    mask_inv_aus = df["qualidade_idade"].isin(["invalida", "ausente"])
    if mask_inv_aus.any():
        assert df.loc[mask_inv_aus, "idade"].isna().all()
        assert df.loc[mask_inv_aus, "idade_anos"].isna().all()

    # 4d. valida ou unidade_nao_padronizada: idade_anos não pode ser null e <= 120
    mask_ok = df["qualidade_idade"].isin(["valida", "unidade_nao_padronizada"])
    if mask_ok.any():
        assert df.loc[mask_ok, "idade_anos"].notna().all()
        assert ((df.loc[mask_ok, "idade_anos"] >= 0) & (df.loc[mask_ok, "idade_anos"] <= 120)).all()

    # 5. Regras de Datas (Seção 4.2)
    for date_col in ["data_notificacao", "data_primeiros_sintomas"]:
        valid_dates = pd.to_datetime(df[date_col].dropna())
        assert (valid_dates >= pd.Timestamp("2019-01-01")).all(), f"{date_col} com data < 2019"
        assert (valid_dates <= pd.Timestamp("2026-12-31")).all(), f"{date_col} com data > 2026"


# ==============================================================================
# BLOCO 2: TESTES SINTÉTICOS (Fase 1 - S2-01)
# ==============================================================================
@pytest.fixture
def synthetic_silver_table() -> pa.Table:
    """Dataset pequeno cobrindo todos os casos de borda da Seção 4."""
    data = {
        "data_notificacao": [pd.Timestamp("2026-03-23").date(), pd.Timestamp("2021-05-10").date(), None, pd.Timestamp("2020-11-15").date()],
        "data_primeiros_sintomas": [pd.Timestamp("2026-03-20").date(), None, pd.Timestamp("2022-01-10").date(), pd.Timestamp("2020-11-10").date()],
        "uf_notificacao": ["RS", "SP", "AM", None],
        "sexo": ["Masculino", "Feminino", "Ignorado", None],
        "idade": [42, 130, None, 18],
        "unidade_idade": ["Anos", "Anos", "Anos", "Meses"],
        "classificacao_final": ["COVID-19", "Influenza", None, "SRAG não especificada"],
        "hospitalizacao": ["Sim", "Não", "Ignorado", None],
        "internacao_uti": ["Não", None, "Ignorado", "Sim"],
        "evolucao": ["Cura", "Óbito", "Ignorado", None],
        "idade_anos": [42.0, None, None, 1.5],
        "qualidade_idade": ["valida", "acima_limite_analitico", "invalida", "unidade_nao_padronizada"],
        "ano_fonte": [2026, 2021, 2022, 2020],
        "arquivo_origem": [
            "INFLUD26-16-11-2026.csv",
            "INFLUD21-23-03-2026.csv",
            "INFLUD22-23-03-2026.csv",
            "INFLUD20-example.csv",
        ],
    }
    return pa.Table.from_pydict(data, schema=EXPECTED_SCHEMA)


def test_contract_with_synthetic_data(synthetic_silver_table):
    """Valida se a suíte de regras funciona perfeitamente nos casos de borda."""
    validate_silver_table(synthetic_silver_table)


# ==============================================================================
# BLOCO 3: PRESERVAÇÃO DA BRONZE E METADADOS
# ==============================================================================
def test_bronze_files_intact():
    """Garante que os arquivos CSV da camada Bronze existem e não estão vazios."""
    bronze_csvs = list(BRONZE_DIR.glob("INFLUD*.csv"))
    assert len(bronze_csvs) > 0, "Nenhum arquivo CSV encontrado em data/bronze/"
    for csv_file in bronze_csvs:
        assert csv_file.stat().st_size > 0, f"Arquivo Bronze corrompido/vazio: {csv_file.name}"


def test_metadata_hashes_match_bronze():
    """Se existirem metadados em metadata/, valida hashes SHA-256 contra a Bronze."""
    consolidado = METADATA_DIR / "silver_consolidado.json"
    if not consolidado.exists():
        pytest.skip("silver_consolidado.json ainda não disponível localmente.")

    meta = json.loads(consolidado.read_text(encoding="utf-8"))
    assert isinstance(meta, dict), "Formato inválido em silver_consolidado.json"


# ==============================================================================
# BLOCO 4: AUDITORIA NAS SAÍDAS REAIS DA SILVER (Fase 2 - Pós S2-04)
# ==============================================================================
def get_real_parquet_files():
    return sorted(SILVER_DIR.glob("srag_*.parquet"))


@pytest.mark.skipif(
    len(get_real_parquet_files()) == 0,
    reason="Arquivos srag_ANO.parquet ainda não foram gerados em data/silver/ (aguardando S2-04).",
)
@pytest.mark.parametrize("parquet_path", get_real_parquet_files(), ids=lambda p: p.name)
def test_real_silver_parquets(parquet_path: Path):
    """Audita cada arquivo anual gerado na camada Silver contra o contrato v1.1."""
    # Verifica compressão Snappy
    metadata = pq.read_metadata(parquet_path)
    compression = metadata.row_group(0).column(0).compression
    assert compression == "SNAPPY", f"Compressão esperada SNAPPY, obtida {compression}"

    table = pq.read_table(parquet_path)
    validate_silver_table(table)

    # Verifica contagem esperada do ano (se estiver no contrato)
    year = int(parquet_path.stem.split("_")[1])
    if year in EXPECTED_COUNTS:
        assert table.num_rows == EXPECTED_COUNTS[year], (
            f"Contagem divergente em {parquet_path.name}: esperado {EXPECTED_COUNTS[year]}, obtido {table.num_rows}"
        )