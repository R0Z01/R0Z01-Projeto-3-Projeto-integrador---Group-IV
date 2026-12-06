# TODO — Encerramento do Projeto Integrador — Group IV

**Referência:** implementação incorporada à `main` no PR #3 (`f59afce`).

O desenvolvimento do pipeline está encerrado para o escopo acadêmico. As atividades restantes devem priorizar integração, validação e entrega. Janela de trabalho disponível: 05 e 06/12/2026. Não ampliar o escopo antes da entrega.

## P0 — Integração e validação final

- [ ] Integrar o dashboard Streamlit com `obter_versao_ativa()` e `atualizar_pipeline()` (PJ).
  - Resolver a base ativa uma única vez por execução da interface e utilizar o caminho como parte da chave de cache.
  - Tratar os estados `atualizado`, `sem_atualizacoes` e as exceções de atualização.
  - Selecionar somente uma referência temporal antes de calcular os indicadores.
- [ ] Validar o dashboard integrado (JR + PJ).
  - Conferir os indicadores sem filtros utilizando a mesma versão da base.
  - Testar os filtros, gráficos, botão de atualização, cache e tratamento de falhas.
  - Revisar o contrato Silver 1.1, domínios e amostras de transformações com PJ; registrar divergências relevantes.
- [ ] Conferir instalação e reprodução na máquina de PJ, especialmente em Windows, se aplicável (JR + PJ).
  - Validar dependências, ambiente virtual e geração inicial da base quando necessária.
  - Verificar a compatibilidade dos caminhos e a execução com saídas existentes.
- [ ] Incorporar a integração final à `main` após a revisão da dupla (JR + PJ).

## P1 — Documentação e apresentação

- [x] Implementar atualização incremental e publicação coordenada das camadas.
- [x] Validar o pipeline com as fontes oficiais.
- [x] Incorporar o orquestrador à `main` pelo PR #3.
- [ ] Revisar e versionar README, documentação técnica e este TODO (JR).
- [ ] Revisar saídas versionadas dos notebooks: evitar registros individuais de saúde e informações locais desnecessárias; confirmar a exclusão de dados operacionais pelo Git (JR).
- [ ] Preparar e revisar a apresentação com arquitetura, metodologia e resultados reais (JR + PJ).
- [ ] Conferir a versão final do projeto e os materiais de entrega (JR + PJ).

## Evidências concluídas

| Item | Resultado |
|---|---|
| Geração das camadas Bronze, Silver e Gold | Validada no ambiente de desenvolvimento |
| Remoção de contagem fixa de registros na Silver | Concluída |
| Regeneração da Silver com metadados existentes | Correção implementada; reprodução independente permanece pendente |
| Detecção automática e atualização seletiva | Validada com fontes oficiais |
| Integridade SHA-256 e rastreabilidade | Validadas na base real |
| Montagem e consolidação global | Validadas |
| Bloqueio e tratamento de falhas | Testes simulados aprovados |
| Preservação de 2019 a 2024 | Hashes correspondentes à base original |
| Atualização de 2025 e 2026 | Publicada localmente |
| Nova consulta após atualização | Nenhuma alteração identificada |

## Referência de resultados — 05/12/2026

| Indicador | Base anterior | Base atualizada |
|---|---:|---:|
| Registros | 4.694.883 | 4.703.866 |
| Hospitalizações | 4.461.948 | 4.470.308 |
| Internações em UTI | 1.325.980 | 1.328.344 |
| Óbitos | 937.415 | 937.823 |

A economia de transferência estimada foi de 86,7%, com seis dos oito anos dispensando reprocessamento. Esses resultados não constituem constantes para futuras validações. Consulte [a documentação do pipeline](docs/pipeline.md) para detalhes e limitações.

## Melhorias futuras — fora do escopo da entrega

- [ ] Automatizar os testes de regressão e integrá-los ao CI.
- [ ] Avaliar política de retenção de versões e recuperação automatizada após interrupções abruptas.
- [ ] Consolidar o versionamento de regras, contratos e dependências para detectar saídas desatualizadas.
- [ ] Medir novamente o desempenho da Gold após atualizações e com o dashboard integrado.

As correções e pendências históricas das sprints anteriores permanecem disponíveis no histórico do Git. A revisão independente da Silver, a ratificação conjunta do contrato, a reprodução em outra máquina e a higiene das saídas dos notebooks não são consideradas concluídas apenas pelo sucesso do orquestrador.
