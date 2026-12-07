# Relatório de Validação Independente — Pipeline SRAG (Silver & Gold)

## 1. Identificação

- **Projeto:** Projeto Integrador — Group IV
- **Arquitetura:** Medallion
- **Responsável:** PJ
- **Data da Execução:** 07/12/2026
- **Suítes Executadas:** `tests/test_silver.py` e `tests/test_gold.py`
- **Evidência de Log:** `docs/pytest_log.txt`

---

## 2. Resumo dos Resultados (`pytest -v`)

| Camada | Arquivo de Teste | Testes Aprovados (`PASSED`) | Testes Pendentes (`SKIPPED`) | Status |
|---|---|---:|---:|---|
| **Bronze / Silver** | `tests/test_silver.py` | 2 | 2 (Aguardando Parquets reais pós-S2-04) | ✅ Suíte Validada |
| **Gold (Multidimensional)** | `tests/test_gold.py` | 1 | 2 (Aguardando `gold_ANO.parquet` locais) | ✅ Suíte Validada |

### Detalhamento por Caso de Teste
- `test_contract_with_synthetic_data` (**PASSED**): Esquema PyArrow (14 colunas), domínios SIVEP-Gripe, regras de idade e datas aprovados.
- `test_bronze_files_intact` (**PASSED**): Arquivos CSV originais da camada Bronze preservados e íntegros.
- `test_gold_rules_against_doc_example` (**PASSED**): Fórmulas de hospitalização (`Sim`), UTI (`Sim`), óbitos por SRAG (excluindo `"Óbito por outras causas"`), explicitamento de desconhecidos e faixas etárias aprovados.
- `test_metadata_hashes_match_bronze` / `test_real_silver_parquets` / `test_real_gold_*` (**SKIPPED**): Aguardando geração dos arquivos `.parquet` locais pelo pipeline.

---

## 3. Divergências Registradas no Trello

- *Nenhuma divergência detectada nas validações de contrato, regras de negócio e integridade da Bronze.*