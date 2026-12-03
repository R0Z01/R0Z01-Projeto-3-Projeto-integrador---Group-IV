TODO — Revisão da Bronze e Silver
Projeto: Projeto Integrador — Group IV
Branch: feature/silver-pipeline
Referência da revisão: commit da80d11
Objetivo: garantir a reprodutibilidade, a qualidade e a integração da Silver antes da Sprint 3.
P0 — Bloqueios antes do merge
- [x] FIX-01 — Permitir a regeneração da Silver em outra máquina (JR)
  - Corrigir o tratamento dos metadados existentes quando os Parquets locais não existem (células 31, 32 e 34).
  - Preservar os relatórios anteriores até a validação das novas saídas; não sobrescrever dados silenciosamente.
  - Diferenciar regeneração autorizada, saídas incompletas e arquivos corrompidos.
  - Aceite: um clone com Bronze válida e metadados versionados, mas sem Parquets, consegue gerar a Silver.
- [x] FIX-02 — Remover a contagem fixa de registros (JR)
  - Substituir 4_694_883 na célula 19 por uma contagem esperada calculada a partir dos metadados válidos da Bronze.
  - Conferir os campos disponíveis nos JSONs anuais e a correspondência com os arquivos de origem (nome e SHA-256).
  - Aceite: uma nova versão da Bronze com contagem diferente pode ser processada sem editar a constante.
- [ ] FIX-03 — Testar a reprodutibilidade (JR + PJ)
  - Executar a Bronze e a Silver desde um kernel reiniciado, respeitando a autorização de download.
  - Testar em um clone separado, sem Parquets locais, preferencialmente também no Windows.
  - Testar uma segunda execução com saídas existentes e verificar que arquivos válidos não são sobrescritos.
  - Aceite: execução sem erros, esquema consistente, nenhuma perda de registros e relatórios coerentes com a versão da Bronze utilizada.
- [ ] FIX-04 — Ratificar o contrato de dados 1.1 (JR + PJ)
  - Conferir o dicionário oficial, os mapeamentos categóricos e os critérios de tratamento das idades (limites de 120 e 150).
  - Confirmar a distinção entre valores ausentes, inválidos e ignorados.
  - Aceite: regras acordadas, documentadas e refletidas no código e nos relatórios.
- [ ] FIX-05 — Executar testes independentes da Silver (PJ)
  - Conferir contagens, esquema, domínios, nulos, hashes, rastreabilidade e qualidade das idades.
  - Comparar amostras de registros transformados com a Bronze e verificar os mapeamentos, além das métricas agregadas.
  - Aceite: resultados documentados, divergências resolvidas e revisão da dupla concluída.
P1 — Documentação e configuração
- [x] FIX-06 — Atualizar o README (JR)
  - Acrescentar a descrição e os resultados da Silver; vincular docs/silver.md.
  - Corrigir blocos Markdown, remover itens informais da lista de ferramentas e incluir instruções para Linux e Windows.
  - Explicar a ordem de execução, a obtenção dos dados locais e o procedimento de regeneração.
- [x] FIX-07 — Revisar a configuração inicial da Bronze (JR)
  - Definir AUTORIZAR_DOWNLOAD = False e selecionar todos os anos por padrão (ANOS.copy()).
  - Documentar como autorizar os downloads e verificar o comportamento quando há arquivos existentes.
- [ ] FIX-08 — Documentar e conferir o ambiente Python (JR + PJ)
  - Registrar Python 3.14.10 como versão de desenvolvimento utilizada, sem prometer compatibilidade não testada.
  - Revisar requirements.txt, a instalação em ambiente virtual e a seleção do kernel em Linux e Windows.
  - Remover referências a caminhos absolutos de uma máquina, caso existam no notebook.
P2 — Higiene do repositório
- [x] FIX-09 — Remover o arquivo acidental h origin main (JR)
  - Confirmar que o arquivo não possui função no projeto antes de removê-lo.
- [ ] FIX-10 — Revisar as saídas dos notebooks (JR)
  - Limpar saídas que exibam registros individuais de saúde ou informações locais desnecessárias.
  - Manter evidências agregadas de qualidade e desempenho nos relatórios e na documentação.
  - Conferir o .gitignore e garantir que CSVs, Parquets e ambientes virtuais não sejam versionados.
Encerramento e integração
- [ ] Versionar as correções na branch feature/silver-pipeline.
- [ ] Revisar o diff e abrir ou atualizar o Pull Request para main.
- [ ] Confirmar os critérios de aceite de P0, resolver pendências de documentação e concluir a revisão de PJ.
- [ ] Realizar o merge após aprovação da dupla.
- [ ] Apresentar os resultados ao professor e registrar eventuais solicitações de ajuste.
Referência da implementação atual
Indicador	Resultado
Registros processados	4.694.883
Arquivos Parquet validados tecnicamente	8
Colunas Silver	14
Row groups	51
Registros descartados	0
Idades analíticas nulas	39
Inconsistências cronológicas	0
Tamanho Bronze	4,69 GiB
Tamanho Silver	29,00 MiB
Redução de armazenamento	99,40%


Os valores acima são referência da versão atualmente processada, não constantes para futuras validações. A revisão do repositório foi estática; a execução integral e os testes em outra máquina ainda precisam ser realizados. Responsáveis e prioridades são propostas para organização da dupla.
Melhorias futuras — não bloqueiam a entrega atual
- [ ] Implementar atualização incremental da Bronze e reprocessamento seletivo da Silver por ano.
- [ ] Registrar versões do contrato, das regras e das dependências para identificar saídas desatualizadas.
- [ ] Automatizar testes com dados sintéticos e, posteriormente, integrá-los ao CI.
- [ ] Avaliar publicação coordenada de Parquet e JSON e recuperação de falhas durante a gravação.