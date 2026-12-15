# TrAcEs — Trilha de Acompanhamento Estudantil (API RESTful — PI4 EP2)

[//]: # "Cópia gerada por scripts/sync_docs.py a partir de README.md. Edite o original."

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
![Testes](https://img.shields.io/badge/Testes-270_aprovados_(215_Pytest_%7C_55_Vitest)-2EA44F?logo=pytest&logoColor=white)
[![License](https://img.shields.io/badge/License-PolyForm_Noncommercial_1.0.0-1B4F8A)](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/LICENSE)

- **Projeto:** TrAcEs — Trilha de Acompanhamento Estudantil
- **Entregável Atual:** Entregável Parcial 2 (EP2) — API RESTful Completa, Validação, Persistência SQLite e Documentação OpenAPI / Swagger UI
- **Disciplina:** Projeto Integrado 4 (Integração de Sistemas)
- **Docente:** Prof. Allysson Allex Araújo
- **Tutor:** Mário Francisco de Lima
- **Instituição:** Universidade Federal do Cariri (UFCA) — Curso de Análise e Desenvolvimento de Sistemas
- **Estudantes:** Antonio Alex Dayson Tomaz e Maria Alexsandra Tomaz
- **Data:** 14/12/2026
- **Status do Projeto:** API RESTful com **86 rotas (150 operações)** `GET`, `POST`, `PUT` e `DELETE` funcionais + **autenticação JWT HS256 com 7 perfis e controle de acesso por perfil e por vínculo** (Seção 1.3) · Persistência durável em SQLite 3 (`41` tabelas em modo `WAL`, incluindo **Secretaria**, **Recursos Humanos**, **AEE**, **Contatos Obrigatórios** e **Contato de Emergência**) · **215 testes Pytest e 55 testes Vitest aprovados (270 no total)** · Frontend SPA React 18 + Vite 6 responsivo (`375px`–`1280px`), modo de alto contraste e **10 pictogramas oficiais PCD**, tendo como meta a conformidade com a WCAG 2.1 nível AA · CI local (`scripts/ci_local.py`) e GitHub Actions aprovados (`backend-ci` e `frontend-ci`, executados a cada *push*)

**Documentação Complementar:** [Relatório Final do EP2](RELATORIO_FINAL_PI4_EP2.md) · [Índice Executivo do EP2](EP2_INDICE.md) · [Registro de Testes e Persistência](TESTES.md) · [Documentação Estática Swagger](../swagger.html)

---

## Como Avaliar a API em 5 Passos

1. **Inicie a API** na raiz do projeto: `python backend/main.py` (instalação completa na [Seção 3.2](#32-iniciar-o-backend-restful-api--swagger-ui--sqlite)). Na primeira execução, o banco é criado com dados de exemplo: estudantes, notas, frequência, avisos, Secretaria, RH e AEE (professora, PEI, horários e vagas).
2. **Abra o Swagger UI:** <http://127.0.0.1:8000/docs>.
3. **Obtenha o token:** expanda **Autenticação → `POST /api/auth/login`**, clique em **Try it out** e depois em **Execute**. O exemplo já preenchido usa a conta `dev@traces.edu.br` (senha `traces123`), que tem acesso a todas as rotas. Copie o valor de `token` da resposta.
4. **Autorize:** clique em **Authorize** (cadeado no topo da página), cole o token e confirme. O token vale por 24 horas e permanece salvo se a página for recarregada.
5. **Teste qualquer rota** com **Try it out → Execute**. Sem o passo 4, as rotas respondem `401` com a orientação de como obter o token.

Para testar pela linha de comando, use os exemplos `curl` da [Seção 2](#2-exemplos-de-requisição-e-resposta-da-api); para testar com outros perfis (responsável, estudante, docente, Secretaria, RH e AEE), use as contas da [Seção 2.0](#20-obter-o-token-de-acesso-post-apiauthlogin).

---

## 1. Visão Geral da API RESTful e Documentação Interativa

O **TrAcEs** é uma plataforma digital de acompanhamento escolar que integra famílias, docentes e secretaria para prevenir a evasão escolar e monitorar o rendimento acadêmico em tempo real. No **Entregável Parcial 2 (EP2)**, o backend em **Python 3.12** sob **Clean Architecture (4 camadas)** consolida uma **API RESTful completa** com suporte semântico aos verbos **`GET`**, **`POST`**, **`PUT`** e **`DELETE`**, validação centralizada de entradas (`backend/src/presentation/validators.py`), persistência transacional em **SQLite 3** (preservando registros entre reinicializações do servidor) e documentação interativa viva no padrão **OpenAPI 3.0.3 / Swagger UI**.

### 1.1 Links da Documentação da API

Após iniciar o backend localmente na porta `8000` (veja a [Seção 3](#3-como-executar-localmente-e-testar-a-api)), acesse:

- **Swagger UI Interativo (ao vivo):** <http://127.0.0.1:8000/docs> (alias compatível: <http://127.0.0.1:8000/apidocs/>)
- **Especificação OpenAPI 3.0.3 (JSON):** <http://127.0.0.1:8000/openapi.json> (alias compatível: <http://127.0.0.1:8000/apispec_1.json>)
- **Rota Inicial de Status:** <http://127.0.0.1:8000/> e <http://127.0.0.1:8000/api/health>
- **Versão Estática Offline (sem precisar subir o servidor):** [`docs/swagger.html`](../swagger.html)
- **Integração na Interface Web (perfil Desenvolvedor):** acesse <http://localhost:5173>, clique em **Entrar como Desenvolvedor** (ou entre com `dev@traces.edu.br` / `traces123`) e use **API Swagger** e **Docs Markdown** no menu.

### 1.2 Mapa Completo de Endpoints (`86` caminhos · `150` operações)

Todas as respostas utilizam JSON (`Content-Type: application/json; charset=utf-8`), com exceção da interface HTML do Swagger UI, das exportações (PEI e relatórios em HTML, DOC ou Markdown), dos downloads de laudos e documentos e das operações `DELETE` bem-sucedidas, que retornam **`204 No Content` sem corpo (`0` bytes)**. A API exige `Authorization: Bearer <token>` (esquema `BearerAuth`), obtido em `POST /api/auth/login` com e-mail e senha (veja as contas de demonstração na [Seção 2.0](#20-obter-o-token-de-acesso-post-apiauthlogin)). Somente `/`, `/api/health`, a documentação (`/docs`, `/apidocs/`, `/openapi.json`, `/apispec_1.json`) e o login são públicos; as permissões de cada perfil estão na [Seção 1.3](#13-perfis-e-permissões-de-acesso). Além dos códigos de cada tabela, toda rota protegida pode responder `401` (sem token) e `403` (perfil ou vínculo sem permissão), qualquer rota responde `400` a um parâmetro de consulta que não aceita, e toda operação com corpo pode responder `413` (corpo acima de 8 MB) e `415` (corpo que não é `application/json`).

#### Sistema e Autenticação

| Método | Rota | Descrição | Códigos HTTP |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Rota raiz de status e links da documentação da API | `200`, `400` |
| `GET` | `/api/health` | Healthcheck real com verificação ativa de leitura SQLite (`SELECT 1`) | `200`, `400`, `503` |
| `POST` | `/api/auth/login` | Autenticação com e-mail e senha; devolve token JWT HS256 com o perfil da conta (`PARENT`, `STUDENT`, `TEACHER`, `SECRETARY`, `HR`, `AEE`, `DEV`) | `200`, `400`, `401`, `403` |
| `GET` | `/api/auth/me` | Usuário identificado pelo token da sessão atual | `200`, `400`, `401` |

#### Estudantes, Responsáveis e Turmas (CRUD Completo)

| Método | Rota | Descrição | Códigos HTTP |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/students` | Lista todos os estudantes ativos ordenados por nome | `200`, `400` |
| `POST` | `/api/students` | Cadastra um novo estudante validando e-mail e matrícula única | `201`, `400`, `409` |
| `GET` | `/api/students/{student_id}` | Consulta um estudante específico pelo ID | `200`, `400`, `404` |
| `PUT` | `/api/students/{student_id}` | Atualiza os dados do estudante preservando o ID | `200`, `400`, `404` |
| `DELETE` | `/api/students/{student_id}` | Exclui o estudante do SQLite (sem corpo) | `204`, `400`, `404` |
| `GET` | `/api/parents` | Lista responsáveis e IDs de estudantes vinculados | `200`, `400` |
| `POST` | `/api/parents` | Cadastra responsável validando e-mail e CPF | `201`, `400`, `409` |
| `GET` | `/api/parents/{parent_id}` | Consulta responsável por ID | `200`, `400`, `404` |
| `PUT` | `/api/parents/{parent_id}` | Atualiza responsável preservando o ID | `200`, `400`, `404` |
| `DELETE` | `/api/parents/{parent_id}` | Exclui responsável do SQLite (sem corpo) | `204`, `400`, `404` |
| `POST` | `/api/parents/{parent_id}/students/{student_id}` | Cria vínculo familiar N:N entre responsável e estudante | `201`, `400`, `404`, `409` |
| `DELETE` | `/api/parents/{parent_id}/students/{student_id}` | Remove vínculo familiar N:N (sem corpo) | `204`, `400`, `404` |
| `GET` | `/api/classrooms` | Lista todas as turmas escolares | `200`, `400` |
| `POST` | `/api/classrooms` | Cadastra nova turma validando turno e nível de ensino | `201`, `400`, `404`, `409` |
| `GET` | `/api/classrooms/{classroom_id}` | Consulta turma por ID | `200`, `400`, `404` |
| `PUT` | `/api/classrooms/{classroom_id}` | Atualiza turma preservando o ID | `200`, `400`, `404` |
| `DELETE` | `/api/classrooms/{classroom_id}` | Exclui turma sem matrículas vinculadas (sem corpo) | `204`, `400`, `404`, `409` |

#### Módulo do Responsável Legal (Consultas Acadêmicas)

| Método | Rota | Descrição | Códigos HTTP |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/parent/dependents` | Resumo de médias, frequência e alertas preventivos dos dependentes | `200`, `400` |
| `GET` | `/api/students/{student_id}/report-card` | Emite boletim anual consolidado dos 4 bimestres | `200`, `400`, `404` |
| `GET` | `/api/students/{student_id}/assessments` | Consulta notas detalhadas por avaliação e média ponderada | `200`, `400`, `404` |
| `GET` | `/api/students/{student_id}/attendance` | Consulta calendário mensal de frequência e justificativas | `200`, `400`, `404` |
| `GET` | `/api/parent/announcements` | Lista avisos e comunicados direcionados ao responsável/aluno | `200`, `400` |
| `POST` | `/api/parent/announcements/{id}/read` | Confirma leitura de um comunicado com timestamp | `200`, `400`, `404` |

#### Módulo do Corpo Docente (Avaliações, Notas, Frequência e Avisos)

| Método | Rota | Descrição | Códigos HTTP |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/teacher/classes` | Lista turmas, disciplinas e alunos atribuídos ao docente | `200`, `400`, `404` |
| `GET` | `/api/teacher/assessments` | Lista avaliações por disciplina, bimestre e ano | `200`, `400` |
| `POST` | `/api/teacher/assessments/add` | Cria nova avaliação sequencial (`Avaliação N`) | `201`, `400`, `404` |
| `GET` | `/api/teacher/assessments/{id}` | Consulta avaliação específica por ID | `200`, `400`, `404` |
| `PUT` | `/api/teacher/assessments/{id}` | Edita título, tipo, peso, nota máxima e descrição da avaliação | `200`, `400`, `404` |
| `DELETE` | `/api/teacher/assessments/{id}` | Exclui avaliação sem notas vinculadas (sem corpo) | `204`, `400`, `404`, `409` |
| `GET` | `/api/teacher/classrooms/{classroom_id}/grades` | Consulta consolidada de avaliações e notas da turma por disciplina e ano | `200`, `400`, `404` |
| `POST` | `/api/teacher/grades/bulk` | Lança e publica notas em lote de forma atômica (respeitando `max_score` da avaliação) | `201`, `400`, `404` |
| `DELETE` | `/api/teacher/grades/{grade_id}` | Remove nota lançada por ID (sem corpo) | `204`, `400`, `404` |
| `GET` / `PUT` | `/api/teacher/schedules` | Consulta ou salva grade horária semanal por turma e disciplina no SQLite | `200`, `400`, `404` |
| `POST` / `DELETE` | `/api/teacher/schedules/exceptions` e `.../{exception_id}` | Cadastra ou remove exceção de calendário / carga horária | `201`, `204`, `400`, `404` |
| `GET` | `/api/teacher/attendance` | Consulta chamada diária gravada (incluindo falta parcial e justificativa) | `200`, `400`, `404` |
| `GET` | `/api/teacher/attendance/monthly` | Consulta a chamada do mês da turma e disciplina (registros por dia e por estudante) | `200`, `400`, `404` |
| `GET` | `/api/teacher/attendance/consolidated` | Consulta frequência consolidada mensal/anual real do SQLite (`P`, `F`, `FJ`) | `200`, `400`, `404` |
| `POST` | `/api/teacher/attendance/bulk` | Registra chamada diária em lote de forma atômica (data ISO-8601 e falta parcial) | `201`, `400` |
| `DELETE` | `/api/teacher/attendance/{attendance_id}` | Remove registro de frequência por ID (sem corpo) | `204`, `400`, `404` |
| `GET` | `/api/teacher/announcements` | Lista avisos com status de leitura pelos responsáveis | `200`, `400` |
| `POST` | `/api/teacher/announcements` | Cria e publica aviso com categoria, cargo e tags | `201`, `400`, `404` |
| `GET` | `/api/teacher/announcements/{id}` | Consulta aviso por ID | `200`, `400`, `404` |
| `PUT` | `/api/teacher/announcements/{id}` | Atualiza conteúdo, categoria ou tags de aviso existente | `200`, `400`, `404` |
| `DELETE` | `/api/teacher/announcements/{id}` | Remove aviso do SQLite (sem corpo) | `204`, `400`, `404` |

#### Módulo Secretaria (Discentes, Inclusão, Acessibilidade e Laudos)

| Método | Rota | Descrição | Códigos HTTP |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/secretaria/catalog` | Catálogos oficiais de deficiências, acessibilidade, saúde, UFs e turmas | `200`, `400` |
| `GET` | `/api/secretaria/students` | Lista dossiês completos com filtros por busca, turma, deficiência e acessibilidade | `200`, `400` |
| `POST` | `/api/secretaria/students` | Cadastra ficha completa gerando matrícula vitalícia `ALU-AAAA-NNNNNN` | `201`, `400`, `404`, `409` |
| `GET` | `/api/secretaria/students/{student_id}` | Consulta dossiê completo do aluno, responsáveis e laudos | `200`, `400`, `404` |
| `PUT` | `/api/secretaria/students/{student_id}` | Atualiza dossiê preservando a matrícula vitalícia imutável | `200`, `400`, `404`, `409` |
| `DELETE` | `/api/secretaria/students/{student_id}` | Exclui cadastro da Secretaria sem corpo (`409` se histórico protegido) | `204`, `400`, `404`, `409` |
| `POST` | `/api/secretaria/students/{student_id}/enrollments` | Matricula ou transfere de turma preservando a matrícula vitalícia (repetir a mesma turma no mesmo ano: `409`) | `201`, `400`, `404`, `409` |
| `GET` | `/api/secretaria/students/{student_id}/medical-report` | Lista metadados dos laudos ou baixa arquivo com `?report_id=` | `200`, `400`, `404` |
| `POST` | `/api/secretaria/students/{student_id}/medical-report` | Anexa laudo/atestado médico comprobatório (PDF, PNG, JPEG via Base64) | `201`, `400`, `404` |
| `DELETE` | `/api/secretaria/students/{student_id}/medical-report` | Remove laudo médico por `?report_id=` (ou o mais recente) | `204`, `400`, `404` |
| `DELETE` | `/api/secretaria/students/{student_id}/medical-report/{report_id}` | Remove laudo médico específico pelo ID | `204`, `400`, `404` |
| `GET` | `/api/secretaria/students/{student_id}/medical-report/{report_id}/download` | Download binário do laudo com `Content-Type` e `Content-Disposition` | `200`, `400`, `404` |

#### Módulo Recursos Humanos (Professores e Funcionários)

| Método | Rota | Descrição | Códigos HTTP |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/rh/catalog` | Catálogos oficiais dos `25` cargos, setores, vínculos, contratos e inclusão | `200`, `400` |
| `GET` | `/api/rh/employees` | Lista professores/funcionários com filtros por cargo, vínculo, contrato e AEE | `200`, `400` |
| `POST` | `/api/rh/employees` | Cadastra servidor gerando matrícula `FUN-AAAA-NNNNNN` e sincronizando docentes | `201`, `400`, `409` |
| `GET` | `/api/rh/employees/{employee_id}` | Consulta ficha funcional, contrato, AEE/Sala de Recursos e laudos | `200`, `400`, `404` |
| `PUT` | `/api/rh/employees/{employee_id}` | Atualiza ficha preservando matrícula `FUN-` e ressincronizando disciplinas | `200`, `400`, `404`, `409` |
| `DELETE` | `/api/rh/employees/{employee_id}` | Exclui servidor (`409` se docente vinculado a turma ativa) | `204`, `400`, `404`, `409` |
| `GET` | `/api/rh/employees/{employee_id}/medical-report` | Lista metadados dos laudos ou baixa arquivo com `?report_id=` | `200`, `400`, `404` |
| `POST` | `/api/rh/employees/{employee_id}/medical-report` | Anexa laudo/atestado médico comprobatório (PDF, PNG, JPEG via Base64) | `201`, `400`, `404` |
| `DELETE` | `/api/rh/employees/{employee_id}/medical-report` | Remove laudo médico por `?report_id=` (ou o mais recente) | `204`, `400`, `404` |
| `DELETE` | `/api/rh/employees/{employee_id}/medical-report/{report_id}` | Remove laudo médico específico do servidor pelo ID | `204`, `400`, `404` |
| `GET` | `/api/rh/employees/{employee_id}/medical-report/{report_id}/download` | Download binário do laudo do servidor | `200`, `400`, `404` |

#### Módulo Atendimento Educacional Especializado — AEE e Inclusão (`/api/aee/*`)

| Método | Rota | Descrição | Códigos HTTP |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/aee/catalog` | Catálogo de deficiências, equipe AEE, suportes, estudantes e turmas | `200`, `400` |
| `GET` | `/api/aee/professionals` | Lista equipe lotada no AEE, intérpretes de Libras, ledor, transcritor e SRM | `200`, `400` |
| `GET` / `POST` | `/api/aee/professionals/schedules` | Lista ou cadastra escala semanal de profissional do AEE (choque de horário: `409`) | `200`, `201`, `400`, `404`, `409` |
| `GET` / `PUT` / `DELETE` | `/api/aee/professionals/schedules/{schedule_id}` | Consulta, atualiza ou remove escala profissional do AEE | `200`, `204`, `400`, `404`, `409` |
| `GET` / `POST` | `/api/aee/support-types` | Lista ou cadastra tipos de atendimento/suporte e atividades | `200`, `201`, `400`, `409` |
| `GET` / `PUT` / `DELETE` | `/api/aee/support-types/{type_id}` | Consulta, atualiza ou remove tipo de suporte do AEE | `200`, `204`, `400`, `404` |
| `GET` / `POST` | `/api/aee/students` | Lista ou vincula estudantes atendidos pelo AEE | `200`, `201`, `400`, `404`, `409` |
| `GET` / `PUT` / `DELETE` | `/api/aee/students/{student_id}` | Ficha completa, atualização de vínculo ou remoção do AEE | `200`, `204`, `400`, `404` |
| `PUT` | `/api/aee/students/{student_id}/disability-profile` | Edita deficiências, locomoção, aprendizagem e acessibilidade em sincronia com Secretaria | `200`, `400`, `404` |
| `GET` / `POST` / `DELETE` | `/api/aee/students/{student_id}/medical-report` | Gerencia laudos médicos do aluno via AEE em sincronia com Secretaria | `200`, `201`, `204`, `400`, `404` |
| `GET` | `/api/aee/students/{student_id}/medical-report/{report_id}/download` | Download binário do laudo médico compartilhado | `200`, `400`, `404` |
| `GET` / `POST` | `/api/aee/student-schedules` | Grade semanal fixa de atendimentos dos alunos no AEE (choque de horário: `409`) | `200`, `201`, `400`, `404`, `409` |
| `GET` / `PUT` / `DELETE` | `/api/aee/student-schedules/{item_id}` | Consulta, atualiza ou remove horário semanal de atendimento | `200`, `204`, `400`, `404`, `409` |
| `GET` / `POST` | `/api/aee/slots` | Disponibiliza horários abertos para chamados de reunião, atendimento e intérprete | `200`, `201`, `400`, `404` |
| `GET` / `PUT` / `DELETE` | `/api/aee/slots/{slot_id}` | Consulta, atualiza ou remove slot disponibilizado | `200`, `204`, `400`, `404` |
| `GET` / `POST` | `/api/aee/appointments` | Solicita agendamento com reserva atômica (retorna `409` se slot já ocupado) | `200`, `201`, `400`, `404`, `409` |
| `GET` / `PUT` / `DELETE` | `/api/aee/appointments/{appointment_id}` | Confirma, responde, conclui ou exclui agendamento | `200`, `204`, `400`, `404` |
| `GET` / `POST` | `/api/aee/messages` | Troca de mensagens entre famílias, estudantes, regentes e equipe AEE | `200`, `201`, `400`, `404` |
| `POST` / `DELETE` | `/api/aee/messages/{message_id}` e `.../read` | Marca mensagem como lida (`POST .../read`) ou exclui | `200`, `204`, `400`, `404` |
| `GET` / `POST` | `/api/aee/documents` | Envia laudos ou materiais didáticos (`PDF`, `PNG`, `JPEG`, `TXT` ou `DOCX`) p/ acessibilização | `200`, `201`, `400`, `404` |
| `GET` / `PUT` / `DELETE` | `/api/aee/documents/{doc_id}` e `.../download` | Baixa documento ou atualiza status (`PENDENTE`, `EM_ADAPTACAO` ou `ACESSIBILIZADO`) | `200`, `204`, `400`, `404` |
| `GET` / `POST` | `/api/aee/sessions` e `/api/aee/sessions/{session_id}` | CRUD de atendimentos realizados (data, bimestre, semestre, evolução) | `200`, `201`, `204`, `400`, `404` |
| `GET` | `/api/aee/reports/attendances` | Relatório multi-filtro (aluno, turma, série, ano, mês, bimestre, semestre, deficiência) | `200`, `400` |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/aee/pei` e `/api/aee/pei/{pei_id}` | CRUD completo do Plano Educacional Individualizado (PEI); um PEI por estudante e ano (`409`) | `200`, `201`, `204`, `400`, `404`, `409` |
| `GET` | `/api/aee/pei/{pei_id}/export` | Gera arquivo exportável do PEI (`?format=html`, `doc` ou `md`) | `200`, `400`, `404` |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/aee/pei-annual-reports` e `.../{report_id}` | CRUD do Relatório Anual do PEI e download via `.../export` (`?format=html`, `doc` ou `md`) | `200`, `201`, `204`, `400`, `404` |
| `GET` | `/api/aee/teacher/students-with-disabilities` | Lista alunos com deficiência nas turmas do professor regente e seu PEI | `200`, `400` |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/aee/inclusive-practices` e `.../{practice_id}` | Registro de práticas educacionais acessíveis do professor regente | `200`, `201`, `204`, `400`, `404` |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/aee/final-strategy-reports` e `.../export` | Relatório Final de Estratégias Acessíveis com exportação `HTML`, `DOC` ou `MD` | `200`, `201`, `204`, `400`, `404` |

---

### 1.3 Perfis e Permissões de Acesso

O controle de acesso tem duas camadas, aplicadas em todas as rotas:

1. **Por perfil:** cada operação informa, no Swagger UI, os perfis autorizados. Sem token, a resposta é `401`; com perfil não autorizado, `403`.
2. **Por vínculo:** o **responsável** (`PARENT`) só acessa os próprios dependentes e o **estudante** (`STUDENT`) só acessa os próprios dados — boletim, notas, frequência, avisos, ficha e documentos do AEE. Nas listagens, a API devolve apenas os registros permitidos; ao pedir um estudante sem vínculo, responde `403`.

| Área | Consultar | Cadastrar, alterar e excluir |
| :--- | :--- | :--- |
| Estudantes e responsáveis (cadastro base) | `PARENT` e `STUDENT` (só os vinculados), `TEACHER`, `SECRETARY`, `AEE`, `DEV` | `SECRETARY`, `DEV` |
| Boletim, notas e frequência do estudante | `PARENT` e `STUDENT` (só os vinculados), `TEACHER`, `SECRETARY`, `AEE`, `DEV` | — |
| Diário do docente (avaliações, notas, chamada, horários e avisos) | `TEACHER`, `SECRETARY`, `AEE`, `DEV` | `TEACHER`, `DEV` |
| Secretaria Escolar (fichas e enturmação) | `SECRETARY`, `AEE`, `DEV` | `SECRETARY`, `DEV` |
| Laudos médicos de estudantes | `SECRETARY`, `AEE`, `DEV` e o responsável vinculado (cada *download* é registrado no log) | `SECRETARY` ou `AEE` (conforme o módulo), `DEV` |
| Recursos Humanos | `HR`, `DEV` | `HR`, `DEV` |
| AEE — agendamentos, mensagens e documentos | Família (só os vinculados), `TEACHER`, `SECRETARY`, `AEE`, `DEV` | Criar: família, `TEACHER`, `AEE`; confirmar, concluir ou responder agendamento: `AEE`, `DEV` (quem solicitou pode apenas **cancelar**); excluir mensagem: quem enviou, `AEE`, `DEV` |
| AEE — gestão, sessões, PEI e relatórios | `AEE`, `TEACHER`, `SECRETARY`, `DEV` (a família consulta o PEI e os horários dos próprios estudantes) | `AEE`, `DEV` (práticas inclusivas e relatório final também `TEACHER`) |

Em agendamentos, mensagens e documentos do AEE, o autor (`requester_role`/`sender_role` e `requester_id`/`sender_id`) é sempre o usuário do token, mesmo que o corpo da requisição informe outro valor.

**Modos de autenticação** (variável `TRACES_AUTH_MODE`):

- `enforced` (**padrão**): token obrigatório, como descrito acima.
- `demo`: aceita requisições sem token, para testes locais rápidos. Só é ativado explicitamente e, nesse modo, o servidor escuta apenas em `127.0.0.1`.

**Contas de demonstração:** criadas pela carga inicial apenas com `ENV=development` (padrão). Com `ENV=production`, não são criadas e as existentes são desativadas. Defina também `TRACES_JWT_SECRET` com um segredo próprio fora do ambiente local.

**Nome da escola nos documentos:** o PEI e os relatórios exportados usam a variável `TRACES_SCHOOL_NAME` (ex.: `TRACES_SCHOOL_NAME="EMEF Padre Cícero"`). Sem ela, aparece o nome de demonstração "Escola Municipal TrAcEs".

**Regras de integridade** (a API responde `400` ou `409` com a explicação):

- Chamada em lote: todos os estudantes precisam ter matrícula ativa na turma informada; se algum não tiver, nada é gravado.
- AEE: vagas só a partir de hoje e de segunda a sábado; horários da equipe dentro do turno (Manhã 06h–12h, Tarde 12h–18h, Noite 18h–23h); sessões, PEI e relatório anual exigem o estudante incluído no AEE, e sessões não podem ter data futura; reincluir quem já está em atendimento devolve `409`.
- Cadastros: estudante entre 3 e 25 anos; funcionário com 16 anos ou mais; ano da turma no formato "9º Ano"; subopção de deficiência só para visual e surdez; textos com tamanho máximo (nomes 120, títulos 150, justificativas 1.000 e demais textos 5.000 caracteres, publicados como `maxLength` na OpenAPI).
- Responsáveis: quando a mãe ou o pai é também o responsável legal, há um único registro com `is_legal_guardian: true` (um `RESPONSAVEL_LEGAL` com o mesmo CPF é unificado automaticamente).
- Nomes não aceitam os caracteres `<` e `>`.

**Convenções da API** (iguais em todos os módulos):

- **`PUT` é atualização parcial:** envie só os campos que mudam (ex.: `PUT /api/parents/1` com `{"phone": "(88) 97777-0002"}`); os demais mantêm o valor atual. Campos obrigatórios não aceitam `null` nem texto vazio. Registro inexistente responde `404` antes de qualquer validação do corpo.
- **Parâmetros de consulta:** um parâmetro que a rota não aceita responde `400` com a lista dos aceitos (ex.: `?search=` em vez de `?q=`). A busca `q` ignora acentos e maiúsculas (`joao`, `JOÃO` e `João` encontram o mesmo estudante). As listagens da Secretaria e do RH aceitam `page` e `limit`.
- **Enturmação:** `201` ao matricular ou transferir; repetir a mesma turma no mesmo ano responde `409`.
- **Catálogos:** cada item com `code` traz `label` em português, e `labels` reúne os rótulos das listas de códigos.
- **Corpo acima de 8 MB:** `413` com mensagem em JSON (também sem token: o servidor lê o corpo antes de responder). Corpo que não é `application/json`: `415`.
- **Swagger:** toda operação tem `operationId`, e os exemplos de corpo funcionam sem edição numa instalação nova.

### 1.4 Requisitos do EP2 e Como Foram Atendidos

| Requisito do EP2 | Como foi atendido no TrAcEs | Onde verificar | Situação |
| :--- | :--- | :--- | :--- |
| API RESTful com todas as rotas do projeto funcionais | `86` caminhos (`150` operações) com `GET`, `POST`, `PUT` e `DELETE` cobrindo estudantes, responsáveis, turmas, docentes, Secretaria, Recursos Humanos e AEE, com persistência em SQLite e autenticação JWT para os 7 perfis | [Seção 1.2](#12-mapa-completo-de-endpoints-86-caminhos--150-operações) e [Seção 2](#2-exemplos-de-requisição-e-resposta-da-api) | Atendido |
| Documentação de toda a API (rotas, recursos etc.) | Especificação **OpenAPI 3.0.3** exibida no Swagger UI ao vivo (`/docs` e `/apidocs/`), em JSON (`/openapi.json` e `/apispec_1.json`) e em versão offline ([`docs/swagger.html`](../swagger.html)). Cada operação tem descrição, *tag*, parâmetros de caminho `integer` obrigatórios, corpo com tipos, campos obrigatórios e exemplos, e códigos de resposta (`200`, `201`, `204`, `400`, `401`, `403`, `404`, `409`, `413` e `415`) | [Seção 1.1](#11-links-da-documentação-da-api) | Atendido |
| README com instruções claras de como testar a API, exemplos de requisição e resposta, link para a documentação e instruções para executá-la localmente | Links da documentação, exemplos `curl` com o JSON enviado e a resposta esperada, execução local do backend e do frontend e as formas de teste (Pytest, Vitest, CI local e Swagger UI) | [Seções 1.1](#11-links-da-documentação-da-api), [2](#2-exemplos-de-requisição-e-resposta-da-api) e [3](#3-como-executar-localmente-e-testar-a-api) | Atendido |
| Componente Extensionista: seção *"Possíveis usos da nossa API"* | Cinco cenários reais: escolas públicas de pequeno porte, cursos livres, projetos sociais, integração com chatbots e redes de educação inclusiva | [Seção 4](#4-componente-extensionista---possíveis-usos-da-nossa-api) | Atendido |
| Uso adequado dos métodos HTTP (critério de avaliação) | `GET` consulta (`200`), `POST` cadastra (`201`), `PUT` atualiza preservando o `id` (`200`) e `DELETE` exclui com `204` sem corpo; `400` com erros por campo e `404` com a mesma mensagem em consulta, atualização e exclusão | [Seção 2.6](#26-tratamento-padronizado-de-erros-400-bad-request-e-404-not-found) | Atendido |

### 1.5 Decisões Técnicas da Equipe

Além dos requisitos, a equipe tomou as decisões técnicas abaixo para dar continuidade à arquitetura construída desde o EP1 (Clean Architecture em 4 camadas, pipeline de CI e frontend integrado):

| Tema | Decisão adotada | Motivo |
| :--- | :--- | :--- |
| Servidor HTTP | Biblioteca padrão do Python (`http.server.ThreadingHTTPServer`), com roteamento próprio em [`server.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/server.py) e controladores separados por módulo, sem framework web externo | Preserva a arquitetura em camadas e os testes do EP1 e mantém a API sem dependências de execução |
| Ambiente e dependências | Ambiente virtual `.venv` e `pip install -r backend/requirements.txt`; só os testes usam bibliotecas externas (Pytest) | A API roda com qualquer Python `3.10+`, sem instalar pacotes |
| Documentação | Especificação **OpenAPI 3.0.3** escrita em [`openapi_spec.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_spec.py) e [`openapi_aee.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_aee.py), exibida pelo Swagger UI `5.36.0`, também nos endereços `/apidocs/` e `/apispec_1.json`, usados por ferramentas Swagger | Esquemas de entrada com `required`, `minLength`, `enum` e `additionalProperties: false` (`38/38`); nos esquemas de atualização parcial (`PUT`), nenhum campo é obrigatório, e a descrição explica o motivo (a OpenAPI 3.0.3 não aceita `required` vazio) |
| Persistência | SQLite em modo `WAL`, [`schema.sql`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/infrastructure/schema.sql) com 41 tabelas, SQL parametrizado (`?`) e `ensure_database_initialized()`, que só cria o banco quando ele não existe. O arquivo fica em `backend/src/infrastructure/school.db`, fora do versionamento pelo padrão `*.db` do [`.gitignore`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/.gitignore) | Os dados cadastrados permanecem entre reinicializações do servidor |
| Validação e respostas | [`validators.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/validators.py) reutilizado pelas rotas: campos obrigatórios, nulos, tipos, textos vazios e campos não permitidos, com `400`, mensagem geral e erros por campo; operação recusada não grava nada | Contrato previsível para quem consome a API |
| Registro de testes | [`TESTES.md`](TESTES.md) com o roteiro manual de 51 passos pela Swagger UI (operação, JSON enviado, resultado esperado, status observado, sucesso ou falha e capturas) e as suítes automatizadas | Cada comportamento da API pode ser conferido e repetido |

O Relatório Final detalha a decisão sobre o servidor HTTP na Seção 6.2.

## 2. Exemplos de Requisição e Resposta da API

Os exemplos usam `curl` em um terminal Bash (Linux, macOS, WSL ou Git Bash no Windows) e o `python` do ambiente do projeto, com o backend em execução (veja a [Seção 3](#3-como-executar-localmente-e-testar-a-api)). Cada comando traz, na linha de comentário anterior, o status HTTP esperado.

- **Execute na ordem:** o passo 2.0 gera o token (`$TOKEN`) usado pelos demais; o passo 2.2 gera o identificador do estudante (`$STUDENT_ID`) usado em 2.3 e 2.4; o passo 2.8 cadastra uma professora do AEE (`$EMPLOYEE_ID`) usada no PEI do passo 2.9.
- **Use sempre o `id` devolvido pela API:** os identificadores variam conforme os registros já existentes no banco. Os valores mostrados nas respostas abaixo são apenas ilustrativos.
- **Executar o mesmo cadastro duas vezes** devolve `409 Conflict` (CPF, e-mail ou matrícula já cadastrados) — comportamento esperado.

### 2.0 Obter o Token de Acesso (`POST /api/auth/login`)

A carga inicial do banco cria **contas de demonstração** para os 7 perfis, todas com a senha `traces123`:

| Perfil (`role`) | E-mail | Uso típico |
| :--- | :--- | :--- |
| `PARENT` | `maria.silva@email.com` | Responsável (portal da família) |
| `STUDENT` | `joao.silva@aluno.escola.edu.br` | Estudante |
| `TEACHER` | `carlos.mendes@escola.edu.br` | Docente regente |
| `AEE` | `aee@escola.edu.br` | Equipe de Atendimento Educacional Especializado |
| `SECRETARY` | `secretaria@escola.edu.br` | Secretaria Escolar |
| `HR` | `rh@escola.edu.br` | Recursos Humanos |
| `DEV` | `dev@traces.edu.br` | Desenvolvedor (acesso a todas as rotas) |

Os exemplos usam a conta `DEV`, que tem acesso a todas as rotas:

```bash
# Esperado: 200 OK
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "dev@traces.edu.br", "password": "traces123", "role": "DEV"}' \
  | python -c "import sys, json; print(json.load(sys.stdin)['token'])")
echo "$TOKEN"
```

No PowerShell, o equivalente é:

```powershell
$TOKEN = (Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/auth/login `
  -ContentType "application/json" `
  -Body '{"email": "dev@traces.edu.br", "password": "traces123", "role": "DEV"}').token
```

Resposta (`200 OK`, token abreviado):

```json
{
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "Bearer",
  "auth_mode": "enforced",
  "user": {
    "id": 1,
    "name": "Desenvolvedor TrAcEs",
    "email": "dev@traces.edu.br",
    "role": "DEV"
  }
}
```

> **Token obrigatório:** todos os exemplos a seguir enviam `Authorization: Bearer $TOKEN`. Sem o token, a API responde `401`. O token vale por 24 horas; ao expirar, repita este passo.

### 2.1 Verificar Funcionamento Inicial (`GET /`)

Rota pública, sem token:

```bash
# Esperado: 200 OK
curl -i http://127.0.0.1:8000/
```

Resposta (`200 OK`):

```json
{
  "status": "ok",
  "mensagem": "API TrAcEs em funcionamento",
  "system": "TrAcEs — Trilha de Acompanhamento Estudantil API",
  "version": "1.0.0",
  "docs_url": "/docs",
  "apidocs_url": "/apidocs/",
  "openapi_url": "/openapi.json",
  "apispec_url": "/apispec_1.json"
}
```

### 2.2 Cadastrar Estudante (`POST /api/students`)

Campos obrigatórios: `name`, `registration`, `email` e `phone` (telefone brasileiro com DDD).

```bash
# Esperado: 201 Created
curl -i -X POST http://127.0.0.1:8000/api/students \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Lucas Oliveira",
    "registration": "2026099",
    "email": "lucas.oliveira@escola.edu.br",
    "phone": "(88) 99123-4567"
  }'
```

Resposta (`201 Created`):

```json
{
  "id": 13,
  "student_id": 13,
  "name": "Lucas Oliveira",
  "registration": "2026099",
  "email": "lucas.oliveira@escola.edu.br",
  "phone": "(88) 99123-4567",
  "active": true,
  "disabilities": []
}
```

Guarde o `id` devolvido para os próximos passos:

```bash
STUDENT_ID=13   # substitua pelo "id" devolvido no seu cadastro
```

### 2.3 Consultar e Atualizar Estudante (`GET` e `PUT /api/students/{id}`)

O `PUT` é parcial: envie só os campos que mudam (o exemplo abaixo envia todos, o que também funciona). O `id` vem apenas no caminho e é preservado.

```bash
# Esperado: 200 OK
curl -i http://127.0.0.1:8000/api/students/$STUDENT_ID \
  -H "Authorization: Bearer $TOKEN"

# Esperado: 200 OK
curl -i -X PUT http://127.0.0.1:8000/api/students/$STUDENT_ID \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Lucas Oliveira Santos",
    "registration": "2026099",
    "email": "lucas.santos@escola.edu.br",
    "phone": "(88) 99123-4567",
    "active": true
  }'
```

Resposta do `PUT` (`200 OK`):

```json
{
  "id": 13,
  "student_id": 13,
  "name": "Lucas Oliveira Santos",
  "registration": "2026099",
  "email": "lucas.santos@escola.edu.br",
  "phone": "(88) 99123-4567",
  "active": true,
  "disabilities": []
}
```

### 2.4 Excluir Estudante (`DELETE /api/students/{id}`)

```bash
# Esperado: 204 No Content
curl -i -X DELETE http://127.0.0.1:8000/api/students/$STUDENT_ID \
  -H "Authorization: Bearer $TOKEN"
```

**Resposta (`204 No Content`):** status `204`, corpo vazio (`0` bytes). Repetir a exclusão ou consultar o mesmo `id` devolve `404 Not Found`.

### 2.5 Lançar Notas em Lote (`POST /api/teacher/grades/bulk`) e Consultar Boletim (`GET /api/students/{id}/report-card`)

```bash
# Esperado: 201 Created
curl -i -X POST http://127.0.0.1:8000/api/teacher/grades/bulk \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "assessment_id": 1,
    "graded_by": "Prof. Carlos Mendes",
    "grades": [
      { "student_id": 1, "score": 9.5 },
      { "student_id": 3, "score": 8.0 }
    ]
  }'

# Esperado: 200 OK
curl -i http://127.0.0.1:8000/api/students/1/report-card \
  -H "Authorization: Bearer $TOKEN"
```

Resposta do lançamento (`201 Created`):

```json
{
  "status": "success",
  "message": "2 notas registradas e publicadas com sucesso!",
  "records_created": 2,
  "warnings": []
}
```

### 2.6 Tratamento Padronizado de Erros (`400 Bad Request` e `404 Not Found`)

Ao enviar campos obrigatórios ausentes, valores `null`, textos vazios ou campos extras não permitidos:

```bash
# Esperado: 400 Bad Request
curl -i -X POST http://127.0.0.1:8000/api/students \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "  ",
    "email": null,
    "extra": 1
  }'
```

Resposta (`400 Bad Request`):

```json
{
  "error": "Existem campos inválidos ou ausentes na requisição.",
  "mensagem": "Existem campos inválidos ou ausentes na requisição.",
  "errors": {
    "extra": "Campo 'extra' não é permitido nesta operação.",
    "name": "O campo 'name' não pode estar vazio ou conter apenas espaços.",
    "registration": "O campo 'registration' é obrigatório.",
    "email": "O campo 'email' não pode ser nulo (null).",
    "phone": "O campo 'phone' é obrigatório."
  },
  "code": 400
}
```

Ao consultar, atualizar ou excluir um identificador inexistente:

```bash
# Esperado: 404 Not Found
curl -i http://127.0.0.1:8000/api/students/999999 \
  -H "Authorization: Bearer $TOKEN"
```

Resposta (`404 Not Found`), idêntica em `GET`, `PUT` e `DELETE`:

```json
{
  "error": "Estudante não encontrado.",
  "mensagem": "Estudante não encontrado.",
  "code": 404
}
```

### 2.7 Cadastrar Estudante na Secretaria (`POST /api/secretaria/students`)

A ficha da Secretaria exige identificação, contatos (`email` e `phone`), **contato de emergência** (nome, telefone e parentesco), dados de saúde, endereço e ao menos o responsável legal:

```bash
# Esperado: 201 Created
curl -i -X POST http://127.0.0.1:8000/api/secretaria/students \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Clara Nogueira Lima",
    "cpf": "153.509.460-56",
    "email": "clara.lima@aluno.escola.edu.br",
    "phone": "(88) 99123-4567",
    "emergency_contact": { "name": "Luciana Nogueira", "phone": "(88) 99888-7766", "relationship": "MAE" },
    "birth_date": "2012-09-18",
    "nationality": "Brasileira",
    "birthplace": "Juazeiro do Norte - CE",
    "blood_type": "O+",
    "address": {
      "street": "Rua São Pedro",
      "number": "102",
      "neighborhood": "Centro",
      "cep": "63010-010",
      "city": "Juazeiro do Norte",
      "state": "CE"
    },
    "disabilities": [{ "category": "TEA" }],
    "accessibility_resources": [{ "resource_type": "TEXTO_AMPLIADO" }],
    "guardians": [
      { "role": "MAE", "name": "Luciana Nogueira", "phone": "(88) 99888-7766", "email": "luciana.nogueira@email.com", "has_disability": false },
      { "role": "RESPONSAVEL_LEGAL", "name": "Luciana Nogueira", "cpf": "111.444.777-35", "phone": "(88) 99888-7766", "email": "luciana.nogueira@email.com" }
    ],
    "classroom_id": 1,
    "academic_year": 2026
  }'
```

Resposta (`201 Created`): devolve a ficha completa com a **matrícula vitalícia gerada pelo sistema** no formato `ALU-AAAA-NNNNNN` (ex.: `"registration": "ALU-2026-000001"`) e a turma atual (`current_enrollment`).

### 2.8 Cadastrar Professor/Funcionário no RH (`POST /api/rh/employees`)

```bash
# Esperado: 201 Created
curl -i -X POST http://127.0.0.1:8000/api/rh/employees \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Profa. Beatriz Albuquerque",
    "cpf": "714.602.380-01",
    "phone": "(88) 99988-7766",
    "email": "beatriz.albuquerque@escola.edu.br",
    "role": "PROFESSOR",
    "employment_link": "EFETIVO",
    "contract_type": "CLT",
    "birth_date": "1987-03-22",
    "nationality": "Brasileira",
    "birthplace": "Crato - CE",
    "blood_type": "B+",
    "address": {
      "street": "Rua Dom Quintino",
      "number": "88",
      "neighborhood": "Centro",
      "cep": "63100-040",
      "city": "Crato",
      "state": "CE"
    },
    "mother_name": "Maria das Dores Albuquerque",
    "subjects": ["Libras", "Educação Especial"],
    "is_multifunctional_room_teacher": true,
    "is_aee_teacher": true
  }'
```

Resposta (`201 Created`): devolve a ficha funcional com **matrícula funcional gerada pelo sistema** no formato `FUN-AAAA-NNNNNN` (ex.: `"registration": "FUN-2026-000004"`) e `teacher_id` sincronizado automaticamente com o módulo docente. Como a professora foi cadastrada com `"is_aee_teacher": true`, ela passa a integrar a equipe do AEE. Guarde o `id` devolvido:

```bash
EMPLOYEE_ID=4   # substitua pelo "id" devolvido no cadastro da professora
```

### 2.9 Criar e Exportar o PEI e Solicitar Intérprete no AEE

A carga inicial já traz um PEI publicado de 2026 para o estudante `1` (João), acompanhado pela professora do AEE Helena Martins. O exemplo cria o PEI de **2027** desse estudante, com a professora cadastrada no passo 2.8 como responsável:

```bash
# Esperado: 201 Created
curl -i -X POST http://127.0.0.1:8000/api/aee/pei   -H "Authorization: Bearer $TOKEN"   -H "Content-Type: application/json"   -d '{
    "student_id": 1,
    "academic_year": 2027,
    "responsible_aee_employee_id": '"$EMPLOYEE_ID"',
    "regular_teacher_name": "Prof. Carlos Mendes",
    "case_study_anamnesis": "Estudante com baixa visão e TEA, acompanhado desde 2024.",
    "student_strengths": "Memória visual e interesse por Matemática.",
    "barriers_identified": "Leitura de textos longos em fonte pequena.",
    "aee_plan_strategies": "Material com fonte ampliada e roteiros visuais.",
    "short_term_goals": "Ler enunciados ampliados com autonomia."
  }'
```

Guarde o `id` do PEI devolvido e exporte o documento (formatos `html`, `doc` ou `md`):

```bash
PEI_ID=2   # substitua pelo "id" devolvido na criação do PEI

# Esperado: 200 OK
curl -i "http://127.0.0.1:8000/api/aee/pei/$PEI_ID/export?format=html"   -H "Authorization: Bearer $TOKEN"   -o PEI_Estudante_1.html
```

A exportação devolve um arquivo com nome significativo (ex.: `PEI_2027_alu_2026_000001.html`, com `Content-Disposition: attachment`).

Solicitação de intérprete de Libras feita pelo professor regente:

```bash
# Esperado: 201 Created
curl -i -X POST http://127.0.0.1:8000/api/aee/appointments   -H "Authorization: Bearer $TOKEN"   -H "Content-Type: application/json"   -d '{
    "requester_role": "TEACHER",
    "requester_name": "Prof. Carlos Mendes",
    "student_id": 1,
    "requested_service": "INTERPRETE_LIBRAS",
    "appointment_date": "2027-03-15",
    "start_time": "09:00",
    "end_time": "10:00",
    "justification": "Intérprete de Libras para a apresentação do projeto bimestral."
  }'
```

---

## 3. Como Executar Localmente e Testar a API

### 3.1 Pré-requisitos

- **Python `3.10+`** (recomendado `3.12`, utilizado no CI; inclui `sqlite3` nativo).
- **Node.js `18+`** (recomendado `22.20.0`) e **NPM** (`npm ci`).

### 3.2 Iniciar o Backend RESTful (API + Swagger UI + SQLite)

Clone o repositório e entre na pasta do projeto:

```powershell
git clone https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2.git
cd sistema_acompanhamento_escolar_pi4_ep2
```

Na raiz do projeto:

```powershell
# 1. (Opcional) Criar e ativar ambiente virtual Python:
python -m venv .venv
.venv\Scripts\Activate.ps1

# 2. Instalar dependências do backend:
pip install -r backend/requirements.txt

# 3. Iniciar o servidor REST na porta 8000:
python backend/main.py
```

> **Persistência Garantida:** Na primeira execução, o servidor cria o schema SQLite (`backend/src/infrastructure/school.db`) e popula os dados iniciais. Nas inicializações seguintes, os dados cadastrados, atualizados ou excluídos via API são **preservados intactos**, e o log mostra uma única linha: `💾 Banco existente verificado (41 tabelas, registros preservados)`. Use `python backend/main.py --verbose` para listar as tabelas. Esse é o único arquivo de banco do projeto; para recomeçar do zero, pare o servidor e apague `school.db` (e os arquivos `school.db-wal` e `school.db-shm`, se existirem).

### 3.3 Iniciar o Frontend SPA (React 18 + Vite 6)

Em um segundo terminal:

```powershell
cd frontend
npm ci
npm run dev
```

- **Interface Web:** <http://localhost:5173>
- O Vite redireciona automaticamente `/api/*`, `/docs` e `/openapi.json` para `http://127.0.0.1:8000`.
- **Entrada:** a interface abre na tela **Entrar no TrAcEs**. Em desenvolvimento, os botões **Entrar como…** fazem login com as contas de demonstração da [Seção 2.0](#20-obter-o-token-de-acesso-post-apiauthlogin) (Responsável, Estudante, Docente, Equipe AEE, Secretaria, Recursos Humanos e Desenvolvedor). Para trocar de perfil, clique em **Sair** no topo e escolha outra conta. O nome e o perfil exibidos vêm do token; cada perfil vê apenas as próprias telas e dados.

### 3.4 Como Testar a API

1. **Testes Automatizados (Pytest — `215` testes unitários, segurança, RBAC, integração HTTP e persistência):**

   ```powershell
   python -m pytest -v --junitxml=reports/pytest-results.xml
   ```

2. **Testes Automatizados do Frontend (Vitest — `55` testes em `10` suítes cobrindo Shell/WCAG/Alto Contraste/URL Routing, login e sessão, Portal Pais, Portal Docente, Secretaria/RH com Contatos/Emergência, AEE/LGPD/Pictogramas Oficiais, navegação e acessibilidade):**

   ```powershell
   cd frontend
   npm test
   ```

3. **Pipeline Local Completo (equivalente ao GitHub Actions):**

   ```powershell
   python scripts/ci_local.py
   ```

4. **Testes Interativos pelo Navegador (Swagger UI):**
   - Com o backend ativo, acesse <http://127.0.0.1:8000/docs> ou <http://127.0.0.1:8000/apidocs/>.
   - **Obtenha o token:** expanda `POST /api/auth/login`, clique em **Try it out**, informe uma conta de demonstração (ex.: `{"email": "dev@traces.edu.br", "password": "traces123", "role": "DEV"}`), clique em **Execute** e copie o valor de `token` da resposta.
   - **Autorize:** clique em **Authorize** (cadeado no topo), cole o token e confirme. A partir daí, todas as operações executadas enviam `Authorization: Bearer <token>`.
   - Expanda qualquer rota (`GET`, `POST`, `PUT`, `DELETE`), clique em **Try it out**, preencha os parâmetros ou o corpo JSON e clique em **Execute** para inspecionar o comando `curl`, o código HTTP e o JSON retornado. Use sempre os `id` devolvidos pelos cadastros.
   - Siga o roteiro de `51` passos do [`TESTES.md`](TESTES.md), com o JSON de cada passo, o resultado esperado e o observado.

---

## 4. Componente extensionista - Possíveis usos da nossa API

> Conexão do projeto acadêmico TrAcEs com demandas concretas da sociedade, instituições educacionais e empreendedores locais.

Embora o **TrAcEs** tenha sido concebido inicialmente para aproximar famílias e escolas públicas da região do Cariri cearense, a estruturação do sistema como uma **API RESTful desacoplada, leve e documentada em OpenAPI 3.0.3** permite que o mesmo núcleo de serviços seja reaproveitado em diversos cenários reais fora da sala de aula:

1. **Escolas Públicas de Pequeno Porte e Creches Comunitárias:**
   Muitas unidades escolares municipais e rurais ainda dependem de cadernetas de papel ou planilhas isoladas em um único computador. Por exigir apenas Python e SQLite 3 (sem custos de licença ou servidores complexos), a API pode rodar em um computador modesto da secretaria, permitindo que múltiplos professores lancem notas e frequência e que as famílias consultem o boletim por celular na rede local ou internet.

2. **Cursos Livres, Escolas de Idiomas e Reforços Escolares (Negócios Locais):**
   Um pequeno empreendedor que gerencia um curso de reforço escolar, preparatório para o ENEM ou escola de música/informática pode consumir diretamente as rotas `/api/students`, `/api/classrooms`, `/api/teacher/grades/bulk` e `/api/teacher/attendance/bulk` para criar seu próprio aplicativo móvel, painel web ou bot de atendimento, sem precisar desenvolver do zero as regras de média ponderada e controle de faltas.

3. **Projetos Sociais, ONGs e Contraturno Esportivo/Cultural:**
   Associações comunitárias que oferecem oficinas gratuitas para crianças e adolescentes precisam comprovar assiduidade para manter bolsas, cestas básicas ou convênios públicos. A rota `/api/students/{id}/attendance` e o módulo de comunicados (`/api/teacher/announcements` e `/api/parent/announcements/{id}/read`) ajudam coordenadores a identificar faltas recorrentes precocemente e registrar a ciência dos responsáveis.

4. **Integração com Chatbots de WhatsApp / Telegram e Portais Existentes:**
   Como toda a comunicação trafega em JSON padronizado sobre HTTP, uma escola que já possui um site institucional ou um serviço de mensagens pode conectar um bot ao endpoint `/api/students/{id}/report-card` e `/api/parent/dependents` para enviar automaticamente resumos semanais de faltas e notas aos pais que possuem baixa familiaridade com sistemas web tradicionais.

5. **Redes de Educação Inclusiva, APAEs e Salas de Recursos Multifuncionais (Módulo AEE):**
   Instituições especializadas e secretarias municipais podem utilizar diretamente os endpoints `/api/aee/*` para coordenar escalas de intérpretes de Libras, transcritores e ledores, gerenciar pedidos de adaptação de provas e materiais didáticos (`/api/aee/documents`), emitir e exportar PEIs e Relatórios Anuais alinhados à Política Nacional de Educação Especial (`/api/aee/pei/{id}/export`) e acompanhar indicadores quantitativos por tipo de deficiência via `/api/aee/reports/attendances`, garantindo identificação visual acessível (pictogramas internacionais + texto alternativo `WCAG 2.1 AA`).

---

## 5. Arquitetura e Integração Contínua (CI)

### 5.1 Clean Architecture (4 Camadas) + MVC

- **Domain ([`backend/src/domain/models.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/domain/models.py)):** Entidades puras (`Student`, `Teacher`, `Parent`, `Classroom`, `Assessment`, `Grade`, `Attendance`, além de dossiês discentes/funcionais, `PEIPlan`, `PEIAnnualReport`, `InclusivePractice` e `FinalStrategyReport`), enums e invariantes de domínio.
- **Application ([`backend/src/application/services.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/application/services.py), [`auth_service.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/application/auth_service.py) e [`aee_documents.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/application/aee_documents.py)):** Casos de uso acadêmicos, Secretaria, autenticação segura (`JWT HS256` + `PBKDF2-HMAC-SHA256` + RBAC) e gerador puro em Python para exportação oficial de PEI, Relatório Anual do PEI e Relatório Final de Estratégias (`HTML`, `DOC`, `Markdown`).
- **Infrastructure ([`backend/src/infrastructure/database.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/infrastructure/database.py), [`aee_repository.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/infrastructure/aee_repository.py), [`file_storage.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/infrastructure/file_storage.py) e [`schema.sql`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/infrastructure/schema.sql)):** `DatabaseManager` em modo `WAL` (`busy_timeout=5000ms`), repositórios SQLite com queries parametrizadas (`?`) em `41` tabelas, armazenamento seguro com checksum `SHA-256` e sincronia AEE ↔ Secretaria.
- **Presentation ([`backend/src/presentation/`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/tree/main/backend/src/presentation)):** Servidor HTTP multithreaded ([`server.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/server.py)), controladores REST ([`controllers.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/controllers.py), [`aee_controller.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/aee_controller.py)), validador centralizado ([`validators.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/validators.py)), inicialização idempotente ([`seed_data.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/seed_data.py)) e especificação OpenAPI ([`openapi_spec.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_spec.py) e [`openapi_aee.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_aee.py)).

### 5.2 Organização do Repositório

```text
.
├── .github/
│   └── workflows/
│       └── ci.yml                          # Pipeline CI GitHub Actions (backend-ci + frontend-ci)
├── .gitignore                              # Banco local (*.db), uploads, node_modules, dist e relatórios
├── .markdownlint.json                      # Regras de qualidade Markdown (0 alertas)
├── .markdownlintignore                     # Pastas fora do markdownlint (dependências e relatórios gerados)
├── CITATION.cff                            # Como citar o projeto
├── LICENSE                                 # PolyForm Noncommercial 1.0.0
├── pytest.ini                              # pythonpath = backend e marcador auth_enforced
├── README.md                               # Guia oficial da API RESTful e Componente Extensionista
├── TESTES.md                               # Roteiro manual na Swagger UI (51 passos) e suítes automatizadas
├── scripts/
│   ├── ci_local.py                         # Executor determinístico local de toda a esteira CI
│   ├── sync_docs.py                        # Gera as cópias de README/TESTES/relatório em docs/ e frontend/public/docs/
│   ├── verificar_links_md.py               # Verifica links relativos e âncoras de todos os Markdown
│   └── verificar_frequencia_orfa.py        # Diagnóstico somente leitura de chamadas sem matrícula
├── backend/
│   ├── main.py                             # Ponto de entrada da API RESTful (porta 8000)
│   ├── requirements.txt                    # Dependências Python (Pytest)
│   ├── src/
│   │   ├── domain/                         # models.py (entidades, enums e invariantes) e labels.py (rótulos em português)
│   │   ├── application/                    # services.py, auth_service.py (JWT/PBKDF2), aee_documents.py
│   │   ├── infrastructure/                 # database.py, aee_repository.py, file_storage.py, schema.sql
│   │   └── presentation/                   # server.py, api.py, controllers.py, aee_controller.py, access_control.py,
│   │                                       # validators.py, openapi_spec.py, openapi_aee.py, seed_data.py, serializers.py
│   └── tests/
│       ├── conftest.py                     # Isolamento de banco SQLite temporário (tmp_path)
│       ├── unit/                           # 8 suítes unitárias (CPF, entidades, validadores, AEE/RH/Secretaria)
│       └── integration/                    # 25 suítes de integração HTTP real, persistência pós-restart, segurança e reauditoria
├── frontend/
│   ├── package.json                        # Scripts: dev, typecheck, test (Vitest), build (Vite 6)
│   ├── package-lock.json                   # Lockfile determinístico (npm ci)
│   ├── vite.config.ts                      # Proxy /api, /docs e /openapi.json para a API
│   ├── vitest.config.ts                    # Configuração dos testes (jsdom)
│   ├── public/
│   │   ├── swagger.html                    # Espelho estático offline do Swagger UI
│   │   ├── img/                            # Logo, banner e avatares ilustrativos
│   │   └── docs/                           # Cópia de docs/ gerada por scripts/sync_docs.py (leitor do Modo Dev)
│   └── src/
│       ├── main.tsx                        # Ponto de entrada do React
│       ├── app/                            # App.tsx (hash routing, React.lazy + Suspense, 7 perfis; telas da família e do docente)
│       ├── assets/pictograms/pcd/          # 10 pictogramas oficiais PCD otimizados (128x128)
│       ├── services/                       # api.ts (cliente tipado + Bearer JWT)
│       ├── types/                          # Tipos compartilhados da API
│       ├── styles/                         # globals.css (alto contraste, impressão e mobile 375px)
│       ├── imports/                        # Descrição textual do protótipo de alta fidelidade (referência, não importada pelo código)
│       └── features/                       # auth/, secretaria/, rh/, aee/, shared/ e __tests__/
└── docs/
    ├── swagger.html                        # Espelho estático offline da documentação OpenAPI 3.0.3
    ├── assets/                             # Acervo das entregas anteriores: wireframes, protótipos, diagramas e prints do CI do EP1
    ├── pi4-ep2/                            # Documentação do EP2 e evidencias/ (todas as capturas desta entrega: registro do EP2, roteiro na Swagger UI, reauditoria final, GitHub e recortes usados no relatório final)
    ├── pi4-ep1/                            # Histórico consolidado da entrega PI4-EP1
    └── pi2-ep2 .. pi3-ep3/                 # Histórico evolutivo do TrAcEs nos PIs anteriores
```

### 5.3 Pipeline de Integração Contínua (`.github/workflows/ci.yml`)

O workflow automatizado valida a cada `push`, `pull_request` ou disparo manual (`workflow_dispatch`):

- **`backend-ci`:** `python -m compileall -q backend/src backend/main.py` e `python -m pytest -v --junitxml=reports/pytest-results.xml` com artefato persistido em `reports/pytest-results.xml`; em seguida, a documentação: `python scripts/sync_docs.py --verificar` (cópias iguais aos originais), `python scripts/verificar_links_md.py` (nenhum link relativo quebrado) e `markdownlint-cli2`.
- **`frontend-ci`:** `npm ci`, `npm run typecheck` (`tsc --noEmit`), `npm test` (`vitest run` com artefato JUnit em `reports/vitest-results.xml`) e `npm run build` (`vite build`).

---

## 6. Equipe Discente e Divisão de Responsabilidades

| Integrante | Responsabilidades Principais no EP2 |
| :--- | :--- |
| **Antonio Alex Dayson Tomaz** | Arquitetura HTTP RESTful com `86` rotas (`server.py`, `controllers.py`, `aee_controller.py`), incluindo `DELETE` com `204`; persistência SQLite em modo `WAL` (`database.py`, `aee_repository.py`, `seed_data.py`) e armazenamento de laudos com `SHA-256` (`file_storage.py`); autenticação JWT HS256 / PBKDF2 e controle de acesso dos 7 perfis (`auth_service.py`, `access_control.py`); módulos Secretaria, RH e AEE na API; suíte Pytest com `215` testes; pipeline local (`ci_local.py`) e GitHub Actions. |
| **Maria Alexsandra Tomaz** | Validação central de entradas (`validators.py`); especificação OpenAPI 3.0.3 / Swagger UI com `150` operações (`openapi_spec.py`, `openapi_aee.py`, `swagger.html`); telas de Secretaria, RH e AEE no frontend, com WCAG 2.1 AA, responsividade em `375px` e modo de alto contraste; 10 pictogramas oficiais PCD; suíte Vitest com `55` testes; redação do `README.md` e do Componente Extensionista (*"Possíveis usos da nossa API"*); registro em `TESTES.md` e auditoria `markdownlint`. |
