# Relatório Sintético de Arquitetura — PI4-EP2 (API RESTful e Sistema TrAcEs)

- **Instituição:** Universidade Federal do Cariri (UFCA) — Centro de Educação a Distância (CEAD)
- **Curso:** Análise e Desenvolvimento de Sistemas (ADS)
- **Disciplina:** Projeto Integrado IV `[ADS0039]` — Integração de Sistemas
- **Estudantes:**
  - Antonio Alex Dayson Tomaz (`2023009790`)
  - Maria Alexsandra Tomaz (`2023018799`)
- **Data:** 14/12/2026
- **Status da Entrega:** Homologado (`86` rotas / `150` operações OpenAPI `3.0.3` · `41` tabelas SQLite `WAL` · `JWT HS256` / RBAC `7` perfis · `215` Pytest + `55` Vitest = `270` testes aprovados · `85` evidências reais)

---

## 1. Visão Geral da Arquitetura (PI4-EP2)

O **TrAcEs (Trilha de Acompanhamento Estudantil)** adota arquitetura Cliente-Servidor desacoplada com **Clean Architecture em 4 camadas** no backend Python `3.12` e **SPA modular** em React `18` + TypeScript `5` + Vite `6` no frontend.

No **EP2**, a plataforma consolidou uma **API RESTful completa** (`GET`, `POST`, `PUT`, `DELETE 204` sem corpo), persistência durável em **SQLite 3** (modo `WAL`), validação centralizada de payloads, autenticação `JWT HS256` / RBAC para `7` perfis e documentação interativa viva no padrão **OpenAPI 3.0.3 / Swagger UI `5.36.0`**.

```text
+-----------------------------------------------------------------------------+
|                ESTEIRA DE INTEGRAÇÃO CONTÍNUA E QUALIDADE (CI)              |
+-------------------------------------+---------------------------------------+
|        JOB BACKEND (PYTHON 3.12)    |        JOB FRONTEND (NODE.JS 22)      |
|  - Runner Ubuntu 24.04              |  - Runner Ubuntu 24.04                |
|  - Cache pip (requirements.txt)     |  - Cache npm (package-lock.json)      |
|  - compileall (Sintaxe Python)      |  - npm ci (Instalação Determinística) |
|  - Pytest: 215 testes (25 suítes)   |  - tsc --noEmit (0 erros TypeScript)  |
|  - Isolamento SQLite (tmp_path)     |  - Vitest: 55 testes (10 suítes)       |
|  - JUnit XML (pytest-results.xml)   |  - JUnit XML (vitest-results.xml)     |
|                                     |  - vite build (Lazy Loading ~374 kB)  |
+-------------------------------------+---------------------------------------+
|          ORQUESTRADOR LOCAL: scripts/ci_local.py (157/157 APROVADOS)        |
+-----------------------------------------------------------------------------+
```

---

## 2. Clean Architecture em 4 Camadas (Backend — `23` Arquivos / `18.590` Linhas)

1. **Camada 1 — Domínio (`backend/src/domain/models.py`):**
   - Entidades puras, enums tipados e invariantes (CPF, e-mail, faixas de notas, matrículas vitalícias `ALU-AAAA-NNNNNN` e funcionais `FUN-AAAA-NNNNNN`).
2. **Camada 2 — Aplicação (`backend/src/application/services.py`, `auth_service.py`, `aee_documents.py`):**
   - Médias bimestrais/anuais, boletins, enturmação com histórico, matrícula automática, autenticação `JWT HS256` + `PBKDF2-HMAC-SHA256`, geração de PEI/Relatório Anual (`HTML`/`DOC`/`MD`) e sincronia bidirecional AEE ↔ Secretaria.
3. **Camada 3 — Infraestrutura (`database.py`, `aee_repository.py`, `file_storage.py`, `schema.sql`):**
   - SQLite 3 em modo `WAL` (`busy_timeout=5000ms`, `foreign_keys=ON`), `41` tabelas físicas e `24` índices relacionais.
   - Queries 100% parametrizadas (`?`) e armazenamento seguro de laudos (`SHA-256`).
4. **Camada 4 — Apresentação (`server.py`, `validators.py`, `controllers.py`, `aee_controller.py`, `openapi_spec.py`, `openapi_aee.py`, `seed_data.py`, `serializers.py`):**
   - `ThreadingHTTPServer` (`GET`, `POST`, `PUT`, `DELETE 204` sem corpo, `HEAD`, `OPTIONS`), RBAC para `7` perfis (`PARENT`, `STUDENT`, `TEACHER`, `SECRETARY`, `HR`, `AEE`, `DEV`), validador centralizado (`400` por campo, `404` uniforme, `409`, `413` limite `8 MB`), compressão `gzip`, cabeçalhos de segurança, proteção contra Path Traversal e inicialização idempotente via `ensure_database_initialized()`.

---

## 3. Mapa Sintético da API RESTful (`84` Rotas · `148` Operações · `12` Tags · `35` Schemas)

- **Swagger UI:** <http://127.0.0.1:8000/docs> *(alias: `/apidocs/`)*
- **OpenAPI JSON:** <http://127.0.0.1:8000/openapi.json> *(alias: `/apispec_1.json`)*
- **Espelho Offline:** `docs/swagger.html` e `frontend/public/swagger.html`
- **Contratos de Entrada:** `38/38` schemas de entrada com `additionalProperties: false`.

| # | Tag OpenAPI `3.0.3` | Rotas / Recursos Principais |
| :---: | :--- | :--- |
| 1 | `Sistema` | `GET /`, `GET /api/health` |
| 2 | `Autenticação` | `POST /api/auth/login` (`JWT HS256`) |
| 3 | `Estudantes` | CRUD `/api/students`, boletim, notas e frequência |
| 4 | `Responsáveis` | CRUD `/api/parents` e vínculos `N:N` |
| 5 | `Turmas` | CRUD `/api/classrooms` |
| 6 | `Módulo Responsável` | `/api/parent/dependents`, `/api/parent/announcements` |
| 7 | `Módulo Docente` | `/api/teacher/classes`, `assessments`, `grades/bulk`, `attendance/bulk`, `schedules`, `exceptions`, `announcements` |
| 8 | `Secretaria` | `/api/secretaria/students/*` (`ALU-`, contatos obrigatórios, Contato de Emergência, inclusão, laudos, enturmação) |
| 9 | `Recursos Humanos` | `/api/rh/employees/*` (`FUN-`, `25` cargos, terceirização, disciplinas, atuação SRM/AEE, laudos) |
| 10 | `AEE - Gestão e Equipe` | Equipe, escalas, suportes, matrícula por busca e sincronia com a Secretaria |
| 11 | `AEE - Agendamentos e Comunicação` | Slots, reserva atômica (`409`), mensagens e materiais didáticos |
| 12 | `AEE - PEI, Sessões e Inclusão` | Sessões multi-filtro, PEI, Relatório Anual (`HTML`/`DOC`/`MD`), práticas inclusivas e relatório regente |

---

## 4. Modelo Físico de Dados (SQLite 3 — `41` Tabelas e `24` Índices)

- **Núcleo Escolar & Auth (`15`):** `students`, `parents`, `student_parent`, `teachers`, `teacher_subjects`, `classrooms`, `classroom_enrollments`, `assessments`, `grades`, `attendance`, `classroom_schedules`, `classroom_schedule_exceptions`, `auth_credentials`, `report_cards`, `announcements`.
- **Secretaria & Inclusão Discente (`7`):** `registration_sequences`, `student_profiles`, `student_learning_needs`, `student_disabilities`, `student_mobility_aids`, `student_accessibility_resources`, `student_guardians`.
- **Recursos Humanos (`5`):** `employees`, `employee_disabilities`, `employee_mobility_aids`, `employee_accessibility_resources`, `employee_subjects`.
- **Anexos / Laudos (`1`):** `medical_reports` (metadados polimórficos + `SHA-256` + limpeza coordenada em exclusões).
- **Módulo AEE (`13`):** `aee_professionals_schedule`, `aee_support_types`, `aee_student_enrollments`, `aee_student_schedules`, `aee_availability_slots`, `aee_appointments`, `aee_session_logs`, `aee_messages`, `aee_shared_documents`, `aee_pei_plans`, `aee_pei_annual_reports`, `aee_inclusive_practices`, `aee_final_strategy_reports`.

---

## 5. Frontend SPA, Acessibilidade (`WCAG 2.1 AA`) e Pictogramas PCD

- **Stack:** React `18.3.1`, TypeScript `5.x`, Vite `6.3.5`, Tailwind CSS `4.1.12`, Radix UI, Lucide React, `react-markdown` + `remark-gfm`, Mermaid.js (lazy).
- **Navegação:** URL hash routing (`#/<perfil>/<tela>`), `React.lazy` + `Suspense`, responsividade mobile validada em `375px` sem overflow horizontal.
- **Acessibilidade:** Central de Acessibilidade (`AccessibilityModal`), Alto Contraste AAA (`>= 7:1`), zoom `A+`/`A-` (`80%`–`140%`), Skip Links, único `<main id="main-content">`, `ConfirmDialog` acessível (zero `window.confirm`/`window.alert`) e ARIA Live Regions.
- **Pictogramas Oficiais PCD:** `10` arquivos otimizados (`128×128` PNG, `78,5 KB`) em `frontend/src/assets/pictograms/pcd/` exibidos junto ao nome de estudantes com deficiência em todos os módulos do sistema, com texto alternativo descritivo.

---

## 6. Validação de Qualidade e Testes Automatizados (`157` Testes — `100%` Verde)

- **Backend Pytest (`215` testes em `25` arquivos):**
  - *Unitários (`8`):* CPF, entidades, aprovação, validadores, Secretaria/RH/AEE.
  - *Integração (`17`):* integridade SQLite, repositórios, endpoints REST, HTTP real (`GET`/`POST`/`PUT`/`DELETE 204`), persistência entre reinícios, segurança JWT/RBAC/`413`/Path Traversal, contatos obrigatórios/emergência, Secretaria, RH e Módulo AEE completo.
- **Frontend Vitest (`55` testes em `10` arquivos):**
  - `shell_accessibility`, `parent_portal`, `teacher_portal`, `secretaria_rh` e `aee_pictograms`.
- **Reauditoria final no Chrome:** `0` erros de console e `0` requisições recusadas em 81 telas dos 7 perfis (1366, 768 e 375 px). Evidências em `docs/pi4-ep2/evidencias/`: registro do EP2 (`01-` a `35-`, incluindo `07b-`), roteiro da Swagger UI (`roteiro-swagger/`) e telas finais (`reauditoria-final/`).
