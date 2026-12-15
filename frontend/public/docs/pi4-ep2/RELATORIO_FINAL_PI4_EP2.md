# Entregável Parcial 2 (EP2) — Relatório

[//]: # "Cópia gerada por scripts/sync_docs.py. Edite o original."

- **Curso:** Análise e Desenvolvimento de Sistemas (ADS)
- **Unidade:** Centro de Educação a Distância (CEAD) — Universidade Federal do Cariri (UFCA)
- **Disciplina:** PROJETO INTEGRADO IV `[ADS0039]` (Integração de Sistemas)
- **Docente:** Prof. Allysson Allex Araújo (`allysson.araujo@ufca.edu.br`)
- **Tutor:** Mário Francisco de Lima
- **Projeto:** TrAcEs — Trilha de Acompanhamento Estudantil
- **Data:** 14/12/2026
- **Integrantes da Equipe:**
  - **Nome completo:** Antonio Alex Dayson Tomaz — **Matrícula:** `2023009790`
  - **Nome completo:** Maria Alexsandra Tomaz — **Matrícula:** `2023018799`
- **Link do repositório no GitHub:** <https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2>
- **Link do vídeo explicativo:** `[A preencher pela equipe após gravação e upload no Google Drive]`
- **Link do relatório:** [`RELATORIO_FINAL_PI4_EP2.md`](RELATORIO_FINAL_PI4_EP2.md)

---

## Sumário

1. [Explique de forma robusta e aprofundada como a equipe compreendeu e atendeu aos requisitos do entregável](#1-explique-de-forma-robusta-e-aprofundada-como-a-equipe-compreendeu-e-atendeu-aos-requisitos-do-entregável)
2. [Link do Vídeo Explicativo no Google Drive](#2-link-do-vídeo-explicativo-no-google-drive)
3. [Link do Repositório no GitHub](#3-link-do-repositório-no-github)
4. [Detalhe como cada membro da equipe contribuiu para o desenvolvimento do entregável](#4-detalhe-como-cada-membro-da-equipe-contribuiu-para-o-desenvolvimento-do-entregável)
5. [Evidências das Contribuições Coletivas e Individuais](#5-evidências-das-contribuições-coletivas-e-individuais)
6. [Uso Transparente e Crítico de Ferramentas de Inteligência Artificial Generativa](#6-uso-transparente-e-crítico-de-ferramentas-de-inteligência-artificial-generativa)
7. [Checklist do Aprendizado](#7-checklist-do-aprendizado)
8. [Referências Bibliográficas e Normativas](#8-referências-bibliográficas-e-normativas)
9. [Anexos: Configuração do Pytest, Pipeline de CI e Documentação OpenAPI](#9-anexos-configuração-do-pytest-pipeline-de-ci-e-documentação-openapi)

---

## 1. Explique de forma robusta e aprofundada como a equipe compreendeu e atendeu aos requisitos do entregável

A equipe compreendeu que o **Entregável Parcial 2 (EP2)** da disciplina Projeto Integrado IV, em integração com Integração de Sistemas, marca a consolidação da camada de serviços e exposição **API RESTful** do sistema **TrAcEs (Trilha de Acompanhamento Estudantil)**, integrando Programação Orientada a Objetos, Clean Architecture (4 camadas: `domain`, `application`, `infrastructure`, `presentation`), padrão MVC, persistência relacional em SQLite 3 e padronização internacional de interfaces HTTP/JSON.

Diferentemente de uma API isolada apenas com rotas de exemplo, o desafio exigiu transformar o núcleo escolar e inclusivo do TrAcEs em uma interface RESTful completa, determinística, segura e autoexplicativa:

1. **Cobertura integral dos verbos HTTP (`GET`, `POST`, `PUT`, `DELETE`):** todas as entidades escolares relevantes (estudantes, responsáveis, vínculos familiares, turmas, boletim, avaliações, notas, horários/chamada docente, avisos, Secretaria, Recursos Humanos e Módulo AEE) passaram a contar com operações completas de leitura, criação (`201`), atualização preservando identificador (`200`) e exclusão sem corpo (`204 No Content`).
2. **Persistência durável em SQLite 3 (modo `WAL`) sem perda de estado:** durante a análise inicial, a equipe identificou que a função `seed_database()` executava `db.reset_database()` a cada inicialização do servidor (`server.py`), apagando alterações feitas via API após reiniciar o processo. Foi criada a função idempotente `ensure_database_initialized()` em [`backend/src/presentation/seed_data.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/seed_data.py), inicializando `schema.sql` (`41` tabelas) apenas quando necessário e preservando integralmente os registros já gravados entre reinicializações.
3. **Validação centralizada de entradas (`400 Bad Request`) e tratamento consistente (`404` / `409` / `413`):** o módulo [`backend/src/presentation/validators.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/validators.py) (`FieldRule` e `validate_payload()`) rejeita JSON malformado, campos obrigatórios ausentes, valores `null`, tipos incorretos (incluindo proteção contra `bool` tratado como `int`/`float` em Python), textos vazios/espaços, enums inválidos, CPF/telefone/e-mail inválidos e campos extras (`additionalProperties: false`).
4. **Documentação viva e acessível (OpenAPI 3.0.3 / Swagger UI `5.36.0`):** especificação modular em [`openapi_spec.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_spec.py) e [`openapi_aee.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_aee.py), servida ao vivo em `/docs` e `/apidocs/` (HTML) e `/openapi.json` e `/apispec_1.json` (JSON), além dos espelhos offline em [`docs/swagger.html`](../swagger.html) e `frontend/public/swagger.html`.

### 1.1 Matriz de Rastreabilidade de Requisitos

A tabela a seguir sintetiza a correspondência entre os objetivos do EP2 e a implementação realizada no projeto TrAcEs:

| Requisito ou Entrega do EP2 | Como Foi Atendido no Projeto TrAcEs | Artefatos e Evidências Verificáveis | Situação |
| :--- | :--- | :--- | :--- |
| API RESTful com todas as rotas funcionais (`GET`, `POST`, `PUT`, `DELETE`) | Implementação de `86` caminhos (`150` operações) cobrindo Sistema, Autenticação JWT com controle de acesso por perfil e por vínculo (`7` perfis), Estudantes, Responsáveis/Vínculos, Turmas, Boletim, Avaliações, Notas, Horários/Chamada Docente real, Avisos, **Secretaria** (com contatos obrigatórios e Contato de Emergência), **Recursos Humanos** e **Atendimento Educacional Especializado (AEE)** | [`backend/src/presentation/server.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/server.py), [`controllers.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/controllers.py), [`aee_controller.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/aee_controller.py) | Concluído |
| Validação de entradas (`400`) e tratamento consistente (`404` / `204`) | Módulo `validators.py` reutilizado nas rotas `POST`/`PUT`, retornando `400` com mapa `errors`, `404` idêntico entre `GET`/`PUT`/`DELETE`, `204` com `0` bytes no `DELETE` e `413` para payloads acima de `8 MB` | [`backend/src/presentation/validators.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/validators.py), [`TESTES.md`](TESTES.md) | Concluído |
| Persistência SQLite parametrizada e durável após reinício | Queries parametrizadas com `?` em `41` tabelas (modo `WAL` + `busy_timeout`), integridade referencial (`FOREIGN KEY`), inicialização idempotente via `ensure_database_initialized()` e testes automatizados de reinício | [`seed_data.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/seed_data.py), [`test_http_api_full.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/tests/integration/test_http_api_full.py) | Concluído |
| Documentação completa da API | Especificação OpenAPI 3.0.3 modularizada com `12` tags, `BearerAuth`, parâmetros de caminho obrigatórios, `50` schemas (`38/38` de entrada com `additionalProperties: false`), exemplos e códigos `200`/`201`/`204`/`400`/`401`/`403`/`404`/`409`/`413`/`415` | [`openapi_spec.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_spec.py), [`openapi_aee.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_aee.py), [`docs/swagger.html`](../swagger.html) | Concluído |
| `README.md` com instruções, exemplos, testes e Componente Extensionista | Guia completo na raiz com comandos reproduzíveis, exemplos `curl`/JSON, links para Swagger UI e seção *"Possíveis usos da nossa API"* | [`README.md`](README.md) | Concluído |
| Registro formal de testes, reauditoria UX/QA e aprovação no CI | Suíte Pytest expandida para `215` testes + `55` testes Vitest no frontend (`270` testes, `100%` aprovados) + reauditoria de usabilidade e acessibilidade no Chrome (pendências tratadas em plano de correções em 9 etapas e reauditoria final sem divergências) + CI local (`scripts/ci_local.py`) | [`TESTES.md`](TESTES.md), [`scripts/ci_local.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/scripts/ci_local.py) | Concluído |

As decisões técnicas adotadas pela equipe (servidor HTTP da biblioteca padrão do Python, OpenAPI 3.0.3 exibida no Swagger UI, ambiente `.venv` com `pip` e persistência em SQLite) estão descritas na Seção 1.5 do [`README.md`](README.md#15-decisões-técnicas-da-equipe) e na Seção 6.2 deste relatório.

### a) Quais rotas da API foram implementadas e quais funcionalidades elas atendem

A API RESTful do TrAcEs implementa **86 rotas (150 operações)** utilizando os quatro verbos HTTP fundamentais (`GET`, `POST`, `PUT`, `DELETE`). Abaixo detalham-se os principais grupos de rotas implementadas e as funcionalidades atendidas:

1. **Status, Diagnóstico e Autenticação (`/` e `/api/auth/login`):**
   - `GET /`: informa o status da API e os links da documentação (`/docs`, `/apidocs/`, `/openapi.json`, `/apispec_1.json`), retornando `200 OK` (`Content-Type: application/json`).
   - `GET /api/health`: verifica a saúde real do SQLite (`SELECT 1`) e do armazenamento de arquivos, retornando `200 OK` (ou `503` em caso de falha) e o modo de autenticação.
   - `POST /api/auth/login`: autentica usuários nos 7 perfis (`PARENT`, `STUDENT`, `TEACHER`, `SECRETARY`, `HR`, `AEE`, `DEV`) emitindo token JWT HS256 (`BearerAuth`).
2. **Gestão de Estudantes (`/api/students` e `/api/students/{student_id}`):**
   - `GET /api/students` e `GET /api/students/{student_id}`: listam estudantes ativos ou consultam um estudante por ID (`200` / `404`).
   - `POST /api/students`: cadastra novo estudante validando nome, matrícula única e e-mail (`201 Created` / `400 Bad Request` / `409 Conflict` para e-mail ou matrícula repetidos).
   - `PUT /api/students/{student_id}` e `DELETE /api/students/{student_id}`: atualizam preservando ID (`200`) ou removem o registro e anexos órfãos retornando `204 No Content` sem corpo (`0` bytes).
3. **Gestão de Responsáveis, Vínculos Familiares e Turmas:**
   - `GET`/`POST /api/parents` e `GET`/`PUT`/`DELETE /api/parents/{parent_id}`: CRUD completo de responsáveis legais com validação algorítmica de CPF e preservação de vínculos em `PUT`.
   - `POST`/`DELETE /api/parents/{parent_id}/students/{student_id}`: gerencia vínculos N:N na tabela `student_parent` (`201`/`204`/`404`/`409`).
   - `GET`/`POST /api/classrooms` e `GET`/`PUT`/`DELETE /api/classrooms/{classroom_id}`: CRUD completo de turmas com `UPDATE` real e proteção referencial (`409 Conflict` se houver matrículas ativas).
4. **Módulo do Responsável Legal / Estudante (Acompanhamento Familiar):**
   - `GET /api/parent/dependents`, `GET /api/students/{student_id}/report-card`, `GET /api/students/{student_id}/assessments`, `GET /api/students/{student_id}/attendance`, `GET /api/parent/announcements` e `POST /api/parent/announcements/{id}/read`: entregam médias reais, alertas preventivos, boletim anual dos 4 bimestres, notas detalhadas, calendário mensal de frequência e mural de avisos com confirmação de leitura.
5. **Módulo do Corpo Docente (Avaliações, Notas, Horários, Frequência e Avisos):**
   - `GET /api/teacher/classes`, `GET /api/teacher/classrooms/{classroom_id}/grades`, `GET`/`POST`/`PUT`/`DELETE /api/teacher/assessments`, `POST /api/teacher/grades/bulk` e `DELETE /api/teacher/grades/{grade_id}`: gestão completa de avaliações e notas em lote (atômica e validada contra `max_score`).
   - `GET`/`PUT /api/teacher/schedules`, `POST`/`DELETE /api/teacher/schedules/exceptions`, `GET /api/teacher/attendance`, `GET /api/teacher/attendance/consolidated`, `POST /api/teacher/attendance/bulk` e `DELETE /api/teacher/attendance/{attendance_id}`: persistência real no SQLite da grade horária, exceções, chamada diária (com falta parcial e justificativa) e consolidado mensal.
   - `GET`/`POST /api/teacher/announcements` e `GET`/`PUT`/`DELETE /api/teacher/announcements/{id}`: CRUD completo de comunicados escolares.
6. **Módulo Secretaria (`/api/secretaria/*`) e Recursos Humanos (`/api/rh/*`):**
   - `GET /api/secretaria/catalog`, `GET`/`POST`/`PUT`/`DELETE /api/secretaria/students`, `POST .../enrollments` e `GET`/`POST`/`DELETE .../medical-report`: ficha completa com matrícula vitalícia `ALU-AAAA-NNNNNN`, contatos obrigatórios (`phone`, `email`), **Contato de Emergência**, deficiências múltiplas (incluindo `SURDOCEGUEIRA` e `DEFICIENCIA_MULTIPLA`), locomoção, aprendizagem (`student_learning_needs`), acessibilidade, saúde, endereço, responsáveis e laudos.
   - `GET /api/rh/catalog`, `GET`/`POST`/`PUT`/`DELETE /api/rh/employees` e `GET`/`POST`/`DELETE .../medical-report`: gestão de professores e funcionários (`25` cargos), contatos obrigatórios, matrícula diferenciada `FUN-AAAA-NNNNNN`, terceirização, sincronização docente (`Sala de Recursos Multifuncionais` e `AEE`) e laudos.
7. **Módulo Atendimento Educacional Especializado — AEE (`/api/aee/*`):**
   - Gestão e equipe: `/api/aee/catalog`, `/api/aee/professionals`, `/api/aee/professionals/schedules`, `/api/aee/support-types`, `/api/aee/students`, `/api/aee/student-schedules` e sincronia bidirecional AEE ↔ Secretaria (`PUT .../disability-profile` e `.../medical-report`).
   - Agenda e comunicação: `/api/aee/slots`, `/api/aee/appointments` (reserva atômica com `409` em conflito e validação de público/data), `/api/aee/messages` e `/api/aee/documents` (envio de materiais didáticos para acessibilização).
   - Ciclo pedagógico e exportações: `/api/aee/sessions`, `/api/aee/reports/attendances` (multi-filtro), `/api/aee/pei` + `.../export`, `/api/aee/pei-annual-reports` + `.../export`, `/api/aee/teacher/students-with-disabilities`, `/api/aee/inclusive-practices` e `/api/aee/final-strategy-reports` + `.../export` (`HTML`, `DOC` e `Markdown`).

#### Evidências das Rotas Implementadas

![Swagger UI — rotas de Sistema, Autenticação e Estudantes, com o CRUD completo de estudantes](evidencias/relatorio/relatorio-01-rotas-sistema-autenticacao-estudantes.png)

A rota raiz `GET /` devolve `200 OK` com um JSON de status e os links da documentação ([`server.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/server.py)):

```python
if path == "/":
    return self._send_json({
        "status": "ok",
        "mensagem": "API TrAcEs em funcionamento",
        "system": "TrAcEs — Trilha de Acompanhamento Estudantil API",
        "version": "1.0.0",
        "docs_url": "/docs",
        "apidocs_url": "/apidocs/",
        "openapi_url": "/openapi.json",
        "apispec_url": "/apispec_1.json",
    })
```

Na exclusão, o controlador devolve `None` quando o registro é removido, e o servidor responde `204 No Content` sem corpo e sem `Content-Type`; um ID inexistente sai como `404` em JSON:

```python
# 1. Excluir Estudante: DELETE /api/students/{student_id}
if len(parts) == 3 and parts[:2] == ["api", "students"]:
    student_id, err = self._parse_int_id(parts[2], "student_id")
    if err:
        return self._send_json(err, 400)
    return self._dispatch_result(self.student_ctrl.delete_student(student_id), 204)

# resultado None (exclusão concluída) vira 204; erros saem em JSON com o código do erro
def _dispatch_result(self, res: Optional[dict], success_code: int = 200):
    if res is None:
        return self._send_no_content()
    if isinstance(res, dict) and "error" in res:
        return self._send_json(res, res.get("code", 400))
    return self._send_json(res, success_code)

def _send_no_content(self):
    """Envia resposta HTTP 204 No Content rigorosamente sem corpo e sem Content-Type."""
    self.send_response(204)
    self._set_security_and_cors_headers(content_type=None)
    self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
    self.end_headers()
```

![Swagger UI — GET /api/students/{id} depois da exclusão: 404 Not Found com a mesma mensagem da consulta, atualização e exclusão](evidencias/relatorio/relatorio-02-get-404-apos-exclusao.png)

![Swagger UI — POST /api/teacher/grades/bulk: notas lançadas em lote e gravadas no SQLite (201 Created)](evidencias/relatorio/relatorio-03-notas-em-lote-201.png)

### b) Ferramenta de Documentação da API e Estruturação

Para documentar a API, foi adotado o padrão internacional **OpenAPI 3.0.3** combinado à interface interativa **Swagger UI (`5.36.0`)**, modularizada em [`backend/src/presentation/openapi_spec.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_spec.py) e [`backend/src/presentation/openapi_aee.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_aee.py), servida ao vivo em `/docs` e `/apidocs/` (HTML) e `/openapi.json` e `/apispec_1.json` (JSON), com espelhos estáticos offline em [`docs/swagger.html`](../swagger.html) e `frontend/public/swagger.html`.

A documentação foi estruturada para facilitar a leitura e o teste imediato por desenvolvedores e avaliadores:

- **Agrupamento semântico por Tags:** as `150` operações foram organizadas em `12` tags funcionais (`Sistema`, `Autenticação`, `Estudantes`, `Responsáveis`, `Turmas`, `Módulo Responsável`, `Módulo Docente`, `Secretaria`, `Recursos Humanos`, `AEE - Gestão e Equipe`, `AEE - Agendamentos e Comunicação` e `AEE - PEI, Sessões e Inclusão`), com abertura inicial colapsada (`docExpansion: "none"`) e botão `Authorize` (`BearerAuth`).
- **Contratos explícitos e reutilizáveis (`components.schemas`):** os `50` schemas (incluindo `38/38` schemas de entrada com `additionalProperties: false`, `required`, `minLength`, `enum`, `EmergencyContactInput` e envelopes `ValidationError400`, `NotFoundError404`, `ConflictError409`, `PayloadTooLargeError413`) deixam explícito o contrato esperado pela API.
- **Parâmetros de caminho e consulta validados:** todos os IDs em URL (`student_id`, `parent_id`, `classroom_id`, `employee_id`, `id`, etc.) estão declarados com `in: path`, `required: true`, `type: integer` e exemplos reais (`0` parâmetros faltantes).
- **Testes interativos (`Try it out`):** cada operação traz exemplos de JSON e mapeamento completo dos códigos HTTP, permitindo testar ao vivo tanto em `/docs` quanto no **Modo Desenvolvedor** da interface web React.

#### Evidências da Estrutura da Documentação

Schema de entrada com campos obrigatórios, tipos, tamanho mínimo, exemplos e recusa de campos extras ([`openapi_spec.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_spec.py)):

```python
"StudentInput": {
    "type": "object",
    "additionalProperties": False,
    "required": ["name", "registration", "email", "phone"],
    "properties": {
        "name": {"type": "string", "minLength": 3, "example": "Lucas Oliveira"},
        "registration": {"type": "string", "minLength": 3, "example": "ALU-2026-000099"},
        "email": {"type": "string", "minLength": 5, "example": "lucas.oliveira@escola.edu.br"},
        "phone": {"type": "string", "minLength": 10, "example": "(88) 99123-4567"},
        "active": {"type": "boolean", "default": True, "example": True},
    },
},
```

Parâmetro de caminho inteiro e obrigatório, reutilizado por todas as operações com ID, e os códigos de resposta documentados na exclusão:

```python
def _path_int_param(name: str, description: str, example: int = 1) -> Dict[str, Any]:
    return {
        "name": name,
        "in": "path",
        "required": True,
        "description": description,
        "schema": {"type": "integer", "minimum": 1, "example": example},
    }

# operação DELETE /api/students/{student_id}
"delete": {
    "tags": ["Estudantes"],
    "summary": "Excluir Estudante",
    "description": "Remove um estudante existente do SQLite pelo ID retornando 204 sem corpo.",
    "parameters": [_path_int_param("student_id", "Identificador numérico do estudante")],
    "responses": {
        "204": {"description": "Estudante excluído com sucesso (sem corpo)"},
        "400": _err_400_response("student_id", "O identificador 'student_id' deve ser um número inteiro positivo."),
        "404": _err_404_response("Estudante não encontrado."),
    },
},
```

Esquema de segurança `BearerAuth`, que habilita o botão **Authorize** do Swagger UI:

```python
"securitySchemes": {
    "BearerAuth": {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
        "description": "Token JWT retornado por POST /api/auth/login. Informe no cabeçalho Authorization: Bearer <token>.",
    }
},
```

![Swagger UI — operações agrupadas por tag: Módulo Responsável e Módulo Docente](evidencias/relatorio/relatorio-04-tags-modulos-responsavel-docente.png)

![Swagger UI — rota protegida sem token: 401 com a orientação para obter o token e usar o Authorize](evidencias/relatorio/relatorio-05-401-orientacao-token.png)

### c) Organização do README e Componente Extensionista

#### Organização do Conteúdo

O arquivo [`README.md`](README.md) (espelhado em [`docs/pi4-ep2/README.md`](README.md)) foi estruturado em ordem progressiva:

1. **Identificação, Status e Links da Documentação (Seção 1.1):** resumo executivo, badges de tecnologia e links diretos para `/docs`, `/apidocs/`, `/openapi.json`, `docs/swagger.html` e `TESTES.md`.
2. **Como Avaliar a API em 5 Passos (início do README):** iniciar a API, abrir o Swagger UI, obter o token, autorizar e testar qualquer rota.
3. **Mapa Completo de Endpoints (Seção 1.2):** tabelas agrupadas por domínio listando método HTTP, rota, finalidade e códigos de retorno (`200` a `503`).
4. **Perfis e Permissões de Acesso (Seção 1.3):** o que cada um dos `7` perfis pode consultar ou alterar, com o controle por perfil e por vínculo.
5. **Requisitos do EP2 e Decisões Técnicas da Equipe (Seções 1.4 e 1.5):** cada requisito do EP2 com a forma como foi atendido e onde conferir, seguido das escolhas técnicas da equipe e de seus motivos.
6. **Exemplos Práticos de Requisição e Resposta (Seção 2):** comandos `curl` copiáveis com payloads JSON enviados e respostas observadas (`200`, `201`, `204` sem corpo, `400` detalhado e `404` consistente).
7. **Guia Reproduzível de Execução Local e Testes (Seção 3):** pré-requisitos, inicialização do backend (`python backend/main.py`) e frontend (`npm ci` + `npm run dev`), execução dos `215` testes Pytest, `55` testes Vitest, orquestrador `scripts/ci_local.py` e roteiro de testes pela Swagger UI.
8. **Arquitetura e Integração Contínua (Seção 5):** síntese das 4 camadas da Clean Architecture e dos jobs `backend-ci` e `frontend-ci` do GitHub Actions.
9. **Equipe Discente e Divisão de Responsabilidades (Seção 6):** responsabilidades de cada integrante no EP2.

![README no GitHub — Seção 1.4: cada requisito do EP2, como foi atendido e onde conferir](evidencias/github/github-04-readme-requisitos.png)

#### Lógica Pedagógica Adotada

A estrutura do `README.md` parte do entendimento funcional (o que a API resolve e onde consultá-la) para a prática imediata (exemplos `curl` prontos para copiar e testar), passando pela execução local reproduzível e culminando na conexão com o mundo real e arquitetura interna — reduzindo a barreira de entrada tanto para avaliadores quanto para novos colaboradores.

Exemplo de requisição e resposta transcrito da Seção 2.2 do `README.md`:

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

#### Componente Extensionista: Possíveis usos da nossa API

Conforme exigido pelas diretrizes do entregável, a seção do **Componente Extensionista** foi redigida em linguagem empática, fluida e acessível, inserida na Seção 4 do `README.md` oficial:

> ### *4. Componente extensionista - Possíveis usos da nossa API*
>
> *(Texto transcrito da Seção 4 do README.md oficial)*
>
> Conexão do projeto acadêmico TrAcEs com demandas concretas da sociedade, instituições educacionais e empreendedores locais.
>
> Embora o **TrAcEs** tenha sido concebido inicialmente para aproximar famílias e escolas públicas da região do Cariri cearense, a estruturação do sistema como uma **API RESTful desacoplada, leve e documentada em OpenAPI 3.0.3** permite que o mesmo núcleo de serviços seja reaproveitado em diversos cenários reais fora da sala de aula:
>
> 1. **Escolas Públicas de Pequeno Porte e Creches Comunitárias:** Muitas unidades escolares municipais e rurais ainda dependem de cadernetas de papel ou planilhas isoladas em um único computador. Por exigir apenas Python e SQLite 3 (sem custos de licença ou servidores complexos), a API pode rodar em um computador modesto da secretaria, permitindo que múltiplos professores lancem notas e frequência e que as famílias consultem o boletim por celular na rede local ou internet.
>
> 2. **Cursos Livres, Escolas de Idiomas e Reforços Escolares (Negócios Locais):** Um pequeno empreendedor que gerencia um curso de reforço escolar, preparatório para o ENEM ou escola de música/informática pode consumir diretamente as rotas `/api/students`, `/api/classrooms`, `/api/teacher/grades/bulk` e `/api/teacher/attendance/bulk` para criar seu próprio aplicativo móvel, painel web ou bot de atendimento, sem precisar desenvolver do zero as regras de média ponderada e controle de faltas.
>
> 3. **Projetos Sociais, ONGs e Contraturno Esportivo/Cultural:** Associações comunitárias que oferecem oficinas gratuitas para crianças e adolescentes precisam comprovar assiduidade para manter bolsas, cestas básicas ou convênios públicos. A rota `/api/students/{id}/attendance` e o módulo de comunicados (`/api/teacher/announcements` e `/api/parent/announcements/{id}/read`) ajudam coordenadores a identificar faltas recorrentes precocemente e registrar a ciência dos responsáveis.
>
> 4. **Integração com Chatbots de WhatsApp / Telegram e Portais Existentes:** Como toda a comunicação trafega em JSON padronizado sobre HTTP, uma escola que já possui um site institucional ou um serviço de mensagens pode conectar um bot ao endpoint `/api/students/{id}/report-card` e `/api/parent/dependents` para enviar automaticamente resumos semanais de faltas e notas aos pais que possuem baixa familiaridade com sistemas web tradicionais.
>
> 5. **Redes de Educação Inclusiva, APAEs e Salas de Recursos Multifuncionais (Módulo AEE):** Instituições especializadas e secretarias municipais podem utilizar diretamente os endpoints `/api/aee/*` para coordenar escalas de intérpretes de Libras, transcritores e ledores, gerenciar pedidos de adaptação de provas e materiais didáticos (`/api/aee/documents`), emitir e exportar PEIs e Relatórios Anuais alinhados à Política Nacional de Educação Especial (`/api/aee/pei/{id}/export`) e acompanhar indicadores quantitativos por tipo de deficiência via `/api/aee/reports/attendances`, garantindo identificação visual acessível (pictogramas internacionais + texto alternativo `WCAG 2.1 AA`).

---

## 2. Link do Vídeo Explicativo no Google Drive

- **Link do vídeo explicativo (acesso aberto, máx. 5 minutos):** `[A preencher pela equipe após gravação e upload no Google Drive]`

---

## 3. Link do Repositório no GitHub

- **Repositório base (EP1):** <https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep1>
- **Repositório oficial do EP2:** <https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2>

> Nota: conforme diretriz do projeto, todo o desenvolvimento, validação automatizada e reauditoria do EP2 foram conduzidos em IDE local antes da sincronização com o GitHub.

---

## 4. Detalhe como cada membro da equipe contribuiu para o desenvolvimento do entregável

### Organização da Equipe, Divisão de Responsabilidades e Versionamento

#### Organização da Equipe e Divisão de Tarefas

O desenvolvimento da API RESTful completa, validação de dados, persistência SQLite, módulos institucionais (Secretaria, Recursos Humanos e AEE), acessibilidade WCAG e documentação OpenAPI/Swagger UI do TrAcEs (Entregável Parcial 2 — EP2 do Projeto Integrado IV / Integração de Sistemas) foi conduzido em regime colaborativo de *Pair Programming* e divisão especializada de responsabilidades entre os discentes do curso de Análise e Desenvolvimento de Sistemas da UFCA:

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                    DIVISÃO DE RESPONSABILIDADES NA EQUIPE                   │
├──────────────────────────────────────┬──────────────────────────────────────┤
│ ANTONIO ALEX DAYSON TOMAZ            │ MARIA ALEXSANDRA TOMAZ               │
├──────────────────────────────────────┼──────────────────────────────────────┤
│ • Arquitetura HTTP RESTful (86 rotas)│ • Validação Central (validators.py)  │
│ • Controladores & Persistência WAL   │ • OpenAPI 3.0.3 / Swagger UI (150 op)│
│ • Auth JWT/RBAC (7 perfis) & Headers │ • Telas Secretaria, RH, AEE & WCAG   │
│ • Módulos Secretaria, RH e AEE (API) │ • Pictogramas Oficiais PCD & Mobile  │
│ • Suíte Pytest (215 testes HTTP/Unit)│ • Redação README & Extensão (EP2)    │
│ • Pipeline Local (ci_local.py) & CI  │ • Registro TESTES.md & Markdownlint  │
└──────────────────────────────────────┴──────────────────────────────────────┘
```

#### Antonio Alex Dayson Tomaz (`2023009790`)

- Responsável pela evolução da arquitetura HTTP RESTful em [`backend/src/presentation/server.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/server.py), implementando os métodos `GET`, `POST`, `PUT`, `DELETE` (`204 No Content` sem corpo), `HEAD` e `OPTIONS`, rota raiz `GET /`, healthcheck real em `/api/health`, proteção contra *Path Traversal* em `/docs/`, cabeçalhos de segurança HTTP, limite de payload (`413`) e logs estruturados.
- Desenvolvimento e consolidação dos controladores e repositórios SQLite em [`controllers.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/controllers.py), [`aee_controller.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/aee_controller.py), [`database.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/infrastructure/database.py) e [`aee_repository.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/infrastructure/aee_repository.py), totalizando `86` rotas (`150` operações) sobre `41` tabelas em modo `WAL` (`busy_timeout`), queries 100% parametrizadas com `?`, proteção de integridade referencial (`409 Conflict`), inicialização idempotente sem perda de dados (`ensure_database_initialized()` em [`seed_data.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/seed_data.py)) e armazenamento seguro de laudos/documentos com `SHA-256` ([`file_storage.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/infrastructure/file_storage.py)).
- Implementação da autenticação JWT HS256 / PBKDF2 e controle de acesso RBAC para os 7 perfis ([`auth_service.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/application/auth_service.py)), geração atômica de matrículas diferenciadas (`ALU-` e `FUN-`), persistência real de grade horária/chamada docente e gerador de documentos exportáveis do AEE (`HTML`, `DOC` e `Markdown`).
- Ampliação da suíte automatizada do backend para `215` testes em Pytest (incluindo testes HTTP end-to-end, persistência pós-reinício de servidor, segurança, RBAC e contatos/emergência) e homologação contínua no executor local [`scripts/ci_local.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/scripts/ci_local.py).

##### Reflexões sobre Desempenho — Antonio Alex Dayson Tomaz

- **O membro cumpriu suas tarefas e contribuiu ativamente para as entregas combinadas?**
  Sim, plenamente. Antonio Alex Dayson Tomaz assumiu e entregou a totalidade dos itens de backend, banco de dados e testes sob sua responsabilidade dentro dos prazos pactuados. Conduziu a implementação das 86 rotas RESTful, a persistência durável em SQLite WAL, a segurança HTTP/JWT/RBAC e os módulos de Secretaria, RH e AEE, mantendo a API estável e validada durante todas as etapas do EP2.
- **O membro participou das discussões, reuniões e decisões da equipe de forma consistente?**
  Sim, com presença constante e contribuição propositiva. Participou de todas as sessões de alinhamento e *pair programming*, contribuindo decisivamente para preservar a Clean Architecture (4 camadas) consolidada no EP1, definir contratos claros de persistência entre Secretaria, RH, Docente e AEE e padronizar as respostas `200`/`201`/`204`/`400`/`404`/`409`/`413`.
- **O membro entregou resultados de qualidade e dentro do esperado pela equipe?**
  Sim, com elevado rigor técnico. A suíte automatizada evoluiu de `79` para `215` testes Pytest com `100%` de aprovação, cobrindo reinicialização real do servidor HTTP sobre SQLite sem perda de dados, bloqueio de vulnerabilidades, isolamento de perfis e execução verde em todas as 8 etapas do `scripts/ci_local.py`.
- **O membro demonstrou disposição para ajudar os colegas e colaborar na solução de problemas?**
  Sim, de maneira exemplar. Apoiou prontamente a integração entre o validador centralizado, os novos contratos de contato obrigatório/emergência e a especificação OpenAPI, além de atuar na depuração de falhas de sincronização entre backend e frontend durante a reauditoria final.
- **O membro manteve uma postura respeitosa, com comunicação clara e assertiva durante o projeto?**
  Sim, com conduta profissional e comunicação transparente. Manteve diálogo claro, cortês e objetivo em todas as fases, registrando decisões técnicas de forma explícita, acolhendo revisões e mantendo um ambiente colaborativo focado na qualidade da entrega.

#### Maria Alexsandra Tomaz (`2023018799`)

- Responsável pelo projeto e implementação do módulo centralizado de validação de entradas ([`backend/src/presentation/validators.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/validators.py)) com `FieldRule` e `validate_payload()`, assegurando validação rigorosa de obrigatoriedade, `null`, tipos, strings vazias, CPF, telefone brasileiro, e-mail, contato de emergência, blocos inclusivos e rejeição de campos extras (`additionalProperties: false`) com mapa padronizado de erros `400`/`404`.
- Estruturação completa da documentação interativa OpenAPI 3.0.3 / Swagger UI `5.36.0` ([`openapi_spec.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_spec.py) e [`openapi_aee.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/openapi_aee.py)), cobrindo `86` caminhos, `150` operações, `50` schemas, `BearerAuth` e `12` tags, além da sincronização dos espelhos offline ([`docs/swagger.html`](../swagger.html) e `frontend/public/swagger.html`).
- Construção, refatoração e adequação WCAG 2.1 AA / usabilidade (10 Heurísticas de Nielsen) das interfaces integradas do frontend SPA React 18 + Vite 6 (Portal Pais/Estudantes, Portal Docente, Secretaria, Recursos Humanos e AEE), incluindo responsividade mobile `375px`, Modo Alto Contraste AAA, integração dos 10 pictogramas oficiais PCD em `frontend/src/assets/pictograms/pcd/` e ampliação da suíte Vitest para `55` testes (`10` arquivos).
- Autoria e organização do [`README.md`](README.md) oficial do EP2 — incluindo exemplos `curl`/JSON, instruções reproduzíveis e a seção do Componente Extensionista (*"Possíveis usos da nossa API"*) —, registro em [`TESTES.md`](TESTES.md) (roteiro manual de `51` passos pela Swagger UI, com JSON enviado, esperado e observado, e as suítes automatizadas), consolidação deste relatório final e auditoria integral de conformidade no `markdownlint`.

##### Avaliação de Desempenho — Maria Alexsandra Tomaz

- **O membro cumpriu suas tarefas e contribuiu ativamente para as entregas combinadas?**
  Sim, de forma exemplar e pontual. Maria Alexsandra Tomaz cumpriu integralmente todas as metas assumidas para o EP2, responsabilizando-se pelo validador centralizado, pela documentação OpenAPI 3.0.3 / Swagger UI com 100% de cobertura das rotas, pela evolução acessível do frontend SPA, pela redação do `README.md` extensionista, pelo registro em `TESTES.md` e pela harmonização deste relatório final.
- **O membro participou das discussões, reuniões e decisões da equipe de forma consistente?**
  Sim, com engajamento contínuo e papel decisivo. Esteve presente em todas as deliberações técnicas e de usabilidade, conduzindo a padronização das mensagens de erro (`400`/`404`), a arquitetura de menus sem redundâncias, a organização pedagógica da documentação e a abordagem extensionista conectada a escolas públicas, cursos livres, ONGs e educação inclusiva.
- **O membro entregou resultados de qualidade e dentro do esperado pela equipe?**
  Sim, superando as expectativas em rigor e acabamento. Garantiu `100%` de cobertura das `86` rotas (`150` operações e `38/38` schemas de entrada com `additionalProperties: false`) no Swagger UI, `0` erros de tipagem TypeScript (`tsc --noEmit`), `55/55` testes Vitest aprovados, reauditoria final no Chrome (`0` erros no console, `0` requisições recusadas e `0` textos abaixo do contraste AA em 81 telas dos 7 perfis) e `0` avisos de `markdownlint` em toda a documentação.
- **O membro demonstrou disposição para ajudar os colegas e colaborar na solução de problemas?**
  Sim, com grande espírito de equipe e proatividade. Colaborou ativamente na revisão técnica dos entregáveis do EP2, na validação ponta a ponta dos fluxos da API pelo navegador e na catalogação das evidências visuais em [`docs/pi4-ep2/evidencias/`](evidencias).
- **O membro manteve uma postura respeitosa, com comunicação clara e assertiva durante o projeto?**
  Sim, mantendo elevado padrão ético e comunicativo. Destacou-se pela empatia, clareza na exposição de ideias e assertividade na revisão técnica e textual, mantendo um ambiente colaborativo e garantindo que todas as decisões fossem tomadas em consenso e com rigor acadêmico.

#### Uso do GitHub, Estratégia de Versionamento e Governança de CI

- **Fluxo de Trabalho e Validação Contínua:** desenvolvimento incremental em ambiente local, com validação obrigatória pelo orquestrador `scripts/ci_local.py` antes de cada envio ao GitHub, onde o GitHub Actions repete a validação (`backend-ci` e `frontend-ci`) a cada *push*.
- **Commits Semânticos Padronizados (Conventional Commits):**
  - `feat`: recursos da API RESTful, Secretaria, Recursos Humanos, AEE e acessibilidade.
  - `test`: suítes Pytest (`215` testes) e Vitest (`55` testes).
  - `docs`: `README.md`, `TESTES.md`, especificação OpenAPI / Swagger UI, evidências e este relatório.
  - `ci`: pipeline `.github/workflows/ci.yml` e orquestrador `scripts/ci_local.py`.
  - `build` / `chore`: configuração do frontend e estrutura do repositório.
- **Autoria e Coautoria:** cada commit registra como autor o integrante que desenvolveu a parte correspondente; os commits compartilhados levam coautoria (`Co-authored-by`), exibida no GitHub com os dois integrantes.
- **Rastreabilidade Histórica dos Entregáveis:** documentação de cada ciclo preservada em `docs/pi4-ep1/` e `docs/pi4-ep2/`, com banco local (`*.db`) excluído no `.gitignore` e arquivos internos de planejamento mantidos fora do versionamento via `.git/info/exclude`.

---

## 5. Evidências das Contribuições Coletivas e Individuais

### Demonstração do Funcionamento e Matriz de Evidências

#### Evidência 1: Execução e Aprovação das Suítes de Testes (`215` Pytest + `55` Vitest)

Comandos executados localmente e integrados ao pipeline CI (`scripts/ci_local.py` e `.github/workflows/ci.yml`):

```powershell
python -m pytest -v --junitxml=reports/pytest-results.xml
```

- **Resultado observado (Backend):** **`215 passed` (100% de aprovação)**, cobrindo `58` testes unitários de domínio e validação, `51` de API HTTP, repositórios e persistência, `8` de Secretaria, RH e AEE com reinício do servidor, `11` de segurança HTTP, SQLite WAL, JWT e contatos/emergência e `87` da reauditoria UX/QA (permissões por perfil e vínculo, integridade dos dados, consistência da API, exemplos do README e roteiro do `TESTES.md`) (`reports/pytest-results.xml`).

#### Evidência 2: Verificação de Tipos, Testes Unitários e Build do Frontend SPA (`Vite`)

```powershell
cd frontend
npm run typecheck
npm test
npm run build
```

- **Resultado observado (Frontend):** `tsc --noEmit` com **`0` erros**, Vitest com **`10` arquivos e `55` testes aprovados** (`shell_accessibility.test.tsx`, `parent_portal.test.tsx`, `teacher_portal.test.tsx`, `secretaria_rh.test.tsx`, `aee_pictograms.test.tsx`, `reaud_etapa3_sessao.test.tsx`, `reaud_etapa6_dados.test.tsx`, `reaud_etapa7_navegacao.test.tsx`, `reaud_etapa8_a11y.test.tsx` e `reaud_etapa9_final.test.tsx`) e build de produção Vite concluído com sucesso (`dist/assets/index-*.js` ~`404 kB` com *code splitting* via `React.lazy`).

#### Evidência 3: Documentação OpenAPI 3.0.3, Persistência SQLite e Registro `TESTES.md`

- Especificação ao vivo em `/docs`, `/apidocs/`, `/openapi.json` e `/apispec_1.json` (e offline em [`docs/swagger.html`](../swagger.html)) cobrindo **`86` caminhos, `150` operações, `50` schemas e `12` tags**.
- Roteiro manual de `51` passos executado pela Swagger UI, com payloads JSON, status esperado e observado, em [`TESTES.md`](TESTES.md) (espelhado em [`docs/pi4-ep2/TESTES.md`](TESTES.md)); o teste `test_reaud_testes_md.py` reexecuta cada passo a cada execução do Pytest.
- Publicação no GitHub: histórico de commits com autoria individual e coautoria nos commits compartilhados, e execuções do GitHub Actions aprovadas (`backend-ci` e `frontend-ci`), com os artefatos `pytest-results-report` e `vitest-results-report` (capturas em [`docs/pi4-ep2/evidencias/github/`](evidencias/github)).

![GitHub — histórico de commits com autoria e coautoria](evidencias/github/github-01-commits.png)

![GitHub Actions — execuções do workflow CI - TrAcEs aprovadas](evidencias/github/github-02-actions.png)

![GitHub Actions — jobs backend-ci e frontend-ci aprovados, com os artefatos dos testes](evidencias/github/github-03-execucao-ci.png)

### Matriz Integral de Evidências Capturadas (`37` capturas da reauditoria final e `4` do GitHub em `docs/pi4-ep2/evidencias/`)

| Evidência | Escopo Demonstrado | Arquivo |
| :--- | :--- | :--- |
| Swagger UI — Visão geral | Cabeçalho, descrição da autenticação, botão **Authorize** e as `12` tags da OpenAPI `3.0.3` | [`swagger-01-visao-geral.png`](evidencias/reauditoria-final/swagger-01-visao-geral.png) |
| Swagger UI — Sistema, Autenticação e Estudantes | `GET /`, `/api/health`, login JWT e CRUD de estudantes (cadeado nas rotas protegidas) | [`swagger-02-sistema-autenticacao-estudantes.png`](evidencias/reauditoria-final/swagger-02-sistema-autenticacao-estudantes.png) |
| Swagger UI — Responsáveis e Turmas | CRUD de responsáveis, vínculos N:N e turmas | [`swagger-03-responsaveis-turmas.png`](evidencias/reauditoria-final/swagger-03-responsaveis-turmas.png) |
| Swagger UI — Módulos Responsável e Docente | Boletim, notas, frequência, avisos, avaliações, notas e chamada em lote | [`swagger-04-modulos-responsavel-docente.png`](evidencias/reauditoria-final/swagger-04-modulos-responsavel-docente.png) |
| Swagger UI — Secretaria | Fichas com matrícula `ALU-`, enturmação e laudos | [`swagger-05-secretaria.png`](evidencias/reauditoria-final/swagger-05-secretaria.png) |
| Swagger UI — Recursos Humanos | Servidores com matrícula `FUN-`, cargos, contratos e laudos | [`swagger-06-recursos-humanos.png`](evidencias/reauditoria-final/swagger-06-recursos-humanos.png) |
| Swagger UI — Módulo AEE | As 3 tags do AEE: gestão e equipe, agendamentos e comunicação, PEI, sessões e inclusão | [`swagger-07-aee.png`](evidencias/reauditoria-final/swagger-07-aee.png) |
| Swagger UI — Schemas | `ValidationError400` e `StudentInput` abertos, com os campos obrigatórios marcados | [`swagger-08-schemas.png`](evidencias/reauditoria-final/swagger-08-schemas.png) |
| Swagger UI — Passo 3 do `TESTES.md` | Rota protegida sem token — `401` com a orientação para obter o token | [`passo-03.png`](evidencias/roteiro-swagger/passo-03.png) |
| Swagger UI — Passo 4 do `TESTES.md` | Login com a conta DEV — `200` com o token usado no **Authorize** | [`passo-04.png`](evidencias/roteiro-swagger/passo-04.png) |
| Swagger UI — Passo 6 do `TESTES.md` | Cadastro de estudante — `201 Created` | [`passo-06.png`](evidencias/roteiro-swagger/passo-06.png) |
| Swagger UI — Passo 8 do `TESTES.md` | Atualização parcial (só o e-mail) — `200 OK` | [`passo-08.png`](evidencias/roteiro-swagger/passo-08.png) |
| Swagger UI — Passo 9 do `TESTES.md` | Exclusão — `204 No Content`, sem corpo | [`passo-09.png`](evidencias/roteiro-swagger/passo-09.png) |
| Swagger UI — Passo 10 do `TESTES.md` | Consulta do estudante excluído — `404 Not Found` | [`passo-10.png`](evidencias/roteiro-swagger/passo-10.png) |
| Swagger UI — Passo 13 do `TESTES.md` | Validação por campo — `400 Bad Request` com o mapa `errors` | [`passo-13.png`](evidencias/roteiro-swagger/passo-13.png) |
| Swagger UI — Passo 17 do `TESTES.md` | Notas em lote pelo docente — `201 Created` | [`passo-17.png`](evidencias/roteiro-swagger/passo-17.png) |
| Swagger UI — Passo 30 do `TESTES.md` | Ficha completa da Secretaria — `201` com a matrícula `ALU-` | [`passo-30.png`](evidencias/roteiro-swagger/passo-30.png) |
| Swagger UI — Passo 35 do `TESTES.md` | CPF repetido na Secretaria — `409 Conflict` | [`passo-35.png`](evidencias/roteiro-swagger/passo-35.png) |
| Swagger UI — Passo 40 do `TESTES.md` | Professora do AEE no RH — `201` com a matrícula `FUN-` | [`passo-40.png`](evidencias/roteiro-swagger/passo-40.png) |
| Swagger UI — Passo 45 do `TESTES.md` | PEI criado pela equipe AEE — `201 Created` | [`passo-45.png`](evidencias/roteiro-swagger/passo-45.png) |
| Swagger UI — Passo 50 do `TESTES.md` | Reserva de vaga já ocupada — `409 Conflict` | [`passo-50.png`](evidencias/roteiro-swagger/passo-50.png) |
| Swagger UI — Passo 51 do `TESTES.md` | Responsável tenta confirmar a reserva — `403 Forbidden` | [`passo-51.png`](evidencias/roteiro-swagger/passo-51.png) |
| Frontend Web — versão final | Família — Início com os alertas e os 3 filhos (1366 px) | [`R_responsavel_inicio_1366.png`](evidencias/reauditoria-final/R_responsavel_inicio_1366.png) |
| Frontend Web — versão final | Docente — chamada do dia em lista (1366 px) | [`R_docente_frequencia_1366.png`](evidencias/reauditoria-final/R_docente_frequencia_1366.png) |
| Frontend Web — versão final | Equipe AEE — PEI com abas navegáveis pelo teclado (1366 px) | [`R_equipe_aee_pei_1366.png`](evidencias/reauditoria-final/R_equipe_aee_pei_1366.png) |
| Frontend Web — versão final | Secretaria — listagem com matrícula `ALU-` (1366 px) | [`R_secretaria_inicio_1366.png`](evidencias/reauditoria-final/R_secretaria_inicio_1366.png) |
| Frontend Web — versão final | Recursos Humanos — listagem com matrícula `FUN-` (1366 px) | [`R_recursos_humanos_inicio_1366.png`](evidencias/reauditoria-final/R_recursos_humanos_inicio_1366.png) |
| Frontend Web — versão final | Modo Dev — Swagger UI embutida (1366 px) | [`R_desenvolvedor_api_swagger_1366.png`](evidencias/reauditoria-final/R_desenvolvedor_api_swagger_1366.png) |
| Frontend Web — versão final | Família — Frequência no celular (375 px) | [`R_responsavel_frequencia_375.png`](evidencias/reauditoria-final/R_responsavel_frequencia_375.png) |
| Frontend Web — versão final | Docente — chamada do dia no celular (375 px) | [`R_docente_frequencia_375.png`](evidencias/reauditoria-final/R_docente_frequencia_375.png) |
| Código-fonte — `server.py` | Rota raiz `GET /` em JSON, `do_DELETE` (autenticação, parâmetros e vínculo antes da operação) e `204` sem corpo nem `Content-Type` | [`codigo-01-server-rotas-delete204.png`](evidencias/reauditoria-final/codigo-01-server-rotas-delete204.png) |
| Código-fonte — `validators.py` | `FieldRule` declarativa, `bool` recusado como número e campos extras, ausentes e nulos com erro `400` por campo | [`codigo-02-validators-400.png`](evidencias/reauditoria-final/codigo-02-validators-400.png) |
| Código-fonte — `seed_data.py` e `database.py` | `ensure_database_initialized()` sem apagar dados e conexão com `foreign_keys = ON`, `busy_timeout` e `WAL` | [`codigo-03-persistencia-sqlite.png`](evidencias/reauditoria-final/codigo-03-persistencia-sqlite.png) |
| Código-fonte — `openapi_spec.py` | Erro `400` padronizado e `StudentInput` com `required` e `additionalProperties: false` | [`codigo-04-openapi-schemas.png`](evidencias/reauditoria-final/codigo-04-openapi-schemas.png) |
| Código-fonte — `test_http_api_full.py` | Teste HTTP: cadastro e exclusão sobrevivem ao reinício do servidor no mesmo SQLite | [`codigo-05-teste-persistencia.png`](evidencias/reauditoria-final/codigo-05-teste-persistencia.png) |
| Código-fonte — `auth_service.py` | Senhas com PBKDF2-HMAC-SHA256 e token JWT HS256 emitido, assinado e validado | [`codigo-06-autenticacao-jwt.png`](evidencias/reauditoria-final/codigo-06-autenticacao-jwt.png) |
| Terminal — `python scripts/ci_local.py` | Saída real (trecho com o resultado de cada etapa): `215` Pytest, `55` Vitest, `tsc`, `vite build`, documentação e as `8` etapas aprovadas | [`ci-local-terminal.png`](evidencias/reauditoria-final/ci-local-terminal.png) |
| GitHub — Commits | Histórico da `main` com autoria individual e coautoria nos commits compartilhados | [`github-01-commits.png`](evidencias/github/github-01-commits.png) |
| GitHub — Actions | Execuções do workflow `CI - TrAcEs` aprovadas a cada *push* | [`github-02-actions.png`](evidencias/github/github-02-actions.png) |
| GitHub — Execução do CI | Jobs `backend-ci` e `frontend-ci` aprovados e artefatos `pytest-results-report` e `vitest-results-report` | [`github-03-execucao-ci.png`](evidencias/github/github-03-execucao-ci.png) |
| GitHub — README, Seção 1.4 | Tabela com cada requisito do EP2, como foi atendido e onde conferir | [`github-04-readme-requisitos.png`](evidencias/github/github-04-readme-requisitos.png) |

As figuras das Seções 1 a) e 1 b) e três figuras da galeria abaixo (login, cadastro de estudante e ficha da Secretaria) são recortes das capturas da Swagger UI listadas acima, com o comando, a URL, o status e o corpo da resposta, guardados em [`docs/pi4-ep2/evidencias/relatorio/`](evidencias/relatorio).

### Galeria de Evidências Visuais

![Swagger UI — Visão geral da documentação OpenAPI 3.0.3](evidencias/reauditoria-final/swagger-01-visao-geral.png)

![Swagger UI — Schemas com campos obrigatórios](evidencias/reauditoria-final/swagger-08-schemas.png)

![Swagger UI — Login com a conta DEV e token para o Authorize](evidencias/relatorio/relatorio-06-login-conta-dev.png)

![Swagger UI — Cadastro de estudante 201 Created](evidencias/relatorio/relatorio-07-cadastro-estudante-201.png)

![Swagger UI — Exclusão 204 No Content](evidencias/roteiro-swagger/passo-09.png)

![Swagger UI — Ficha da Secretaria 201 com matrícula ALU-](evidencias/relatorio/relatorio-08-ficha-secretaria-alu.png)

![Frontend — Família, Início (1366 px)](evidencias/reauditoria-final/R_responsavel_inicio_1366.png)

![Frontend — Docente, chamada do dia (1366 px)](evidencias/reauditoria-final/R_docente_frequencia_1366.png)

![Frontend — Equipe AEE, PEI (1366 px)](evidencias/reauditoria-final/R_equipe_aee_pei_1366.png)

![Frontend — Docente, chamada do dia no celular (375 px)](evidencias/reauditoria-final/R_docente_frequencia_375.png)

![Código-fonte — validators.py (validação centralizada e erro 400 por campo)](evidencias/reauditoria-final/codigo-02-validators-400.png)

![Código-fonte — auth_service.py (PBKDF2 e JWT HS256)](evidencias/reauditoria-final/codigo-06-autenticacao-jwt.png)

![Terminal — python scripts/ci_local.py com as 8 etapas aprovadas](evidencias/reauditoria-final/ci-local-terminal.png)

---

## 6. Uso Transparente e Crítico de Ferramentas de Inteligência Artificial Generativa

Em consonância com as diretrizes de integridade acadêmica da Universidade Federal do Cariri (UFCA), a equipe declara de forma transparente que, durante o desenvolvimento do EP2, utilizou assistente de IA generativa (modelo Gemini integrado à IDE local) exclusivamente como instrumento secundário de apoio à revisão técnica, identificação de falhas e estruturação de documentação, mantendo a validação prática em ambiente local (`pytest`, `vitest`, `markdownlint` e testes ao vivo na Swagger UI e no navegador). O projeto arquitetural, a concepção do pipeline e o raciocínio crítico foram conduzidos de forma autônoma pelos discentes Antonio Alex Dayson Tomaz e Maria Alexsandra Tomaz. Três usos relevantes estão sintetizados abaixo:

### 6.1 Apoio na Detecção de Falhas e Padronização de Validações (`validators.py`) — Aceita

- **Ferramenta e objetivo:** Assistente de IA generativa (Gemini na IDE local), para revisar falhas potenciais na validação de payloads JSON (`POST` e `PUT`) e evitar duplicação de regras nos controladores.
- **Descrição da solicitação:** Identificar casos de borda na validação de tipos numéricos, nulos e campos extras em Python.
- **Principal sugestão fornecida pela IA:** Centralizar a validação em regras declarativas (`FieldRule`) e checar explicitamente `not isinstance(value, bool)` em campos numéricos.
- **Avaliação crítica da equipe:** Em Python, `bool` herda de `int` (`isinstance(True, int) == True`), o que permitiria valores booleanos passarem como notas ou IDs.
- **Decisão adotada:** **Aceita.** A regra foi incorporada em [`validators.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/presentation/validators.py) e validada por testes unitários.
- **Fundamentação da decisão:** Testes automatizados em [`test_validators.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/tests/unit/test_validators.py), semântica de tipos do Python 3.12 e boas práticas da RFC 9110 (`400 Bad Request` detalhado por campo).

### 6.2 Proposta de Substituição da Arquitetura Nativa por Flask + Flasgger + `uv` — Rejeitada

- **Ferramenta e objetivo:** Assistente de IA generativa (Gemini na IDE local), consultado sobre a evolução da API do EP1 para o EP2.
- **Descrição da solicitação:** Verificar como estruturar as rotas (incluindo `GET /`), a documentação Swagger e a persistência em SQLite da API do TrAcEs.
- **Principal sugestão fornecida pela IA:** Reescrever o backend em um arquivo monolítico Flask com Flasgger (Swagger 2.0) e migrar o ambiente Python para o gerenciador `uv`.
- **Avaliação crítica da equipe (Limitação Identificada):** A recomendação mostrou-se genérica e inadequada ao contexto real do projeto, pois descartaria a Clean Architecture (4 camadas) consolidada no EP1, alteraria o pipeline de CI (`.github/workflows/ci.yml`), adicionaria dependências externas desnecessárias e quebraria a integração com o proxy do Vite e o OpenAPI 3.0.3 já conectado ao frontend.
- **Decisão adotada:** **Rejeitada e substituída por solução própria.** A equipe manteve o backend em Python 3.12 com `.venv` e biblioteca padrão, implementando diretamente a rota `GET /`, a documentação em `/docs` e `/apidocs/`, a especificação em `/openapi.json` e `/apispec_1.json`, o `DELETE` com `204` sem corpo e a inicialização idempotente do SQLite.
- **Fundamentação da decisão:** Princípios de Clean Architecture (Martin, 2017), continuidade arquitetural do EP1 e aderência ao padrão OpenAPI 3.0.3. As decisões técnicas da equipe estão descritas na Seção 1.5 do [`README.md`](README.md#15-decisões-técnicas-da-equipe).

### 6.3 Revisão Textual, Documentação (`README.md` / `TESTES.md`) e Regra de Campos Opcionais — Modificada

- **Ferramenta e objetivo:** Assistente de IA generativa (Gemini na IDE local), para revisar a clareza técnica dos documentos Markdown (`markdownlint`) e endurecer a rejeição de strings vazias nos endpoints de atualização.
- **Descrição da solicitação:** Revisar o texto técnico do relatório/`README.md` e bloquear campos de texto vazios em rotas `PUT`.
- **Principal sugestão fornecida pela IA:** Aplicar bloqueio irrestrito de string vazia (`""`) a todos os campos textuais de entrada.
- **Avaliação crítica da equipe:** Ao testar a integração real com a interface React, a equipe verificou que campos opcionais como `description` e `justification` podem legitimamente ser enviados vazios pelo usuário, de modo que o bloqueio irrestrito causaria erro `400` indevido na operação docente.
- **Decisão adotada:** **Modificada.** A equipe ajustou a regra introduzindo o parâmetro `allow_empty=True` apenas para campos descritivos opcionais, preservando a validação estrita nos campos obrigatórios.
- **Fundamentação da decisão:** Testes de integração entre frontend React e API RESTful e coerência com o contrato OpenAPI (`required`, `minLength` e `additionalProperties: false`).

---

## 7. Checklist do Aprendizado

- [x] **Revisão de Conceitos e Artefatos:** Lemos o nosso trabalho final e garantimos que os conceitos técnicos, diagramas e metodologias de Análise e Desenvolvimento de Sistemas exigidos para este Entregável Parcial 2 (EP2) — incluindo API RESTful (`GET`, `POST`, `PUT`, `DELETE` e códigos `200`/`201`/`204`/`400`/`404`/`409`), POO em Python, Clean Architecture (4 camadas), modelagem relacional SQLite 3, OpenAPI 3.0.3 / Swagger UI e acessibilidade/usabilidade — foram aplicados corretamente e fazem sentido para o cenário do projeto TrAcEs.
- [x] **Reflexão Prática:** Como equipe, conseguimos compreender de que forma a solução proposta e os requisitos levantados nesta fase do Projeto Integrado IV geram valor ou resolvem o problema real proposto no desafio, inclusive sob a perspectiva extensionista? Sim — a API RESTful desacoplada do TrAcEs reduz a fragmentação de dados escolares e apoia a prevenção à evasão, além de poder ser reutilizada em escolas públicas, cursos livres, ONGs e redes de educação inclusiva (conforme a seção *"Possíveis usos da nossa API"*).
- [x] **Completude:** Verificamos o roteiro original do projeto e confirmamos que todas as perguntas e requisitos do EP2 foram respondidos na íntegra com a devida profundidade *(restando apenas preencher o link do vídeo no Google Drive)*.
- [x] **Transparência e Equidade:** As evidências de contribuição coletivas e individuais (fotos, atas, commits) anexadas no item 5 refletem de forma honesta, justa e transparente a dedicação de cada membro da equipe (Antonio Alex Dayson Tomaz e Maria Alexsandra Tomaz).
- [x] **Uso Crítico de Ferramentas (IA):** Revisamos as respostas do item 6 e garantimos transparência no uso de IAs Generativas, documentando adequadamente os prompts, as avaliações críticas e, obrigatoriamente, evidenciando pelo menos uma situação em que a resposta da IA precisou ser corrigida ou rejeitada.
- [x] **Qualidade e Profissionalismo:** O documento passou por uma revisão final de formatação, clareza e ortografia (incluindo conformidade com o `markdownlint`), apresentando uma linguagem técnica e profissional condizente com a área de Tecnologia e Desenvolvimento de Software.
- [x] **Originalidade e Autoria:** Garantimos que a fundamentação do trabalho foi construída com as ideias da equipe, que o auxílio de IA serviu apenas como apoio metodológico (conforme declarado) e que todas as fontes e referências bibliográficas utilizadas foram devidamente citadas.

---

## 8. Referências Bibliográficas e Normativas

As referências estão listadas conforme padrão ABNT NBR 6023:

1. **FIELDING, Roy Thomas.** *Architectural Styles and the Design of Network-based Software Architectures*. Tese (Doutorado em Ciência da Computação) — University of California, Irvine, 2000.
2. **MARTIN, Robert C.** *Clean Architecture: A Craftsman's Guide to Software Structure and Design*. Boston: Prentice Hall, 2017.
3. **OPENAPI INITIATIVE.** *OpenAPI Specification v3.0.3*. 2020. Disponível em: <https://spec.openapis.org/oas/v3.0.3>. Acesso em: 14 dez. 2026.
4. **IETF.** *RFC 9110: HTTP Semantics*. Internet Engineering Task Force, 2022. Disponível em: <https://www.rfc-editor.org/rfc/rfc9110>. Acesso em: 14 dez. 2026.
5. **PYTHON SOFTWARE FOUNDATION.** *Python 3.12 Documentation: sqlite3 & http.server*. 2026. Disponível em: <https://docs.python.org/3.12/>. Acesso em: 14 dez. 2026.
6. **W3C.** *Web Content Accessibility Guidelines (WCAG) 2.1*. World Wide Web Consortium, 2018. Disponível em: <https://www.w3.org/TR/WCAG21/>. Acesso em: 14 dez. 2026.
7. **NIELSEN, Jakob.** *10 Usability Heuristics for User Interface Design*. Nielsen Norman Group, 1994. Disponível em: <https://www.nngroup.com/articles/ten-usability-heuristics/>. Acesso em: 14 dez. 2026.

---

## 9. Anexos: Configuração do Pytest, Pipeline de CI e Documentação OpenAPI

### `pytest.ini` (raiz do repositório)

```ini
[pytest]
testpaths = backend/tests
norecursedirs = .venv node_modules frontend .git
pythonpath = backend
markers =
    auth_enforced: executa o teste com TRACES_AUTH_MODE=enforced (token obrigatório, padrão da aplicação)
```

### Artefatos Complementares Versionados no Repositório

- **Pipeline de Integração Contínua:** [`.github/workflows/ci.yml`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/.github/workflows/ci.yml) e executor local [`scripts/ci_local.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/scripts/ci_local.py).
- **Schema SQLite (`41` tabelas):** [`backend/src/infrastructure/schema.sql`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/src/infrastructure/schema.sql).
- **Documentação OpenAPI Offline:** [`docs/swagger.html`](../swagger.html) e espelho SPA em `frontend/public/swagger.html`.
- **Registro Completo de Testes e Persistência:** [`TESTES.md`](TESTES.md) e [`docs/pi4-ep2/TESTES.md`](TESTES.md).
