# Especificação Técnica e Regras de Negócio — Camada Gold

## 1. Identificação

- **Projeto:** Projeto Integrador — Group IV
- **Arquitetura:** Medallion
- **Camada:** Gold (`data/gold/multidimensional/gold_ANO.parquet`)
- **Sprint:** 03
- **Responsável:** PJ
- **Prioridade:** P0
- **Dependências:** S3-01, Camada Silver (`srag_ANO.parquet`) e Orquestrador (`pipeline.py`)
- **Status:** Documentado e alinhado ao contrato multidimensional, aguardando ratificação final da equipe.

---

## 2. Premissas Metodológicas e Governança de Dados

Para garantir rigor epidemiológico e evitar interpretações distorcidas nas visualizações (Streamlit), todas as agregações e consultas sobre a camada Gold obedecem às seguintes premissas obrigatórias:

1. **Unidade de Análise (Fichas vs. Indivíduos):** Os contadores representam **fichas de notificação individual** registradas no SIVEP-Gripe, e não necessariamente pessoas únicas (um mesmo indivíduo pode possuir múltiplas notificações ao longo do período ou em reinternações).
2. **Período Parcial de 2026:** Os registros referentes a `ano_fonte = 2026` representam um ano epidemiológico **em curso/parcial**, sujeitos a atrasos de digitação e revisões retrospectivas de desfecho (`evolucao`) e diagnóstico (`classificacao_final`).
3. **Referência Temporal Única (Regra Anti-Duplicidade):**
   - Cada arquivo `gold_ANO.parquet` armazena os mesmos registros consolidados sob duas perspectivas temporais na coluna `tipo_referencia`: `"Sintomas"` (baseada em `data_primeiros_sintomas`) e `"Notificação"` (baseada em `data_notificacao`).
   - **Regra crítica:** Toda consulta ou cálculo de indicador **deve filtrar exatamente uma referência** (`tipo_referencia == "Sintomas"` ou `tipo_referencia == "Notificação"`). Somar ambas duplicará todas as métricas.
4. **Agregação Pré-Calculada (`SUM` vs. `COUNT`):** Cada linha da Gold multidimensional representa um cubo pré-agregado. Os totais devem ser obtidos via soma das colunas de métricas (`df["total_registros"].sum()`), e nunca via contagem de linhas (`len(df)`).
5. **Tratamento de Desconhecidos (`"Ignorado"` vs. `null`) e Denominadores:**
   - Valores desconhecidos não são imputados e permanecem explicitados nas dimensões (`"Ignorado"` ou categorias explícitas de não informado) e nos denominadores das taxas.

---

## 3. Contrato da Tabela Multidimensional (`gold_ANO.parquet`)

### 3.1. Dimensões

| Coluna | Tipo | Descrição / Regra de Mapeamento |
|---|---|---|
| `data_referencia` | `date32` | Data de referência temporal (`data_primeiros_sintomas` ou `data_notificacao`). |
| `tipo_referencia` | `string` | Eixo temporal selecionado: `"Sintomas"` ou `"Notificação"`. |
| `uf_notificacao` | `string` | Sigla da UF de notificação (ou categoria explícita para desconhecidos). |
| `classificacao_final` | `string` | Diagnóstico etiológico oficial SIVEP-Gripe (explicitando desconhecidos). |
| `faixa_etaria` | `string` | Agrupamento etário padronizado derivado de `idade_anos` (explicitando idade ausente/inválida). |
| `sexo` | `string` | `"Masculino"`, `"Feminino"`, `"Ignorado"` ou desconhecido explicitado. |
| `ano_fonte` | `int16` | Ano de referência do lote original (`2019` a `2026`). |

### 3.2. Métricas Pré-Agregadas

| Coluna | Regra de Origem na Silver | Descrição |
|---|---|---|
| `total_registros` | $\text{COUNT}(*)$ no grupo | Quantidade total de fichas notificadas no recorte dimensional. |
| `total_hospitalizacoes` | $\text{COUNT}(\text{hospitalizacao} = \text{"Sim"})$ | Quantidade de fichas com internação hospitalar confirmada (`"Sim"`). |
| `total_uti` | $\text{COUNT}(\text{internacao\_uti} = \text{"Sim"})$ | Quantidade de fichas com internação em UTI confirmada (`"Sim"`). |
| `total_obitos` | $\text{COUNT}(\text{evolucao} = \text{"Óbito"})$ | Quantidade de óbitos por SRAG (**exclui** `"Óbito por outras causas"`). |

---

## 4. Fórmulas dos Indicadores Analíticos

Após aplicar o filtro obrigatório de `tipo_referencia` (e eventuais filtros de ano, UF ou etiologia), os indicadores são calculados como:

### 4.1. Contagens Absolutas
- **Total de Registros Filtrados ($N_{\text{total}}$):**
  $$N_{\text{total}} = \sum \text{total\_registros}$$
- **Hospitalizações (`Sim`):**
  $$N_{\text{hosp}} = \sum \text{total\_hospitalizacoes}$$
- **Internações em UTI (`Sim`):**
  $$N_{\text{uti}} = \sum \text{total\_uti}$$
- **Óbitos por SRAG (excluindo outras causas):**
  $$N_{\text{obitos}} = \sum \text{total\_obitos}$$

### 4.2. Proporção de Hospitalizações
$$\text{Proporção de Hospitalizações (\%)} = \left( \frac{\sum \text{total\_hospitalizacoes}}{\sum \text{total\_registros}} \right) \times 100$$
- **Denominador:** Total de registros filtrados ($\sum \text{total\_registros}$) na referência temporal ativa, explicitando que o universo inclui registros com status de hospitalização desconhecido (`"Ignorado"` ou `null`).

### 4.3. Distribuições (Etiológica, Etária e por UF)
Para cada categoria $c$ da dimensão analisada (`classificacao_final`, `faixa_etaria` ou `uf_notificacao`):
$$\text{Participação}_c\text{ (\%)} = \left( \frac{\sum_{i \in c} \text{total\_registros}_i}{\sum \text{total\_registros}} \right) \times 100$$
- Registros com dimensões nulas na Silver são agrupados em categorias explícitas de desconhecidos para preservar a transparência do denominador e garantir soma igual a $100\%$.

---

## 5. Exemplos Práticos de Cálculo

### 5.1. Exemplo Didático (Recorte Fictício de 10 Fichas — 2025 / RS)

Considere um recorte filtrado para `tipo_referencia == "Notificação"`, `ano_fonte == 2025` e `uf_notificacao == "RS"`, totalizando **$10$ fichas** (notificações, não pessoas únicas):

- **Hospitalizações (`Sim`):** `6` fichas (`1` `"Ignorado"` e `1` `null` explicitados como desconhecidos).
- **Proporção de Hospitalizações:** $\frac{6}{10} \times 100 = \mathbf{60,0\%}$ (Denominador: $N_{\text{total}} = 10$).
- **Internações em UTI (`Sim`):** `2` fichas.
- **Evolução Óbito (SRAG):** `2` fichas (excluindo `1` ficha classificada como `"Óbito por outras causas"`).
- **Distribuição Etiológica:** `COVID-19` (`40%`), `Influenza` (`20%`), `SRAG não especificada` (`20%`), `Outros vírus respiratórios` (`10%`) e `Desconhecido/Não informado` (`10%`).

### 5.2. Valores Reais de Referência (Base Consolidada 2019–2026)

Na execução real de validação da camada Gold multidimensional (referência: atualização de 05/12/2026, utilizando uma única `tipo_referencia` sem filtros adicionais), os indicadores consolidados apresentam os seguintes valores de referência:

| Indicador | Base Inicial (Snapshot S2) | Base Atualizada (05/12/2026) | Proporção sobre Total (Atualizada) |
|---|---:|---:|---:|
| **Total de Registros** (`total_registros`) | 4.694.883 | 4.703.866 | 100,00% |
| **Hospitalizações** (`total_hospitalizacoes`) | 4.461.948 | 4.470.308 | 95,03% |
| **Internações em UTI** (`total_uti`) | 1.325.980 | 1.328.344 | 28,24% |
| **Óbitos por SRAG** (`total_obitos`) | 937.415 | 937.823 | 19,94% |