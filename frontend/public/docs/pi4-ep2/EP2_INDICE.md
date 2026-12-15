# Catálogo e Índice Executivo — PI4 EP2 (API RESTful Completa, Inclusão e Qualidade)

- **Projeto:** TrAcEs — Trilha de Acompanhamento Estudantil
- **Entregável:** Entregável Parcial 2 (EP2) — Desenvolvimento e Documentação de API RESTful Completa
- **Disciplina:** Projeto Integrado IV `[ADS0039]` (Integração de Sistemas)
- **Instituição:** Universidade Federal do Cariri (UFCA) — Centro de Educação a Distância (CEAD)
- **Curso:** Análise e Desenvolvimento de Sistemas (ADS)
- **Estudantes:** Antonio Alex Dayson Tomaz (`2023009790`) e Maria Alexsandra Tomaz (`2023018799`)
- **Data:** 14/12/2026
- **Status Geral:** Homologado em ambiente local e CI (`86` rotas / `150` operações REST · `41` tabelas SQLite em modo `WAL` · `JWT HS256` / RBAC `7` perfis · `215` testes Pytest + `55` testes Vitest = `270` testes aprovados · `82` evidências visuais · `WCAG 2.1 AA`)

---

## 1. Resumo Executivo da Entrega (PI4-EP2)

O **Entregável Parcial 2 (EP2)** consolida a camada de integração e serviços **API RESTful** do sistema **TrAcEs**, evoluindo a base de Integração Contínua construída no EP1 para uma plataforma escolar e inclusiva completa:

1. **API RESTful Completa (`86` rotas · `150` operações):** cobertura semântica dos métodos `GET`, `POST`, `PUT` e `DELETE` (com `204 No Content` sem corpo), validação centralizada de entradas (`400 Bad Request` por campo em `validators.py`), tratamento uniforme de recursos inexistentes (`404 Not Found`), conflitos (`409 Conflict`) e limite de payload (`413 Payload Too Large`, `8 MB`).
2. **Persistência Durável e Segura em SQLite 3:** esquema físico expandido para `41` tabelas e `24` índices em modo `WAL` (`busy_timeout=5000ms`), queries 100% parametrizadas (`?`) e inicialização idempotente via `ensure_database_initialized()` preservando todos os dados entre reinicializações do servidor.
3. **Autenticação, RBAC e Novos Módulos Institucionais:** `JWT HS256` com senhas `PBKDF2-HMAC-SHA256` para `7` perfis (`PARENT`, `STUDENT`, `TEACHER`, `SECRETARY`, `HR`, `AEE`, `DEV`), incorporando **Secretaria Escolar** (`ALU-AAAA-NNNNNN`, contatos obrigatórios e Contato de Emergência), **Recursos Humanos** (`FUN-AAAA-NNNNNN`, `25` cargos e vínculo docente AEE/SRM) e **Atendimento Educacional Especializado (AEE)** com PEI/Relatório Anual exportáveis, sincronia bidirecional AEE ↔ Secretaria e isolamento LGPD.
4. **Documentação OpenAPI 3.0.3 / Swagger UI `5.36.0`:** especificação modularizada em `12` tags e `50` schemas (`38/38` de entrada com `additionalProperties: false`), servida ao vivo em `/docs`, `/apidocs/`, `/openapi.json` e `/apispec_1.json`, além do espelho offline `docs/swagger.html`.
5. **Acessibilidade, Pictogramas PCD e Qualidade End-to-End:** interface SPA React 18 + Vite 6 responsiva (`375px`–`1280px`), modo de alto contraste, Central de Acessibilidade, `10` pictogramas oficiais PCD otimizados (`frontend/src/assets/pictograms/pcd/`) e `270` testes automatizados (`215` Pytest + `55` Vitest) aprovados no `scripts/ci_local.py`.

---

## 2. Catálogo Completo dos Documentos desta Entrega (`docs/pi4-ep2/`)

| # | Documento | Finalidade Principal | Escopo |
| :---: | :--- | :--- | :--- |
| 01 | [`EP2_INDICE.md`](EP2_INDICE.md) | Índice executivo, resumo consolidado e mapa de navegação da entrega PI4-EP2 | Navegação Geral |
| 02 | [`EP2_README.md`](EP2_README.md) | Guia mestre da entrega PI4-EP2 com execução local, API, arquitetura e componente extensionista | Guia Mestre |
| 03 | [`README.md`](README.md) | Espelho idêntico do `README.md` oficial na raiz do repositório (API RESTful, exemplos JSON e *"Possíveis usos da nossa API"*) | Raiz / API |
| 04 | [`RELATORIO_FINAL_PI4_EP2.md`](RELATORIO_FINAL_PI4_EP2.md) | Relatório Final oficial do EP2 seguindo a sequência acadêmica da UFCA (questões 1 a 7, evidências, uso de IA e checklist) | Entrega Acadêmica |
| 05 | [`TESTES.md`](TESTES.md) | Roteiro manual na Swagger UI (`51` passos com JSON enviado, esperado e observado) e suítes automatizadas (`215` Pytest + `55` Vitest) | Qualidade / QA |
| 06 | [`EP2_ARQUITETURA.md`](EP2_ARQUITETURA.md) | Especificação técnica da Clean Architecture (4 camadas), `86` rotas REST, `41` tabelas SQLite, segurança JWT/RBAC e pipeline CI | Engenharia |
| 07 | [`DESCRICAO_DO_PROJETO_pi4-ep2.md`](DESCRICAO_DO_PROJETO_pi4-ep2.md) | Inventário físico de pastas, módulos de código e volumetria real verificada no repositório | Inventário |
| 08 | [`RELATORIO_ATENDIMENTO_REQUISITOS-pi4-ep2.md`](RELATORIO_ATENDIMENTO_REQUISITOS-pi4-ep2.md) | Matriz de rastreabilidade e verificação de conformidade contra os requisitos oficiais do EP2 e da API RESTful | Conformidade |
| 09 | [`RELATORIO_MVP_WEB_FUNCIONAL.md`](RELATORIO_MVP_WEB_FUNCIONAL.md) | Relatório executivo do sistema web funcional + API RESTful nos `7` perfis de acesso e auditoria UX/QA no Chrome | Funcionalidade |
| 10 | [`relatorio_tecnologias_frontend_projeto.md`](relatorio_tecnologias_frontend_projeto.md) | Especificação do ecossistema frontend (React 18, Vite 6, TypeScript 5, Tailwind 4, Vitest, Lazy Loading e Pictogramas PCD) | Frontend |
| 11 | [`relatorio-arquitetura-ep2-v1.md`](relatorio-arquitetura-ep2-v1.md) | Síntese técnica em Markdown da arquitetura, API RESTful, banco SQLite, acessibilidade e esteira de testes | Síntese Arquitetural |

---

## 3. Indicadores Quantitativos Consolidados (PI4-EP2)

| Métrica | Valor Verificado no EP2 | Referência de Verificação |
| :--- | :---: | :--- |
| Caminhos REST documentados (OpenAPI 3.0.3) | `86` rotas | `backend/src/presentation/openapi_spec.py` |
| Operações HTTP (`GET`/`POST`/`PUT`/`DELETE`) | `150` operações | `/openapi.json` e `/apispec_1.json` |
| Schemas JSON (com `additionalProperties: false` na entrada) | `50` schemas (`38/38` entrada) | `openapi_spec.py` e `openapi_aee.py` |
| Tabelas e índices no SQLite 3 (`WAL`) | `41` tabelas · `24` índices | `backend/src/infrastructure/schema.sql` |
| Perfis de acesso RBAC (JWT HS256) | `7` perfis | `backend/src/application/auth_service.py` |
| Testes automatizados Backend (Pytest) | `215` aprovados (`33` arquivos) | `reports/pytest-results.xml` |
| Testes automatizados Frontend (Vitest) | `55` aprovados (`10` arquivos) | `frontend/src/features/__tests__/` |
| Total de testes no pipeline CI (`ci_local.py`) | `270` aprovados (`100%`) | `scripts/ci_local.py` |
| Capturas de evidência visual no repositório | `36` arquivos PNG | `docs/pi4-ep2/evidencias/` |
| Pictogramas oficiais de acessibilidade PCD | `10` ativos (`128×128`, `78,5 KB`) | `frontend/src/assets/pictograms/pcd/` |

---

## 4. Fluxo Recomendado de Leitura

1. **Visão rápida e execução local:** inicie por [`EP2_README.md`](EP2_README.md) ou [`README.md`](README.md).
2. **Avaliação acadêmica integral:** consulte [`RELATORIO_FINAL_PI4_EP2.md`](RELATORIO_FINAL_PI4_EP2.md) e [`RELATORIO_ATENDIMENTO_REQUISITOS-pi4-ep2.md`](RELATORIO_ATENDIMENTO_REQUISITOS-pi4-ep2.md).
3. **Auditoria de engenharia e testes:** revise [`EP2_ARQUITETURA.md`](EP2_ARQUITETURA.md), [`TESTES.md`](TESTES.md) e [`DESCRICAO_DO_PROJETO_pi4-ep2.md`](DESCRICAO_DO_PROJETO_pi4-ep2.md).
4. **Inspeção visual do frontend e acessibilidade:** leia [`RELATORIO_MVP_WEB_FUNCIONAL.md`](RELATORIO_MVP_WEB_FUNCIONAL.md) e [`relatorio_tecnologias_frontend_projeto.md`](relatorio_tecnologias_frontend_projeto.md).
