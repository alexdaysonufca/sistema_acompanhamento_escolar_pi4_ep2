# Descrição do Projeto, Inventário Físico e Volumetria — PI4-EP2

- **Projeto:** TrAcEs — Trilha de Acompanhamento Estudantil
- **Entregável:** Entregável Parcial 2 (EP2) — API RESTful Completa, Módulos Institucionais e Documentação OpenAPI
- **Disciplina:** Projeto Integrado IV `[ADS0039]` — Integração de Sistemas
- **Instituição:** Universidade Federal do Cariri (UFCA) — Centro de Educação a Distância (CEAD)
- **Curso:** Análise e Desenvolvimento de Sistemas (ADS)
- **Estudantes:** Antonio Alex Dayson Tomaz (`2023009790`) e Maria Alexsandra Tomaz (`2023018799`)
- **Data:** 14/12/2026

---

## 1. Propósito do Sistema TrAcEs

O **TrAcEs (Trilha de Acompanhamento Estudantil)** é um ecossistema escolar digital completo voltado à transparência pedagógica, prevenção da evasão escolar e gestão da educação inclusiva. No **Entregável Parcial 2 (EP2)**, o sistema combina uma **API RESTful completa** (`86` rotas / `150` operações OpenAPI 3.0.3), persistência durável em **SQLite 3 (`41` tabelas em modo `WAL`)**, autenticação **JWT HS256 / RBAC (`7` perfis)** e uma **interface web SPA acessível (`WCAG 2.1 AA`)** integrada a Secretaria Escolar, Recursos Humanos e Atendimento Educacional Especializado (AEE).

---

## 2. Estrutura Física do Repositório (`pi4-ep2`)

```text
c:\pi4-ep2/
├── .github/
│   └── workflows/
│       └── ci.yml                          # Pipeline CI GitHub Actions (backend-ci + frontend-ci)
├── .markdownlint.json                      # Regras de qualidade Markdown (0 alertas)
├── pytest.ini                              # Resolução universal pythonpath = backend
├── README.md                               # Guia oficial da API RESTful e Componente Extensionista
├── TESTES.md                               # Registro de testes HTTP, Pytest, Vitest e 30 evidências
├── scripts/
│   └── ci_local.py                         # Executor determinístico local de toda a esteira CI
├── backend/
│   ├── main.py                             # Ponto de entrada da API RESTful (porta 8000)
│   ├── requirements.txt                    # Dependências Python (Pytest)
│   ├── src/
│   │   ├── domain/                         # Entidades puras, enums e invariantes (models.py)
│   │   ├── application/                    # Casos de uso e auth (services.py, auth_service.py, aee_documents.py)
│   │   ├── infrastructure/                 # SQLite WAL (database.py, aee_repository.py, file_storage.py, schema.sql)
│   │   └── presentation/                   # HTTPServer, JWT/RBAC, validators, controllers, OpenAPI 3.0.3, seed_data
│   └── tests/
│       ├── conftest.py                     # Fixtures isoladas em diretórios temporários (tmp_path)
│       ├── unit/                           # 8 suítes unitárias (domínio, CPF, notas, validadores, Secretaria/RH/AEE)
│       └── integration/                    # 17 suítes de integração HTTP real, segurança, SQLite e persistência
├── frontend/
│   ├── package.json                        # Scripts: dev, typecheck, test (Vitest), build (Vite 6)
│   ├── vite.config.ts                      # Proxy /api, /docs, /openapi.json + config Vitest
│   ├── public/
│   │   ├── swagger.html                    # Espelho estático offline do Swagger UI
│   │   └── docs/                           # Espelho público renderizado no Modo Dev (pi2-ep2 .. pi4-ep2)
│   └── src/
│       ├── app/                            # App.tsx (roteamento hash, lazy loading, 7 perfis RBAC)
│       ├── assets/pictograms/pcd/          # 10 pictogramas oficiais PCD otimizados (128x128, 78,5 KB)
│       ├── services/                       # api.ts (cliente tipado + JWT + fallback)
│       ├── styles/                         # globals.css (tokens acessíveis, Alto Contraste AAA, mobile 375px)
│       └── features/
│           ├── parent/                     # Portal da Família e Estudante + AEE com isolamento LGPD
│           ├── teacher/                    # Portal Docente Regente + chamada/grade real + AEE Regente
│           ├── secretaria/                 # Cadastro completo ALU, contatos obrigatórios, emergência, laudos
│           ├── rh/                         # Recursos Humanos FUN, 25 cargos, terceirização, docente AEE/SRM
│           ├── aee/                        # Módulo AEE pleno (equipe, slots, busca/matrícula, PEI, sessões)
│           ├── shared/                     # Header, Footer, AccessibilityModal, ConfirmDialog, Pictogramas, DocsViewer
│           └── __tests__/                  # 5 suítes Vitest + Testing Library (55 testes automatizados)
└── docs/
    ├── swagger.html                        # Espelho estático offline da documentação OpenAPI 3.0.3
    ├── pi4-ep2/                            # Documentação oficial da entrega PI4-EP2 + 30 PNGs em evidencias/
    ├── pi4-ep1/                            # Histórico consolidado da entrega PI4-EP1
    └── pi2-ep2 .. pi3-ep3/                 # Histórico evolutivo completo do TrAcEs nos PIs anteriores
```

---

## 3. Volumetria Real Verificada do Código-Fonte (PI4-EP2)

Os números abaixo foram medidos diretamente sobre os diretórios versionados do repositório `pi4-ep2` (excluindo `node_modules/`, `.venv/`, `dist/` e arquivos temporários):

| Componente / Diretório | Arquivos | Linhas de Código | Tecnologia Principal |
| :--- | :---: | :---: | :--- |
| **Backend — Código-Fonte (`backend/src/`)** | `23` | `18.590` | Python `3.12` + SQL (`schema.sql`) |
| **Backend — Testes (`backend/tests/`)** | `28` (`25` suítes `test_*.py`) | `6.058` | Pytest (`215` testes aprovados) |
| **Frontend — Código-Fonte e Testes (`frontend/src/`)** | `78` (`10` suítes `.test.tsx`) | `27.993` | React `18.3.1` + TypeScript `5.x` + Tailwind `4` + Vitest (`55` testes) |
| **Total de Código-Fonte Medido** | **`129`** | **`52.641`** | Full-Stack Python + TypeScript |

---

## 4. Inventário Funcional dos Módulos Entregues

| Módulo | Rotas / Recursos Principais | Destaques Técnicos do EP2 |
| :--- | :--- | :--- |
| **Núcleo Acadêmico** | `/api/students`, `/api/parents`, `/api/classrooms`, `/api/teacher/*`, `/api/parent/*` | CRUD completo (`GET`/`POST`/`PUT`/`DELETE`), boletim anual, notas em lote, grade horária/chamada real e avisos com confirmação de leitura |
| **Secretaria Escolar** | `/api/secretaria/students/*` | Matrícula vitalícia `ALU-AAAA-NNNNNN`, `Telefone *` e `E-mail *` obrigatórios, **Contato de Emergência**, inclusão múltipla, laudos `SHA-256` e enturmação rápida |
| **Recursos Humanos** | `/api/rh/employees/*` | Matrícula funcional `FUN-AAAA-NNNNNN`, `25` cargos, CLT/efetivo/estágio/voluntário/terceirizado, disciplinas e marcação SRM/AEE |
| **Módulo AEE** | `/api/aee/*` | Busca de estudante por nome/matrícula, sincronia bidirecional AEE ↔ Secretaria, reserva atômica de slots (`409`), mensagens, materiais, sessões multi-filtro, PEI e Relatório Anual exportáveis (`HTML`/`DOC`/`MD`) |
| **Segurança & Documentação** | `/`, `/api/health`, `/api/auth/login`, `/docs`, `/apidocs/`, `/openapi.json`, `/apispec_1.json` | JWT HS256 + `PBKDF2-HMAC-SHA256`, RBAC `7` perfis, `86` rotas (`150` operações), `50` schemas OpenAPI 3.0.3 e Swagger UI `5.36.0` |
| **Acessibilidade & Qualidade** | `AccessibilityModal`, `DisabilityPictogramBadges`, `ConfirmDialog`, `ci_local.py` | `10` pictogramas oficiais PCD (`128×128`), Alto Contraste AAA (`>= 7:1`), mobile `375px`, `270` testes automatizados e `73` evidências PNG |
