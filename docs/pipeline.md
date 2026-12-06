# Atualização incremental do pipeline SRAG

## 1. Objetivo

Atualizar a base local de SRAG de 2019 a 2026 sem repetir a coleta e as transformações dos anos inalterados. O processo utiliza os notebooks existentes, coordenados por `pipeline.py`, e mantém a versão anterior disponível durante a preparação de uma nova versão.

A unidade de atualização é o arquivo anual completo, não o registro individual. Não há captura contínua de alterações nem atualização em tempo real.

## 2. Estrutura e configuração

```text
notebooks/
  01_bronze.ipynb
  02_silver.ipynb
  03_gold.ipynb
pipeline.py
data/
  bronze/
  silver/
  gold/multidimensional/
  .pipeline/
    workspaces/
    versions/
      v<identificador>/
        data/bronze/
        data/silver/
        data/gold/multidimensional/
        metadata/
    active.json
    pipeline.lock
metadata/
```

Os notebooks possuem configuração por variáveis de ambiente. O orquestrador define essas variáveis para cada subprocesso; o usuário não precisa configurá-las manualmente ao solicitar uma atualização.

| Variável | Finalidade |
|---|---|
| `SRAG_MODO` | Selecionar execução manual ou incremental |
| `SRAG_WORKSPACE` | Indicar a raiz isolada de processamento |
| `SRAG_ANOS` | Selecionar os anos a processar |
| `SRAG_AUTORIZAR_DOWNLOAD` | Autorizar explicitamente a coleta |
| `SRAG_PLANO` | Indicar o plano de coleta validado pela Bronze |

O inventário considera limites de 2 GiB por CSV, 6 GiB para a Bronze e uma reserva de disco de 30 GiB, conforme a configuração utilizada durante os testes.

## 3. Fluxo de atualização

1. Adquirir o bloqueio de atualização e resolver a versão ativa. Na ausência do manifesto, utilizar a base original.
2. Descobrir as URLs oficiais e realizar consultas HEAD para obter os metadados HTTP dos oito arquivos anuais.
3. Comparar as informações remotas com os metadados locais e classificar os anos em preservados, modificados, sujeitos a recoleta ou indeterminados. Um planejamento bloqueado impede o processamento.
4. Caso não existam alterações, retornar sem iniciar downloads ou publicar uma nova versão.
5. Criar um workspace temporário e executar Bronze, Silver e Gold, nesta ordem, em subprocessos Python independentes, apenas para os anos selecionados.
6. Incorporar os arquivos anuais preservados da versão ativa mediante cópia local, sem transformar novamente esses dados.
7. Reconstruir os relatórios consolidados a partir dos metadados anuais e dos perfis preservados e atualizados.
8. Validar a integridade física, a rastreabilidade e as contagens; mover o workspace validado para o diretório de versões e substituir atomicamente o manifesto.
9. Liberar o bloqueio e retornar o resultado.

```mermaid
flowchart TD
    A[Resolver base ativa e adquirir bloqueio] --> B[Descobrir fontes e planejar]
    B --> C{Planejamento válido?}
    C -- Não --> X[Interromper sem publicar]
    C -- Sim --> D{Existem alterações?}
    D -- Não --> Y[Manter versão ativa]
    D -- Sim --> E[Workspace isolado]
    E --> F[Bronze]
    F --> G[Silver]
    G --> H[Gold]
    H --> I[Copiar anos preservados]
    I --> J[Consolidar metadados]
    J --> K{Validação física}
    K -- Falha --> X
    K -- Sucesso --> L[Publicar versão e manifesto]
    L --> M[Liberar bloqueio]
    X --> M
    Y --> M
```

## 4. Detecção e integridade

A comparação anual considera a URL oficial e os metadados HTTP disponíveis: tamanho, ETag e Last-Modified. Quando as informações são insuficientes para decidir com segurança, o planejamento bloqueia a atualização em vez de assumir que o arquivo não mudou.

Na coleta incremental, a Bronze verifica a consistência do inventário com o plano autorizado, utiliza `If-Match` quando há ETag forte e confere a identidade da resposta GET com os metadados esperados. Os downloads são preparados em arquivos temporários, com cálculo de SHA-256 e verificação do tamanho antes da conclusão da gravação.

ETag é um identificador HTTP de versão do objeto e não deve ser interpretado como SHA-256. O SHA-256 é calculado sobre os arquivos locais e utilizado para verificar sua integridade e rastreabilidade entre camadas.

Antes de publicar, o orquestrador recalcula os hashes dos CSVs e Parquets dos oito anos, confere os tamanhos, a cadeia Bronze–Silver–Gold e as contagens físicas dos Parquets. Os totais consolidados devem ser coerentes com os metadados anuais.

## 5. Consolidação e publicação

Os relatórios `perfil_silver.json`, `silver_consolidado.json` e `gold_consolidado.json` são reconstruídos para contemplar todos os anos. As métricas são reconciliadas com as saídas anuais, sem repetir as transformações dos anos preservados.

Os benchmarks anteriores da Gold não são apresentados como novas medições. O campo `benchmark_executado` é definido como falso na consolidação incremental.

A publicação utiliza uma versão completa com identificador único. O manifesto `active.json` registra a versão ativa, a versão anterior, a data de publicação e os totais validados. Sua substituição utiliza `os.replace()`, evitando expor um manifesto parcialmente escrito.

A base anterior permanece intacta. Caso uma falha ocorra após a movimentação do workspace, mas antes da substituição do manifesto, poderá existir uma versão completa inativa. A versão anteriormente publicada continua sendo a referência.

O bloqueio é adquirido mediante criação exclusiva de um arquivo e liberado ao encerrar a execução normal ou após exceções tratadas. Uma interrupção abrupta pode deixar um bloqueio residual. Nesse caso, verificar primeiro que nenhum processo de atualização continua ativo antes de remover manualmente o arquivo `data/.pipeline/pipeline.lock`.

## 6. Interface do orquestrador

| Função | Responsabilidade |
|---|---|
| `obter_versao_ativa()` | Retornar a raiz da base publicada como `Path` |
| `planejar_atualizacao(base_publicada)` | Consultar fontes e retornar o plano sem download dos CSVs |
| `atualizar_pipeline()` | Coordenar a atualização e publicar se necessário |
| `validar_versao(base)` | Verificar a integridade física e os totais da versão indicada |

A função principal retorna `status` igual a `atualizado` ou `sem_atualizacoes`. O primeiro resultado inclui os anos atualizados, a base ativa e o manifesto. Falhas são sinalizadas por exceções.

Para integrar o dashboard, resolver a base ativa após o bloco de atualização e utilizar o mesmo caminho para carregar todos os arquivos de uma execução da interface. A chave do cache deve incluir o caminho da versão ativa. O botão de atualização deve executar a função principal somente sob demanda.

## 7. Evidências da validação

O teste integral realizado em 05/12/2026 partiu de uma base original com 4.694.883 registros. A consulta identificou os arquivos `INFLUD25-30-11-2026.csv` e `INFLUD26-30-11-2026.csv` como modificados.

| Indicador | Antes | Depois | Diferença |
|---|---:|---:|---:|
| Registros | 4.694.883 | 4.703.866 | +8.983 |
| Hospitalizações | 4.461.948 | 4.470.308 | +8.360 |
| Internações em UTI | 1.325.980 | 1.328.344 | +2.364 |
| Óbitos | 937.415 | 937.823 | +408 |

Os indicadores foram comparados utilizando a referência temporal Sintomas. As diferenças refletem revisões entre versões da base e não devem ser interpretadas diretamente como incidência durante o intervalo entre coletas.

| Medida | Resultado |
|---|---:|
| Anos consultados | 8 |
| Anos reprocessados | 2 (2025 e 2026) |
| Anos preservados | 6 (2019 a 2024) |
| Volume informado para coleta integral | aproximadamente 4,70 GiB |
| Volume informado para coleta seletiva | 640,57 MiB |
| Economia estimada de transferência | 86,7% |
| Anos que dispensaram reprocessamento | 75% |

A versão local publicada foi `vd0f551593de2`. Esse identificador registra a evidência do teste e não é um caminho fixo para outras instalações.

### Testes executados

| Verificação | Tipo de teste | Resultado |
|---|---|---|
| Descoberta e detecção de alterações | Fontes oficiais | Aprovado |
| Execução seletiva Silver–Gold | Dados sintéticos e reais | Aprovado |
| Montagem dos arquivos anuais | Dados sintéticos e reais | Aprovado |
| Consolidação dos relatórios | Metadados reais e atualização integral | Aprovado |
| Integridade física e publicação | Base real | Aprovado |
| Manifesto e rejeição de publicação inválida | Simulado | Aprovado |
| Bloqueio concorrente e tratamento de falhas | Simulado | Aprovado |
| Comparação dos hashes dos anos preservados | Base real | Aprovado |
| Nova consulta após publicação | Fontes oficiais | Nenhuma alteração identificada |
| Reprodução integral em Windows | Outra máquina | Pendente de confirmação |
| Integração do dashboard | Aplicação final | Pendente |

A comparação de transferência é uma estimativa baseada nos tamanhos informados pelas fontes, não uma medição de tráfego total ou de redução de tempo de execução. Não foi medido um novo benchmark global da Gold após a atualização.

## 8. Limitações e escopo

- A atualização é síncrona e sob demanda, sem agendamento automático.
- O processamento utiliza arquivos anuais completos; não realiza atualização por linha.
- As versões são armazenadas integralmente, com cópias dos anos preservados. Não há exclusão automática de versões anteriores.
- A proteção de publicação e o bloqueio destinam-se à execução local do projeto acadêmico; não constituem uma solução distribuída de produção.
- A execução em outra máquina depende da disponibilidade de espaço, das dependências e de uma base inicial completa.

Referências de implementação: commit `d52caa9` e Pull Request #3, incorporado à `main` no commit `f59afce`.
