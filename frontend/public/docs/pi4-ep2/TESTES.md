# Registro de Testes da API RESTful — TrAcEs (PI4-EP2)

[//]: # "Cópia gerada por scripts/sync_docs.py a partir de TESTES.md. Edite o original."

Este documento registra como a API do **TrAcEs — Trilha de Acompanhamento Estudantil** foi testada na versão final (reauditoria final). Está dividido em duas partes independentes:

- **Roteiro manual pela Swagger UI (Seção 2):** 51 passos numerados, na ordem, com o JSON enviado, o resultado esperado e o observado. Qualquer pessoa pode repeti-lo em `http://127.0.0.1:8000/docs` logo após instalar o projeto.
- **Suítes automatizadas (Seção 3):** Pytest (backend), Vitest (frontend), reauditoria final e CI.

---

## 1. Ambiente e Condições da Execução

- **Execução:** na reauditoria final, numa **instalação nova** (sem `school.db`; a carga inicial de demonstração é criada na primeira inicialização).
- **Backend:** Python `3.12` + biblioteca padrão (`http.server`, `sqlite3`, `hashlib`, `hmac`, `gzip`, `logging`), iniciado com `python backend/main.py --no-reload`.
- **Banco de dados:** SQLite 3 em modo `WAL`, `41` tabelas. Os testes automatizados usam bancos temporários (`tmp_path`).
- **URL base da API:** `http://127.0.0.1:8000` · **Swagger UI:** `http://127.0.0.1:8000/docs` (alias `/apidocs/`) · **OpenAPI 3.0.3:** `/openapi.json` (alias `/apispec_1.json`), com `86` caminhos e `150` operações.
- **Autenticação:** token obrigatório (`TRACES_AUTH_MODE=enforced`, padrão). As contas de demonstração dos 7 perfis usam a senha `traces123` (lista no [`README.md` — Seção 2.0](README.md#20-obter-o-token-de-acesso-post-apiauthlogin)).
- **Datas geradas pelo servidor:** nas respostas exibidas, os campos que a API preenche com a data e a hora da própria execução (`created_at`, `updated_at`, `date_published`) aparecem como `"<data e hora da execução>"`. Ao repetir o roteiro, eles trazem a data em que ele for executado.
- **Identificadores:** os `id` mostrados (estudante `4`, aviso `5`, ficha `5`, PEI `2`…) são os que uma instalação nova devolve seguindo o roteiro na ordem. Em um banco já usado, use o `id` devolvido pela própria API.

---

## 2. Roteiro manual pela Swagger UI

### 2.1 Como executar

1. Inicie o backend numa instalação nova (`python backend/main.py --no-reload`) e abra `http://127.0.0.1:8000/docs`.
2. Siga os passos na ordem. Em cada um: abra a operação, clique em **Try it out**, preencha os parâmetros do caminho e da consulta e, quando houver, cole o **corpo enviado**. Depois clique em **Execute**.
3. Nos passos de **login**, copie o valor de `token` da resposta, clique em **Authorize** (cadeado no topo), cole o token e confirme. A linha **Token (Authorize)** de cada passo indica qual token deve estar ativo.

**Conferência deste registro:**
- o roteiro foi executado pela própria Swagger UI, com cliques reais no Chrome, e os 51 passos devolveram o status esperado (51/51);
- o teste [`test_reaud_testes_md.py`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/backend/tests/integration/test_reaud_testes_md.py) relê esta seção e repete cada passo numa instalação nova a cada execução do Pytest e do CI. Se o documento e a API divergirem, o teste falha.

### 2.2 Resumo dos passos

| Passo | Cenário | Operação | Token | Esperado | Observado (HTTP) | Observado (Swagger UI) | Situação |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| 1 | Rota inicial pública | `GET /` | — | `200` | `200` | `200` | Aprovado |
| 2 | Saúde da API e do banco | `GET /api/health` | — | `200` | `200` | `200` | Aprovado |
| 3 | Rota protegida sem token | `GET /api/students` | — | `401` | `401` | `401` | Aprovado |
| 4 | Login com a conta DEV | `POST /api/auth/login` | — | `200` | `200` | `200` | Aprovado |
| 5 | Listar estudantes | `GET /api/students` | `DEV` | `200` | `200` | `200` | Aprovado |
| 6 | Cadastrar estudante | `POST /api/students` | `DEV` | `201` | `201` | `201` | Aprovado |
| 7 | Consultar o estudante cadastrado | `GET /api/students/4` | `DEV` | `200` | `200` | `200` | Aprovado |
| 8 | Atualizar só o e-mail (PUT parcial) | `PUT /api/students/4` | `DEV` | `200` | `200` | `200` | Aprovado |
| 9 | Excluir o estudante | `DELETE /api/students/4` | `DEV` | `204` | `204` | `204` | Aprovado |
| 10 | Consultar o estudante excluído | `GET /api/students/4` | `DEV` | `404` | `404` | `404` | Aprovado |
| 11 | Atualizar o estudante excluído | `PUT /api/students/4` | `DEV` | `404` | `404` | `404` | Aprovado |
| 12 | Excluir de novo o estudante excluído | `DELETE /api/students/4` | `DEV` | `404` | `404` | `404` | Aprovado |
| 13 | Campos vazio, nulo, ausente e extra | `POST /api/students` | `DEV` | `400` | `400` | `400` | Aprovado |
| 14 | JSON malformado | `POST /api/students` | `DEV` | `400` | `400` | `400` | Aprovado |
| 15 | Turma com matrículas não pode ser excluída | `DELETE /api/classrooms/1` | `DEV` | `409` | `409` | `409` | Aprovado |
| 16 | Login do docente | `POST /api/auth/login` | — | `200` | `200` | `200` | Aprovado |
| 17 | Lançar notas em lote | `POST /api/teacher/grades/bulk` | `TEACHER` | `201` | `201` | `201` | Aprovado |
| 18 | Nota para estudante inexistente | `POST /api/teacher/grades/bulk` | `TEACHER` | `400` | `400` | `400` | Aprovado |
| 19 | Publicar aviso para todos | `POST /api/teacher/announcements` | `TEACHER` | `201` | `201` | `201` | Aprovado |
| 20 | Editar o aviso | `PUT /api/teacher/announcements/5` | `TEACHER` | `200` | `200` | `200` | Aprovado |
| 21 | Login da responsável | `POST /api/auth/login` | — | `200` | `200` | `200` | Aprovado |
| 22 | Filhos da responsável | `GET /api/parent/dependents` | `PARENT` | `200` | `200` | `200` | Aprovado |
| 23 | Boletim do João | `GET /api/students/1/report-card` | `PARENT` | `200` | `200` | `200` | Aprovado |
| 24 | Frequência do João em março | `GET /api/students/1/attendance` | `PARENT` | `200` | `200` | `200` | Aprovado |
| 25 | Confirmar leitura do aviso | `POST /api/parent/announcements/5/read` | `PARENT` | `200` | `200` | `200` | Aprovado |
| 26 | Responsável tenta ler o RH | `GET /api/rh/employees` | `PARENT` | `403` | `403` | `403` | Aprovado |
| 27 | Excluir o aviso (docente) | `DELETE /api/teacher/announcements/5` | `TEACHER` | `204` | `204` | `204` | Aprovado |
| 28 | Login da Secretaria | `POST /api/auth/login` | — | `200` | `200` | `200` | Aprovado |
| 29 | Catálogo de opções da ficha | `GET /api/secretaria/catalog` | `SECRETARY` | `200` | `200` | `200` | Aprovado |
| 30 | Cadastrar ficha completa | `POST /api/secretaria/students` | `SECRETARY` | `201` | `201` | `201` | Aprovado |
| 31 | Buscar pelo CPF com pontuação | `GET /api/secretaria/students` | `SECRETARY` | `200` | `200` | `200` | Aprovado |
| 32 | Atualizar o telefone (PUT parcial) | `PUT /api/secretaria/students/5` | `SECRETARY` | `200` | `200` | `200` | Aprovado |
| 33 | Enturmar no 6º Ano B | `POST /api/secretaria/students/5/enrollments` | `SECRETARY` | `201` | `201` | `201` | Aprovado |
| 34 | Repetir a mesma enturmação | `POST /api/secretaria/students/5/enrollments` | `SECRETARY` | `409` | `409` | `409` | Aprovado |
| 35 | Cadastrar de novo o mesmo CPF | `POST /api/secretaria/students` | `SECRETARY` | `409` | `409` | `409` | Aprovado |
| 36 | Ficha com campo não permitido | `POST /api/secretaria/students` | `SECRETARY` | `400` | `400` | `400` | Aprovado |
| 37 | Excluir a ficha | `DELETE /api/secretaria/students/5` | `SECRETARY` | `204` | `204` | `204` | Aprovado |
| 38 | Consultar a ficha excluída | `GET /api/secretaria/students/5` | `SECRETARY` | `404` | `404` | `404` | Aprovado |
| 39 | Login do RH | `POST /api/auth/login` | — | `200` | `200` | `200` | Aprovado |
| 40 | Cadastrar professora do AEE | `POST /api/rh/employees` | `HR` | `201` | `201` | `201` | Aprovado |
| 41 | Coordenador sem setor | `POST /api/rh/employees` | `HR` | `400` | `400` | `400` | Aprovado |
| 42 | Filtrar professores do AEE | `GET /api/rh/employees` | `HR` | `200` | `200` | `200` | Aprovado |
| 43 | Login da equipe AEE | `POST /api/auth/login` | — | `200` | `200` | `200` | Aprovado |
| 44 | Publicar vaga de atendimento | `POST /api/aee/slots` | `AEE` | `201` | `201` | `201` | Aprovado |
| 45 | Criar o PEI de 2027 do João | `POST /api/aee/pei` | `AEE` | `201` | `201` | `201` | Aprovado |
| 46 | Exportar o PEI em Markdown | `GET /api/aee/pei/2/export` | `AEE` | `200` | `200` | `200` | Aprovado |
| 47 | PEI repetido para o mesmo ano | `POST /api/aee/pei` | `AEE` | `409` | `409` | `409` | Aprovado |
| 48 | Login da responsável (de novo) | `POST /api/auth/login` | — | `200` | `200` | `200` | Aprovado |
| 49 | Reservar a vaga | `POST /api/aee/appointments` | `PARENT` | `201` | `201` | `201` | Aprovado |
| 50 | Reservar a mesma vaga de novo | `POST /api/aee/appointments` | `PARENT` | `409` | `409` | `409` | Aprovado |
| 51 | Responsável tenta confirmar a reserva | `PUT /api/aee/appointments/1` | `PARENT` | `403` | `403` | `403` | Aprovado |

### 2.3 Passos — Sistema e autenticação

#### Passo 1 — Rota inicial pública

- **Requisição:** `GET /`
- **Token (Authorize):** nenhum (rota pública ou login)
- **Esperado:** `200 OK` — API em funcionamento, com os endereços da documentação.
- **Observado na reauditoria final:** `200 OK`

  Resposta:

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

#### Passo 2 — Saúde da API e do banco

- **Requisição:** `GET /api/health`
- **Token (Authorize):** nenhum (rota pública ou login)
- **Esperado:** `200 OK` — `database` e `storage` com `ok`; `auth_mode` `enforced` (token obrigatório).
- **Observado na reauditoria final:** `200 OK`

  Resposta:

  ```json
  {
    "status": "ok",
    "system": "TrAcEs — Trilha de Acompanhamento Estudantil API",
    "version": "1.0.0",
    "auth_mode": "enforced",
    "demo_accounts": true,
    "school_name": "Escola Municipal TrAcEs",
    "checks": {
      "database": "ok",
      "storage": "ok"
    },
    "docs_url": "/docs",
    "apidocs_url": "/apidocs/",
    "openapi_url": "/openapi.json"
  }
  ```

#### Passo 3 — Rota protegida sem token

- **Requisição:** `GET /api/students`
- **Token (Authorize):** nenhum (rota pública ou login)
- **Esperado:** `401 Unauthorized` — Sem o cabeçalho `Authorization`, a API recusa e explica como obter o token.
- **Observado na reauditoria final:** `401 Unauthorized`

  Resposta:

  ```json
  {
    "error": "Autenticação obrigatória. Envie o cabeçalho Authorization: Bearer <token>.",
    "mensagem": "Autenticação obrigatória para acessar este recurso. Obtenha o token em POST /api/auth/login (conta de demonstração: dev@traces.edu.br / traces123) e, no Swag…",
    "code": 401
  }
  ```

#### Passo 4 — Login com a conta DEV

- **Requisição:** `POST /api/auth/login`
- **Token (Authorize):** nenhum (rota pública ou login)
- **Corpo enviado:**

  ```json
  {
    "email": "dev@traces.edu.br",
    "password": "traces123",
    "role": "DEV"
  }
  ```

- **Esperado:** `200 OK` — Token JWT. Na Swagger UI, clique em **Authorize** e cole o valor de `token`.
- **Observado na reauditoria final:** `200 OK`

  Resposta:

  ```json
  {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9…",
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

### 2.4 Passos — Estudantes (CRUD)

#### Passo 5 — Listar estudantes

- **Requisição:** `GET /api/students`
- **Token (Authorize):** `DEV`
- **Esperado:** `200 OK` — Os 3 estudantes da carga inicial.
- **Observado na reauditoria final:** `200 OK`

  Resposta (trecho):

  ```json
  [
    {
      "id": 2,
      "student_id": 2,
      "name": "Ana Silva Oliveira",
      "registration": "ALU-2026-000002",
      "email": "ana.silva@aluno.escola.edu.br",
      "phone": "(88) 99101-2002",
      "active": true,
      "disabilities": []
    },
    "… mais 2 item(ns)"
  ]
  ```

#### Passo 6 — Cadastrar estudante

- **Requisição:** `POST /api/students`
- **Token (Authorize):** `DEV`
- **Corpo enviado:**

  ```json
  {
    "name": "Lucas Oliveira",
    "registration": "2026099",
    "email": "lucas.oliveira@escola.edu.br",
    "phone": "(88) 99123-4567"
  }
  ```

- **Esperado:** `201 Created` — Estudante criado; guarde o `id` devolvido.
- **Observado na reauditoria final:** `201 Created`

  Resposta:

  ```json
  {
    "id": 4,
    "student_id": 4,
    "name": "Lucas Oliveira",
    "registration": "2026099",
    "email": "lucas.oliveira@escola.edu.br",
    "phone": "(88) 99123-4567",
    "active": true,
    "disabilities": []
  }
  ```

#### Passo 7 — Consultar o estudante cadastrado

- **Requisição:** `GET /api/students/4`
- **Token (Authorize):** `DEV`
- **Esperado:** `200 OK` — O mesmo registro do passo anterior.
- **Observado na reauditoria final:** `200 OK`

  Resposta:

  ```json
  {
    "id": 4,
    "student_id": 4,
    "name": "Lucas Oliveira",
    "registration": "2026099",
    "email": "lucas.oliveira@escola.edu.br",
    "phone": "(88) 99123-4567",
    "active": true,
    "disabilities": []
  }
  ```

#### Passo 8 — Atualizar só o e-mail (PUT parcial)

- **Requisição:** `PUT /api/students/4`
- **Token (Authorize):** `DEV`
- **Corpo enviado:**

  ```json
  {
    "email": "lucas.santos@escola.edu.br"
  }
  ```

- **Esperado:** `200 OK` — Só o e-mail muda; os demais campos e o `id` são preservados.
- **Observado na reauditoria final:** `200 OK`

  Resposta:

  ```json
  {
    "id": 4,
    "student_id": 4,
    "name": "Lucas Oliveira",
    "registration": "2026099",
    "email": "lucas.santos@escola.edu.br",
    "phone": "(88) 99123-4567",
    "active": true,
    "disabilities": []
  }
  ```

#### Passo 9 — Excluir o estudante

- **Requisição:** `DELETE /api/students/4`
- **Token (Authorize):** `DEV`
- **Esperado:** `204 No Content` — Sem corpo na resposta.
- **Observado na reauditoria final:** `204 No Content` (corpo vazio)

#### Passo 10 — Consultar o estudante excluído

- **Requisição:** `GET /api/students/4`
- **Token (Authorize):** `DEV`
- **Esperado:** `404 Not Found` — Mensagem padronizada de recurso inexistente.
- **Observado na reauditoria final:** `404 Not Found`

  Resposta:

  ```json
  {
    "error": "Estudante não encontrado.",
    "mensagem": "Estudante não encontrado.",
    "code": 404
  }
  ```

#### Passo 11 — Atualizar o estudante excluído

- **Requisição:** `PUT /api/students/4`
- **Token (Authorize):** `DEV`
- **Corpo enviado:**

  ```json
  {
    "name": "Lucas"
  }
  ```

- **Esperado:** `404 Not Found` — A existência é conferida antes da validação do corpo.
- **Observado na reauditoria final:** `404 Not Found`

  Resposta:

  ```json
  {
    "error": "Estudante não encontrado.",
    "mensagem": "Estudante não encontrado.",
    "code": 404
  }
  ```

#### Passo 12 — Excluir de novo o estudante excluído

- **Requisição:** `DELETE /api/students/4`
- **Token (Authorize):** `DEV`
- **Esperado:** `404 Not Found` — Mesma mensagem do `GET`.
- **Observado na reauditoria final:** `404 Not Found`

  Resposta:

  ```json
  {
    "error": "Estudante não encontrado.",
    "mensagem": "Estudante não encontrado.",
    "code": 404
  }
  ```

### 2.5 Passos — Validação de entradas

#### Passo 13 — Campos vazio, nulo, ausente e extra

- **Requisição:** `POST /api/students`
- **Token (Authorize):** `DEV`
- **Corpo enviado:**

  ```json
  {
    "name": "  ",
    "email": null,
    "extra": 1
  }
  ```

- **Esperado:** `400 Bad Request` — Mapa `errors` com um motivo por campo.
- **Observado na reauditoria final:** `400 Bad Request`

  Resposta:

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

#### Passo 14 — JSON malformado

- **Requisição:** `POST /api/students`
- **Token (Authorize):** `DEV`
- **Corpo enviado:**

  ```text
  {bad
  ```

- **Esperado:** `400 Bad Request` — `errors._body` pede um JSON válido.
- **Observado na reauditoria final:** `400 Bad Request`

  Resposta:

  ```json
  {
    "error": "JSON malformado no corpo da requisição.",
    "mensagem": "JSON malformado no corpo da requisição.",
    "errors": {
      "_body": "Envie um JSON sintaticamente válido."
    },
    "code": 400
  }
  ```

#### Passo 15 — Turma com matrículas não pode ser excluída

- **Requisição:** `DELETE /api/classrooms/1`
- **Token (Authorize):** `DEV`
- **Esperado:** `409 Conflict` — Integridade referencial: a turma tem estudantes matriculados.
- **Observado na reauditoria final:** `409 Conflict`

  Resposta:

  ```json
  {
    "error": "Não é possível excluir turma que possui estudantes matriculados.",
    "mensagem": "Não é possível excluir turma que possui estudantes matriculados.",
    "code": 409
  }
  ```

### 2.6 Passos — Docente e família

#### Passo 16 — Login do docente

- **Requisição:** `POST /api/auth/login`
- **Token (Authorize):** nenhum (rota pública ou login)
- **Corpo enviado:**

  ```json
  {
    "email": "carlos.mendes@escola.edu.br",
    "password": "traces123",
    "role": "TEACHER"
  }
  ```

- **Esperado:** `200 OK` — Authorize com o token do docente.
- **Observado na reauditoria final:** `200 OK`

  Resposta:

  ```json
  {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9…",
    "token_type": "Bearer",
    "auth_mode": "enforced",
    "user": {
      "id": 1,
      "name": "Prof. Carlos Mendes",
      "email": "carlos.mendes@escola.edu.br",
      "role": "TEACHER",
      "subjects": [
        "Matemática",
        "Português"
      ]
    }
  }
  ```

#### Passo 17 — Lançar notas em lote

- **Requisição:** `POST /api/teacher/grades/bulk`
- **Token (Authorize):** `TEACHER`
- **Corpo enviado:**

  ```json
  {
    "assessment_id": 1,
    "grades": [
      {
        "student_id": 1,
        "score": 9.5
      },
      {
        "student_id": 3,
        "score": 8.0
      }
    ]
  }
  ```

- **Esperado:** `201 Created` — 2 notas gravadas e publicadas.
- **Observado na reauditoria final:** `201 Created`

  Resposta:

  ```json
  {
    "status": "success",
    "message": "2 notas registradas e publicadas com sucesso!",
    "records_created": 2,
    "warnings": []
  }
  ```

#### Passo 18 — Nota para estudante inexistente

- **Requisição:** `POST /api/teacher/grades/bulk`
- **Token (Authorize):** `TEACHER`
- **Corpo enviado:**

  ```json
  {
    "assessment_id": 1,
    "grades": [
      {
        "student_id": 99999,
        "score": 7
      }
    ]
  }
  ```

- **Esperado:** `400 Bad Request` — O lote é validado por inteiro: nada é gravado e o erro aponta o item.
- **Observado na reauditoria final:** `400 Bad Request`

  Resposta:

  ```json
  {
    "error": "Falha ao validar lote de notas. Nenhuma nota foi gravada.",
    "mensagem": "Falha ao validar lote de notas. Corrija os itens inválidos e tente novamente.",
    "errors": {
      "grades[0].student_id": "Estudante 99999 não encontrado."
    },
    "details": [
      "Estudante 99999 não encontrado."
    ],
    "code": 400
  }
  ```

#### Passo 19 — Publicar aviso para todos

- **Requisição:** `POST /api/teacher/announcements`
- **Token (Authorize):** `TEACHER`
- **Corpo enviado:**

  ```json
  {
    "title": "Reunião de pais",
    "content": "Reunião no auditório na sexta-feira, às 18h.",
    "category": "GENERAL",
    "target_type": "ALL"
  }
  ```

- **Esperado:** `201 Created` — Aviso publicado; guarde o `id`.
- **Observado na reauditoria final:** `201 Created`

  Resposta:

  ```json
  {
    "status": "success",
    "message": "Aviso criado e publicado com sucesso no mural!",
    "announcement": {
      "id": 5,
      "announcement_id": 5,
      "title": "Reunião de pais",
      "content": "Reunião no auditório na sexta-feira, às 18h.",
      "category": "GENERAL",
      "sender_role": "PROFESSOR",
      "sender_name": "Prof. Carlos Mendes",
      "sender": "Prof. Carlos Mendes — Matemática (Geral)",
      "target_type": "ALL",
      "classroom_id": null,
      "student_id": null,
      "student_name": null,
      "student_registration": null,
      "classroom_name": null,
      "subject": "Matemática",
      "tags": [],
      "date_published": "<data e hora da execução>",
      "is_read": false,
      "read_at": null,
      "created_at": "<data e hora da execução>"
    }
  }
  ```

#### Passo 20 — Editar o aviso

- **Requisição:** `PUT /api/teacher/announcements/5`
- **Token (Authorize):** `TEACHER`
- **Corpo enviado:**

  ```json
  {
    "title": "Reunião de pais — horário confirmado"
  }
  ```

- **Esperado:** `200 OK` — Título alterado.
- **Observado na reauditoria final:** `200 OK`

  Resposta:

  ```json
  {
    "status": "success",
    "message": "Aviso atualizado com sucesso!",
    "announcement": {
      "id": 5,
      "announcement_id": 5,
      "title": "Reunião de pais — horário confirmado",
      "content": "Reunião no auditório na sexta-feira, às 18h.",
      "category": "GENERAL",
      "sender_role": "PROFESSOR",
      "sender_name": "Prof. Carlos Mendes",
      "sender": "Prof. Carlos Mendes — Matemática (Geral)",
      "target_type": "ALL",
      "classroom_id": null,
      "student_id": null,
      "student_name": null,
      "student_registration": null,
      "classroom_name": null,
      "subject": "Matemática",
      "tags": [],
      "date_published": "<data e hora da execução>",
      "is_read": false,
      "read_at": null,
      "created_at": "<data e hora da execução>"
    }
  }
  ```

#### Passo 21 — Login da responsável

- **Requisição:** `POST /api/auth/login`
- **Token (Authorize):** nenhum (rota pública ou login)
- **Corpo enviado:**

  ```json
  {
    "email": "maria.silva@email.com",
    "password": "traces123",
    "role": "PARENT"
  }
  ```

- **Esperado:** `200 OK` — Authorize com o token da responsável Maria.
- **Observado na reauditoria final:** `200 OK`

  Resposta:

  ```json
  {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9…",
    "token_type": "Bearer",
    "auth_mode": "enforced",
    "user": {
      "id": 1,
      "name": "Maria Silva Oliveira",
      "email": "maria.silva@email.com",
      "role": "PARENT",
      "dependents": [
        1,
        2,
        3
      ]
    }
  }
  ```

#### Passo 22 — Filhos da responsável

- **Requisição:** `GET /api/parent/dependents`
- **Token (Authorize):** `PARENT`
- **Esperado:** `200 OK` — Só os 3 filhos vinculados à Maria.
- **Observado na reauditoria final:** `200 OK`

  Resposta (trecho):

  ```json
  [
    {
      "student_id": 1,
      "name": "João Silva Oliveira",
      "registration": "ALU-2026-000001",
      "email": "joao.silva@aluno.escola.edu.br",
      "classroom": "9º Ano A",
      "shift": "MANHA",
      "average_grade": 8.38,
      "attendance_rate": 95.5,
      "total_absences": 1,
      "disabilities": [
        {
          "category": "VISUAL",
          "suboption": "BAIXA_VISAO",
          "details": null
        },
        {
          "category": "TEA",
          "suboption": null,
          "details": null
        }
      ],
      "alerts": {
        "critical_attendance": false,
        "low_grades": false
      }
    },
    "… mais 2 item(ns)"
  ]
  ```

#### Passo 23 — Boletim do João

- **Requisição:** `GET /api/students/1/report-card?year=2026`
- **Token (Authorize):** `PARENT`
- **Esperado:** `200 OK` — Médias por disciplina e situação parcial do ano.
- **Observado na reauditoria final:** `200 OK`

  Resposta (trecho):

  ```json
  {
    "student_id": 1,
    "student_name": "João Silva Oliveira",
    "registration": "ALU-2026-000001",
    "classroom": "9º Ano A",
    "shift": "MANHA",
    "academic_year": 2026,
    "attendance_rate": 95.5,
    "disabilities": [
      {
        "category": "VISUAL",
        "suboption": "BAIXA_VISAO",
        "details": null
      },
      {
        "category": "TEA",
        "suboption": null,
        "details": null
      }
    ],
    "report": [
      {
        "subject": "Matemática",
        "teacher": "Prof. Carlos Mendes",
        "bimester_grades": {
          "1": 9.5,
          "2": 7.5,
          "3": null,
    …
  }
  ```

#### Passo 24 — Frequência do João em março

- **Requisição:** `GET /api/students/1/attendance?subject=Matem%C3%A1tica&month=3&year=2026`
- **Token (Authorize):** `PARENT`
- **Esperado:** `200 OK` — Calendário do mês e resumo com o percentual considerado.
- **Observado na reauditoria final:** `200 OK`

  Resposta (trecho):

  ```json
  {
    "student_id": 1,
    "student_name": "João Silva Oliveira",
    "subject": "Matemática",
    "month": 3,
    "year": 2026,
    "disabilities": [
      {
        "category": "VISUAL",
        "suboption": "BAIXA_VISAO",
        "details": null
      },
      {
        "category": "TEA",
        "suboption": null,
        "details": null
      }
    ],
    "summary": {
      "total_classes": 22,
      "presences": 19,
      "absences": 1,
      "justified_absences": 2,
      "attendance_rate": 95.5,
      "minimum_rate": 75.0
    },
    "calendar": [
      {
    …
  }
  ```

#### Passo 25 — Confirmar leitura do aviso

- **Requisição:** `POST /api/parent/announcements/5/read`
- **Token (Authorize):** `PARENT`
- **Esperado:** `200 OK` — `is_read` passa a `true`.
- **Observado na reauditoria final:** `200 OK`

  Resposta:

  ```json
  {
    "status": "success",
    "announcement_id": 5,
    "is_read": true,
    "message": "Aviso marcado como lido com sucesso."
  }
  ```

#### Passo 26 — Responsável tenta ler o RH

- **Requisição:** `GET /api/rh/employees`
- **Token (Authorize):** `PARENT`
- **Esperado:** `403 Forbidden` — Perfil sem permissão para dados de funcionários.
- **Observado na reauditoria final:** `403 Forbidden`

  Resposta:

  ```json
  {
    "error": "Perfil 'PARENT' não autorizado para GET /api/rh/employees.",
    "mensagem": "Você não tem permissão para acessar este recurso.",
    "code": 403
  }
  ```

#### Passo 27 — Excluir o aviso (docente)

- **Requisição:** `DELETE /api/teacher/announcements/5`
- **Token (Authorize):** `TEACHER`
- **Esperado:** `204 No Content` — Authorize de novo com o token do docente (passo 16).
- **Observado na reauditoria final:** `204 No Content` (corpo vazio)

### 2.7 Passos — Secretaria

#### Passo 28 — Login da Secretaria

- **Requisição:** `POST /api/auth/login`
- **Token (Authorize):** nenhum (rota pública ou login)
- **Corpo enviado:**

  ```json
  {
    "email": "secretaria@escola.edu.br",
    "password": "traces123",
    "role": "SECRETARY"
  }
  ```

- **Esperado:** `200 OK` — Authorize com o token da Secretaria.
- **Observado na reauditoria final:** `200 OK`

  Resposta:

  ```json
  {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9…",
    "token_type": "Bearer",
    "auth_mode": "enforced",
    "user": {
      "id": 1,
      "name": "Secretaria Escolar TrAcEs",
      "email": "secretaria@escola.edu.br",
      "role": "SECRETARY"
    }
  }
  ```

#### Passo 29 — Catálogo de opções da ficha

- **Requisição:** `GET /api/secretaria/catalog`
- **Token (Authorize):** `SECRETARY`
- **Esperado:** `200 OK` — Códigos e rótulos (tipos sanguíneos, deficiências, recursos, turmas…).
- **Observado na reauditoria final:** `200 OK`

  Resposta (trecho):

  ```json
  {
    "blood_types": [
      "A+",
      "A-",
      "B+",
      "… mais 6 item(ns)"
    ],
    "disability_categories": [
      {
        "code": "FISICA",
        "requires_details": true,
        "label": "Física"
      },
      {
        "code": "VISUAL",
        "requires_details": false,
        "label": "Visual"
      },
      {
        "code": "SURDEZ",
        "requires_details": false,
        "label": "Surdez / Perda Auditiva"
      },
      "… mais 6 item(ns)"
    ],
    "visual_suboptions": [
      "CEGUEIRA",
      "BAIXA_VISAO",
    …
  }
  ```

#### Passo 30 — Cadastrar ficha completa

- **Requisição:** `POST /api/secretaria/students`
- **Token (Authorize):** `SECRETARY`
- **Corpo enviado:**

  ```json
  {
    "name": "Clara Nogueira Lima",
    "cpf": "153.509.460-56",
    "email": "clara.lima@aluno.escola.edu.br",
    "phone": "(88) 99123-4567",
    "emergency_contact": {
      "name": "Luciana Nogueira",
      "phone": "(88) 99888-7766",
      "relationship": "MAE"
    },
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
    "disabilities": [
      {
        "category": "TEA"
      }
    ],
    "accessibility_resources": [
      {
        "resource_type": "TEXTO_AMPLIADO"
      }
    ],
    "guardians": [
      {
        "role": "MAE",
        "name": "Luciana Nogueira",
        "cpf": "111.444.777-35",
        "phone": "(88) 99888-7766",
        "email": "luciana.nogueira@email.com",
        "is_legal_guardian": true
      }
    ],
    "classroom_id": 1,
    "academic_year": 2026
  }
  ```

- **Esperado:** `201 Created` — Matrícula vitalícia gerada no formato `ALU-AAAA-NNNNNN`; guarde o `id`.
- **Observado na reauditoria final:** `201 Created`

  Resposta (trecho):

  ```json
  {
    "id": 5,
    "student_id": 5,
    "name": "Clara Nogueira Lima",
    "social_name": null,
    "cpf": "15350946056",
    "registration": "ALU-2026-000004",
    "email": "clara.lima@aluno.escola.edu.br",
    "phone": "(88) 99123-4567",
    "emergency_contact": {
      "name": "Luciana Nogueira",
      "phone": "(88) 99888-7766",
      "relationship": "MAE"
    },
    "active": true,
    "birth_date": "2012-09-18",
    "nationality": "Brasileira",
    "birthplace": "Juazeiro do Norte - CE",
    "blood_type": "O+",
    "has_food_allergy": false,
    "food_allergy_details": null,
    "has_learning_need": false,
    "learning_needs": [],
    "learning_need_other": null,
    "address": {
      "street": "Rua São Pedro",
      "number": "102",
      "neighborhood": "Centro",
    …
  }
  ```

#### Passo 31 — Buscar pelo CPF com pontuação

- **Requisição:** `GET /api/secretaria/students?q=153.509.460-56`
- **Token (Authorize):** `SECRETARY`
- **Esperado:** `200 OK` — Encontra a Clara (o CPF é comparado sem pontuação).
- **Observado na reauditoria final:** `200 OK`

  Resposta (trecho):

  ```json
  [
    {
      "id": 5,
      "student_id": 5,
      "name": "Clara Nogueira Lima",
      "social_name": null,
      "cpf": "15350946056",
      "registration": "ALU-2026-000004",
      "email": "clara.lima@aluno.escola.edu.br",
      "phone": "(88) 99123-4567",
      "emergency_contact": {
        "name": "Luciana Nogueira",
        "phone": "(88) 99888-7766",
        "relationship": "MAE"
      },
      "active": true,
      "birth_date": "2012-09-18",
      "nationality": "Brasileira",
      "birthplace": "Juazeiro do Norte - CE",
      "blood_type": "O+",
      "has_food_allergy": false,
      "food_allergy_details": null,
      "has_learning_need": false,
      "learning_needs": [],
      "learning_need_other": null,
      "address": {
        "street": "Rua São Pedro",
        "number": "102",
    …
  ]
  ```

#### Passo 32 — Atualizar o telefone (PUT parcial)

- **Requisição:** `PUT /api/secretaria/students/5`
- **Token (Authorize):** `SECRETARY`
- **Corpo enviado:**

  ```json
  {
    "phone": "(88) 99777-1234"
  }
  ```

- **Esperado:** `200 OK` — A matrícula `ALU-` não muda.
- **Observado na reauditoria final:** `200 OK`

  Resposta (trecho):

  ```json
  {
    "id": 5,
    "student_id": 5,
    "name": "Clara Nogueira Lima",
    "social_name": null,
    "cpf": "15350946056",
    "registration": "ALU-2026-000004",
    "email": "clara.lima@aluno.escola.edu.br",
    "phone": "(88) 99777-1234",
    "emergency_contact": {
      "name": "Luciana Nogueira",
      "phone": "(88) 99888-7766",
      "relationship": "MAE"
    },
    "active": true,
    "birth_date": "2012-09-18",
    "nationality": "Brasileira",
    "birthplace": "Juazeiro do Norte - CE",
    "blood_type": "O+",
    "has_food_allergy": false,
    "food_allergy_details": null,
    "has_learning_need": false,
    "learning_needs": [],
    "learning_need_other": null,
    "address": {
      "street": "Rua São Pedro",
      "number": "102",
      "neighborhood": "Centro",
    …
  }
  ```

#### Passo 33 — Enturmar no 6º Ano B

- **Requisição:** `POST /api/secretaria/students/5/enrollments`
- **Token (Authorize):** `SECRETARY`
- **Corpo enviado:**

  ```json
  {
    "classroom_id": 2,
    "academic_year": 2026
  }
  ```

- **Esperado:** `201 Created` — Nova enturmação registrada.
- **Observado na reauditoria final:** `201 Created`

  Resposta (trecho):

  ```json
  {
    "id": 5,
    "student_id": 5,
    "name": "Clara Nogueira Lima",
    "social_name": null,
    "cpf": "15350946056",
    "registration": "ALU-2026-000004",
    "email": "clara.lima@aluno.escola.edu.br",
    "phone": "(88) 99777-1234",
    "emergency_contact": {
      "name": "Luciana Nogueira",
      "phone": "(88) 99888-7766",
      "relationship": "MAE"
    },
    "active": true,
    "birth_date": "2012-09-18",
    "nationality": "Brasileira",
    "birthplace": "Juazeiro do Norte - CE",
    "blood_type": "O+",
    "has_food_allergy": false,
    "food_allergy_details": null,
    "has_learning_need": false,
    "learning_needs": [],
    "learning_need_other": null,
    "address": {
      "street": "Rua São Pedro",
      "number": "102",
      "neighborhood": "Centro",
    …
  }
  ```

#### Passo 34 — Repetir a mesma enturmação

- **Requisição:** `POST /api/secretaria/students/5/enrollments`
- **Token (Authorize):** `SECRETARY`
- **Corpo enviado:**

  ```json
  {
    "classroom_id": 2,
    "academic_year": 2026
  }
  ```

- **Esperado:** `409 Conflict` — Já matriculada nessa turma.
- **Observado na reauditoria final:** `409 Conflict`

  Resposta:

  ```json
  {
    "error": "Clara Nogueira Lima já está matriculado(a) nesta turma (6º Ano B - Manhã) em 2026.",
    "mensagem": "Clara Nogueira Lima já está matriculado(a) nesta turma (6º Ano B - Manhã) em 2026.",
    "code": 409
  }
  ```

#### Passo 35 — Cadastrar de novo o mesmo CPF

- **Requisição:** `POST /api/secretaria/students`
- **Token (Authorize):** `SECRETARY`
- **Corpo enviado:**

  ```json
  {
    "name": "Clara Nogueira Lima",
    "cpf": "153.509.460-56",
    "email": "clara.lima@aluno.escola.edu.br",
    "phone": "(88) 99123-4567",
    "emergency_contact": {
      "name": "Luciana Nogueira",
      "phone": "(88) 99888-7766",
      "relationship": "MAE"
    },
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
    "disabilities": [
      {
        "category": "TEA"
      }
    ],
    "accessibility_resources": [
      {
        "resource_type": "TEXTO_AMPLIADO"
      }
    ],
    "guardians": [
      {
        "role": "MAE",
        "name": "Luciana Nogueira",
        "cpf": "111.444.777-35",
        "phone": "(88) 99888-7766",
        "email": "luciana.nogueira@email.com",
        "is_legal_guardian": true
      }
    ],
    "classroom_id": 1,
    "academic_year": 2026
  }
  ```

- **Esperado:** `409 Conflict` — CPF já cadastrado; a sequência `ALU-` não é consumida.
- **Observado na reauditoria final:** `409 Conflict`

  Resposta:

  ```json
  {
    "error": "Já existe estudante cadastrado com este e-mail.",
    "mensagem": "Já existe estudante cadastrado com este e-mail.",
    "code": 409
  }
  ```

#### Passo 36 — Ficha com campo não permitido

- **Requisição:** `POST /api/secretaria/students`
- **Token (Authorize):** `SECRETARY`
- **Corpo enviado:**

  ```json
  {
    "name": "Teste",
    "campo_extra": 1
  }
  ```

- **Esperado:** `400 Bad Request` — Campos ausentes e o campo extra aparecem em `errors`.
- **Observado na reauditoria final:** `400 Bad Request`

  Resposta:

  ```json
  {
    "error": "Existem campos inválidos ou ausentes na requisição.",
    "mensagem": "Existem campos inválidos ou ausentes na requisição.",
    "errors": {
      "campo_extra": "Campo 'campo_extra' não é permitido nesta operação.",
      "cpf": "O campo 'cpf' é obrigatório.",
      "email": "O campo 'email' é obrigatório.",
      "phone": "O campo 'phone' é obrigatório.",
      "emergency_contact": "O campo 'emergency_contact' é obrigatório.",
      "birth_date": "O campo 'birth_date' é obrigatório.",
      "nationality": "O campo 'nationality' é obrigatório.",
      "birthplace": "O campo 'birthplace' é obrigatório.",
      "blood_type": "O campo 'blood_type' é obrigatório.",
      "address": "O campo 'address' é obrigatório.",
      "guardians": "O campo 'guardians' é obrigatório."
    },
    "code": 400
  }
  ```

#### Passo 37 — Excluir a ficha

- **Requisição:** `DELETE /api/secretaria/students/5`
- **Token (Authorize):** `SECRETARY`
- **Esperado:** `204 No Content` — Remove também os laudos e as enturmações.
- **Observado na reauditoria final:** `204 No Content` (corpo vazio)

#### Passo 38 — Consultar a ficha excluída

- **Requisição:** `GET /api/secretaria/students/5`
- **Token (Authorize):** `SECRETARY`
- **Esperado:** `404 Not Found` — Recurso inexistente.
- **Observado na reauditoria final:** `404 Not Found`

  Resposta:

  ```json
  {
    "error": "Estudante não encontrado.",
    "mensagem": "Estudante não encontrado.",
    "code": 404
  }
  ```

### 2.8 Passos — Recursos Humanos

#### Passo 39 — Login do RH

- **Requisição:** `POST /api/auth/login`
- **Token (Authorize):** nenhum (rota pública ou login)
- **Corpo enviado:**

  ```json
  {
    "email": "rh@escola.edu.br",
    "password": "traces123",
    "role": "HR"
  }
  ```

- **Esperado:** `200 OK` — Authorize com o token do RH.
- **Observado na reauditoria final:** `200 OK`

  Resposta:

  ```json
  {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9…",
    "token_type": "Bearer",
    "auth_mode": "enforced",
    "user": {
      "id": 1,
      "name": "Recursos Humanos TrAcEs",
      "email": "rh@escola.edu.br",
      "role": "HR"
    }
  }
  ```

#### Passo 40 — Cadastrar professora do AEE

- **Requisição:** `POST /api/rh/employees`
- **Token (Authorize):** `HR`
- **Corpo enviado:**

  ```json
  {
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
    "subjects": [
      "Libras",
      "Educação Especial"
    ],
    "is_multifunctional_room_teacher": true,
    "is_aee_teacher": true
  }
  ```

- **Esperado:** `201 Created` — Matrícula funcional `FUN-AAAA-NNNNNN` e `teacher_id` criado; guarde o `id`.
- **Observado na reauditoria final:** `201 Created`

  Resposta (trecho):

  ```json
  {
    "id": 4,
    "employee_id": 4,
    "teacher_id": 4,
    "name": "Profa. Beatriz Albuquerque",
    "social_name": null,
    "cpf": "71460238001",
    "registration": "FUN-2026-000004",
    "email": "beatriz.albuquerque@escola.edu.br",
    "phone": "(88) 99988-7766",
    "role": "PROFESSOR",
    "role_other": null,
    "sector": null,
    "employment_link": "EFETIVO",
    "contract_type": "CLT",
    "contract_company": null,
    "birth_date": "1987-03-22",
    "nationality": "Brasileira",
    "birthplace": "Crato - CE",
    "blood_type": "B+",
    "has_food_allergy": false,
    "food_allergy_details": null,
    "address": {
      "street": "Rua Dom Quintino",
      "number": "88",
      "neighborhood": "Centro",
      "cep": "63100040",
      "city": "Crato",
    …
  }
  ```

#### Passo 41 — Coordenador sem setor

- **Requisição:** `POST /api/rh/employees`
- **Token (Authorize):** `HR`
- **Corpo enviado:**

  ```json
  {
    "name": "Paulo Coordenador",
    "cpf": "529.982.247-25",
    "phone": "(88) 99555-1212",
    "email": "paulo.coord@escola.edu.br",
    "role": "COORDENADOR",
    "employment_link": "EFETIVO",
    "contract_type": "CLT",
    "birth_date": "1980-01-10",
    "nationality": "Brasileira",
    "birthplace": "Crato - CE",
    "blood_type": "A+",
    "address": {
      "street": "Rua Dom Quintino",
      "number": "90",
      "neighborhood": "Centro",
      "cep": "63100-040",
      "city": "Crato",
      "state": "CE"
    },
    "mother_name": "Ana Coordenadora"
  }
  ```

- **Esperado:** `400 Bad Request` — Coordenação exige o setor (`sector`).
- **Observado na reauditoria final:** `400 Bad Request`

  Resposta:

  ```json
  {
    "error": "Existem campos inválidos ou ausentes na requisição.",
    "mensagem": "Existem campos inválidos ou ausentes na requisição.",
    "errors": {
      "sector": "Selecione o setor de atuação para o cargo 'COORDENADOR'."
    },
    "code": 400
  }
  ```

#### Passo 42 — Filtrar professores do AEE

- **Requisição:** `GET /api/rh/employees?is_aee_teacher=true`
- **Token (Authorize):** `HR`
- **Esperado:** `200 OK` — Inclui a professora cadastrada.
- **Observado na reauditoria final:** `200 OK`

  Resposta (trecho):

  ```json
  [
    {
      "id": 4,
      "employee_id": 4,
      "teacher_id": 4,
      "name": "Profa. Beatriz Albuquerque",
      "social_name": null,
      "cpf": "71460238001",
      "registration": "FUN-2026-000004",
      "email": "beatriz.albuquerque@escola.edu.br",
      "phone": "(88) 99988-7766",
      "role": "PROFESSOR",
      "role_other": null,
      "sector": null,
      "employment_link": "EFETIVO",
      "contract_type": "CLT",
      "contract_company": null,
      "birth_date": "1987-03-22",
      "nationality": "Brasileira",
      "birthplace": "Crato - CE",
      "blood_type": "B+",
      "has_food_allergy": false,
      "food_allergy_details": null,
      "address": {
        "street": "Rua Dom Quintino",
        "number": "88",
        "neighborhood": "Centro",
        "cep": "63100040",
    …
  ]
  ```

### 2.9 Passos — AEE

#### Passo 43 — Login da equipe AEE

- **Requisição:** `POST /api/auth/login`
- **Token (Authorize):** nenhum (rota pública ou login)
- **Corpo enviado:**

  ```json
  {
    "email": "aee@escola.edu.br",
    "password": "traces123",
    "role": "AEE"
  }
  ```

- **Esperado:** `200 OK` — Authorize com o token da equipe AEE.
- **Observado na reauditoria final:** `200 OK`

  Resposta:

  ```json
  {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9…",
    "token_type": "Bearer",
    "auth_mode": "enforced",
    "user": {
      "id": 1,
      "name": "Equipe AEE TrAcEs",
      "email": "aee@escola.edu.br",
      "role": "AEE"
    }
  }
  ```

#### Passo 44 — Publicar vaga de atendimento

- **Requisição:** `POST /api/aee/slots`
- **Token (Authorize):** `AEE`
- **Corpo enviado:**

  ```json
  {
    "employee_id": 2,
    "service_type": "REUNIAO",
    "slot_date": "2030-06-03",
    "start_time": "09:00",
    "end_time": "10:00"
  }
  ```

- **Esperado:** `201 Created` — Vaga aberta; guarde o `id`.
- **Observado na reauditoria final:** `201 Created`

  Resposta:

  ```json
  {
    "slot_id": 3,
    "employee_id": 2,
    "service_type": "REUNIAO",
    "slot_date": "2030-06-03",
    "start_time": "09:00",
    "end_time": "10:00",
    "target_audience": "TODOS",
    "notes": null,
    "is_available": true,
    "created_at": "<data e hora da execução>",
    "employee_name": "Profa. Patrícia Lima",
    "employee_role": "PROFESSOR",
    "id": 3
  }
  ```

#### Passo 45 — Criar o PEI de 2027 do João

- **Requisição:** `POST /api/aee/pei`
- **Token (Authorize):** `AEE`
- **Corpo enviado:**

  ```json
  {
    "student_id": 1,
    "academic_year": 2027,
    "responsible_aee_employee_id": 2,
    "regular_teacher_name": "Prof. Carlos Mendes",
    "case_study_anamnesis": "Estudante com baixa visão e TEA, acompanhado desde 2024.",
    "student_strengths": "Memória visual e interesse por Matemática.",
    "barriers_identified": "Leitura de textos longos em fonte pequena.",
    "aee_plan_strategies": "Material com fonte ampliada e roteiros visuais.",
    "short_term_goals": "Ler enunciados ampliados com autonomia."
  }
  ```

- **Esperado:** `201 Created` — PEI criado; guarde o `id`.
- **Observado na reauditoria final:** `201 Created`

  Resposta (trecho):

  ```json
  {
    "pei_id": 2,
    "student_id": 1,
    "academic_year": 2027,
    "responsible_aee_employee_id": 2,
    "school_name": "Escola Municipal TrAcEs",
    "regular_teacher_name": "Prof. Carlos Mendes",
    "support_professionals": null,
    "case_study_anamnesis": "Estudante com baixa visão e TEA, acompanhado desde 2024.",
    "cid_or_diagnosis": null,
    "external_therapies": null,
    "communication_profile": null,
    "student_strengths": "Memória visual e interesse por Matemática.",
    "barriers_identified": "Leitura de textos longos em fonte pequena.",
    "aee_plan_strategies": "Material com fonte ampliada e roteiros visuais.",
    "assistive_technologies": null,
    "srm_activities": null,
    "weekly_frequency": 2,
    "short_term_goals": "Ler enunciados ampliados com autonomia.",
    "medium_term_goals": null,
    "long_term_goals": null,
    "family_agreements": null,
    "evaluation_criteria": null,
    "monitoring_notes": null,
    "status": "PUBLICADO",
    "created_at": "<data e hora da execução>",
    "updated_at": "<data e hora da execução>",
    "student_name": "João Silva Oliveira",
    …
  }
  ```

#### Passo 46 — Exportar o PEI em Markdown

- **Requisição:** `GET /api/aee/pei/2/export?format=md`
- **Token (Authorize):** `AEE`
- **Esperado:** `200 OK` — Arquivo para download, sem códigos internos.
- **Observado na reauditoria final:** `200 OK`

  Resposta (trecho):

  ```text
  # Plano Educacional Individualizado (PEI) — AEE

  **TrAcEs — Trilha de Acompanhamento Estudantil · Ano Letivo 2027**

  ## 1. Identificação da Escola, do Estudante e Equipe

  - **Instituição de Ensino:** Escola Municipal TrAcEs
  - **Ano Letivo / Status:** 2027 · Publicado
  - **Estudante:** João Silva Oliveira (ALU-2026-000001)
  - **Série / Turma / Turno:** 9º Ano A - Manhã
  - **Público-Alvo / Deficiência(s):** Deficiência visual — baixa visão; Transtorno do Espectro Autista (TEA)
  - **Docente do AEE Responsável:** Profa. Patrícia Lima
  …
  ```

#### Passo 47 — PEI repetido para o mesmo ano

- **Requisição:** `POST /api/aee/pei`
- **Token (Authorize):** `AEE`
- **Corpo enviado:**

  ```json
  {
    "student_id": 1,
    "academic_year": 2027,
    "responsible_aee_employee_id": 2,
    "regular_teacher_name": "Prof. Carlos Mendes",
    "case_study_anamnesis": "Estudante com baixa visão e TEA, acompanhado desde 2024.",
    "student_strengths": "Memória visual e interesse por Matemática.",
    "barriers_identified": "Leitura de textos longos em fonte pequena.",
    "aee_plan_strategies": "Material com fonte ampliada e roteiros visuais.",
    "short_term_goals": "Ler enunciados ampliados com autonomia."
  }
  ```

- **Esperado:** `409 Conflict` — Já existe PEI de 2027 para o João.
- **Observado na reauditoria final:** `409 Conflict`

  Resposta:

  ```json
  {
    "error": "Já existe PEI cadastrado para este estudante neste ano letivo.",
    "mensagem": "Já existe PEI cadastrado para este estudante neste ano letivo.",
    "code": 409
  }
  ```

#### Passo 48 — Login da responsável (de novo)

- **Requisição:** `POST /api/auth/login`
- **Token (Authorize):** nenhum (rota pública ou login)
- **Corpo enviado:**

  ```json
  {
    "email": "maria.silva@email.com",
    "password": "traces123",
    "role": "PARENT"
  }
  ```

- **Esperado:** `200 OK` — Authorize com o token da Maria.
- **Observado na reauditoria final:** `200 OK`

  Resposta:

  ```json
  {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9…",
    "token_type": "Bearer",
    "auth_mode": "enforced",
    "user": {
      "id": 1,
      "name": "Maria Silva Oliveira",
      "email": "maria.silva@email.com",
      "role": "PARENT",
      "dependents": [
        1,
        2,
        3
      ]
    }
  }
  ```

#### Passo 49 — Reservar a vaga

- **Requisição:** `POST /api/aee/appointments`
- **Token (Authorize):** `PARENT`
- **Corpo enviado:**

  ```json
  {
    "requester_role": "PARENT",
    "requester_name": "Maria Silva Oliveira",
    "student_id": 1,
    "slot_id": 3,
    "requested_service": "REUNIAO",
    "appointment_date": "2030-06-03",
    "start_time": "09:00",
    "end_time": "10:00",
    "justification": "Conversar sobre a adaptação dos materiais."
  }
  ```

- **Esperado:** `201 Created` — Reserva registrada como pendente de confirmação da equipe.
- **Observado na reauditoria final:** `201 Created`

  Resposta (trecho):

  ```json
  {
    "appointment_id": 1,
    "requester_role": "PARENT",
    "requester_id": 1,
    "requester_name": "Maria Silva Oliveira",
    "student_id": 1,
    "slot_id": 3,
    "professional_id": 2,
    "requested_service": "REUNIAO",
    "appointment_date": "2030-06-03",
    "start_time": "09:00",
    "end_time": "10:00",
    "justification": "Conversar sobre a adaptação dos materiais.",
    "status": "PENDENTE",
    "team_response": null,
    "created_at": "<data e hora da execução>",
    "updated_at": "<data e hora da execução>",
    "student_name": "João Silva Oliveira",
    "student_registration": "ALU-2026-000001",
    "professional_name": "Profa. Patrícia Lima",
    "id": 1,
    "disabilities": [
      {
        "category": "VISUAL",
        "suboption": "BAIXA_VISAO",
        "details": null
      },
      {
    …
  }
  ```

#### Passo 50 — Reservar a mesma vaga de novo

- **Requisição:** `POST /api/aee/appointments`
- **Token (Authorize):** `PARENT`
- **Corpo enviado:**

  ```json
  {
    "requester_role": "PARENT",
    "requester_name": "Maria Silva Oliveira",
    "student_id": 1,
    "slot_id": 3,
    "requested_service": "REUNIAO",
    "appointment_date": "2030-06-03",
    "start_time": "09:00",
    "end_time": "10:00",
    "justification": "Conversar sobre a adaptação dos materiais."
  }
  ```

- **Esperado:** `409 Conflict` — A vaga já está reservada (reserva atômica).
- **Observado na reauditoria final:** `409 Conflict`

  Resposta:

  ```json
  {
    "error": "Este horário disponibilizado pelo AEE já está reservado.",
    "mensagem": "Este horário disponibilizado pelo AEE já está reservado.",
    "code": 409
  }
  ```

#### Passo 51 — Responsável tenta confirmar a reserva

- **Requisição:** `PUT /api/aee/appointments/1`
- **Token (Authorize):** `PARENT`
- **Corpo enviado:**

  ```json
  {
    "status": "CONFIRMADO"
  }
  ```

- **Esperado:** `403 Forbidden` — Só a equipe do AEE confirma agendamentos.
- **Observado na reauditoria final:** `403 Forbidden`

  Resposta:

  ```json
  {
    "error": "Somente a equipe do AEE pode confirmar, concluir ou responder agendamentos. Você pode apenas cancelar a sua solicitação.",
    "mensagem": "Somente a equipe do AEE pode confirmar, concluir ou responder agendamentos. Você pode apenas cancelar a sua solicitação.",
    "code": 403
  }
  ```

---

## 3. Suítes Automatizadas

Executadas na reauditoria final: **`215` testes Pytest** e **`55` testes Vitest**, todos aprovados (`270` no total).

### 3.1 Backend — Pytest (`python -m pytest -q`)

| Grupo | Arquivos | Testes |
| :--- | :--- | :---: |
| Regras de domínio e validação (unitários) | `backend/tests/unit/` (`test_entities.py`, `test_validators.py`, `test_cpf_validation.py`, `test_passing_grade.py`, `test_aee_domain.py`, `test_aee_validators.py`, `test_secretaria_rh_domain.py`, `test_secretaria_rh_validators.py`) | `58` |
| API HTTP, repositórios e persistência (EP1/EP2) | `test_api_endpoints.py`, `test_http_api_full.py`, `test_manual_repositories.py`, `test_integrity.py`, `test_2nd_bimester_launch.py`, `test_4_bimesters_launch.py`, `test_etapa3_repositories.py`, `test_aee_repositories.py` | `51` |
| Secretaria, RH e AEE por HTTP, com reinício do servidor | `test_secretaria_http.py`, `test_rh_http.py`, `test_secretaria_rh_persistence_http.py`, `test_aee_http_part1.py`, `test_aee_http_part2.py`, `test_aee_persistence_http.py` | `8` |
| Segurança HTTP, SQLite WAL, JWT e contatos | `test_etapa1_security_sqlite.py`, `test_etapa2_domain_auth.py`, `test_etapa3_contacts_aee.py` | `11` |
| Reauditoria UX/QA | `test_reaud_etapa2_authz.py` (permissões por perfil e vínculo, `36`), `test_reaud_etapa4_integridade.py` (`12`), `test_reaud_etapa5_api.py` (`24`), `test_reaud_etapa6_api.py` (`4`), `test_reaud_be34_aee_demo.py` (`4`), `test_reaud_etapa9_final.py` (corpo não lido e status documentados, `3`), `test_reaud_readme_examples.py` (exemplos do README, `2`), `test_reaud_testes_md.py` (este roteiro, `2`) | `87` |

### 3.2 Frontend — Vitest + React Testing Library (`cd frontend && npm test`)

| Arquivo | Testes | O que cobre |
| :--- | :---: | :--- |
| [`shell_accessibility.test.tsx`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/frontend/src/features/__tests__/shell_accessibility.test.tsx) | `5` | `<main>` único, foco inicial, Central de Acessibilidade, rotas por URL e leitor de documentos |
| [`parent_portal.test.tsx`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/frontend/src/features/__tests__/parent_portal.test.tsx) | `5` | Painel da família, calendário de Frequência e Avisos |
| [`teacher_portal.test.tsx`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/frontend/src/features/__tests__/teacher_portal.test.tsx) | `3` | Área do docente, filtro de ano e avisos |
| [`secretaria_rh.test.tsx`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/frontend/src/features/__tests__/secretaria_rh.test.tsx) | `7` | Contatos obrigatórios, CPF, diálogo de confirmação e enturmação |
| [`aee_pictograms.test.tsx`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/frontend/src/features/__tests__/aee_pictograms.test.tsx) | `9` | Pictogramas PCD, isolamento por estudante no portal da família e listagens do AEE |
| [`reaud_etapa3_sessao.test.tsx`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/frontend/src/features/__tests__/reaud_etapa3_sessao.test.tsx) | `9` | Tela de login, "Sair", sessão expirada e mensagens compreensíveis |
| [`reaud_etapa6_dados.test.tsx`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/frontend/src/features/__tests__/reaud_etapa6_dados.test.tsx) | `5` | Percentuais iguais aos da API, aviso de alterações não publicadas e formulário da Secretaria |
| [`reaud_etapa7_navegacao.test.tsx`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/frontend/src/features/__tests__/reaud_etapa7_navegacao.test.tsx) | `4` | Um nível de navegação no AEE, rodapé institucional e rota inexistente |
| [`reaud_etapa8_a11y.test.tsx`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/frontend/src/features/__tests__/reaud_etapa8_a11y.test.tsx) | `6` | Foco preso nos diálogos, preferências lembradas, setas nas abas e validação dos formulários do AEE |
| [`reaud_etapa9_final.test.tsx`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/frontend/src/features/__tests__/reaud_etapa9_final.test.tsx) | `2` | Título visível depois da troca de tela no celular (foco sem rolagem, rolagem abaixo do cabeçalho fixo) |

### 3.3 Reauditoria final e CI

- **Reauditoria final:** numa instalação nova, a API foi verificada por perfil (permissões e contrato da OpenAPI) e as 81 telas dos 7 perfis foram percorridas no Chrome, em 1366, 768 e 375 px. Resultado: `0` divergências, `0` requisições recusadas e `0` erros no console.
- **CI local:** `python scripts/ci_local.py` executa compilação, Pytest, verificação de tipos, Vitest, *build* do frontend, sincronia das cópias da documentação, verificação de links e `markdownlint` (8 etapas).
- **CI no GitHub:** [`.github/workflows/ci.yml`](https://github.com/alexdaysonufca/sistema_acompanhamento_escolar_pi4_ep2/blob/main/.github/workflows/ci.yml), com os mesmos passos, aprovado a cada *push* (`backend-ci` e `frontend-ci`; capturas na Seção 4.4).

---

## 4. Evidências Visuais

### 4.1 Roteiro manual executado na Swagger UI (reauditoria final)

![Passo 3 — Rota protegida sem token — 401 com a orientação para obter o token](evidencias/roteiro-swagger/passo-03.png)

![Passo 4 — Login com a conta DEV — 200 com o token usado no Authorize](evidencias/roteiro-swagger/passo-04.png)

![Passo 6 — Cadastro de estudante — 201 Created](evidencias/roteiro-swagger/passo-06.png)

![Passo 8 — PUT parcial (só o e-mail) — 200 OK](evidencias/roteiro-swagger/passo-08.png)

![Passo 9 — Exclusão — 204 No Content, sem corpo](evidencias/roteiro-swagger/passo-09.png)

![Passo 10 — Consulta do estudante excluído — 404 Not Found](evidencias/roteiro-swagger/passo-10.png)

![Passo 13 — Validação por campo — 400 Bad Request com o mapa errors](evidencias/roteiro-swagger/passo-13.png)

![Passo 17 — Notas em lote pelo docente — 201 Created](evidencias/roteiro-swagger/passo-17.png)

![Passo 30 — Ficha completa da Secretaria — 201 com a matrícula ALU-](evidencias/roteiro-swagger/passo-30.png)

![Passo 35 — CPF repetido na Secretaria — 409 Conflict](evidencias/roteiro-swagger/passo-35.png)

![Passo 40 — Professora do AEE no RH — 201 com a matrícula FUN-](evidencias/roteiro-swagger/passo-40.png)

![Passo 45 — PEI de 2027 criado pela equipe AEE — 201 Created](evidencias/roteiro-swagger/passo-45.png)

![Passo 50 — Reserva da vaga já ocupada — 409 Conflict](evidencias/roteiro-swagger/passo-50.png)

![Passo 51 — Responsável tenta confirmar a reserva — 403 Forbidden](evidencias/roteiro-swagger/passo-51.png)

### 4.2 Telas da versão final (reauditoria final)

![Família — Início com os alertas e os 3 filhos (1366 px)](evidencias/reauditoria-final/R_responsavel_inicio_1366.png)

![Docente — chamada do dia em lista (1366 px)](evidencias/reauditoria-final/R_docente_frequencia_1366.png)

![Equipe AEE — PEI com abas navegáveis pelo teclado (1366 px)](evidencias/reauditoria-final/R_equipe_aee_pei_1366.png)

![Secretaria — listagem com matrícula ALU- (1366 px)](evidencias/reauditoria-final/R_secretaria_inicio_1366.png)

![Recursos Humanos — listagem com matrícula FUN- (1366 px)](evidencias/reauditoria-final/R_recursos_humanos_inicio_1366.png)

![Modo Dev — Swagger UI embutida (1366 px)](evidencias/reauditoria-final/R_desenvolvedor_api_swagger_1366.png)

![Família — Frequência no celular (375 px)](evidencias/reauditoria-final/R_responsavel_frequencia_375.png)

![Docente — chamada do dia no celular (375 px)](evidencias/reauditoria-final/R_docente_frequencia_375.png)

### 4.3 Documentação na Swagger UI, código-fonte e execução do CI (reauditoria final)

![Swagger UI — visão geral: autenticação, Authorize e as 12 tags](evidencias/reauditoria-final/swagger-01-visao-geral.png)

![Swagger UI — Sistema, Autenticação e Estudantes](evidencias/reauditoria-final/swagger-02-sistema-autenticacao-estudantes.png)

![Swagger UI — Responsáveis e Turmas](evidencias/reauditoria-final/swagger-03-responsaveis-turmas.png)

![Swagger UI — Módulos Responsável e Docente](evidencias/reauditoria-final/swagger-04-modulos-responsavel-docente.png)

![Swagger UI — Secretaria](evidencias/reauditoria-final/swagger-05-secretaria.png)

![Swagger UI — Recursos Humanos](evidencias/reauditoria-final/swagger-06-recursos-humanos.png)

![Swagger UI — Módulo AEE (3 tags)](evidencias/reauditoria-final/swagger-07-aee.png)

![Swagger UI — Schemas com campos obrigatórios](evidencias/reauditoria-final/swagger-08-schemas.png)

![Código-fonte — server.py: rota raiz JSON e DELETE com 204 sem corpo](evidencias/reauditoria-final/codigo-01-server-rotas-delete204.png)

![Código-fonte — validators.py: validação centralizada e erro 400 por campo](evidencias/reauditoria-final/codigo-02-validators-400.png)

![Código-fonte — seed_data.py e database.py: inicialização idempotente e WAL](evidencias/reauditoria-final/codigo-03-persistencia-sqlite.png)

![Código-fonte — openapi_spec.py: erro 400 e schema com additionalProperties: false](evidencias/reauditoria-final/codigo-04-openapi-schemas.png)

![Código-fonte — test_http_api_full.py: persistência após reinício](evidencias/reauditoria-final/codigo-05-teste-persistencia.png)

![Código-fonte — auth_service.py: PBKDF2 e JWT HS256](evidencias/reauditoria-final/codigo-06-autenticacao-jwt.png)

![Terminal — python scripts/ci_local.py (saída real, trecho): 8 etapas aprovadas](evidencias/reauditoria-final/ci-local-terminal.png)

### 4.4 Publicação no GitHub

![GitHub — histórico de commits com autoria e coautoria](evidencias/github/github-01-commits.png)

![GitHub Actions — execuções do workflow CI - TrAcEs aprovadas](evidencias/github/github-02-actions.png)

![GitHub Actions — jobs backend-ci e frontend-ci aprovados, com os artefatos dos testes](evidencias/github/github-03-execucao-ci.png)
