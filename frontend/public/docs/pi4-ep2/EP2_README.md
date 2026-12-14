# TrAcEs — Guia Mestre do Entregável Parcial 2 (PI4-EP2)

[![CI - TrAcEs](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/actions/workflows/ci.yml/badge.svg)](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![OpenAPI](https://img.shields.io/badge/OpenAPI-3.0.3-6BA539?logo=openapiinitiative&logoColor=white)
![Swagger UI](https://img.shields.io/badge/Swagger_UI-5.36.0-85EA2D?logo=swagger&logoColor=black)
![SQLite](https://img.shields.io/badge/SQLite-3_WAL-003B57?logo=sqlite&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-22.20.0-339933?logo=node.js&logoColor=white)
![React](https://img.shields.io/badge/React-18.3.1-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9.3-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-6.3.5-646CFF?logo=vite&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4.1.12-06B6D4?logo=tailwindcss&logoColor=white)
![Testes](https://img.shields.io/badge/Testes-157_aprovados_(128_Pytest_%7C_29_Vitest)-2EA44F?logo=pytest&logoColor=white)
[![License](https://img.shields.io/badge/License-PolyForm_Noncommercial_1.0.0-1B4F8A)](https://polyformproject.org/licenses/noncommercial/1.0.0)

- **Projeto:** TrAcEs — Trilha de Acompanhamento Estudantil
- **Entregável:** Entregável Parcial 2 (EP2) — API RESTful Completa, Persistência Durável SQLite, Módulos Institucionais e Documentação OpenAPI / Swagger UI
- **Disciplina:** Projeto Integrado IV `[ADS0039]` — Integração de Sistemas
- **Instituição:** Universidade Federal do Cariri (UFCA) — Centro de Educação a Distância (CEAD)
- **Curso:** Análise e Desenvolvimento de Sistemas (ADS)
- **Estudantes:** Antonio Alex Dayson Tomaz (`2023009790`) e Maria Alexsandra Tomaz (`2023018799`)
- **Data:** 14/12/2026

> Para a versão completa com todos os exemplos JSON/`curl` e a tabela detalhada das `86` rotas, consulte também [`README.md`](README.md) (espelho fiel da raiz do repositório). Para o índice executivo de todos os artefatos desta entrega, veja [`EP2_INDICE.md`](EP2_INDICE.md).

---

## 1. Visão Geral da Evolução do EP1 para o EP2

No **EP1**, a equipe estabeleceu a fundação de qualidade e automação com Integração Contínua (GitHub Actions, `scripts/ci_local.py` e suíte inicial de testes). No **EP2**, o **TrAcEs** consolidou uma **API RESTful completa** sobre **Clean Architecture (4 camadas)** em Python 3.12 e um **Frontend SPA acessível** em React 18 + Vite 6 + TypeScript 5, abrangendo todo o ciclo acadêmico, administrativo e inclusivo:

- **API RESTful (`86` rotas · `150` operações):** verbos `GET`, `POST`, `PUT` e `DELETE` (`204 No Content` sem corpo), validação centralizada (`validators.py`), tratamento consistente de erros (`400`, `401`, `403`, `404`, `409`, `413`), compressão `gzip` e cabeçalhos de segurança HTTP.
- **Segurança e Perfis RBAC (`7` papéis):** autenticação real com `JWT HS256` e hash `PBKDF2-HMAC-SHA256` para `PARENT`, `STUDENT`, `TEACHER`, `SECRETARY`, `HR`, `AEE` e `DEV`.
- **Persistência Durável em SQLite 3 (`41` tabelas · `24` índices):** modo `WAL` com `busy_timeout=5000ms`, queries 100% parametrizadas (`?`), integridade referencial (`FOREIGN KEY`) e inicialização idempotente via `ensure_database_initialized()` (preservando registros após reinicialização do servidor).
- **Módulos Completos Entregues no EP2:**
  1. **Portal da Família e do Estudante:** boletim dos 4 bimestres, notas detalhadas (somente leitura), frequência com calendário tátil, mural de avisos com confirmação de leitura e acesso ao AEE com isolamento LGPD por `student_id`.
  2. **Portal Docente Regente:** gestão de turmas/disciplinas, criação e edição de avaliações, lançamento de notas em lote, grade horária real e chamada diária persistida no SQLite, mural de avisos e integração com o AEE (materiais acessíveis, práticas inclusivas e relatório final de estratégias).
  3. **Secretaria Escolar:** dossiê completo de estudantes com matrícula vitalícia `ALU-AAAA-NNNNNN`, contatos obrigatórios (`Telefone *` e `E-mail *`), **Contato de Emergência** (nome, telefone e parentesco), deficiências múltiplas, recursos de acessibilidade, upload/download seguro de laudos (`SHA-256`) e enturmação rápida.
  4. **Recursos Humanos (RH):** cadastro de docentes e servidores (`FUN-AAAA-NNNNNN`), `25` cargos, controle de vínculo/contrato/terceirização, disciplinas lecionadas e marcação de atuação em Sala de Recursos Multifuncionais (SRM) / AEE.
  5. **Atendimento Educacional Especializado (AEE):** gestão de equipe e escalas, reserva atômica de horários (`409` em caso de conflito), cadastro de estudantes no AEE via busca por nome/matrícula com sincronia bidirecional AEE ↔ Secretaria, registro de sessões com filtros múltiplos, Plano Educacional Individualizado (PEI) e Relatório Anual exportáveis em `HTML`, `DOC` e `MD`.
- **Acessibilidade Universal (`WCAG 2.1 AA`):** Barra de Acessibilidade + Central de Acessibilidade (`AccessibilityModal`), Modo Alto Contraste AAA (`>= 7:1`), ajuste de fonte (`80%`–`140%`), `ConfirmDialog` acessível (zero `window.alert`/`window.confirm`), responsividade mobile `375px` e **10 pictogramas oficiais PCD** (`frontend/src/assets/pictograms/pcd/`) exibidos junto ao nome dos estudantes com deficiência em todos os módulos.

---

## 2. Acesso Rápido à Documentação Interativa da API

Com o backend em execução na porta `8000`:

| Recurso | Endereço Local | Observação |
| :--- | :--- | :--- |
| **Rota Raiz de Status** | <http://127.0.0.1:8000/> | Resumo JSON da API e links de documentação |
| **Healthcheck SQLite** | <http://127.0.0.1:8000/api/health> | Verifica leitura ativa (`SELECT 1`) no banco SQLite |
| **Swagger UI Interativo** | <http://127.0.0.1:8000/docs> | Alias compatível em <http://127.0.0.1:8000/apidocs/> (`docExpansion: "none"`, `BearerAuth`) |
| **OpenAPI 3.0.3 (JSON)** | <http://127.0.0.1:8000/openapi.json> | Alias compatível em <http://127.0.0.1:8000/apispec_1.json> |
| **Espelho Offline Swagger** | `docs/swagger.html` | Consulta estática sem necessidade de subir o servidor |
| **Frontend SPA (perfil Desenvolvedor)** | <http://localhost:5173> | Botão **Entrar como Desenvolvedor** na tela de entrada; o menu exibe Swagger UI e este leitor de documentação |

---

## 3. Como Executar Localmente e Validar o Pipeline

### 3.1 Requisitos de Ambiente

- **Python `3.12+`** (com ambiente virtual `.venv` na raiz do repositório)
- **Node.js `22.x`** e **NPM `10+`**

### 3.2 Inicialização do Backend (API RESTful — Porta `8000`)

```powershell
# Windows (PowerShell)
.\.venv\Scripts\python.exe backend\main.py
```

```bash
# Linux / macOS
.venv/bin/python backend/main.py
```

Ao iniciar, `ensure_database_initialized()` cria o banco `backend/src/infrastructure/school.db` apenas se não existir, preservando todos os registros gravados via API entre reinicializações.

### 3.3 Inicialização do Frontend SPA (React 18 + Vite 6 — Porta `5173`)

```powershell
Set-Location frontend
npm ci
npm run dev
```

### 3.4 Execução Completa dos Testes e Pipeline CI Local

```powershell
# Pipeline completo: compileall + 215 Pytest + tsc --noEmit + 55 Vitest + vite build
.\.venv\Scripts\python.exe scripts\ci_local.py
```

Resultado validado no EP2:

- `python -m compileall -q backend/src backend/main.py` — **0 erros**
- `pytest -v --junitxml=reports/pytest-results.xml` — **`215` testes aprovados (`100%`)**
- `npm run typecheck` (`tsc --noEmit`) — **0 erros**
- `npm run test` (`vitest run`) — **`55` testes aprovados (`10` suítes, `100%`)**
- `npm run build` (`vite build`) — **build de produção gerado com lazy loading**

---

## 4. Componente Extensionista — Possíveis Usos da Nossa API

Em alinhamento com o caráter extensionista do Projeto Integrado IV na Universidade Federal do Cariri (UFCA), a API RESTful do TrAcEs foi concebida com contratos abertos (OpenAPI 3.0.3), zero dependências proprietárias pesadas e banco SQLite de baixo custo operacional, permitindo adoção prática em cenários comunitários reais:

1. **Escolas Públicas Municipais e Estaduais de Pequeno e Médio Porte:** digitalização de secretaria, controle de frequência, boletins e acompanhamento inclusivo (AEE/PEI) mesmo em laboratórios com hardware modesto ou conectividade intermitente.
2. **Projetos Sociais, ONGs e Reforços Escolares Comunitários:** uso imediato das rotas de cadastro de estudantes, frequência e avisos para acompanhar crianças e jovens em contraturno escolar e prestar contas de assiduidade às famílias.
3. **Núcleos de Acessibilidade e Salas de Recursos Multifuncionais (SRM/AEE):** organização centralizada de escalas de intérpretes de Libras, cuidadores, laudos médicos, agendamentos sem colisão (`409`) e emissão padronizada de PEI e relatórios anuais.
4. **Integração com Aplicativos Móveis e Portais de Transparência:** qualquer aplicativo externo (Android/iOS, bots de mensageria ou painéis municipais) pode consumir o contrato JSON em `/openapi.json` usando `BearerAuth` JWT, preservando validação centralizada e auditoria.

---

## 5. Navegação pelos Demais Documentos do PI4-EP2

- [`EP2_INDICE.md`](EP2_INDICE.md) — Índice executivo e indicadores consolidados.
- [`EP2_ARQUITETURA.md`](EP2_ARQUITETURA.md) — Arquitetura de software, diagramas Mermaid, `41` tabelas e pipeline CI.
- [`RELATORIO_FINAL_PI4_EP2.md`](RELATORIO_FINAL_PI4_EP2.md) — Relatório Final oficial do EP2.
- [`TESTES.md`](TESTES.md) — Roteiro manual na Swagger UI (`51` passos), suítes automatizadas e capturas da versão final.
- [`RELATORIO_ATENDIMENTO_REQUISITOS-pi4-ep2.md`](RELATORIO_ATENDIMENTO_REQUISITOS-pi4-ep2.md) — Matriz completa de atendimento aos requisitos.
- [`DESCRICAO_DO_PROJETO_pi4-ep2.md`](DESCRICAO_DO_PROJETO_pi4-ep2.md) — Inventário físico e volumetria real.
- [`RELATORIO_MVP_WEB_FUNCIONAL.md`](RELATORIO_MVP_WEB_FUNCIONAL.md) — Relatório executivo do sistema web funcional.
- [`relatorio_tecnologias_frontend_projeto.md`](relatorio_tecnologias_frontend_projeto.md) — Stack frontend, acessibilidade e testes Vitest.
- [`relatorio-arquitetura-ep2-v1.md`](relatorio-arquitetura-ep2-v1.md) — Síntese arquitetural da API, SQLite e CI.
