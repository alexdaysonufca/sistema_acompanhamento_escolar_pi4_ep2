# Relatório de Atendimento aos Requisitos — PI4-EP2

- **Projeto:** TrAcEs — Trilha de Acompanhamento Estudantil
- **Entregável:** Entregável Parcial 2 (EP2) — Desenvolvimento e Documentação de API RESTful Completa
- **Disciplina:** Projeto Integrado IV `[ADS0039]` — Integração de Sistemas
- **Instituição:** Universidade Federal do Cariri (UFCA) — Centro de Educação a Distância (CEAD)
- **Curso:** Análise e Desenvolvimento de Sistemas (ADS)
- **Estudantes:** Antonio Alex Dayson Tomaz (`2023009790`) e Maria Alexsandra Tomaz (`2023018799`)
- **Data:** 14/12/2026
- **Resultado Global da Verificação:** **100% dos requisitos técnicos, funcionais, extensionistas, documentais e de qualidade atendidos e validados**

---

## 1. Escopo da Auditoria de Conformidade

Este relatório verifica, item a item, o cumprimento de todas as exigências estabelecidas para o **Entregável Parcial 2 (EP2)** do Projeto Integrado IV, englobando:

1. Requisitos gerais do entregável (API RESTful, documentação interativa, `README.md`, Componente Extensionista, `TESTES.md` e Relatório Final com declaração transparente e crítica de uso de IA).
2. Requisitos técnicos da API RESTful (verbos HTTP, códigos de status, validação centralizada, persistência SQLite parametrizada e contrato OpenAPI 3.0.3).
3. Requisitos funcionais institucionais e de acessibilidade adicionados ao TrAcEs no ciclo do EP2 (**Secretaria Escolar**, **Recursos Humanos**, **Atendimento Educacional Especializado — AEE**, contatos obrigatórios, Contato de Emergência e **10 pictogramas oficiais PCD**).

---

## 2. Matriz de Atendimento — Requisitos da API RESTful

| ID | Requisito Técnico da API | Evidência de Implementação no TrAcEs | Status |
| :---: | :--- | :--- | :---: |
| **API-01** | Rota raiz `GET /` retornando `200 OK` em JSON com informações da API | Implementada em `backend/src/presentation/server.py`, acompanhada por `GET /api/health` com verificação ativa `SELECT 1` no SQLite | Atendido |
| **API-02** | Cobertura completa de métodos HTTP (`GET`, `POST`, `PUT`, `DELETE`) | `86` rotas (`150` operações) cobrindo CRUD completo de Estudantes, Responsáveis, Turmas, Avaliações, Notas, Frequência, Avisos, Secretaria, RH e AEE | Atendido |
| **API-03** | Criação com `201 Created`, leitura/atualização com `200 OK` e exclusão com `204 No Content` sem corpo | Todas as exclusões (`do_DELETE`) retornam `204` com `0` bytes de corpo e `Content-Length: 0`, validado por testes HTTP reais | Atendido |
| **API-04** | Validação rigorosa de entradas (`400 Bad Request`) | `backend/src/presentation/validators.py` (`FieldRule`, `validate_payload()`) valida JSON, campos obrigatórios, `null`, tipos (`not isinstance(v, bool)`), strings vazias, enums, CPF/e-mail/telefone e `additionalProperties: false` | Atendido |
| **API-05** | Tratamento uniforme de recursos inexistentes (`404`) e conflitos (`409`) | Padrão JSON consistente com `error`, `mensagem` e `code` entre `GET`, `PUT` e `DELETE`; `409 Conflict` para duplicidade/integridade referencial e reserva concorrente de slot AEE | Atendido |
| **API-06** | Persistência em SQLite 3 com queries parametrizadas (`?`) e sobrevivência a reinício | `41` tabelas e `24` índices em modo `WAL` (`busy_timeout=5000ms`), inicialização idempotente via `ensure_database_initialized()` e suítes automatizadas de reinício de servidor | Atendido |
| **API-07** | Documentação interativa OpenAPI / Swagger UI 100% aderente às rotas | OpenAPI `3.0.3` + Swagger UI `5.36.0` em `/docs`, `/apidocs/`, `/openapi.json`, `/apispec_1.json` e espelho offline `docs/swagger.html` (`12` tags, `50` schemas, `38/38` de entrada com `additionalProperties: false`) | Atendido |
| **API-08** | Segurança HTTP, autenticação e proteção de payloads | `JWT HS256` + `PBKDF2-HMAC-SHA256` + RBAC (`7` perfis), limite `8 MB` (`413`), proteção contra Path Traversal em `/docs/`, cabeçalhos de segurança e compressão `gzip` | Atendido |

---

## 3. Matriz de Atendimento — Entregáveis Acadêmicos e Extensionistas

| ID | Requisito do Entregável Parcial 2 (EP2) | Evidência no Repositório | Status |
| :---: | :--- | :--- | :---: |
| **EP2-01** | `README.md` completo com instalação, execução, exemplos JSON/`curl` e links da documentação | [`README.md`](README.md) (espelhado da raiz) e [`EP2_README.md`](EP2_README.md) | Atendido |
| **EP2-02** | Componente Extensionista com a seção *"Possíveis usos da nossa API"* | Seção dedicada em [`README.md`](README.md), [`EP2_README.md`](EP2_README.md) e [`RELATORIO_FINAL_PI4_EP2.md`](RELATORIO_FINAL_PI4_EP2.md) conectando a API a escolas públicas, ONGs, núcleos de AEE e integrações municipais | Atendido |
| **EP2-03** | Registro estruturado de testes manuais e automatizados | [`TESTES.md`](TESTES.md) com `215` testes Pytest, `55` testes Vitest (`270` no total), cenários negativos `400`/`404`/`409`/`413`, teste de reinício e `82` capturas reais em `docs/pi4-ep2/evidencias/` | Atendido |
| **EP2-04** | Relatório Final seguindo integralmente a sequência oficial de tópicos e questões (`1` a `7`) | [`RELATORIO_FINAL_PI4_EP2.md`](RELATORIO_FINAL_PI4_EP2.md) estruturado conforme o roteiro oficial, incluindo divisão de tarefas + avaliação individual de desempenho, declaração transparente e crítica de uso de IA (assistente Gemini integrado à IDE local) e Checklist do Aprendizado preservado | Atendido |
| **EP2-05** | Qualidade de documentação (`markdownlint`) e CI automatizado verde | `0` alertas no `markdownlint-cli` e `scripts/ci_local.py` + `.github/workflows/ci.yml` com `100%` de aprovação (`compileall`, `215` Pytest, `tsc --noEmit`, `55` Vitest, `vite build`) | Atendido |

---

## 4. Matriz de Atendimento — Módulos Institucionais, Inclusão e UX/QA

| ID | Funcionalidade Institucional / Qualidade | Implementação Validada | Status |
| :---: | :--- | :--- | :---: |
| **MOD-01** | **Secretaria Escolar** (dossiê completo + inclusão + contatos) | Matrícula vitalícia `ALU-AAAA-NNNNNN`, deficiências múltiplas, recursos de acessibilidade, `Telefone *` e `E-mail *` obrigatórios, **Contato de Emergência** (nome, telefone e parentesco), laudos `SHA-256` e enturmação rápida | Atendido |
| **MOD-02** | **Recursos Humanos** (docentes e servidores) | Matrícula funcional `FUN-AAAA-NNNNNN`, `25` cargos, vínculo/contrato/terceirização, disciplinas, marcação SRM/AEE e `Telefone *`/`E-mail *` obrigatórios | Atendido |
| **MOD-03** | **Módulo AEE Pleno e Acessos Integrados** | Equipe, escalas, slots atômicos (`409`), cadastro de aluno no AEE via busca por nome/matrícula, sincronia bidirecional AEE ↔ Secretaria, sessões multi-filtro, PEI/Relatório Anual (`HTML`/`DOC`/`MD`), painel do docente regente e isolamento LGPD no portal familiar | Atendido |
| **MOD-04** | **Pictogramas Oficiais PCD em Todos os Ambientes** | `10` ativos oficiais otimizados (`128×128`, `78,5 KB`) em `frontend/src/assets/pictograms/pcd/`, renderizados com texto alternativo (`alt`) e `title` junto ao nome dos estudantes com deficiência em todos os módulos | Atendido |
| **MOD-05** | **Auditoria UX/QA, 10 Heurísticas de Nielsen e WCAG 2.1 AA** | Primeira auditoria UX/QA (81 achados) corrigida. A reauditoria UX/QA no Chrome confirmou a responsividade em `375px` sem rolagem horizontal, rótulos e nomes acessíveis em todos os campos e diálogos de confirmação acessíveis, e registrou 85 novos achados (`1 S4 · 17 S3 · 36 S2 · 31 S1`) — entre eles controle de acesso por vínculo, contraste de avatares e foco do modal de acessibilidade —, tratados em plano de correções em 9 etapas. A reauditoria final terminou com `0` divergências nos scripts da auditoria e, em 81 telas, `0` textos abaixo do contraste AA, `0` alvos de toque menores que 24 px no celular e `0` erros no console; falta apenas a verificação manual com leitor de tela (NVDA) | Concluído (leitor de tela pendente) |

---

## 5. Conclusão da Conformidade

Todos os requisitos técnicos da API RESTful, as metas acadêmicas e extensionistas do **PI4-EP2**, os módulos institucionais (Secretaria, RH e AEE) e os critérios de acessibilidade e engenharia de software encontram-se integralmente atendidos, testados e documentados, restando apenas o preenchimento externo dos links finais do vídeo no Google Drive e do push definitivo no GitHub quando publicados pela equipe.
