# Artefato 6 - Verificação e Validação dos Diagramas

Disciplina: Design de Software - CI1163 - 2026-2 (UFPR)
Data da verificação: 26/11/2026

## Método

1. **Verificação sintática**: todos os 18 diagramas PlantUML compilados com `plantuml` (v1.2020.02) - 0 erros de sintaxe (`scripts/render.sh` falha em caso de erro).
2. **Verificação de consistência (rastreabilidade)**: grep dos nomes canônicos definidos em `docs/PLANO.md` em todos os artefatos - cada uma das 10 operações do sistema aparece em: 1 DSS (mensagem), 1 diagrama de interação (título) e 1 contrato de operação. Controladores citados nos diagramas de interação (ProjetosController ×5, AtividadesController ×2, FiscalController, MembrosController, RelatoriosController) são exatamente os mesmos do diagrama de classes e do código (`src/blueprints/`).
3. **Verificação de qualidade gráfica**: inspeção visual de cada um dos 18 PNGs renderizados — nenhuma sobreposição de elementos em nenhum diagrama. Problemas de poluição gráfica no diagrama de classes (dependências tracejadas cruzando o diagrama) foram detectados e corrigidos em 2 rodadas.
4. **Validação por execução**: suíte de testes **`src/tests/test_ecomp_app.py` (26 testes)** incluída no repositório/executável (`cd src && python3 -m unittest discover -s tests`), cobrindo os fluxos básicos, os fluxos alternativos dos ECUs e os pontos de extensão contra o app completo (banco SQLite temporário):
   - ECU001: cadastro com **cliente novo inline** (bloqueio de banco vazio resolvido), cliente existente, erro sem cliente, campos obrigatórios com dados preservados, upload do contrato e **importação posterior** (`importarContrato`, passos 2–3 do fluxo).
   - ECU002: cadastro de etapa, **rejeição de status inválido** e atualização de cronograma.
   - ECU003: desenvolvedor vinculado, **rejeição de duplicado no mesmo projeto** (unique + validação), rejeição sem membro e **horas no projeto pelo desenvolvedor** (ponto de extensão; não-desenvolvedor rejeitado).
   - ECU004: atividade com **período de realização e edital de comunicação**, **participante inexistente rejeitado sem cadastro parcial**, horas por participante e **rejeição de horas por não-participante** (Contrato 07).
   - ECU005: nota e recibo; campo obrigatório faltante.
   - ECU006: membro com **RG**, rejeição sem RG, CPF inválido e CPF em falta.
   - ECU007: os dois relatórios com **PDF real gerado (fpdf2)**, `caminho_pdf` persistido e download (`/relatorios/<id>/pdf` respondendo `%PDF`).

## Ajustes de V&V aplicados

| Achado | Correção |
|---|---|
| `registrarHorasAtividade` (ponto de extensão do ECU004) não aparecia em nenhum DSS | Incluído em `dss-04` via `ref` do ponto de extensão — rastreabilidade 10/10 fechada |
| Falta de `secret_key` no app fazia `flash()` falhar nos POSTs | Corrigido em `src/app.py` |
| Diagrama de classes com dependências tracejadas cruzando o layout | Substituídas por dependências de pacote (UI/Controle → Domínio/Persistência) |
| **Banco vazio sem cliente** impedia cadastrar o primeiro projeto (bloqueio da demo) | Cadastro inline de cliente no formulário de projeto — alinhado ao Contrato 01 ("se o cliente foi informado como novo, a instância de `Cliente` foi criada") |
| Relatório não era disponibilizado em PDF (ECU007/Contrato 10) | Geração real de PDF (fpdf2), arquivo persistido e rota de download |
| Horas aceitas para membro que não participava da atividade | Rejeição com erro — alinhado à pré-condição do Contrato 07 |
| Horas aceitas para membro não desenvolvedor do projeto | Rejeição com erro (extensão do ECU003) |
| Desenvolvedor duplicado no mesmo projeto era aceito | Unique constraint (membro, projeto) + validação com flash |
| Participante inexistente era descartado em silêncio | Cadastro da atividade é rejeitado por completo com flash do id inválido |
| `cadastrarEtapasProjeto` não validava o status | Whitelist planejada/em andamento/concluída |
| Enunciado cita RG (ECU006) | Campo RG adicionado ao cadastro e à validação |
| Enunciado cita período de realização e edital de comunicação (atividade) | Campos `periodo_inicio`/`periodo_fim`/`edital_comunicacao` em `Atividade` |
| Enunciado cita horas no projeto (extensão ECU003) | `RegistroHoras.projeto_id` + rota por projeto |

## Mapeamento código -> diagrama de classes

A visão de projeto é implementada em Flask com correspondência funcional: os **controladores** do diagrama (`ProjetosController` etc.) correspondem aos **blueprints** de mesmo nome em `src/blueprints/`, com um método por operação do sistema (mesmas assinaturas lógicas); o **`Repositorio`** (`<<db.session>>`) corresponde a `db.session` do Flask-SQLAlchemy; as **classes de domínio** são os modelos de `src/models.py` (mesmos atributos do diagrama, que também registra chaves primárias e estrangeiras geradas pelo ORM). A lógica dos métodos de controle reside nas funções de rota correspondentes a cada operação — a tabela de rastreabilidade da seção 5 liga cada operação do sistema à sua rota.

## Suposições de projeto

- **Ator conectado** (pré-condição de todos os ECUs): o sistema não implementa autenticação; todas as telas estão acessíveis a um usuário "conectado" por padrão — suposição declarada e coberta pelos fluxos testados.
- A tela de cadastro de projeto incorpora os passos 2–3 do ECU001 (upload/importação do contrato) em um único formulário, com importação posterior também disponível na tela do projeto quando o contrato não foi enviado.

## Matriz de rastreabilidade

| Operação do sistema | ECU | DSS | Interação | Contrato | Implementação |
|---|---|---|---|---|---|
| cadastrarProjeto | ECU001 | dss-01 | interacao-01 | 01 (GRR20203935) | `projetos.nova` |
| importarContrato | ECU001 | dss-01 | interacao-02 | 02 (GRR20203935) | `projetos.nova` (upload) |
| cadastrarEtapasProjeto | ECU002 | dss-02 | interacao-03 | 03 (GRR20224759) | `projetos.cadastrar_etapas` |
| atualizarCronogramaEtapa | ECU002 | dss-02 | interacao-04 | 04 (GRR20224759) | `projetos.atualizar_cronograma_etapa` |
| adicionarDesenvolvedorProjeto | ECU003 | dss-03 | interacao-05 | 05 (GRR20223829) | `projetos.adicionar_desenvolvedor` |
| cadastrarAtividade | ECU004 | dss-04 | interacao-06 | 06 (GRR20223829) | `atividades.nova` |
| registrarHorasAtividade | ECU004 (ext.) | dss-04 (ref) | interacao-07 | 07 (GRR20224377) | `atividades.registrar_horas` |
| cadastrarItemFiscal | ECU005 | dss-05 | interacao-08 | 08 (GRR20224377) | `fiscal.nova` |
| cadastrarMembro | ECU006 | dss-06 | interacao-09 | 09 (GRR20221261) | `membros.novo` |
| gerarRelatorio | ECU007 | dss-07 | interacao-10 | 10 (GRR20221261) | `relatorios.gerar` |

## Decisões documentadas de projeto

- `Relatorio` é um **snapshot** da geração (ECU007): registra tipo, filtros, data e o arquivo PDF do conteúdo integrado; não mantém associação persistente com as instâncias de origem — o diagrama de classes mostra isso com dependências tracejadas "consulta (geração)" de `Relatorio` para `Atividade`, `RegistroHoras` e `ItemFiscal` (Contrato 10 alinhado).
- `Ecomp` (conceitual) não vira classe de projeto: a fachada é a aplicação Flask (`app.py`), conforme nota no diagrama de classes.
- `Ecomper` (conceitual) é representado por `Membro`; `Desenvolvedor` e `Participante` referenciam `Membro` (o enunciado modela herança conceitual; na visão de projeto usou-se associação por simplicidade de persistência).
- O enunciado cita CPF/RG no fluxo alternativo do ECU006; a implementação valida o CPF (dígitos verificadores) e exige a presença do RG no cadastro, que é persistido em `Membro.rg` (Contrato 09).
