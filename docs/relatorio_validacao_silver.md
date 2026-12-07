# Relatório de Validação Independente — Camada Silver

## 1. Identificação

- **Projeto:** Projeto Integrador — Group IV
- **Arquitetura:** Medallion
- **Camada:** Silver
- **Sprint:** 02
- **Responsável:** PJ
- **Contrato de referência:** `docs/silver.md` (versão 1.1)
- **Suíte de testes:** `tests/test_silver.py` (`pytest`)
- **Status:** Fase 1 (Validação Sintética e Integridade Bronze) concluída; Fase 2 (Saídas Reais pós-S2-04) pendente.

---

## 2. Escopo e Critérios Auditados

A suíte de validação independente foi desenvolvida em arquivo isolado (`tests/test_silver.py`), sem qualquer alteração no notebook principal de implementação (`notebooks/02_silver.ipynb`), auditando os seguintes requisitos do contrato:

1. **Esquema e Tipagem PyArrow:** Conferência das 14 colunas obrigatórias e seus respectivos tipos (`date32`, `string`, `int16`, `float64`), além da compressão `SNAPPY` nos arquivos Parquet.
2. **Domínios e Valores Permitidos:** Verificação dos mapeamentos oficiais do dicionário SIVEP-Gripe (`sexo`, `unidade_idade`, `classificacao_final`, `hospitalizacao`, `internacao_uti`, `evolucao` e `qualidade_idade`), garantindo a separação entre `"Ignorado"` e `null`.
3. **Política de Ausências:** Garantia de zero valores nulos nas colunas obrigatórias (`qualidade_idade`, `ano_fonte`, `arquivo_origem`) e preservação de nulos nativos nas demais sem imputação indevida.
4. **Regras de Idade e Qualidade Etária:** Validação do intervalo `[0, 150]`, limite analítico de `120` anos (`acima_limite_analitico` com `idade_anos = null`) e consistência entre `idade`, `idade_anos` e `qualidade_idade`.
5. **Consistência Temporal:** Verificação de datas válidas dentro do intervalo esperado (`2019-01-01` a `2026-12-31`).
6. **Contagens e Preservação da Bronze:** Integridade dos arquivos CSV originais em `data/bronze/` (sem alteração ou exclusão) e batimento de volume de registros por ano (`srag_ANO.parquet`).

---

## 3. Resultados da Execução

### 3.1. Fase 1 — Validação Assíncrona (Dados Sintéticos e Bronze)

Executada via `pytest tests/test_silver.py -v` sobre massa sintética de casos de borda e verificação direta do diretório `data/bronze/`:

| Caso de Teste | Objetivo | Status | Observações |
|---|---|---|---|
| `test_contract_with_synthetic_data` | Validar esquema PyArrow, domínios, datas e regras de borda de idade | ✅ PASSED | Todas as 14 colunas, tipos e categorias de `qualidade_idade` aprovados. |
| `test_bronze_files_intact` | Verificar existência e integridade dos CSVs originais em `data/bronze/` | ✅ PASSED | Arquivos brutos preservados e íntegros. |
| `test_metadata_hashes_match_bronze` | Conferir rastreabilidade em `metadata/silver_consolidado.json` | ⏭️ SKIPPED | Aguardando disponibilidade local dos metadados consolidados. |
| `test_real_silver_parquets` | Auditar arquivos anuais `srag_ANO.parquet` em `data/silver/` | ⏭️ SKIPPED | Aguardando conclusão da tarefa **S2-04**. |

---

### 3.2. Fase 2 — Validação sobre Saídas Reais (Pós-S2-04)

> *Preencher após a geração dos arquivos `.parquet` em `data/silver/` e reexecução do `pytest`.*

| Ano | Registros Esperados (`docs/silver.md`) | Registros Obtidos | Esquema / Tipos | Domínios / Nulos | Status |
|---|---:|---:|---|---|---|
| 2019 | 48.941 | *Pendente* | *Pendente* | *Pendente* | ⏳ |
| 2020 | 1.206.920 | *Pendente* | *Pendente* | *Pendente* | ⏳ |
| 2021 | 1.745.672 | *Pendente* | *Pendente* | *Pendente* | ⏳ |
| 2022 | 560.577 | *Pendente* | *Pendente* | *Pendente* | ⏳ |
| 2023 | 279.453 | *Pendente* | *Pendente* | *Pendente* | ⏳ |
| 2024 | 267.986 | *Pendente* | *Pendente* | *Pendente* | ⏳ |
| 2025 | 336.435 | *Pendente* | *Pendente* | *Pendente* | ⏳ |
| 2026 | 248.899 | *Pendente* | *Pendente* | *Pendente* | ⏳ |
| **Total** | **4.694.883** | ***Pendente*** | — | — | ⏳ |

---

## 4. Registro de Divergências (Trello)

Conforme critério de conclusão da Sprint 2, eventuais não conformidades detectadas durante a validação devem ser registradas no quadro Trello do projeto:

| ID / Card Trello | Camada / Arquivo | Descrição da Divergência | Severidade | Status |
|---|---|---|---|---|
| *N/A* | *Fase 1 (Sintética)* | *Nenhuma divergência encontrada na validação da suíte de testes.* | — | — |