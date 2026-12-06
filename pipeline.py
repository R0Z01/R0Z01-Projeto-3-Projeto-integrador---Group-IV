"""
Orquestrador do pipeline incremental SRAG.

Coordena a execução das camadas Bronze, Silver e Gold,
a validação e a publicação de novas versões dos dados.
"""

import os
import sys
import json
import subprocess
from tempfile import TemporaryDirectory
import shutil
import hashlib
import re
from contextlib import contextmanager
from uuid import uuid4
from datetime import datetime, timezone
from tempfile import NamedTemporaryFile

import pyarrow.parquet as pq

from pathlib import Path


# Diretórios do projeto

ROOT = Path(__file__).resolve().parent

DATA = ROOT / "data"
METADATA = ROOT / "metadata"
NOTEBOOKS = ROOT / "notebooks"


# Diretórios operacionais

PIPELINE_DIR = DATA / ".pipeline"

WORKSPACES = PIPELINE_DIR / "workspaces"
VERSIONS = PIPELINE_DIR / "versions"

MANIFESTO = PIPELINE_DIR / "active.json"
LOCK = PIPELINE_DIR / "pipeline.lock"


# Configuração das camadas

ANOS_DISPONIVEIS = list(range(2019, 2027))

CAMADAS = {
    "bronze": NOTEBOOKS / "01_bronze.ipynb",
    "silver": NOTEBOOKS / "02_silver.ipynb",
    "gold": NOTEBOOKS / "03_gold.ipynb"
}


def inicializar_ambiente():

    for diretorio in [DATA, METADATA, NOTEBOOKS]:

        if not diretorio.is_dir():

            raise FileNotFoundError(
                f"Diretório não encontrado: {diretorio}"
            )

    for camada, notebook in CAMADAS.items():

        if not notebook.is_file():

            raise FileNotFoundError(
                f"Notebook não encontrado: {notebook}"
            )

    for diretorio in [
        PIPELINE_DIR,
        WORKSPACES,
        VERSIONS
    ]:

        diretorio.mkdir(
            parents=True,
            exist_ok=True
        )


CODIGO_EXECUTOR = """
import json
import sys

from pathlib import Path
from IPython.display import display

caminho = Path(sys.argv[1])

notebook = json.loads(
    caminho.read_text(encoding="utf-8")
)

contexto = {
    "__name__": "__main__",
    "display": display
}

celulas = [
    celula
    for celula in notebook["cells"]
    if celula["cell_type"] == "code"
]

for numero, celula in enumerate(celulas, start=1):

    print(
        f"{caminho.name} | "
        f"Célula {numero}/{len(celulas)}",
        flush=True
    )

    codigo = compile(
        "".join(celula["source"]),
        f"{caminho.name} - célula {numero}",
        "exec"
    )

    exec(codigo, contexto)

print(f"Notebook concluído: {caminho.name}", flush=True)
"""


def executar_notebook(
    notebook,
    workspace,
    anos,
    autorizar_download=False,
    plano=None
):

    notebook = Path(notebook).resolve()
    workspace = Path(workspace).resolve()

    anos = list(anos)

    if not notebook.is_file():

        raise FileNotFoundError(notebook)

    if not workspace.is_dir():

        raise FileNotFoundError(workspace)

    if not workspace.is_relative_to(WORKSPACES.resolve()):

        raise ValueError(
            "O processamento exige um workspace operacional."
        )

    if (
        not anos
        or len(anos) != len(set(anos))
        or not all(
            ano in ANOS_DISPONIVEIS
            for ano in anos
        )
    ):

        raise ValueError(
            f"Seleção inválida de anos: {anos}"
        )

    # Configuração do ambiente do subprocesso

    ambiente = os.environ.copy()

    ambiente.update({
        "SRAG_MODO": "incremental",
        "SRAG_WORKSPACE": str(workspace),
        "SRAG_ANOS": ",".join(
            str(ano) for ano in sorted(anos)
        ),
        "SRAG_AUTORIZAR_DOWNLOAD": (
            "true" if autorizar_download else "false"
        )
    })

    # Impedir a reutilização de um plano herdado

    ambiente.pop("SRAG_PLANO", None)

    # Transmissão do planejamento

    if plano is not None:

        caminho_plano = Path(plano).resolve()

        if not caminho_plano.is_file():

            raise FileNotFoundError(caminho_plano)

        if not caminho_plano.is_relative_to(workspace):

            raise ValueError(
                "O plano deve pertencer ao workspace."
            )

        ambiente["SRAG_PLANO"] = str(caminho_plano)

    # Execução do notebook em processo independente

    subprocess.run(
        [
            sys.executable,
            "-u",
            "-c",
            CODIGO_EXECUTOR,
            str(notebook)
        ],
        cwd=ROOT,
        env=ambiente,
        check=True
    )
def planejar_atualizacao(base_publicada=ROOT):

    inicializar_ambiente()

    base_publicada = Path(base_publicada).resolve()

    if not (base_publicada / "metadata").is_dir():

        raise FileNotFoundError(
            "Metadados da versão publicada não encontrados."
        )

    if not (base_publicada / "data" / "bronze").is_dir():

        raise FileNotFoundError(
            "Dados Bronze da versão publicada não encontrados."
        )

    # Carregar o notebook original da Bronze

    notebook = json.loads(
        CAMADAS["bronze"].read_text(encoding="utf-8")
    )

    celulas = [
        celula
        for celula in notebook["cells"]
        if celula["cell_type"] == "code"
    ]

    # Utilizar somente as seções anteriores ao download

    celulas_deteccao = celulas[:5]

    codigo_deteccao = "".join(
        celulas_deteccao[-1]["source"]
    )

    if "def detectar_atualizacoes(" not in codigo_deteccao:

        raise RuntimeError(
            "A estrutura do notebook Bronze foi modificada."
        )

    with TemporaryDirectory(dir=WORKSPACES) as diretorio:

        workspace = Path(diretorio).resolve()

        # Célula adicional para gerar o plano de atualização

        codigo_planejamento = f"""
base_publicada = Path({str(base_publicada)!r})

resultado_deteccao = detectar_atualizacoes(
    fontes,
    inventario,
    base_publicada
)

display(resultado_deteccao)

plano = {{
    "fontes": fontes,
    "inventario": inventario,
    "resultados": json.loads(
        resultado_deteccao.to_json(
            orient="records",
            force_ascii=False
        )
    )
}}

(WORKSPACE / "plano.json").write_text(
    json.dumps(
        plano,
        ensure_ascii=False,
        indent=2
    ),
    encoding="utf-8"
)
"""

        celula_planejamento = {
            "cell_type": "code",
            "source": codigo_planejamento.splitlines(
                keepends=True
            ),
            "metadata": {},
            "outputs": [],
            "execution_count": None
        }

        # Notebook temporário dedicado à detecção

        notebook["cells"] = (
            celulas_deteccao + [celula_planejamento]
        )

        caminho_deteccao = (
            workspace / "detectar_atualizacoes.ipynb"
        )

        caminho_deteccao.write_text(
            json.dumps(
                notebook,
                ensure_ascii=False
            ),
            encoding="utf-8"
        )

        executar_notebook(
            notebook=caminho_deteccao,
            workspace=workspace,
            anos=ANOS_DISPONIVEIS,
            autorizar_download=False
        )

        plano = json.loads(
            (workspace / "plano.json")
            .read_text(encoding="utf-8")
        )

    # Validar o resultado da detecção

    resultados = plano["resultados"]

    anos_detectados = sorted(
        item["ano"]
        for item in resultados
    )

    if anos_detectados != ANOS_DISPONIVEIS:

        raise RuntimeError(
            "O planejamento não contempla todos os anos."
        )

    situacoes_validas = {
        "preservar",
        "atualizar",
        "recoletar",
        "indeterminado"
    }

    for item in resultados:

        if item["situacao"] not in situacoes_validas:

            raise RuntimeError(
                f"Situação desconhecida: {item}"
            )

    # Classificar os anos conforme a ação necessária

    plano["anos_atualizar"] = sorted(
        item["ano"]
        for item in resultados
        if item["situacao"] in {
            "atualizar",
            "recoletar"
        }
    )

    plano["anos_preservados"] = sorted(
        item["ano"]
        for item in resultados
        if item["situacao"] == "preservar"
    )

    plano["anos_indeterminados"] = sorted(
        item["ano"]
        for item in resultados
        if item["situacao"] == "indeterminado"
    )

    plano["bloqueado"] = bool(
        plano["anos_indeterminados"]
    )

    return plano

def processar_camadas(plano, workspace):

    workspace = Path(workspace).resolve()

    if plano["bloqueado"]:
        raise RuntimeError(
            "Atualização bloqueada pelo planejamento."
        )

    anos = plano["anos_atualizar"]

    if not anos:
        print("Nenhuma atualização necessária.")
        return False

    if not workspace.is_dir():
        raise FileNotFoundError(workspace)

    if not workspace.is_relative_to(WORKSPACES.resolve()):
        raise ValueError("Workspace inválido.")

    if workspace == WORKSPACES.resolve():
        raise ValueError("Utilize um workspace individual.")

    if any(workspace.iterdir()):
        raise RuntimeError("O workspace deve estar vazio.")

    # Persistir o planejamento

    caminho_plano = workspace / "plano.json"

    caminho_plano.write_text(
        json.dumps(
            plano,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    # Executar as camadas sequencialmente

    for camada, notebook in CAMADAS.items():

        print("\n" + "=" * 60)
        print(f"INICIANDO {camada.upper()}")
        print(f"Anos selecionados: {anos}")
        print("=" * 60)

        executar_notebook(
            notebook=notebook,
            workspace=workspace,
            anos=anos,
            autorizar_download=(camada == "bronze"),
            plano=(
                caminho_plano
                if camada == "bronze"
                else None
            )
        )

        print(f"[OK] {camada.upper()} concluída.")

    print("\nPROCESSAMENTO INCREMENTAL CONCLUÍDO")

    return True

def ler_json(caminho):

    with Path(caminho).open(
        "r",
        encoding="utf-8"
    ) as arquivo:

        return json.load(arquivo)

def arquivos_anuais(base, ano):

    base = Path(base).resolve()

    metadados = [
        Path("metadata") / f"bronze_{ano}.json",
        Path("metadata") / f"qualidade_{ano}.json",
        Path("metadata") / f"silver_{ano}.json",
        Path("metadata") / f"gold_{ano}.json"
    ]

    relatorios = [
        ler_json(base / caminho)
        for caminho in metadados
    ]

    for caminho, relatorio in zip(metadados, relatorios):

        if relatorio["ano"] != ano:

            raise RuntimeError(
                f"Ano incompatível: {caminho}"
            )

    bronze, qualidade, silver, gold = relatorios

    nome_csv = bronze["arquivo"]

    if (
        Path(nome_csv).name != nome_csv
        or not nome_csv.startswith(
            f"INFLUD{ano % 100:02d}-"
        )
        or not nome_csv.endswith(".csv")
    ):

        raise RuntimeError(
            f"Nome de CSV inválido: {nome_csv}"
        )

    if qualidade["arquivo"] != nome_csv:

        raise RuntimeError(
            f"{ano}: relatório Bronze incompatível."
        )

    if silver["arquivo_bronze"] != nome_csv:

        raise RuntimeError(
            f"{ano}: origem Silver incompatível."
        )

    if silver["arquivo_silver"] != f"srag_{ano}.parquet":

        raise RuntimeError(
            f"{ano}: arquivo Silver incompatível."
        )

    if gold["arquivo_silver"] != silver["arquivo_silver"]:

        raise RuntimeError(
            f"{ano}: origem Gold incompatível."
        )

    if gold["arquivo_gold"] != f"gold_{ano}.parquet":

        raise RuntimeError(
            f"{ano}: arquivo Gold incompatível."
        )

    arquivos = [

        Path("data/bronze") / nome_csv,

        Path("data/silver") / f"srag_{ano}.parquet",

        Path("data/gold/multidimensional") / f"gold_{ano}.parquet",

        *metadados

    ]

    for caminho in arquivos:

        if not (base / caminho).is_file():

            raise FileNotFoundError(
                base / caminho
            )

    return arquivos


def completar_workspace(
    plano,
    workspace,
    base_publicada=ROOT
):

    workspace = Path(workspace).resolve()
    base_publicada = Path(base_publicada).resolve()

    if plano["bloqueado"]:

        raise RuntimeError(
            "Planejamento bloqueado."
        )

    if not workspace.is_dir():

        raise FileNotFoundError(workspace)

    if (
        workspace == WORKSPACES.resolve()
        or not workspace.is_relative_to(
            WORKSPACES.resolve()
        )
    ):

        raise ValueError("Workspace inválido.")

    if workspace == base_publicada:

        raise ValueError(
            "Workspace e base publicada devem ser distintos."
        )

    atualizados = plano["anos_atualizar"]
    preservados = plano["anos_preservados"]

    if sorted(atualizados + preservados) != ANOS_DISPONIVEIS:

        raise RuntimeError(
            "O planejamento não contempla corretamente "
            "todos os anos."
        )

    # Validar os arquivos atualizados

    for ano in atualizados:

        arquivos_anuais(workspace, ano)

        print(f"[OK] {ano}: atualização disponível")

    # Planejar a cópia dos arquivos preservados

    arquivos_copiar = []

    for ano in preservados:

        for relativo in arquivos_anuais(
            base_publicada,
            ano
        ):

            origem = base_publicada / relativo
            destino = workspace / relativo

            if destino.exists():

                raise FileExistsError(destino)

            arquivos_copiar.append(
                (origem, destino)
            )

    # Verificar o espaço necessário

    total_bytes = sum(
        origem.stat().st_size
        for origem, destino in arquivos_copiar
    )

    reserva_disco = 30 * 1024**3

    if (
        shutil.disk_usage(workspace).free
        - total_bytes
        < reserva_disco
    ):

        raise RuntimeError(
            "Espaço insuficiente para montar a versão."
        )

    print(
        f"\nVolume a copiar: "
        f"{total_bytes / 1024**3:.2f} GiB"
    )

    # Copiar somente os arquivos preservados

    for origem, destino in arquivos_copiar:

        destino.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        shutil.copy2(origem, destino)

        if origem.stat().st_size != destino.stat().st_size:

            raise RuntimeError(
                f"Falha na cópia: {destino}"
            )

    # Confirmar a presença de todos os anos

    for ano in ANOS_DISPONIVEIS:

        arquivos_anuais(workspace, ano)

        print(f"[OK] {ano}: versão completa")

    print("\nWORKSPACE COMPLETO")

    return workspace

def consolidar_metadados(plano, workspace, base_publicada=ROOT):

    from collections import Counter
    from datetime import datetime, timezone

    workspace = Path(workspace).resolve()
    base_publicada = Path(base_publicada).resolve()

    atualizados = plano["anos_atualizar"]
    preservados = plano["anos_preservados"]

    if plano["bloqueado"]:
        raise RuntimeError("Planejamento bloqueado.")

    if sorted(atualizados + preservados) != ANOS_DISPONIVEIS:
        raise RuntimeError("Seleção de anos inconsistente.")

    if (
        workspace == WORKSPACES.resolve()
        or not workspace.is_relative_to(WORKSPACES.resolve())
        or workspace == base_publicada
    ):
        raise ValueError("Workspace inválido.")

    metadata = workspace / "metadata"
    metadata_anterior = base_publicada / "metadata"

    agora = datetime.now(timezone.utc).isoformat()

    def exigir(condicao, mensagem):

        if not condicao:
            raise RuntimeError(mensagem)

    # ==========================================
    # 1. CARREGAMENTO DOS METADADOS ANUAIS
    # ==========================================

    bronze = {}
    qualidade = {}
    silver = {}
    gold = {}

    for ano in ANOS_DISPONIVEIS:

        bronze[ano] = ler_json(
            metadata / f"bronze_{ano}.json"
        )

        qualidade[ano] = ler_json(
            metadata / f"qualidade_{ano}.json"
        )

        silver[ano] = ler_json(
            metadata / f"silver_{ano}.json"
        )

        gold[ano] = ler_json(
            metadata / f"gold_{ano}.json"
        )

        registros = qualidade[ano]["total_registros"]
        gerais = silver[ano]["metricas_gerais"]

        exigir(
            registros
            == gerais["registros_entrada"]
            == gerais["registros_saida"]
            == gold[ano]["registros_entrada"],
            f"{ano}: contagens incompatíveis entre camadas."
        )

        exigir(
            gerais["registros_descartados"] == 0,
            f"{ano}: registros descartados."
        )

        exigir(
            bronze[ano]["sha256"]
            == silver[ano]["sha256_bronze"],
            f"{ano}: rastreabilidade Bronze-Silver inválida."
        )

        exigir(
            silver[ano]["sha256_silver"]
            == gold[ano]["sha256_silver"],
            f"{ano}: rastreabilidade Silver-Gold inválida."
        )

        exigir(
            silver[ano]["status"]
            == gold[ano]["status"]
            == "validado_tecnicamente",
            f"{ano}: processamento não validado."
        )

    total_registros = sum(
        item["total_registros"]
        for item in qualidade.values()
    )

    total_bronze_bytes = sum(
        item["tamanho_bytes"]
        for item in bronze.values()
    )

    total_silver_bytes = sum(
        item["tamanho_bytes"]
        for item in silver.values()
    )

    total_gold_bytes = sum(
        item["tamanho_bytes"]
        for item in gold.values()
    )

    # ==========================================
    # 2. PERFILAMENTO SILVER
    # ==========================================

    perfil_anterior = ler_json(
        metadata_anterior / "perfil_silver.json"
    )

    perfil_parcial = ler_json(
        metadata / "perfil_silver.json"
    )

    exigir(
        perfil_anterior["colunas_analisadas"]
        == perfil_parcial["colunas_analisadas"],
        "Contratos de perfilamento incompatíveis."
    )

    perfil = dict(perfil_parcial)

    campos_perfil = [
        "perfil_categorico",
        "perfil_datas",
        "perfil_idades",
        "consistencia_cronologica",
        "anomalias_idade"
    ]

    for campo in campos_perfil:

        perfil[campo] = [
            item
            for item in perfil_anterior[campo]
            if item["ano"] in preservados
        ] + [
            item
            for item in perfil_parcial[campo]
            if item["ano"] in atualizados
        ]

    perfil.update({
        "gerado_em_utc": agora,
        "anos_analisados": ANOS_DISPONIVEIS,
        "total_registros": total_registros,
        "arquivos_origem": {
            str(ano): bronze[ano]["arquivo"]
            for ano in ANOS_DISPONIVEIS
        }
    })

    contagens_perfil = {
        item["ano"]: item["registros"]
        for item in perfil["perfil_datas"]
        if item["coluna"] == "DT_NOTIFIC"
    }

    exigir(
        contagens_perfil == {
            ano: qualidade[ano]["total_registros"]
            for ano in ANOS_DISPONIVEIS
        },
        "Perfilamento incompatível com a Bronze."
    )

    # ==========================================
    # 3. CONSOLIDADO SILVER
    # ==========================================

    silver_anterior = ler_json(
        metadata_anterior / "silver_consolidado.json"
    )

    silver_parcial = ler_json(
        metadata / "silver_consolidado.json"
    )

    exigir(
        silver_anterior["esquema"]
        == silver_parcial["esquema"],
        "Esquemas Silver incompatíveis."
    )

    gerais = Counter()
    idades = Counter()

    colunas = {
        coluna: Counter()
        for coluna in silver_parcial["metricas_colunas"]
    }

    for relatorio in silver.values():

        gerais.update(relatorio["metricas_gerais"])
        idades.update(relatorio["qualidade_idade"])

        for coluna, metricas in relatorio["metricas_colunas"].items():

            colunas[coluna].update(metricas)

    exigir(
        gerais["registros_saida"] == total_registros,
        "Contagem consolidada Silver inválida."
    )

    exigir(
        sum(idades.values()) == total_registros,
        "Qualidade das idades inconsistente."
    )

    for coluna, metricas in colunas.items():

        exigir(
            metricas["validos"]
            + metricas["ausentes"]
            + metricas["invalidos"]
            == total_registros,
            f"Contagem inconsistente: {coluna}"
        )

    validacoes = [
        item
        for item in silver_anterior["validacoes"]
        if item["ano"] in preservados
    ] + [
        item
        for item in silver_parcial["validacoes"]
        if item["ano"] in atualizados
    ]

    exigir(
        sorted(item["ano"] for item in validacoes)
        == ANOS_DISPONIVEIS,
        "Validações anuais incompletas."
    )

    exigir(
        all(
            item["status"] == "aprovado"
            and item["registros"]
            == qualidade[item["ano"]]["total_registros"]
            for item in validacoes
        ),
        "Validações Silver inconsistentes."
    )

    silver_global = dict(silver_parcial)

    silver_global.update({
        "gerado_em_utc": agora,
        "anos_processados": ANOS_DISPONIVEIS,
        "total_arquivos": len(ANOS_DISPONIVEIS),
        "total_row_groups": sum(
            item["row_groups"]
            for item in silver.values()
        ),
        "metricas_gerais": dict(gerais),
        "metricas_colunas": {
            coluna: dict(metricas)
            for coluna, metricas in colunas.items()
        },
        "qualidade_idade": dict(idades),
        "armazenamento": {
            "bronze_bytes": total_bronze_bytes,
            "silver_bytes": total_silver_bytes,
            "reducao_percentual": round(
                (1 - total_silver_bytes / total_bronze_bytes) * 100,
                4
            )
        },
        "duracao_processamento_segundos": round(
            sum(
                item["duracao_segundos"]
                for item in silver.values()
            ),
            2
        ),
        "validacoes": validacoes,
        "arquivos": list(silver.values())
    })

    # ==========================================
    # 4. CONSOLIDADO GOLD
    # ==========================================

    gold_parcial = ler_json(
        metadata / "gold_consolidado.json"
    )

    referencias = ["Sintomas", "Notificação"]

    metricas_gold = {}

    for referencia in referencias:

        acumulador = Counter()

        for ano, relatorio in gold.items():

            metricas = relatorio[
                "metricas_por_referencia"
            ][referencia]

            exigir(
                metricas["total_registros"]
                == qualidade[ano]["total_registros"],
                f"{ano}: métricas Gold incompatíveis."
            )

            acumulador.update(metricas)

        metricas_gold[referencia] = dict(acumulador)

    exigir(
        metricas_gold["Sintomas"]
        == metricas_gold["Notificação"],
        "Referências temporais inconsistentes."
    )

    exigir(
        metricas_gold["Sintomas"]["total_registros"]
        == total_registros,
        "Contagem consolidada Gold inválida."
    )

    total_linhas_gold = sum(
        item["linhas_gold"]
        for item in gold.values()
    )

    gold_global = dict(gold_parcial)

    gold_global.update({
        "gerado_em_utc": agora,
        "escopo": "completo",
        "anos_processados": ANOS_DISPONIVEIS,
        "total_arquivos": len(ANOS_DISPONIVEIS),
        "total_registros_silver": total_registros,
        "total_linhas_gold": total_linhas_gold,
        "armazenamento": {
            "silver_bytes": total_silver_bytes,
            "gold_bytes": total_gold_bytes,
            "reducao_percentual": round(
                (1 - total_gold_bytes / total_silver_bytes) * 100,
                4
            ),
            "reducao_linhas_percentual": round(
                (1 - total_linhas_gold / (2 * total_registros)) * 100,
                4
            )
        },
        "desempenho": {
            "tempo_acumulado_geracao_s": round(
                sum(
                    item["duracao_total_segundos"]
                    for item in gold.values()
                ),
                4
            ),
            "benchmark_consultas": None,
            "memoria_dataframe_mib": None,
            "tempo_mediano_carregamento_s": None,
            "benchmark_executado": False
        },
        "metricas_por_referencia": metricas_gold,
        "arquivos_anuais": {
            str(ano): relatorio
            for ano, relatorio in gold.items()
        }
    })

    # ==========================================
    # 5. GRAVAÇÃO DOS RELATÓRIOS
    # ==========================================

    relatorios = {
        "perfil_silver.json": perfil,
        "silver_consolidado.json": silver_global,
        "gold_consolidado.json": gold_global
    }

    for nome, relatorio in relatorios.items():

        destino = metadata / nome
        temporario = metadata / f"{nome}.tmp"

        temporario.write_text(
            json.dumps(
                relatorio,
                ensure_ascii=False,
                indent=4,
                allow_nan=False
            ),
            encoding="utf-8"
        )

        temporario.replace(destino)

        print(f"[OK] {nome}")

    print("\nCONSOLIDAÇÃO GLOBAL CONCLUÍDA")
    print(f"Anos: {ANOS_DISPONIVEIS}")
    print(f"Registros: {total_registros:,}")
    print(f"Linhas Gold: {total_linhas_gold:,}")

    return relatorios

def calcular_sha256(caminho):

    sha = hashlib.sha256()

    with Path(caminho).open("rb") as arquivo:

        for bloco in iter(
            lambda: arquivo.read(1024**2),
            b""
        ):

            sha.update(bloco)

    return sha.hexdigest()


def validar_versao(base):

    base = Path(base).resolve()
    metadata = base / "metadata"

    total_registros = 0
    total_linhas_gold = 0

    for ano in ANOS_DISPONIVEIS:

        arquivos = arquivos_anuais(base, ano)

        bronze = ler_json(
            metadata / f"bronze_{ano}.json"
        )

        qualidade = ler_json(
            metadata / f"qualidade_{ano}.json"
        )

        silver = ler_json(
            metadata / f"silver_{ano}.json"
        )

        gold = ler_json(
            metadata / f"gold_{ano}.json"
        )

        verificacoes = [

            (
                base / arquivos[0],
                bronze["sha256"],
                bronze["tamanho_bytes"]
            ),

            (
                base / arquivos[1],
                silver["sha256_silver"],
                silver["tamanho_bytes"]
            ),

            (
                base / arquivos[2],
                gold["sha256_gold"],
                gold["tamanho_bytes"]
            )
        ]

        for caminho, sha_esperado, tamanho in verificacoes:

            if caminho.stat().st_size != tamanho:

                raise RuntimeError(
                    f"Tamanho divergente: {caminho}"
                )

            if calcular_sha256(caminho) != sha_esperado:

                raise RuntimeError(
                    f"SHA-256 divergente: {caminho}"
                )

        # Rastreabilidade entre camadas

        if bronze["sha256"] != silver["sha256_bronze"]:

            raise RuntimeError(
                f"{ano}: origem Silver incompatível."
            )

        if silver["sha256_silver"] != gold["sha256_silver"]:

            raise RuntimeError(
                f"{ano}: origem Gold incompatível."
            )

        # Contagens físicas dos Parquets

        registros = qualidade["total_registros"]

        parquet_silver = pq.read_metadata(
            base / arquivos[1]
        )

        parquet_gold = pq.read_metadata(
            base / arquivos[2]
        )

        if parquet_silver.num_rows != registros:

            raise RuntimeError(
                f"{ano}: contagem Silver divergente."
            )

        if parquet_gold.num_rows != gold["linhas_gold"]:

            raise RuntimeError(
                f"{ano}: contagem Gold divergente."
            )

        total_registros += registros
        total_linhas_gold += parquet_gold.num_rows

        print(f"[OK] {ano}: integridade física confirmada")

    # Validação dos relatórios globais

    perfil = ler_json(
        metadata / "perfil_silver.json"
    )

    silver = ler_json(
        metadata / "silver_consolidado.json"
    )

    gold = ler_json(
        metadata / "gold_consolidado.json"
    )

    if not (
        perfil["anos_analisados"]
        == silver["anos_processados"]
        == gold["anos_processados"]
        == ANOS_DISPONIVEIS
    ):

        raise RuntimeError(
            "Relatórios globais incompletos."
        )

    if not (
        perfil["total_registros"]
        == silver["metricas_gerais"]["registros_saida"]
        == gold["total_registros_silver"]
        == total_registros
    ):

        raise RuntimeError(
            "Contagem global inconsistente."
        )

    if gold["total_linhas_gold"] != total_linhas_gold:

        raise RuntimeError(
            "Contagem global Gold inconsistente."
        )

    if base != ROOT and gold.get("escopo") != "completo":

        raise RuntimeError(
            "A nova versão possui consolidação parcial."
        )

    print("\nVALIDAÇÃO FÍSICA CONCLUÍDA")

    return {
        "total_registros": total_registros,
        "total_linhas_gold": total_linhas_gold,
        "anos": ANOS_DISPONIVEIS.copy()
    }

def obter_versao_ativa():

    if not MANIFESTO.exists():

        return ROOT

    manifesto = ler_json(MANIFESTO)

    versao = manifesto["versao"]

    if not re.fullmatch(r"v[0-9a-f]{12}", versao):

        raise RuntimeError(
            "Identificador de versão inválido."
        )

    caminho = VERSIONS / versao

    if not caminho.is_dir():

        raise FileNotFoundError(
            f"Versão ativa não encontrada: {caminho}"
        )

    return caminho

def gravar_manifesto(conteudo):

    temporario = None

    try:

        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=MANIFESTO.parent,
            prefix="active-",
            suffix=".tmp",
            delete=False
        ) as arquivo:

            temporario = Path(arquivo.name)

            json.dump(
                conteudo,
                arquivo,
                ensure_ascii=False,
                indent=4
            )

            arquivo.flush()
            os.fsync(arquivo.fileno())

        os.replace(temporario, MANIFESTO)

    finally:

        if temporario is not None:

            temporario.unlink(missing_ok=True)

def publicar_versao(workspace):

    workspace = Path(workspace).resolve()

    if (
        workspace == WORKSPACES.resolve()
        or not workspace.is_relative_to(
            WORKSPACES.resolve()
        )
    ):

        raise ValueError("Workspace inválido.")

    anterior = obter_versao_ativa()

    # Validar antes de publicar

    resultado = validar_versao(workspace)

    # Identificador único da versão

    versao = f"v{uuid4().hex[:12]}"

    destino = VERSIONS / versao

    if destino.exists():

        raise FileExistsError(destino)

    manifesto = {
        "schema_versao": 1,
        "versao": versao,
        "versao_anterior": (
            "original"
            if anterior == ROOT
            else anterior.name
        ),
        "publicado_em_utc": (
            datetime.now(timezone.utc).isoformat()
        ),
        **resultado
    }

    # Mover o workspace validado

    workspace.rename(destino)

    # Ativar a nova versão

    gravar_manifesto(manifesto)

    print(f"\nVersão publicada: {versao}")
    print(f"Versão anterior: {manifesto['versao_anterior']}")
    print(f"Diretório ativo: {destino}")

    return manifesto

@contextmanager
def bloquear_atualizacao():

    inicializar_ambiente()

    try:

        descritor = os.open(
            LOCK,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY
        )

    except FileExistsError as erro:

        raise RuntimeError(
            "Já existe uma atualização em andamento."
        ) from erro

    try:

        with os.fdopen(
            descritor,
            "w",
            encoding="utf-8"
        ) as arquivo:

            json.dump({
                "pid": os.getpid(),
                "inicio_utc": datetime.now(
                    timezone.utc
                ).isoformat()
            }, arquivo)

        yield

    finally:

        LOCK.unlink(missing_ok=True)
def atualizar_pipeline():

    inicializar_ambiente()

    with bloquear_atualizacao():

        # 1. Identificar a versão atualmente publicada

        base_publicada = obter_versao_ativa()

        print("\nBASE ATUAL")
        print(base_publicada)

        # 2. Detectar atualizações

        plano = planejar_atualizacao(
            base_publicada
        )

        if plano["bloqueado"]:

            raise RuntimeError(
                "Atualização bloqueada. "
                f"Anos indeterminados: "
                f"{plano['anos_indeterminados']}"
            )

        anos = plano["anos_atualizar"]

        if not anos:

            print("A base já está atualizada.")

            return {
                "status": "sem_atualizacoes",
                "anos_atualizados": [],
                "base_ativa": str(base_publicada)
            }

        print(f"Anos para atualizar: {anos}")

        # 3. Criar ambiente isolado

        with TemporaryDirectory(
            dir=WORKSPACES
        ) as diretorio:

            workspace = Path(diretorio).resolve()

            # 4. Executar Bronze, Silver e Gold

            processar_camadas(
                plano,
                workspace
            )

            # 5. Incorporar os anos preservados

            completar_workspace(
                plano,
                workspace,
                base_publicada
            )

            # 6. Reconstruir os relatórios globais

            consolidar_metadados(
                plano,
                workspace,
                base_publicada
            )

            # 7. Validar e publicar

            manifesto = publicar_versao(
                workspace
            )

        # 8. Retornar o resultado

        return {
            "status": "atualizado",
            "anos_atualizados": anos,
            "anos_preservados": plano["anos_preservados"],
            "base_ativa": str(obter_versao_ativa()),
            "manifesto": manifesto
        }

if __name__ == "__main__":

    inicializar_ambiente()

    print("Ambiente do pipeline inicializado.")

    print(f"Raiz: {ROOT}")
    print(f"Python: {sys.executable}")
    print(f"Workspaces: {WORKSPACES}")
    print(f"Versões: {VERSIONS}")

    for camada, notebook in CAMADAS.items():

        print(f"[OK] {camada.upper()}: {notebook.name}")
