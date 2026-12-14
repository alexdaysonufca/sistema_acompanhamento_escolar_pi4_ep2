# TrAcEs — Especificação Arquitetural de Software, API RESTful e Esteira CI/CD (PI4-EP2)

- **Projeto:** TrAcEs — Trilha de Acompanhamento Estudantil
- **Entregável:** Entregável Parcial 2 (EP2) — Arquitetura da API RESTful Completa, Módulos Institucionais e Inclusivos
- **Disciplina:** Projeto Integrado IV `[ADS0039]` — Integração de Sistemas
- **Instituição:** Universidade Federal do Cariri (UFCA) — Centro de Educação a Distância (CEAD)
- **Curso:** Análise e Desenvolvimento de Sistemas (ADS)
- **Estudantes:** Antonio Alex Dayson Tomaz (`2023009790`) e Maria Alexsandra Tomaz (`2023018799`)
- **Data:** 14/12/2026
- **Status da Arquitetura:** Consolidada e validada (`86` rotas / `150` operações OpenAPI 3.0.3 · `41` tabelas SQLite `WAL` · `JWT HS256` / RBAC `7` perfis · `215` Pytest + `55` Vitest = `270` testes · `WCAG 2.1 AA`)

---

## 1. Visão Geral da Arquitetura

O **TrAcEs** segue o estilo arquitetural **Cliente-Servidor Desacoplado** combinando **Clean Architecture em 4 camadas** no backend Python (`backend/src/`) com uma **Single Page Application (SPA)** modular em React 18 + TypeScript 5 + Vite 6 (`frontend/src/`). A comunicação ocorre exclusivamente por **API RESTful sobre HTTP/JSON**, documentada de forma viva no padrão **OpenAPI 3.0.3 / Swagger UI `5.36.0`**.

```mermaid
graph TD
    subgraph Client ["Frontend SPA (React 18 + Vite 6 + TypeScript 5)"]
        UI["7 Perfis RBAC + Hash Routing (#/perfil/tela)"]
        A11Y["Barra e Central de Acessibilidade (WCAG 2.1 AA / AAA)"]
        PIC["10 Pictogramas Oficiais PCD (128x128)"]
        API_CLIENT["Cliente HTTP Tipado (frontend/src/services/api.ts)"]
    end

    subgraph API ["Camada HTTP RESTful + OpenAPI 3.0.3 (Porta 8000)"]
        HTTP["ThreadingHTTPServer + Gzip + Security Headers + Limite 8MB"]
        AUTH["JWT HS256 + PBKDF2-HMAC-SHA256 + RBAC 7 Perfis"]
        VAL["Validação Centralizada (validators.py: 400/404/409/413)"]
        SWAGGER["Swagger UI (/docs, /apidocs/) + Spec (/openapi.json, /apispec_1.json)"]
    end

    subgraph Core ["Clean Architecture (Backend Python 3.12)"]
        CTRL["Presentation: Controllers (Core, Secretaria, RH, AEE)"]
        APP["Application: Serviços e Auth (services.py, auth_service.py, aee_documents.py)"]
        DOM["Domain: Entidades Puras, Enums e Invariantes (models.py)"]
        INFRA["Infrastructure: Repositórios SQL Parametrizados + FileStorage SHA-256"]
    end

    subgraph Storage ["Persistência Local Durável"]
        SQLITE[("SQLite 3 (WAL + busy_timeout=5000ms) — 41 Tabelas · 24 Índices")]
        UPLOADS["Armazenamento Seguro de Laudos e Documentos (backend/uploads/)"]
    end

    UI --> API_CLIENT
    A11Y --> UI
    PIC --> UI
    API_CLIENT <-->|"JSON + Bearer JWT"| HTTP
    HTTP --> AUTH --> VAL --> CTRL
    SWAGGER <--> HTTP
    CTRL --> APP --> DOM
    APP --> INFRA
    INFRA --> SQLITE
    INFRA --> UPLOADS
```

---

## 2. Clean Architecture em 4 Camadas (Backend)

A regra de dependência aponta estritamente das camadas externas para o domínio central:

| Camada | Diretório / Arquivos Principais | Responsabilidades Arquiteturais |
| :--- | :--- | :--- |
| **1. Domínio** | `backend/src/domain/models.py` | Entidades puras (`Student`, `Parent`, `Teacher`, `Classroom`, `Assessment`, `Grade`, `Attendance`, `Employee`, `AEEStudentEnrollment`, `PEIPlan`, etc.), enums fortemente tipados (`Bimester`, `Shift`, `EmployeeRole`, `DisabilityCategory`, `AEEServiceRequestType`), validação algorítmica de CPF, e-mail, faixas numéricas e matrículas (`ALU-AAAA-NNNNNN`, `FUN-AAAA-NNNNNN`). |
| **2. Aplicação** | `backend/src/application/services.py`, `auth_service.py`, `aee_documents.py` | Orquestração de casos de uso: cálculo de médias ponderadas bimestrais e anuais, consolidação de boletins, enturmação com histórico, matrícula automática segura, autenticação `JWT HS256` / `PBKDF2-HMAC-SHA256`, geração de PEI/Relatório Anual em `HTML`/`DOC`/`MD` e sincronia bidirecional AEE ↔ Secretaria. |
| **3. Infraestrutura** | `backend/src/infrastructure/database.py`, `aee_repository.py`, `file_storage.py`, `schema.sql` | `DatabaseManager` thread-safe com `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON` e `busy_timeout=5000ms`; `41` tabelas e `24` índices; queries 100% parametrizadas (`?`); armazenamento validado de anexos com verificação de assinatura/tamanho e hash `SHA-256`. |
| **4. Apresentação** | `backend/src/presentation/server.py`, `validators.py`, `controllers.py`, `aee_controller.py`, `openapi_spec.py`, `openapi_aee.py`, `seed_data.py`, `serializers.py` | Servidor `ThreadingHTTPServer` com suporte a `GET`, `POST`, `PUT`, `DELETE` (`204` sem corpo), `HEAD` e `OPTIONS`; middleware JWT/RBAC; `FieldRule` + `validate_payload()`; compressão `gzip`; proteção contra Path Traversal em `/docs/`; inicialização idempotente `ensure_database_initialized()`. |

---

## 3. Segurança, Autenticação e Controle de Acesso (RBAC)

O módulo [`backend/src/application/auth_service.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/application/auth_service.py) implementa autenticação nativa sem dependências externas frágeis:

- **Criptografia de Senhas:** `PBKDF2-HMAC-SHA256` com salt por credencial armazenado na tabela `auth_credentials`.
- **Tokens JWT (`HS256`):** assinados com segredo configurável (`TRACES_JWT_SECRET`), expiração controlada e verificação de assinatura em tempo constante (`hmac.compare_digest`).
- **Modos Operacionais:** `TRACES_AUTH_MODE=enforced` (**padrão**: token obrigatório, `401` sem token e `403` para perfil sem permissão ou dado sem vínculo) e `TRACES_AUTH_MODE=demo` (sem autenticação obrigatória, ativado só explicitamente e restrito a `127.0.0.1`). As contas de demonstração existem apenas com `ENV=development`.
- **Autorização em duas camadas:** tabela de permissões por perfil (`PERMISSION_RULES`, em `auth_service.py`) e verificação por vínculo ([`access_control.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/access_control.py)): o responsável acessa apenas os dependentes e o estudante, apenas os próprios dados.
- **Segregação de 7 Perfis RBAC:**
  1. `PARENT` (Responsável Legal): consulta somente leitura de boletim/notas/frequência dos dependentes, confirmação de avisos e canal AEE restrito ao `student_id` vinculado (isolamento LGPD).
  2. `STUDENT` (Estudante): visualização própria de boletim, notas, frequência, avisos e interações AEE.
  3. `TEACHER` (Docente Regente): turmas, avaliações, notas em lote, grade horária/chamada real no SQLite, avisos e integração AEE para suas turmas.
  4. `SECRETARY` (Secretaria Escolar): gestão integral do dossiê de alunos, contatos obrigatórios, Contato de Emergência, inclusão, laudos e enturmação.
  5. `HR` (Recursos Humanos): cadastro e gestão de docentes e demais servidores (`25` cargos, vínculo, terceirização e atuação AEE/SRM).
  6. `AEE` (Equipe AEE): gestão plena de equipe, escalas, slots, agendamentos, busca e matrícula de alunos no AEE, sincronia de deficiências/laudos, sessões, PEI e Relatório Anual.
  7. `DEV` (Desenvolvedor / Avaliador): painel técnico com Swagger UI ao vivo, leitor de documentação Markdown/Mermaid, integrantes e arquitetura.
- **Proteções HTTP Adicionais:** cabeçalhos `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: no-referrer`, limite máximo de `8 MB` por requisição (`413 Payload Too Large`) e sanitização de caminho na entrega de documentos estáticos.

---

## 4. Arquitetura da API RESTful (`84` Rotas · `148` Operações)

A especificação OpenAPI 3.0.3 organiza as `150` operações em **`12` tags funcionais** e **`50` schemas** (`38/38` schemas de entrada com `additionalProperties: false`):

| # | Tag OpenAPI | Escopo Funcional | Verbos Suportados |
| :---: | :--- | :--- | :--- |
| 1 | `Sistema` | Status raiz (`GET /`) e healthcheck real SQLite (`GET /api/health`) | `GET` |
| 2 | `Autenticação` | Login com emissão de token JWT HS256 (`POST /api/auth/login`) | `POST` |
| 3 | `Estudantes` | CRUD completo de estudantes, boletim, notas e frequência | `GET`, `POST`, `PUT`, `DELETE` |
| 4 | `Responsáveis` | CRUD de responsáveis e vinculação socioafetiva N:N (`student_parent`) | `GET`, `POST`, `PUT`, `DELETE` |
| 5 | `Turmas` | CRUD de turmas, turnos, níveis e enturmação | `GET`, `POST`, `PUT`, `DELETE` |
| 6 | `Módulo Responsável` | Dependentes consolidados e mural de avisos com confirmação de leitura | `GET`, `POST` |
| 7 | `Módulo Docente` | Turmas, avaliações, notas/chamada em lote, grade horária/exceções e avisos | `GET`, `POST`, `PUT`, `DELETE` |
| 8 | `Secretaria` | Dossiê completo (`ALU-AAAA-NNNNNN`), contatos obrigatórios, Contato de Emergência, inclusão, laudos e enturmação rápida | `GET`, `POST`, `PUT`, `DELETE` |
| 9 | `Recursos Humanos` | Servidores (`FUN-AAAA-NNNNNN`), `25` cargos, terceirização, disciplinas e laudos | `GET`, `POST`, `PUT`, `DELETE` |
| 10 | `AEE - Gestão e Equipe` | Equipe AEE, escalas, tipos de suporte, matrícula por busca e sincronia com Secretaria | `GET`, `POST`, `PUT`, `DELETE` |
| 11 | `AEE - Agendamentos e Comunicação` | Slots de disponibilidade, reserva atômica (`409`), mensagens e materiais didáticos | `GET`, `POST`, `PUT`, `DELETE` |
| 12 | `AEE - PEI, Sessões e Inclusão` | Sessões multi-filtro, PEI, Relatório Anual (`HTML`/`DOC`/`MD`), práticas inclusivas e relatório do regente | `GET`, `POST`, `PUT`, `DELETE` |

---

## 5. Modelo Físico de Dados (SQLite 3 — `41` Tabelas e `24` Índices)

O banco [`backend/src/infrastructure/schema.sql`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/infrastructure/schema.sql) agrupa as `41` tabelas em 5 domínios relacionais íntegros:

| Domínio Relacional | Quantidade | Tabelas Principais |
| :--- | :---: | :--- |
| **Núcleo Escolar & Autenticação** | `15` | `students`, `parents`, `student_parent`, `teachers`, `teacher_subjects`, `classrooms`, `classroom_enrollments`, `assessments`, `grades`, `attendance`, `classroom_schedules`, `classroom_schedule_exceptions`, `auth_credentials`, `report_cards`, `announcements` |
| **Secretaria Escolar & Inclusão Discente** | `7` | `registration_sequences`, `student_profiles`, `student_learning_needs`, `student_disabilities`, `student_mobility_aids`, `student_accessibility_resources`, `student_guardians` |
| **Recursos Humanos & Servidores** | `5` | `employees`, `employee_disabilities`, `employee_mobility_aids`, `employee_accessibility_resources`, `employee_subjects` |
| **Anexos e Laudos Polimórficos** | `1` | `medical_reports` (metadados + hash `SHA-256` com limpeza coordenada em exclusões) |
| **Atendimento Educacional Especializado (AEE)** | `13` | `aee_professionals_schedule`, `aee_support_types`, `aee_student_enrollments`, `aee_student_schedules`, `aee_availability_slots`, `aee_appointments`, `aee_session_logs`, `aee_messages`, `aee_shared_documents`, `aee_pei_plans`, `aee_pei_annual_reports`, `aee_inclusive_practices`, `aee_final_strategy_reports` |

---

## 6. Arquitetura do Frontend SPA e Acessibilidade

A interface em `frontend/src/` foi organizada por domínio funcional (`features/`) com carregamento sob demanda (`React.lazy` + `Suspense`), reduzindo o bundle principal (`index-*.js` ~`374 kB`) e mantendo roteamento sincronizado via hash (`#/<perfil>/<tela>`):

- **`features/parent/`:** painel familiar, boletim, notas detalhadas, frequência, avisos e canal AEE familiar.
- **`features/teacher/`:** painel docente, grade horária e chamada real no SQLite, avaliações/notas em lote, avisos e canal AEE do regente.
- **`features/secretaria/` e `features/rh/`:** formulários institucionais estruturados com `InstitutionalFormBlocks.tsx`, validações inline, contatos obrigatórios e Contato de Emergência.
- **`features/aee/`:** módulo pleno da equipe AEE (`AEEScreen.tsx`), busca/matrícula por nome ou matrícula, PEI/Relatório Anual e barra de interação multiperfil (`AEEInteractionPanel.tsx`).
- **`features/shared/`:** `AppHeader`, `AppFooter`, `AccessibilityModal`, `ConfirmDialog`, `DisabilityPictogramBadges` (`10` pictogramas oficiais PCD em `frontend/src/assets/pictograms/pcd/`) e `MarkdownDocsViewer`.

---

## 7. Pipeline de Integração Contínua (GitHub Actions + `scripts/ci_local.py`)

```mermaid
flowchart LR
    TRIG["Push / PR / Local ci_local.py"] --> BE["Backend CI (Python 3.12)"]
    TRIG --> FE["Frontend CI (Node.js 22)"]

    subgraph BE_STEPS ["Validação Backend"]
        B1["compileall (Sintaxe)"] --> B2["Pytest: 215 testes (SQLite tmp_path)"]
        B2 --> B3["Relatório JUnit XML (reports/pytest-results.xml)"]
    end

    subgraph FE_STEPS ["Validação Frontend"]
        F1["npm ci"] --> F2["tsc --noEmit (0 erros)"]
        F2 --> F3["Vitest: 55 testes (10 suítes)"]
        F3 --> F4["vite build (produção)"]
    end

    BE --> B1
    FE --> F1
    B3 --> OK["Build & Qualidade 100% Aprovados (270 testes)"]
    F4 --> OK
```

Todo o fluxo é executável offline com `.\.venv\Scripts\python.exe scripts\ci_local.py` e espelhado no workflow [`.github/workflows/ci.yml`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/.github/workflows/ci.yml) sob runner `ubuntu-24.04` com privilégios mínimos (`permissions: contents: read`) e cancelamento automático de execuções obsoletas.
