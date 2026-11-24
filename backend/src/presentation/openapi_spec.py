"""
Especificação OpenAPI 3.0.3 completa e Swagger UI para a API RESTful do Sistema TrAcEs.
"""
import json
import re
from typing import Any, Dict, List

from src.presentation.openapi_aee import (
    AEE_OPENAPI_SCHEMAS,
    AEE_OPENAPI_TAGS,
    build_aee_openapi_paths,
)


def _err_400_response(example_field: str = "name", example_msg: str = "O campo é obrigatório.") -> Dict[str, Any]:
    return {
        "description": "Dados inválidos, tipos incorretos, campos vazios ou campos extras não permitidos",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ValidationError400"},
                "example": {
                    "error": "Existem campos inválidos ou ausentes na requisição.",
                    "mensagem": "Existem campos inválidos ou ausentes na requisição.",
                    "errors": {example_field: example_msg},
                    "code": 400,
                },
            }
        },
    }


def _err_404_response(resource_msg: str = "Registro não encontrado.") -> Dict[str, Any]:
    return {
        "description": "Recurso não encontrado para o identificador informado",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/NotFoundError404"},
                "example": {
                    "error": resource_msg,
                    "mensagem": resource_msg,
                    "code": 404,
                },
            }
        },
    }


def _err_409_response(conflict_msg: str = "Conflito de integridade referencial.") -> Dict[str, Any]:
    return {
        "description": "Conflito com registros dependentes ou duplicidade",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ConflictError409"},
                "example": {
                    "error": conflict_msg,
                    "mensagem": conflict_msg,
                    "code": 409,
                },
            }
        },
    }


def _err_413_response() -> Dict[str, Any]:
    return {
        "description": "Corpo da requisição excede o limite máximo de 8 MB (anexos Base64 até 5 MB)",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/PayloadTooLargeError413"},
                "example": {
                    "error": "Corpo da requisição excede o limite máximo de 8 MB.",
                    "mensagem": "Corpo da requisição excede o limite máximo de 8 MB.",
                    "code": 413,
                },
            }
        },
    }


def _path_int_param(name: str, description: str, example: int = 1) -> Dict[str, Any]:
    return {
        "name": name,
        "in": "path",
        "required": True,
        "description": description,
        "schema": {"type": "integer", "minimum": 1, "example": example},
    }


def _json_body(schema: Dict[str, Any], example: Any = None) -> Dict[str, Any]:
    media: Dict[str, Any] = {"schema": schema}
    if example is not None:
        media["example"] = example
    return {
        "required": True,
        "content": {"application/json": media},
    }


OPENAPI_SPEC: Dict[str, Any] = {
    "openapi": "3.0.3",
    "info": {
        "title": "TrAcEs — Trilha de Acompanhamento Estudantil API",
        "description": (
            "API RESTful completa do sistema **TrAcEs (Trilha de Acompanhamento Estudantil)**.\n\n"
            "Construída sob **Clean Architecture (4 Camadas: Domain, Application, Infrastructure, Presentation)** "
            "com Python 3.12 e persistência transacional em **SQLite 3** (`schema.sql` com 41 tabelas e 24 índices).\n\n"
            "Contempla operações completas com os verbos HTTP (`GET`, `POST`, `PUT`, `DELETE`), "
            "validação centralizada de entrada (`400 Bad Request` detalhado por campo, `additionalProperties: false`), "
            "tratamento consistente de recursos inexistentes (`404 Not Found`) e exclusão sem corpo (`204 No Content`).\n\n"
            "**Autenticação:** obtenha o token em `POST /api/auth/login`, clique em **Authorize** e informe-o. "
            "Por padrão (`TRACES_AUTH_MODE=enforced`) toda rota, exceto `/`, `/api/health`, a documentação e o login, "
            "exige `Authorization: Bearer <token>` (sem token: `401`). Cada operação lista os **perfis autorizados**; "
            "além do perfil, responsáveis só acessam os próprios dependentes e estudantes só acessam os próprios dados (`403`). "
            "O modo `TRACES_AUTH_MODE=demo` (sem autenticação obrigatória) só é ativado explicitamente e escuta apenas em `127.0.0.1`."
        ),
        "version": "1.0.0",
        "contact": {
            "name": "Equipe de Engenharia TrAcEs — ADS UFCA",
            "email": "traces@escola.edu.br",
        },
        "license": {
            "name": "PolyForm Noncommercial License 1.0.0",
            "url": "https://polyformproject.org/licenses/noncommercial/1.0.0",
        },
    },
    "servers": [
        {
            "url": "/",
            "description": "API RESTful TrAcEs (Ambiente Local / Proxy Vite)",
        }
    ],
    "tags": [
        {"name": "Sistema", "description": "Status inicial, healthcheck e diagnóstico da API"},
        {"name": "Autenticação", "description": "Autenticação e controle de sessão por perfil (RBAC)"},
        {"name": "Estudantes", "description": "Operações CRUD completas para estudantes no SQLite"},
        {"name": "Responsáveis", "description": "Operações CRUD para responsáveis legais e vínculos familiares N:N"},
        {"name": "Turmas", "description": "Operações CRUD completas para turmas escolares"},
        {"name": "Módulo Responsável", "description": "Consultas acadêmicas para pais/tutores (Boletim, Notas, Frequência e Avisos)"},
        {"name": "Módulo Docente", "description": "Gestão de avaliações, lançamento em lote de notas/frequência e avisos"},
        {"name": "Secretaria", "description": "Gestão cadastral de estudantes, matrícula vitalícia (ALU-), inclusão, acessibilidade, responsáveis e laudos"},
        {"name": "Recursos Humanos", "description": "Gestão de professores e funcionários, matrícula diferenciada (FUN-), cargos, contratos, AEE e laudos"},
        *AEE_OPENAPI_TAGS,
    ],
    "components": {
        "securitySchemes": {
            "BearerAuth": {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
                "description": "Token JWT retornado por POST /api/auth/login. Informe no cabeçalho Authorization: Bearer <token>.",
            }
        },
        "schemas": {
            "PayloadTooLargeError413": {
                "type": "object",
                "additionalProperties": False,
                "required": ["error", "mensagem", "code"],
                "properties": {
                    "error": {"type": "string"},
                    "mensagem": {"type": "string"},
                    "code": {"type": "integer", "example": 413},
                },
            },
            "ValidationError400": {
                "type": "object",
                "required": ["error", "mensagem", "errors", "code"],
                "properties": {
                    "error": {"type": "string"},
                    "mensagem": {"type": "string"},
                    "errors": {
                        "type": "object",
                        "additionalProperties": {"type": "string"},
                    },
                    "code": {"type": "integer", "example": 400},
                },
            },
            "NotFoundError404": {
                "type": "object",
                "required": ["error", "mensagem", "code"],
                "properties": {
                    "error": {"type": "string"},
                    "mensagem": {"type": "string"},
                    "code": {"type": "integer", "example": 404},
                },
            },
            "ConflictError409": {
                "type": "object",
                "required": ["error", "mensagem", "code"],
                "properties": {
                    "error": {"type": "string"},
                    "mensagem": {"type": "string"},
                    "code": {"type": "integer", "example": 409},
                },
            },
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
            "ParentInput": {
                "type": "object",
                "additionalProperties": False,
                "required": ["name", "email", "cpf", "phone"],
                "properties": {
                    "name": {"type": "string", "minLength": 3, "example": "Fernanda Costa"},
                    "email": {"type": "string", "minLength": 5, "example": "fernanda.costa@email.com"},
                    "cpf": {"type": "string", "minLength": 11, "example": "52998224725"},
                    "phone": {"type": "string", "minLength": 10, "example": "(88) 99999-0000"},
                },
            },
            "ClassroomInput": {
                "type": "object",
                "additionalProperties": False,
                "required": ["year", "identifier", "shift", "education_level"],
                "properties": {
                    "year": {"type": "string", "minLength": 2, "pattern": r"^([1-9]|1[0-2])\s*[ºª°]\s*(Ano|Série)$", "example": "8º Ano", "description": "Ano/série no formato \"9º Ano\" ou \"1ª Série\"."},
                    "identifier": {"type": "string", "minLength": 1, "maxLength": 1, "example": "C"},
                    "shift": {"type": "string", "enum": ["MANHA", "TARDE", "NOITE", "INTEGRAL"], "example": "TARDE"},
                    "education_level": {
                        "type": "string",
                        "enum": ["INFANTIL", "FUNDAMENTAL_I", "FUNDAMENTAL_II", "MEDIO"],
                        "example": "FUNDAMENTAL_II",
                    },
                    "teacher_id": {"type": "integer", "nullable": True, "minimum": 1, "example": 1},
                },
            },
            "AddressInput": {
                "type": "object",
                "additionalProperties": False,
                "required": ["street", "number", "neighborhood", "cep", "city", "state"],
                "properties": {
                    "street": {"type": "string", "minLength": 2, "example": "Rua São Pedro"},
                    "number": {"type": "string", "minLength": 1, "example": "102"},
                    "neighborhood": {"type": "string", "minLength": 2, "example": "Centro"},
                    "cep": {"type": "string", "minLength": 8, "example": "63010-010"},
                    "city": {"type": "string", "minLength": 2, "example": "Juazeiro do Norte"},
                    "state": {"type": "string", "minLength": 2, "maxLength": 2, "example": "CE"},
                    "complement": {"type": "string", "nullable": True, "example": "Apto 202"},
                },
            },
            "DisabilityInput": {
                "type": "object",
                "additionalProperties": False,
                "required": ["category"],
                "properties": {
                    "category": {
                        "type": "string",
                        "enum": [
                            "FISICA", "VISUAL", "SURDEZ", "INTELECTUAL", "TEA",
                            "SUPERDOTACAO", "SURDOCEGUEIRA", "DEFICIENCIA_MULTIPLA", "OUTRAS",
                        ],
                        "example": "VISUAL",
                    },
                    "suboption": {
                        "type": "string",
                        "nullable": True,
                        "example": "BAIXA_VISAO",
                        "description": "Obrigatória só para VISUAL (CEGUEIRA, BAIXA_VISAO, VISAO_MONOCULAR) e SURDEZ (BILATERAL, UNILATERAL); nas demais categorias deve ser nula.",
                    },
                    "details": {"type": "string", "nullable": True, "example": "Usa lupa e material com fonte ampliada"},
                },
            },
            "MobilityAidInput": {
                "type": "object",
                "additionalProperties": False,
                "required": ["aid_type"],
                "properties": {
                    "aid_type": {"type": "string", "enum": ["CADEIRA_RODAS", "MULETA", "ANDADOR", "ORTESE", "PROTESE"]},
                    "limb_location": {"type": "string", "nullable": True, "example": "Membro inferior direito"},
                },
            },
            "AccessibilityResourceInput": {
                "type": "object",
                "additionalProperties": False,
                "required": ["resource_type"],
                "properties": {
                    "resource_type": {
                        "type": "string",
                        "enum": [
                            "TEXTO_AMPLIADO", "TEXTO_BRAILE", "LEDOR", "TRANSCRITOR",
                            "INTERPRETE_LIBRAS", "CUIDADOR", "TECNOLOGIAS_ASSISTIVAS",
                            "ADAPTACAO_ESPACOS", "OUTROS",
                        ],
                    },
                    "details": {"type": "string", "nullable": True, "example": "Mesa adaptada com rampa"},
                },
            },
            "EmergencyContactInput": {
                "type": "object",
                "additionalProperties": False,
                "required": ["name", "phone", "relationship"],
                "properties": {
                    "name": {"type": "string", "minLength": 3, "example": "Luciana Nogueira"},
                    "phone": {"type": "string", "minLength": 10, "example": "(88) 99888-7766"},
                    "relationship": {"type": "string", "minLength": 2, "example": "MAE"},
                },
            },
            "GuardianInput": {
                "type": "object",
                "additionalProperties": False,
                "required": ["role", "name", "phone", "email"],
                "properties": {
                    "role": {"type": "string", "enum": ["MAE", "PAI", "RESPONSAVEL_LEGAL", "RESPONSAVEL_FINANCEIRO"]},
                    "name": {"type": "string", "minLength": 3, "example": "Luciana Nogueira"},
                    "cpf": {"type": "string", "nullable": True, "example": "12345678909"},
                    "phone": {"type": "string", "minLength": 10, "example": "(88) 99888-7766"},
                    "email": {"type": "string", "minLength": 5, "example": "luciana.nogueira@email.com"},
                    "has_disability": {"type": "boolean", "default": False},
                    "disability_details": {"type": "string", "nullable": True},
                    "parent_id": {"type": "integer", "nullable": True, "minimum": 1},
                    "is_legal_guardian": {
                        "type": "boolean",
                        "default": False,
                        "description": "Marque na mãe ou no pai quando essa pessoa for também o responsável legal "
                        "(não é preciso repetir os dados em RESPONSAVEL_LEGAL). Um RESPONSAVEL_LEGAL com o mesmo CPF "
                        "da mãe ou do pai é unificado automaticamente.",
                    },
                },
            },
            "SecretariaStudentInput": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "name", "cpf", "email", "phone", "emergency_contact",
                    "birth_date", "nationality", "birthplace", "blood_type", "address", "guardians",
                ],
                "properties": {
                    "name": {"type": "string", "minLength": 3, "example": "Clara Nogueira Lima"},
                    "social_name": {"type": "string", "nullable": True, "example": "Clara Lima"},
                    "cpf": {"type": "string", "minLength": 11, "example": "52998224725"},
                    "email": {"type": "string", "minLength": 5, "example": "clara.lima@aluno.escola.edu.br"},
                    "phone": {"type": "string", "minLength": 10, "example": "(88) 99123-4567"},
                    "emergency_contact": {"$ref": "#/components/schemas/EmergencyContactInput"},
                    "active": {"type": "boolean", "default": True},
                    "birth_date": {"type": "string", "format": "date", "example": "2012-09-18", "description": "Estudante entre 3 e 25 anos."},
                    "nationality": {"type": "string", "minLength": 2, "example": "Brasileira"},
                    "birthplace": {"type": "string", "minLength": 2, "example": "Juazeiro do Norte - CE"},
                    "blood_type": {"type": "string", "enum": ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]},
                    "has_food_allergy": {"type": "boolean", "default": False},
                    "food_allergy_details": {"type": "string", "nullable": True},
                    "has_learning_need": {"type": "boolean", "default": False},
                    "learning_needs": {"type": "array", "items": {"type": "string"}},
                    "learning_need_other": {"type": "string", "nullable": True},
                    "address": {"$ref": "#/components/schemas/AddressInput"},
                    "disabilities": {"type": "array", "items": {"$ref": "#/components/schemas/DisabilityInput"}},
                    "mobility_aids": {"type": "array", "items": {"$ref": "#/components/schemas/MobilityAidInput"}},
                    "accessibility_resources": {"type": "array", "items": {"$ref": "#/components/schemas/AccessibilityResourceInput"}},
                    "guardians": {"type": "array", "items": {"$ref": "#/components/schemas/GuardianInput"}},
                    "classroom_id": {"type": "integer", "nullable": True, "minimum": 1},
                    "academic_year": {"type": "integer", "nullable": True, "example": 2026},
                },
            },
            "SecretariaEnrollmentInput": {
                "type": "object",
                "additionalProperties": False,
                "required": ["classroom_id"],
                "properties": {
                    "classroom_id": {"type": "integer", "minimum": 1, "example": 1},
                    "academic_year": {"type": "integer", "example": 2026},
                },
            },
            "EmployeeInput": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "name", "cpf", "email", "phone", "role", "employment_link", "contract_type",
                    "birth_date", "nationality", "birthplace", "blood_type", "address", "mother_name",
                ],
                "properties": {
                    "name": {"type": "string", "minLength": 3, "example": "Profa. Beatriz Albuquerque"},
                    "social_name": {"type": "string", "nullable": True},
                    "cpf": {"type": "string", "minLength": 11, "example": "52998224725"},
                    "email": {"type": "string", "minLength": 5, "example": "beatriz@escola.edu.br"},
                    "phone": {"type": "string", "minLength": 10, "example": "(88) 99222-3344"},
                    "role": {
                        "type": "string",
                        "enum": [
                            "PROFESSOR", "SECRETARIO", "PSICOLOGO", "PEDAGOGO", "CUIDADOR",
                            "INTERPRETE_LIBRAS", "TRANSCRITOR", "AUDIODESCRITOR", "LEDOR",
                            "ASSISTENTE_SOCIAL", "TECNICO_INFORMATICA", "TECNICO_LABORATORIO",
                            "SERVENTE", "FAXINEIRO", "COPEIRO", "ZELADOR", "COZINHEIRO",
                            "FUNCIONARIO_LIMPEZA", "SEGURANCA", "TECNICO_SOM", "COORDENADOR",
                            "DIRETOR", "SUPERVISOR_PEDAGOGICO", "CONTADOR", "OUTROS",
                        ],
                    },
                    "role_other": {"type": "string", "nullable": True},
                    "sector": {
                        "type": "string",
                        "nullable": True,
                        "enum": [
                            "GERAL", "PEDAGOGICO", "ADMINISTRATIVO", "FINANCEIRO",
                            "EDUCACAO_ESPECIAL", "INFANTIL", "FUNDAMENTAL_I", "FUNDAMENTAL_II", "MEDIO",
                        ],
                    },
                    "employment_link": {
                        "type": "string",
                        "enum": ["EFETIVO", "ESTAGIO_REMUNERADO", "ESTAGIO_NAO_REMUNERADO", "VOLUNTARIO"],
                    },
                    "contract_type": {"type": "string", "enum": ["CLT", "TERCEIRIZADO_HORA", "TERCEIRIZADO_POSTO"]},
                    "contract_company": {"type": "string", "nullable": True},
                    "birth_date": {"type": "string", "format": "date", "example": "1987-03-22", "description": "Funcionário com 16 anos ou mais."},
                    "nationality": {"type": "string", "minLength": 2, "example": "Brasileira"},
                    "birthplace": {"type": "string", "minLength": 2, "example": "Crato - CE"},
                    "blood_type": {"type": "string", "enum": ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]},
                    "has_food_allergy": {"type": "boolean", "default": False},
                    "food_allergy_details": {"type": "string", "nullable": True},
                    "address": {"$ref": "#/components/schemas/AddressInput"},
                    "mother_name": {"type": "string", "minLength": 3, "example": "Maria das Dores"},
                    "subjects": {"type": "array", "items": {"type": "string"}},
                    "is_multifunctional_room_teacher": {"type": "boolean", "default": False},
                    "is_aee_teacher": {"type": "boolean", "default": False},
                    "disabilities": {"type": "array", "items": {"$ref": "#/components/schemas/DisabilityInput"}},
                    "mobility_aids": {"type": "array", "items": {"$ref": "#/components/schemas/MobilityAidInput"}},
                    "accessibility_resources": {"type": "array", "items": {"$ref": "#/components/schemas/AccessibilityResourceInput"}},
                    "active": {"type": "boolean", "default": True},
                },
            },
            "MedicalReportUpload": {
                "type": "object",
                "additionalProperties": False,
                "required": ["file_name", "mime_type", "content_base64"],
                "properties": {
                    "file_name": {"type": "string", "minLength": 1, "maxLength": 255, "example": "laudo_medico.pdf"},
                    "mime_type": {"type": "string", "enum": ["application/pdf", "image/png", "image/jpeg", "image/jpg"]},
                    "content_base64": {"type": "string", "minLength": 4, "example": "JVBERi0xLjQK"},
                },
            },
            **AEE_OPENAPI_SCHEMAS,
        }
    },
    "paths": {
        "/": {
            "get": {
                "tags": ["Sistema"],
                "summary": "Rota Inicial da API",
                "description": "Verifica se a API RESTful TrAcEs está ativa e retorna os links da documentação.",
                "responses": {
                    "200": {
                        "description": "API em funcionamento",
                        "content": {
                            "application/json": {
                                "example": {
                                    "status": "ok",
                                    "mensagem": "API TrAcEs em funcionamento",
                                    "system": "TrAcEs — Trilha de Acompanhamento Estudantil API",
                                    "version": "1.0.0",
                                    "docs_url": "/docs",
                                    "apidocs_url": "/apidocs/",
                                    "openapi_url": "/openapi.json",
                                    "apispec_url": "/apispec_1.json",
                                }
                            }
                        },
                    }
                },
            }
        },
        "/api/health": {
            "get": {
                "tags": ["Sistema"],
                "summary": "Healthcheck do Servidor",
                "description": "Verifica a integridade e disponibilidade do servidor backend e da API REST.",
                "responses": {
                    "200": {
                        "description": "Servidor operando normalmente",
                        "content": {
                            "application/json": {
                                "example": {
                                    "status": "ok",
                                    "system": "TrAcEs — Trilha de Acompanhamento Estudantil API",
                                    "version": "1.0.0",
                                    "docs_url": "/docs",
                                    "apidocs_url": "/apidocs/",
                                    "openapi_url": "/openapi.json",
                                }
                            }
                        },
                    }
                },
            }
        },
        "/api/auth/login": {
            "post": {
                "tags": ["Autenticação"],
                "summary": "Autenticação de Usuário (Login JWT)",
                "description": (
                    "Autentica com e-mail e senha (sempre obrigatórios) e retorna um token JWT assinado (HS256) "
                    "válido por 24 horas. O perfil (`PARENT`, `STUDENT`, `TEACHER`, `SECRETARY`, `HR`, `AEE`, `DEV`) "
                    "vem da credencial; o campo `role` é opcional e, se diferente do perfil da conta, a resposta é `401`. "
                    "Contas de demonstração (senha `traces123`) existem apenas em desenvolvimento (`ENV=development`).\n\n"
                    "**Para testar todas as rotas, use a conta `dev@traces.edu.br`** (perfil `DEV`, acesso completo). "
                    "Demais contas: `maria.silva@email.com` (`PARENT`), `joao.silva@aluno.escola.edu.br` (`STUDENT`), "
                    "`carlos.mendes@escola.edu.br` (`TEACHER`), `secretaria@escola.edu.br` (`SECRETARY`), "
                    "`rh@escola.edu.br` (`HR`) e `aee@escola.edu.br` (`AEE`).\n\n"
                    "Depois de executar, copie o valor de `token`, clique em **Authorize** (cadeado no topo da página), "
                    "cole o token e confirme."
                ),
                "requestBody": _json_body(
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["email", "password"],
                        "properties": {
                            "email": {"type": "string", "minLength": 3, "example": "dev@traces.edu.br"},
                            "password": {"type": "string", "minLength": 1, "example": "traces123"},
                            "role": {
                                "type": "string",
                                "enum": ["PARENT", "STUDENT", "TEACHER", "SECRETARY", "HR", "AEE", "DEV"],
                                "example": "PARENT",
                            },
                        },
                    },
                    {"email": "dev@traces.edu.br", "password": "traces123"},
                ),
                "responses": {
                    "200": {
                        "description": "Autenticação realizada com sucesso (JWT HS256)",
                        "content": {
                            "application/json": {
                                "example": {
                                    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                                    "token_type": "Bearer",
                                    "auth_mode": "enforced",
                                    "user": {
                                        "id": 1,
                                        "name": "Desenvolvedor TrAcEs",
                                        "email": "dev@traces.edu.br",
                                        "role": "DEV",
                                    },
                                }
                            }
                        },
                    },
                    "400": _err_400_response("password", "Informe a senha."),
                    "401": {"description": "E-mail ou senha incorretos (mesma resposta para conta inexistente ou perfil divergente)"},
                    "403": {"description": "Conta desativada"},
                },
            }
        },
        "/api/students": {
            "get": {
                "tags": ["Estudantes"],
                "summary": "Listar Estudantes",
                "description": "Retorna todos os estudantes ativos cadastrados no banco SQLite ordenados por nome.",
                "responses": {
                    "200": {
                        "description": "Lista de estudantes ativos",
                        "content": {
                            "application/json": {
                                "example": [
                                    {
                                        "id": 1,
                                        "student_id": 1,
                                        "name": "João Silva Oliveira",
                                        "registration": "ALU-2026-000001",
                                        "email": "joao.silva@aluno.escola.edu.br",
                                        "active": True,
                                    }
                                ]
                            }
                        },
                    }
                },
            },
            "post": {
                "tags": ["Estudantes"],
                "summary": "Cadastrar Estudante",
                "description": "Cadastra um novo estudante no banco de dados SQLite validando matrícula única e e-mail.",
                "requestBody": _json_body({"$ref": "#/components/schemas/StudentInput"}),
                "responses": {
                    "201": {
                        "description": "Estudante cadastrado com sucesso",
                        "content": {
                            "application/json": {
                                "example": {
                                    "id": 4,
                                    "student_id": 4,
                                    "name": "Lucas Oliveira",
                                    "registration": "ALU-2026-000099",
                                    "email": "lucas.oliveira@escola.edu.br",
                                    "active": True,
                                }
                            }
                        },
                    },
                    "400": _err_400_response("name", "O campo 'name' é obrigatório."),
                },
            },
        },
        "/api/students/{student_id}": {
            "get": {
                "tags": ["Estudantes"],
                "summary": "Consultar Estudante por ID",
                "description": "Retorna os dados de um estudante específico a partir do seu identificador numérico.",
                "parameters": [_path_int_param("student_id", "Identificador numérico do estudante")],
                "responses": {
                    "200": {
                        "description": "Estudante encontrado",
                        "content": {
                            "application/json": {
                                "example": {
                                    "id": 1,
                                    "student_id": 1,
                                    "name": "João Silva Oliveira",
                                    "registration": "ALU-2026-000001",
                                    "email": "joao.silva@aluno.escola.edu.br",
                                    "active": True,
                                }
                            }
                        },
                    },
                    "400": _err_400_response("student_id", "O identificador 'student_id' deve ser um número inteiro positivo."),
                    "404": _err_404_response("Estudante não encontrado."),
                },
            },
            "put": {
                "tags": ["Estudantes"],
                "summary": "Atualizar Estudante",
                "description": "Atualiza os dados de um estudante existente no SQLite preservando o ID e protegendo matrícula vitalícia ALU-.",
                "parameters": [_path_int_param("student_id", "Identificador numérico do estudante")],
                "requestBody": _json_body({"$ref": "#/components/schemas/StudentInput"}),
                "responses": {
                    "200": {"description": "Estudante atualizado com sucesso"},
                    "400": _err_400_response("registration", "E-mail inválido ou tentativa de alterar matrícula vitalícia ALU-."),
                    "404": _err_404_response("Estudante não encontrado."),
                },
            },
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
        },
        "/api/parents": {
            "get": {
                "tags": ["Responsáveis"],
                "summary": "Listar Responsáveis",
                "description": "Retorna todos os responsáveis legais cadastrados e os IDs de seus dependentes.",
                "responses": {
                    "200": {
                        "description": "Lista de responsáveis",
                        "content": {
                            "application/json": {
                                "example": [
                                    {
                                        "id": 1,
                                        "parent_id": 1,
                                        "name": "Maria Silva Oliveira",
                                        "email": "maria.silva@email.com",
                                        "cpf": "12345678909",
                                        "phone": None,
                                        "dependents": [1, 2, 3],
                                    }
                                ]
                            }
                        },
                    }
                },
            },
            "post": {
                "tags": ["Responsáveis"],
                "summary": "Cadastrar Responsável",
                "description": "Cadastra um novo responsável validando e-mail e dígitos verificadores do CPF.",
                "requestBody": _json_body({"$ref": "#/components/schemas/ParentInput"}),
                "responses": {
                    "201": {"description": "Responsável cadastrado com sucesso"},
                    "400": _err_400_response("cpf", "CPF inválido."),
                },
            },
        },
        "/api/parents/{parent_id}": {
            "get": {
                "tags": ["Responsáveis"],
                "summary": "Consultar Responsável por ID",
                "description": "Retorna os dados de um responsável e a lista de IDs dos estudantes vinculados.",
                "parameters": [_path_int_param("parent_id", "Identificador numérico do responsável")],
                "responses": {
                    "200": {"description": "Responsável encontrado"},
                    "400": _err_400_response("parent_id", "O identificador 'parent_id' deve ser um número inteiro positivo."),
                    "404": _err_404_response("Responsável não encontrado."),
                },
            },
            "put": {
                "tags": ["Responsáveis"],
                "summary": "Atualizar Responsável",
                "description": "Atualiza os dados cadastrais de um responsável existente preservando seu ID.",
                "parameters": [_path_int_param("parent_id", "Identificador numérico do responsável")],
                "requestBody": _json_body({"$ref": "#/components/schemas/ParentInput"}),
                "responses": {
                    "200": {"description": "Responsável atualizado com sucesso"},
                    "400": _err_400_response("cpf", "CPF inválido."),
                    "404": _err_404_response("Responsável não encontrado."),
                },
            },
            "delete": {
                "tags": ["Responsáveis"],
                "summary": "Excluir Responsável",
                "description": "Remove um responsável do banco SQLite retornando 204 sem corpo.",
                "parameters": [_path_int_param("parent_id", "Identificador numérico do responsável")],
                "responses": {
                    "204": {"description": "Responsável excluído com sucesso (sem corpo)"},
                    "400": _err_400_response("parent_id", "O identificador 'parent_id' deve ser um número inteiro positivo."),
                    "404": _err_404_response("Responsável não encontrado."),
                },
            },
        },
        "/api/parents/{parent_id}/students/{student_id}": {
            "post": {
                "tags": ["Responsáveis"],
                "summary": "Vincular Responsável a Estudante",
                "description": "Cria um vínculo familiar N:N entre um responsável e um estudante na tabela student_parent.",
                "parameters": [
                    _path_int_param("parent_id", "ID do responsável"),
                    _path_int_param("student_id", "ID do estudante"),
                ],
                "requestBody": _json_body(
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "relationship_type": {
                                "type": "string",
                                "enum": [
                                    "Pai", "Mãe", "Responsável", "Tutor", "Tutora",
                                    "Avô", "Avó", "Tio", "Tia", "Padrasto", "Madrasta",
                                ],
                                "default": "Responsável",
                                "example": "Mãe",
                            }
                        },
                    },
                    {"relationship_type": "Mãe"},
                ),
                "responses": {
                    "201": {"description": "Vínculo cadastrado com sucesso"},
                    "400": _err_400_response("relationship_type", "Valor inválido para 'relationship_type'."),
                    "404": _err_404_response("Estudante não encontrado."),
                    "409": _err_409_response("Vínculo entre responsável e estudante já existe."),
                },
            },
            "delete": {
                "tags": ["Responsáveis"],
                "summary": "Desvincular Responsável e Estudante",
                "description": "Remove o vínculo familiar entre responsável e estudante retornando 204 sem corpo.",
                "parameters": [
                    _path_int_param("parent_id", "ID do responsável"),
                    _path_int_param("student_id", "ID do estudante"),
                ],
                "responses": {
                    "204": {"description": "Vínculo removido com sucesso (sem corpo)"},
                    "400": _err_400_response("parent_id", "Identificador inválido."),
                    "404": _err_404_response("Vínculo entre responsável e estudante não encontrado."),
                },
            },
        },
        "/api/classrooms": {
            "get": {
                "tags": ["Turmas"],
                "summary": "Listar Turmas",
                "description": "Retorna todas as turmas escolares cadastradas no banco SQLite.",
                "responses": {
                    "200": {"description": "Lista de turmas"}
                },
            },
            "post": {
                "tags": ["Turmas"],
                "summary": "Cadastrar Turma",
                "description": "Cadastra uma nova turma validando identificador alfabético único, turno e nível de ensino.",
                "requestBody": _json_body({"$ref": "#/components/schemas/ClassroomInput"}),
                "responses": {
                    "201": {"description": "Turma cadastrada com sucesso"},
                    "400": _err_400_response("shift", "Valor inválido para 'shift'."),
                    "404": _err_404_response("Professor informado não encontrado."),
                },
            },
        },
        "/api/classrooms/{classroom_id}": {
            "get": {
                "tags": ["Turmas"],
                "summary": "Consultar Turma por ID",
                "description": "Retorna os detalhes de uma turma específica pelo identificador numérico.",
                "parameters": [_path_int_param("classroom_id", "Identificador numérico da turma")],
                "responses": {
                    "200": {"description": "Turma encontrada"},
                    "400": _err_400_response("classroom_id", "Identificador inválido."),
                    "404": _err_404_response("Turma não encontrada."),
                },
            },
            "put": {
                "tags": ["Turmas"],
                "summary": "Atualizar Turma",
                "description": "Atualiza os dados de uma turma existente preservando seu ID.",
                "parameters": [_path_int_param("classroom_id", "Identificador numérico da turma")],
                "requestBody": _json_body({"$ref": "#/components/schemas/ClassroomInput"}),
                "responses": {
                    "200": {"description": "Turma atualizada com sucesso"},
                    "400": _err_400_response("identifier", "O identificador da turma deve ser uma única letra (A-Z)."),
                    "404": _err_404_response("Turma não encontrada."),
                },
            },
            "delete": {
                "tags": ["Turmas"],
                "summary": "Excluir Turma",
                "description": "Exclui uma turma sem matrículas vinculadas retornando 204 sem corpo.",
                "parameters": [_path_int_param("classroom_id", "Identificador numérico da turma")],
                "responses": {
                    "204": {"description": "Turma excluída com sucesso (sem corpo)"},
                    "400": _err_400_response("classroom_id", "Identificador inválido."),
                    "404": _err_404_response("Turma não encontrada."),
                    "409": _err_409_response("Não é possível excluir turma que possui estudantes matriculados."),
                },
            },
        },
        "/api/parent/dependents": {
            "get": {
                "tags": ["Módulo Responsável"],
                "summary": "Listar Estudantes Dependentes",
                "description": "Retorna o resumo sintético de médias, faltas e alertas preventivos dos dependentes do responsável.",
                "parameters": [
                    {
                        "name": "parent_id",
                        "in": "query",
                        "description": "ID do responsável",
                        "required": False,
                        "schema": {"type": "integer", "default": 1},
                    }
                ],
                "responses": {
                    "200": {"description": "Lista de dependentes com indicadores pedagógicos"},
                    "400": _err_400_response("parent_id", "O parâmetro 'parent_id' deve ser um número inteiro."),
                },
            }
        },
        "/api/students/{student_id}/report-card": {
            "get": {
                "tags": ["Módulo Responsável"],
                "summary": "Emitir Boletim Escolar Consolidado",
                "description": "Retorna o boletim acadêmico do estudante com as notas dos 4 bimestres, média anual e situação por disciplina. A situação final (Aprovado, Recuperação, Reprovado) só aparece com os 4 bimestres lançados; antes disso é \"Parcial: acima da média\", \"Parcial: abaixo da média\" ou \"Em andamento\".",
                "parameters": [
                    _path_int_param("student_id", "ID do estudante"),
                    {
                        "name": "year",
                        "in": "query",
                        "description": "Ano letivo",
                        "required": False,
                        "schema": {"type": "integer", "default": 2026},
                    },
                ],
                "responses": {
                    "200": {"description": "Boletim escolar consolidado"},
                    "400": _err_400_response("student_id", "Identificador inválido."),
                    "404": _err_404_response("Estudante não encontrado."),
                },
            }
        },
        "/api/students/{student_id}/assessments": {
            "get": {
                "tags": ["Módulo Responsável"],
                "summary": "Consultar Notas Detalhadas por Avaliação",
                "description": "Retorna a composição analítica de cada avaliação com tipo, peso pedagógico e média ponderada por bimestre.",
                "parameters": [
                    _path_int_param("student_id", "ID do estudante"),
                    {"name": "subject", "in": "query", "required": False, "schema": {"type": "string", "default": "Matemática"}},
                    {"name": "year", "in": "query", "required": False, "schema": {"type": "integer", "default": 2026}},
                ],
                "responses": {
                    "200": {"description": "Composição detalhada de avaliações e média ponderada"},
                    "400": _err_400_response("student_id", "Identificador inválido."),
                    "404": _err_404_response("Estudante não encontrado."),
                },
            }
        },
        "/api/students/{student_id}/attendance": {
            "get": {
                "tags": ["Módulo Responsável"],
                "summary": "Consultar Calendário de Frequência e Assiduidade",
                "description": "Retorna a grade diária de presenças e faltas do mês com justificativas e extrato percentual.",
                "parameters": [
                    _path_int_param("student_id", "ID do estudante"),
                    {"name": "subject", "in": "query", "schema": {"type": "string", "default": "Matemática"}},
                    {"name": "month", "in": "query", "schema": {"type": "integer", "minimum": 1, "maximum": 12, "default": 3}},
                    {"name": "year", "in": "query", "schema": {"type": "integer", "default": 2026}},
                ],
                "responses": {
                    "200": {"description": "Calendário tátil de frequência e extrato de assiduidade"},
                    "400": _err_400_response("month", "Informe um mês entre 1 e 12."),
                    "404": _err_404_response("Estudante não encontrado."),
                },
            }
        },
        "/api/parent/announcements": {
            "get": {
                "tags": ["Módulo Responsável"],
                "summary": "Consultar Mural de Avisos e Comunicados",
                "description": "Retorna comunicados emitidos pela instituição com status de leitura e filtragem opcional por estudante.",
                "parameters": [
                    {"name": "student_id", "in": "query", "required": False, "schema": {"type": "integer"}},
                    {"name": "parent_id", "in": "query", "required": False, "schema": {"type": "integer"}},
                ],
                "responses": {
                    "200": {"description": "Lista de comunicados institucionais"},
                    "400": _err_400_response("student_id", "O parâmetro 'student_id' deve ser um número inteiro."),
                },
            }
        },
        "/api/parent/announcements/{id}/read": {
            "post": {
                "tags": ["Módulo Responsável"],
                "summary": "Marcar Aviso / Comunicado como Lido",
                "description": "Atualiza o status do aviso para lido pelo responsável com timestamp de confirmação.",
                "parameters": [_path_int_param("id", "ID único do aviso", 1)],
                "responses": {
                    "200": {"description": "Status de leitura atualizado com sucesso"},
                    "400": _err_400_response("id", "Identificador inválido."),
                    "404": _err_404_response("Aviso não encontrado."),
                },
            }
        },
        "/api/teacher/classes": {
            "get": {
                "tags": ["Módulo Docente"],
                "summary": "Consultar Turmas e Estudantes do Professor",
                "description": "Retorna as turmas, disciplinas e alunos matriculados atribuídos ao docente.",
                "parameters": [{"name": "teacher_id", "in": "query", "schema": {"type": "integer", "default": 1}}],
                "responses": {
                    "200": {"description": "Escopo de turmas e lista de estudantes matriculados"},
                    "400": _err_400_response("teacher_id", "O parâmetro 'teacher_id' deve ser um número inteiro."),
                },
            }
        },
        "/api/teacher/assessments": {
            "get": {
                "tags": ["Módulo Docente"],
                "summary": "Listar Avaliações por Escopo/Bimestre",
                "description": "Retorna a listagem de avaliações criadas com títulos sequenciais para uma disciplina e bimestre.",
                "parameters": [
                    {"name": "subject", "in": "query", "schema": {"type": "string", "default": "Matemática"}},
                    {"name": "bimester", "in": "query", "schema": {"type": "string"}},
                    {"name": "year", "in": "query", "schema": {"type": "integer", "default": 2026}},
                ],
                "responses": {
                    "200": {"description": "Lista de avaliações"},
                    "400": _err_400_response("year", "O parâmetro 'year' deve ser um número inteiro."),
                },
            }
        },
        "/api/teacher/assessments/add": {
            "post": {
                "tags": ["Módulo Docente"],
                "summary": "Adicionar Nova Avaliação Sequencial",
                "description": "Cria uma nova avaliação sequencial (Avaliação N) para uma disciplina e bimestre com peso e nota opcional.",
                "requestBody": _json_body(
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["subject", "bimester"],
                        "properties": {
                            "student_id": {"type": "integer", "nullable": True, "minimum": 1, "example": 1},
                            "subject": {"type": "string", "minLength": 1, "example": "Matemática"},
                            "bimester": {
                                "type": "string",
                                "minLength": 1,
                                "enum": ["PRIMEIRO", "SEGUNDO", "TERCEIRO", "QUARTO", "1", "2", "3", "4"],
                                "example": "PRIMEIRO",
                            },
                            "academic_year": {"type": "integer", "default": 2026, "example": 2026},
                            "title": {"type": "string", "minLength": 3, "example": "Avaliação 2"},
                            "assessment_type": {
                                "type": "string",
                                "enum": ["PROVA", "TRABALHO", "SEMINARIO", "PARTICIPACAO", "ATIVIDADE_PRATICA", "PROJETO"],
                                "default": "TRABALHO",
                            },
                            "weight": {"type": "number", "minimum": 0.1, "maximum": 10.0, "default": 1.0},
                            "max_score": {"type": "number", "minimum": 0.1, "maximum": 100.0, "default": 10.0},
                            "score": {"type": "number", "nullable": True, "minimum": 0.0, "maximum": 10.0, "example": 8.5},
                            "description": {"type": "string", "nullable": True, "example": "Trabalho de Geometria em Grupo"},
                            "graded_by": {"type": "string", "default": "Prof. Carlos Mendes"},
                        },
                    }
                ),
                "responses": {
                    "201": {"description": "Avaliação criada com sucesso"},
                    "400": _err_400_response("bimester", "Bimestre inválido."),
                    "404": _err_404_response("Estudante não encontrado."),
                },
            }
        },
        "/api/teacher/assessments/{id}": {
            "get": {
                "tags": ["Módulo Docente"],
                "summary": "Consultar Avaliação por ID",
                "description": "Retorna os detalhes de uma avaliação específica cadastrada no SQLite.",
                "parameters": [_path_int_param("id", "ID da avaliação")],
                "responses": {
                    "200": {"description": "Avaliação encontrada"},
                    "400": _err_400_response("id", "Identificador inválido."),
                    "404": _err_404_response("Avaliação não encontrada."),
                },
            },
            "put": {
                "tags": ["Módulo Docente"],
                "summary": "Editar Avaliação Existente",
                "description": "Atualiza os atributos de uma avaliação existente (título, tipo, peso, descrição, nota máxima).",
                "parameters": [_path_int_param("id", "ID da avaliação")],
                "requestBody": _json_body(
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "title": {"type": "string", "minLength": 3, "example": "Avaliação 1 Revisada"},
                            "assessment_type": {
                                "type": "string",
                                "enum": ["PROVA", "TRABALHO", "ATIVIDADE_PRATICA", "SEMINARIO", "PARTICIPACAO", "PROJETO"],
                                "example": "PROVA",
                            },
                            "weight": {"type": "number", "minimum": 0.1, "maximum": 10.0, "example": 2.0},
                            "max_score": {"type": "number", "minimum": 0.1, "maximum": 10.0, "example": 10.0},
                            "description": {"type": "string", "nullable": True, "example": "Álgebra Linear e Geometria"},
                        },
                    }
                ),
                "responses": {
                    "200": {"description": "Avaliação atualizada com sucesso"},
                    "400": _err_400_response("weight", "O campo 'weight' deve ser maior ou igual a 0.1."),
                    "404": _err_404_response("Avaliação não encontrada."),
                },
            },
            "delete": {
                "tags": ["Módulo Docente"],
                "summary": "Excluir Avaliação",
                "description": "Remove uma avaliação sem notas lançadas do SQLite retornando 204 sem corpo.",
                "parameters": [_path_int_param("id", "ID da avaliação")],
                "responses": {
                    "204": {"description": "Avaliação excluída com sucesso (sem corpo)"},
                    "400": _err_400_response("id", "Identificador inválido."),
                    "404": _err_404_response("Avaliação não encontrada."),
                    "409": _err_409_response("Não é possível excluir avaliação que já possui notas lançadas."),
                },
            },
        },
        "/api/teacher/grades/bulk": {
            "post": {
                "tags": ["Módulo Docente"],
                "summary": "Lançamento de Notas em Lote (Docente)",
                "description": "Grava e publica notas em lote para uma avaliação, validando o intervalo de 0.0 a 10.0.",
                "requestBody": _json_body(
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["grades"],
                        "properties": {
                            "assessment_id": {"type": "integer", "nullable": True, "minimum": 1, "example": 1},
                            "subject": {"type": "string", "nullable": True, "example": "Matemática"},
                            "bimester": {"type": "string", "nullable": True, "example": "PRIMEIRO"},
                            "academic_year": {"type": "integer", "default": 2026, "example": 2026},
                            "graded_by": {"type": "string", "example": "Prof. Carlos Mendes"},
                            "grades": {
                                "type": "array",
                                "minItems": 1,
                                "items": {
                                    "type": "object",
                                    "additionalProperties": False,
                                    "required": ["student_id", "score"],
                                    "properties": {
                                        "student_id": {"type": "integer", "minimum": 1, "example": 1},
                                        "score": {"type": "number", "minimum": 0.0, "maximum": 10.0, "example": 9.5},
                                    },
                                },
                            },
                        },
                    }
                ),
                "responses": {
                    "201": {"description": "Notas registradas com sucesso no banco SQLite"},
                    "400": _err_400_response("grades[0]", "O campo 'score' deve ser menor ou igual a 10.0."),
                    "404": _err_404_response("Avaliação não encontrada."),
                },
            }
        },
        "/api/teacher/grades/{grade_id}": {
            "delete": {
                "tags": ["Módulo Docente"],
                "summary": "Excluir Nota Lançada",
                "description": "Remove uma nota específica pelo ID retornando 204 sem corpo.",
                "parameters": [_path_int_param("grade_id", "ID da nota lançada")],
                "responses": {
                    "204": {"description": "Nota excluída com sucesso (sem corpo)"},
                    "400": _err_400_response("grade_id", "Identificador inválido."),
                    "404": _err_404_response("Nota não encontrada."),
                },
            }
        },
        "/api/teacher/classrooms/{classroom_id}/grades": {
            "get": {
                "tags": ["Módulo Docente"],
                "summary": "Consultar Notas Consolidadas da Turma (Sem N+1)",
                "description": "Retorna avaliações e notas de todos os alunos ativos da turma em uma única consulta.",
                "parameters": [
                    _path_int_param("classroom_id", "ID único da turma"),
                    {"name": "subject", "in": "query", "schema": {"type": "string", "default": "Matemática"}},
                    {"name": "year", "in": "query", "schema": {"type": "integer", "default": 2026}},
                ],
                "responses": {
                    "200": {"description": "Matriz de avaliações e notas da turma"},
                    "400": _err_400_response("classroom_id", "Identificador inválido."),
                    "404": _err_404_response("Turma não encontrada."),
                },
            }
        },
        "/api/teacher/attendance": {
            "get": {
                "tags": ["Módulo Docente"],
                "summary": "Consultar Chamada Diária Persistida (Docente)",
                "description": "Retorna os registros reais de chamada da turma/disciplina em uma data YYYY-MM-DD.",
                "parameters": [
                    {"name": "classroom_id", "in": "query", "required": True, "schema": {"type": "integer", "minimum": 1}},
                    {"name": "subject", "in": "query", "schema": {"type": "string", "default": "Matemática"}},
                    {"name": "date", "in": "query", "required": True, "schema": {"type": "string", "format": "date"}},
                ],
                "responses": {
                    "200": {"description": "Registros de frequência da data informada"},
                    "400": _err_400_response("date", "Informe date=YYYY-MM-DD."),
                    "404": _err_404_response("Turma não encontrada."),
                },
            }
        },
        "/api/teacher/attendance/monthly": {
            "get": {
                "tags": ["Módulo Docente"],
                "summary": "Consultar Chamada do Mês (Docente)",
                "description": "Todos os lançamentos de frequência da turma/disciplina no mês, inclusive em dias fora da grade configurada, em uma única requisição.",
                "parameters": [
                    {"name": "classroom_id", "in": "query", "required": True, "schema": {"type": "integer", "minimum": 1, "example": 1}},
                    {"name": "subject", "in": "query", "schema": {"type": "string", "default": "Matemática"}},
                    {"name": "month", "in": "query", "schema": {"type": "integer", "minimum": 1, "maximum": 12, "default": 3}},
                    {"name": "year", "in": "query", "schema": {"type": "integer", "default": 2026}},
                ],
                "responses": {
                    "200": {"description": "Lançamentos do mês (data, estudante, aulas, presenças, faltas e justificativa)"},
                    "400": _err_400_response("month", "Mês inválido."),
                    "404": _err_404_response("Turma não encontrada."),
                },
            }
        },
        "/api/teacher/attendance/consolidated": {
            "get": {
                "tags": ["Módulo Docente"],
                "summary": "Consultar Consolidado Mensal de Frequência (Docente)",
                "description": "Agrega aulas dadas, presenças, faltas não justificadas e faltas justificadas do SQLite.",
                "parameters": [
                    {"name": "classroom_id", "in": "query", "required": True, "schema": {"type": "integer", "minimum": 1}},
                    {"name": "subject", "in": "query", "schema": {"type": "string", "default": "Matemática"}},
                    {"name": "month", "in": "query", "schema": {"type": "integer", "minimum": 1, "maximum": 12, "default": 3}},
                    {"name": "year", "in": "query", "schema": {"type": "integer", "default": 2026}},
                ],
                "responses": {
                    "200": {"description": "Consolidado mensal por estudante"},
                    "400": _err_400_response("month", "Mês inválido."),
                    "404": _err_404_response("Turma não encontrada."),
                },
            }
        },
        "/api/teacher/schedules": {
            "get": {
                "tags": ["Módulo Docente"],
                "summary": "Consultar Grade Horária Semanal e Exceções",
                "description": "Retorna carga horária por dia da semana e exceções de calendário da turma/disciplina.",
                "parameters": [
                    {"name": "classroom_id", "in": "query", "required": True, "schema": {"type": "integer", "minimum": 1}},
                    {"name": "subject", "in": "query", "schema": {"type": "string", "default": "Matemática"}},
                ],
                "responses": {
                    "200": {"description": "Grade horária e exceções retornadas"},
                    "400": _err_400_response("classroom_id", "Identificador inválido."),
                    "404": _err_404_response("Turma não encontrada."),
                },
            },
            "put": {
                "tags": ["Módulo Docente"],
                "summary": "Salvar Grade Horária Semanal e Vigência",
                "description": "Persiste a grade semanal de aulas e vigência no SQLite.",
                "requestBody": _json_body(
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["classroom_id", "subject", "weekdays"],
                        "properties": {
                            "classroom_id": {"type": "integer", "minimum": 1},
                            "subject": {"type": "string", "minLength": 2},
                            "valid_from": {"type": "string", "nullable": True, "format": "date"},
                            "valid_until": {"type": "string", "nullable": True, "format": "date"},
                            "weekdays": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "additionalProperties": False,
                                    "required": ["weekday", "lessons_count"],
                                    "properties": {
                                        "weekday": {"type": "integer", "minimum": 0, "maximum": 6},
                                        "lessons_count": {"type": "integer", "minimum": 0, "maximum": 10},
                                    },
                                },
                            },
                        },
                    }
                ),
                "responses": {
                    "200": {"description": "Grade horária salva com sucesso"},
                    "400": _err_400_response("weekdays", "Grade inválida."),
                    "404": _err_404_response("Turma não encontrada."),
                },
            },
        },
        "/api/teacher/schedules/exceptions": {
            "post": {
                "tags": ["Módulo Docente"],
                "summary": "Registrar Exceção de Grade Horária (Feriado/Reposição)",
                "description": "Adiciona ou atualiza uma exceção pontual de aulas em uma data específica.",
                "requestBody": _json_body(
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["classroom_id", "subject", "exception_date", "lessons_count"],
                        "properties": {
                            "classroom_id": {"type": "integer", "minimum": 1},
                            "subject": {"type": "string", "minLength": 2, "example": "Matemática"},
                            "exception_date": {"type": "string", "format": "date"},
                            "lessons_count": {"type": "integer", "minimum": 0, "maximum": 10},
                            "reason": {"type": "string", "nullable": True},
                        },
                    }
                ),
                "responses": {
                    "201": {"description": "Exceção registrada com sucesso"},
                    "400": _err_400_response("exception_date", "Data inválida."),
                    "404": _err_404_response("Turma não encontrada."),
                },
            }
        },
        "/api/teacher/schedules/exceptions/{exception_id}": {
            "delete": {
                "tags": ["Módulo Docente"],
                "summary": "Remover Exceção de Grade Horária",
                "description": "Exclui uma exceção de grade horária pelo ID.",
                "parameters": [_path_int_param("exception_id", "ID único da exceção")],
                "responses": {
                    "204": {"description": "Exceção removida com sucesso"},
                    "400": _err_400_response("exception_id", "Identificador inválido."),
                    "404": _err_404_response("Exceção não encontrada."),
                },
            }
        },
        "/api/teacher/attendance/bulk": {
            "post": {
                "tags": ["Módulo Docente"],
                "summary": "Registro de Chamada Diária em Lote (Docente)",
                "description": "Registra presenças e faltas da turma para uma data no formato ISO-8601 (YYYY-MM-DD).",
                "requestBody": _json_body(
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["date", "subject", "records"],
                        "properties": {
                            "date": {"type": "string", "format": "date", "example": "2026-03-25"},
                            "subject": {"type": "string", "minLength": 1, "example": "Matemática"},
                            "classroom_id": {"type": "integer", "nullable": True, "minimum": 1, "example": 1},
                            "records": {
                                "type": "array",
                                "minItems": 1,
                                "items": {
                                    "type": "object",
                                    "additionalProperties": False,
                                    "required": ["student_id", "is_present"],
                                    "properties": {
                                        "student_id": {"type": "integer", "minimum": 1, "example": 1},
                                        "is_present": {"type": "boolean", "example": True},
                                        "justification": {"type": "string", "nullable": True, "example": "Atestado médico"},
                                    },
                                },
                            },
                        },
                    }
                ),
                "responses": {
                    "201": {"description": "Chamada gravada com sucesso"},
                    "400": _err_400_response("date", "Data inválida. Utilize o formato ISO-8601 (YYYY-MM-DD)."),
                },
            }
        },
        "/api/teacher/attendance/{attendance_id}": {
            "delete": {
                "tags": ["Módulo Docente"],
                "summary": "Excluir Registro de Frequência",
                "description": "Remove um registro de presença/falta pelo ID retornando 204 sem corpo.",
                "parameters": [_path_int_param("attendance_id", "ID do registro de frequência")],
                "responses": {
                    "204": {"description": "Registro de frequência excluído com sucesso (sem corpo)"},
                    "400": _err_400_response("attendance_id", "Identificador inválido."),
                    "404": _err_404_response("Registro de frequência não encontrado."),
                },
            }
        },
        "/api/teacher/announcements": {
            "get": {
                "tags": ["Módulo Docente"],
                "summary": "Listar Avisos e Comunicados da Turma",
                "description": "Retorna todos os comunicados gerados com status de leitura pelos responsáveis.",
                "parameters": [
                    {"name": "classroom_id", "in": "query", "required": False, "schema": {"type": "integer", "example": 1}},
                    {"name": "teacher_id", "in": "query", "required": False, "schema": {"type": "integer", "example": 1}},
                ],
                "responses": {
                    "200": {"description": "Lista de avisos gerenciados pelo docente"},
                    "400": _err_400_response("classroom_id", "O parâmetro 'classroom_id' deve ser um número inteiro."),
                },
            },
            "post": {
                "tags": ["Módulo Docente"],
                "summary": "Criar Novo Aviso / Comunicado",
                "description": "Cadastra um novo comunicado para toda a escola, turma ou estudante específico.",
                "requestBody": _json_body(
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["title", "content"],
                        "properties": {
                            "title": {"type": "string", "minLength": 3, "example": "Inscrições da OBMEP"},
                            "content": {"type": "string", "minLength": 1, "example": "Inscrições abertas para a olimpíada de matemática."},
                            "category": {"type": "string", "enum": ["GENERAL", "IMPORTANT", "URGENT", "EVENT"], "default": "GENERAL"},
                            "sender_role": {"type": "string", "enum": ["COORDENACAO", "DIRECAO", "SECRETARIA", "PROFESSOR"], "default": "PROFESSOR"},
                            "sender_name": {"type": "string", "example": "Prof. Carlos Mendes"},
                            "target_type": {"type": "string", "enum": ["ALL", "CLASSROOM", "STUDENT"], "default": "CLASSROOM"},
                            "classroom_id": {"type": "integer", "nullable": True, "minimum": 1, "example": 1},
                            "student_id": {"type": "integer", "nullable": True, "minimum": 1, "example": 1},
                            "subject": {"type": "string", "nullable": True, "example": "Matemática"},
                            "date_published": {"type": "string", "format": "date", "example": "2026-06-15"},
                            "tags": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "label": {"type": "string"},
                                        "color": {"type": "string"},
                                        "bg": {"type": "string"},
                                    },
                                },
                            },
                        },
                    }
                ),
                "responses": {
                    "201": {"description": "Aviso criado com sucesso"},
                    "400": _err_400_response("title", "O campo 'title' é obrigatório."),
                    "404": _err_404_response("Turma informada não encontrada."),
                },
            },
        },
        "/api/teacher/announcements/{id}": {
            "get": {
                "tags": ["Módulo Docente"],
                "summary": "Consultar Aviso por ID",
                "description": "Retorna os detalhes completos de um aviso ou comunicado pelo ID.",
                "parameters": [_path_int_param("id", "ID único do aviso")],
                "responses": {
                    "200": {"description": "Aviso encontrado"},
                    "400": _err_400_response("id", "Identificador inválido."),
                    "404": _err_404_response("Aviso não encontrado."),
                },
            },
            "put": {
                "tags": ["Módulo Docente"],
                "summary": "Editar Aviso / Comunicado Existente",
                "description": "Atualiza os dados de um aviso previamente publicado.",
                "parameters": [_path_int_param("id", "ID único do aviso")],
                "requestBody": _json_body(
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "title": {"type": "string", "minLength": 3, "example": "OBMEP 2026 — Prorrogado"},
                            "content": {"type": "string", "minLength": 1, "example": "Inscrições prorrogadas até sexta-feira."},
                            "category": {"type": "string", "enum": ["GENERAL", "IMPORTANT", "URGENT", "EVENT"]},
                            "sender_role": {"type": "string", "enum": ["COORDENACAO", "DIRECAO", "SECRETARIA", "PROFESSOR"]},
                            "sender_name": {"type": "string"},
                            "target_type": {"type": "string", "enum": ["ALL", "CLASSROOM", "STUDENT"]},
                            "classroom_id": {"type": "integer", "nullable": True, "minimum": 1},
                            "student_id": {"type": "integer", "nullable": True, "minimum": 1},
                            "subject": {"type": "string", "nullable": True},
                            "date_published": {"type": "string", "format": "date"},
                            "tags": {"type": "array", "items": {"type": "object"}},
                        },
                    }
                ),
                "responses": {
                    "200": {"description": "Aviso atualizado com sucesso"},
                    "400": _err_400_response("title", "O campo 'title' deve ter pelo menos 3 caractere(s)."),
                    "404": _err_404_response("Aviso não encontrado."),
                },
            },
            "delete": {
                "tags": ["Módulo Docente"],
                "summary": "Excluir Aviso / Comunicado",
                "description": "Remove um aviso existente do SQLite retornando 204 sem corpo.",
                "parameters": [_path_int_param("id", "ID único do aviso")],
                "responses": {
                    "204": {"description": "Aviso excluído com sucesso (sem corpo)"},
                    "400": _err_400_response("id", "Identificador inválido."),
                    "404": _err_404_response("Aviso não encontrado."),
                },
            },
        },
        "/api/secretaria/catalog": {
            "get": {
                "tags": ["Secretaria"],
                "summary": "Consultar Catálogo da Secretaria",
                "description": "Retorna enums e turmas disponíveis para preenchimento dos formulários da Secretaria.",
                "responses": {"200": {"description": "Catálogo retornado com sucesso"}},
            }
        },
        "/api/secretaria/students": {
            "get": {
                "tags": ["Secretaria"],
                "summary": "Listar Estudantes da Secretaria",
                "description": "Lista dossiês completos de estudantes com filtros por busca, turma, deficiência, acessibilidade e status.",
                "parameters": [
                    {"name": "q", "in": "query", "schema": {"type": "string"}},
                    {"name": "classroom_id", "in": "query", "schema": {"type": "integer", "minimum": 1}},
                    {"name": "disability_category", "in": "query", "schema": {"type": "string"}},
                    {"name": "accessibility_resource", "in": "query", "schema": {"type": "string"}},
                    {"name": "active", "in": "query", "schema": {"type": "boolean"}},
                    {"name": "page", "in": "query", "schema": {"type": "integer", "minimum": 1}, "description": "Página (com `limit`, a resposta vem como `{items, pagination}`)."},
                    {"name": "limit", "in": "query", "schema": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20}, "description": "Itens por página (máximo 100)."},
                ],
                "responses": {
                    "200": {"description": "Lista de dossiês de estudantes"},
                    "400": _err_400_response("classroom_id", "Parâmetro de consulta inválido."),
                },
            },
            "post": {
                "tags": ["Secretaria"],
                "summary": "Cadastrar Aluno na Secretaria (Matrícula Vitalícia Automática)",
                "description": "Cadastra ficha completa do aluno gerando automaticamente matrícula vitalícia ALU-AAAA-NNNNNN.",
                "requestBody": _json_body({"$ref": "#/components/schemas/SecretariaStudentInput"}),
                "responses": {
                    "201": {"description": "Aluno cadastrado com matrícula vitalícia gerada"},
                    "400": _err_400_response("cpf", "Dados inválidos ou regra condicional não atendida."),
                    "404": _err_404_response("Turma informada não encontrada."),
                    "409": _err_409_response("Já existe estudante cadastrado com este CPF."),
                },
            },
        },
        "/api/secretaria/students/{student_id}": {
            "get": {
                "tags": ["Secretaria"],
                "summary": "Consultar Dossiê Completo do Aluno",
                "description": "Retorna ficha cadastral, inclusão, acessibilidade, endereço, responsáveis, enturmação e laudos.",
                "parameters": [_path_int_param("student_id", "ID único do estudante")],
                "responses": {
                    "200": {"description": "Dossiê encontrado"},
                    "400": _err_400_response("student_id", "Identificador inválido."),
                    "404": _err_404_response("Estudante não encontrado."),
                },
            },
            "put": {
                "tags": ["Secretaria"],
                "summary": "Atualizar Dossiê do Aluno (Matrícula Imutável)",
                "description": "Atualiza dados completos preservando a matrícula vitalícia original do estudante.",
                "parameters": [_path_int_param("student_id", "ID único do estudante")],
                "requestBody": _json_body({"$ref": "#/components/schemas/SecretariaStudentInput"}),
                "responses": {
                    "200": {"description": "Dossiê atualizado com sucesso"},
                    "400": _err_400_response("address.cep", "CEP inválido."),
                    "404": _err_404_response("Estudante não encontrado."),
                    "409": _err_409_response("Já existe outro estudante cadastrado com este CPF."),
                },
            },
            "delete": {
                "tags": ["Secretaria"],
                "summary": "Excluir Cadastro de Estudante na Secretaria",
                "description": "Remove estudante caso não possua vínculos protegidos retornando 204 sem corpo.",
                "parameters": [_path_int_param("student_id", "ID único do estudante")],
                "responses": {
                    "204": {"description": "Estudante excluído com sucesso (sem corpo)"},
                    "400": _err_400_response("student_id", "Identificador inválido."),
                    "404": _err_404_response("Estudante não encontrado."),
                    "409": _err_409_response("Não é possível excluir estudante com histórico protegido."),
                },
            },
        },
        "/api/secretaria/students/{student_id}/enrollments": {
            "post": {
                "tags": ["Secretaria"],
                "summary": "Atualizar Série, Turma e Turno do Aluno",
                "description": "Realiza ou altera a enturmação do estudante preservando sua matrícula vitalícia.",
                "parameters": [_path_int_param("student_id", "ID único do estudante")],
                "requestBody": _json_body({"$ref": "#/components/schemas/SecretariaEnrollmentInput"}),
                "responses": {
                    "201": {"description": "Enturmação registrada (nova turma ou transferência no mesmo ano)"},
                    "400": _err_400_response("classroom_id", "Turma obrigatória."),
                    "404": _err_404_response("Estudante ou turma não encontrados."),
                    "409": _err_409_response("O estudante já está matriculado nesta turma neste ano."),
                },
            }
        },
        "/api/secretaria/students/{student_id}/medical-report": {
            "get": {
                "tags": ["Secretaria"],
                "summary": "Listar ou Baixar Laudos Médicos do Aluno",
                "description": "Lista metadados dos laudos do estudante ou retorna binário ao informar ?report_id=.",
                "parameters": [
                    _path_int_param("student_id", "ID único do estudante"),
                    {"name": "report_id", "in": "query", "schema": {"type": "integer", "minimum": 1}},
                ],
                "responses": {
                    "200": {"description": "Lista de laudos ou download binário"},
                    "400": _err_400_response("student_id", "Identificador inválido."),
                    "404": _err_404_response("Estudante ou laudo não encontrados."),
                },
            },
            "post": {
                "tags": ["Secretaria"],
                "summary": "Anexar Laudo ou Atestado Médico ao Aluno",
                "description": "Armazena laudo médico comprobatório (PDF, PNG ou JPEG até 5 MB) via Base64.",
                "parameters": [_path_int_param("student_id", "ID único do estudante")],
                "requestBody": _json_body({"$ref": "#/components/schemas/MedicalReportUpload"}),
                "responses": {
                    "201": {"description": "Laudo médico anexado com sucesso"},
                    "400": _err_400_response("mime_type", "Arquivo de laudo inválido."),
                    "404": _err_404_response("Estudante não encontrado."),
                    "413": _err_413_response(),
                },
            },
            "delete": {
                "tags": ["Secretaria"],
                "summary": "Remover Laudo Médico do Aluno",
                "description": "Exclui laudo por query ?report_id= (ou o mais recente quando omitido).",
                "parameters": [
                    _path_int_param("student_id", "ID único do estudante"),
                    {"name": "report_id", "in": "query", "schema": {"type": "integer", "minimum": 1}},
                ],
                "responses": {
                    "204": {"description": "Laudo removido com sucesso (sem corpo)"},
                    "400": _err_400_response("student_id", "Identificador inválido."),
                    "404": _err_404_response("Laudo médico não encontrado."),
                },
            },
        },
        "/api/secretaria/students/{student_id}/medical-report/{report_id}": {
            "delete": {
                "tags": ["Secretaria"],
                "summary": "Remover Laudo Específico do Aluno",
                "description": "Remove um laudo médico específico pelo seu identificador.",
                "parameters": [
                    _path_int_param("student_id", "ID único do estudante"),
                    _path_int_param("report_id", "ID único do laudo médico"),
                ],
                "responses": {
                    "204": {"description": "Laudo removido com sucesso (sem corpo)"},
                    "400": _err_400_response("report_id", "Identificador inválido."),
                    "404": _err_404_response("Laudo médico não encontrado."),
                },
            }
        },
        "/api/secretaria/students/{student_id}/medical-report/{report_id}/download": {
            "get": {
                "tags": ["Secretaria"],
                "summary": "Download Binário de Laudo Médico do Aluno",
                "description": "Retorna o arquivo original (PDF/PNG/JPEG) com headers Content-Type e Content-Disposition.",
                "parameters": [
                    _path_int_param("student_id", "ID único do estudante"),
                    _path_int_param("report_id", "ID único do laudo médico"),
                ],
                "responses": {
                    "200": {"description": "Arquivo binário do laudo"},
                    "400": _err_400_response("report_id", "Identificador inválido."),
                    "404": _err_404_response("Laudo médico não encontrado."),
                },
            }
        },
        "/api/rh/catalog": {
            "get": {
                "tags": ["Recursos Humanos"],
                "summary": "Consultar Catálogo Oficial de Recursos Humanos",
                "description": "Retorna cargos, setores, vínculos, contratos, deficiências, locomoção, acessibilidades e UFs.",
                "responses": {"200": {"description": "Catálogo de RH retornado com sucesso"}},
            }
        },
        "/api/rh/employees": {
            "get": {
                "tags": ["Recursos Humanos"],
                "summary": "Listar Professores e Funcionários (RH)",
                "description": "Lista funcionários com filtros por cargo, vínculo, contrato, AEE, Sala de Recursos e deficiência.",
                "parameters": [
                    {"name": "q", "in": "query", "schema": {"type": "string"}},
                    {"name": "role", "in": "query", "schema": {"type": "string"}},
                    {"name": "employment_link", "in": "query", "schema": {"type": "string"}},
                    {"name": "contract_type", "in": "query", "schema": {"type": "string"}},
                    {"name": "is_aee_teacher", "in": "query", "schema": {"type": "boolean"}},
                    {"name": "is_multifunctional_room_teacher", "in": "query", "schema": {"type": "boolean"}},
                    {"name": "disability_category", "in": "query", "schema": {"type": "string"}},
                    {"name": "active", "in": "query", "schema": {"type": "boolean"}},
                    {"name": "page", "in": "query", "schema": {"type": "integer", "minimum": 1}, "description": "Página (com `limit`, a resposta vem como `{items, pagination}`)."},
                    {"name": "limit", "in": "query", "schema": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20}, "description": "Itens por página (máximo 100)."},
                ],
                "responses": {
                    "200": {"description": "Lista de funcionários retornada"},
                    "400": _err_400_response("is_aee_teacher", "Parâmetro booleano inválido."),
                },
            },
            "post": {
                "tags": ["Recursos Humanos"],
                "summary": "Cadastrar Professor ou Funcionário no RH (Matrícula FUN-)",
                "description": "Cadastra servidor gerando matrícula diferenciada FUN-AAAA-NNNNNN e sincronizando docentes no sistema.",
                "requestBody": _json_body({"$ref": "#/components/schemas/EmployeeInput"}),
                "responses": {
                    "201": {"description": "Funcionário cadastrado com sucesso"},
                    "400": _err_400_response("sector", "Dados inválidos ou obrigatórios por cargo/contrato ausentes."),
                    "409": _err_409_response("Já existe funcionário cadastrado com este CPF."),
                },
            },
        },
        "/api/rh/employees/{employee_id}": {
            "get": {
                "tags": ["Recursos Humanos"],
                "summary": "Consultar Ficha Completa de Funcionário",
                "description": "Retorna ficha funcional, cargo, contrato, inclusão, acessibilidade, disciplinas/AEE e laudos.",
                "parameters": [_path_int_param("employee_id", "ID único do funcionário")],
                "responses": {
                    "200": {"description": "Funcionário encontrado"},
                    "400": _err_400_response("employee_id", "Identificador inválido."),
                    "404": _err_404_response("Funcionário não encontrado."),
                },
            },
            "put": {
                "tags": ["Recursos Humanos"],
                "summary": "Atualizar Ficha Funcional (Matrícula Imutável)",
                "description": "Atualiza dados do servidor preservando matrícula FUN- e ressincronizando disciplinas docentes.",
                "parameters": [_path_int_param("employee_id", "ID único do funcionário")],
                "requestBody": _json_body({"$ref": "#/components/schemas/EmployeeInput"}),
                "responses": {
                    "200": {"description": "Funcionário atualizado com sucesso"},
                    "400": _err_400_response("contract_company", "Empresa responsável obrigatória para terceirizados."),
                    "404": _err_404_response("Funcionário não encontrado."),
                    "409": _err_409_response("Já existe outro funcionário cadastrado com este CPF."),
                },
            },
            "delete": {
                "tags": ["Recursos Humanos"],
                "summary": "Excluir Funcionário do RH",
                "description": "Remove servidor caso não seja docente vinculado a turma ativa, retornando 204 sem corpo.",
                "parameters": [_path_int_param("employee_id", "ID único do funcionário")],
                "responses": {
                    "204": {"description": "Funcionário excluído com sucesso (sem corpo)"},
                    "400": _err_400_response("employee_id", "Identificador inválido."),
                    "404": _err_404_response("Funcionário não encontrado."),
                    "409": _err_409_response("Não é possível excluir docente vinculado a turma ativa."),
                },
            },
        },
        "/api/rh/employees/{employee_id}/medical-report": {
            "get": {
                "tags": ["Recursos Humanos"],
                "summary": "Listar ou Baixar Laudos Médicos do Funcionário",
                "description": "Lista metadados dos laudos do servidor ou retorna binário ao informar ?report_id=.",
                "parameters": [
                    _path_int_param("employee_id", "ID único do funcionário"),
                    {"name": "report_id", "in": "query", "schema": {"type": "integer", "minimum": 1}},
                ],
                "responses": {
                    "200": {"description": "Lista de laudos ou download binário"},
                    "400": _err_400_response("employee_id", "Identificador inválido."),
                    "404": _err_404_response("Funcionário ou laudo não encontrados."),
                },
            },
            "post": {
                "tags": ["Recursos Humanos"],
                "summary": "Anexar Laudo ou Atestado Médico ao Funcionário",
                "description": "Armazena laudo médico comprobatório (PDF, PNG ou JPEG até 5 MB) via Base64.",
                "parameters": [_path_int_param("employee_id", "ID único do funcionário")],
                "requestBody": _json_body({"$ref": "#/components/schemas/MedicalReportUpload"}),
                "responses": {
                    "201": {"description": "Laudo médico anexado com sucesso"},
                    "400": _err_400_response("mime_type", "Arquivo de laudo inválido."),
                    "404": _err_404_response("Funcionário não encontrado."),
                    "413": _err_413_response(),
                },
            },
            "delete": {
                "tags": ["Recursos Humanos"],
                "summary": "Remover Laudo Médico do Funcionário",
                "description": "Exclui laudo por query ?report_id= (ou o mais recente quando omitido).",
                "parameters": [
                    _path_int_param("employee_id", "ID único do funcionário"),
                    {"name": "report_id", "in": "query", "schema": {"type": "integer", "minimum": 1}},
                ],
                "responses": {
                    "204": {"description": "Laudo removido com sucesso (sem corpo)"},
                    "400": _err_400_response("employee_id", "Identificador inválido."),
                    "404": _err_404_response("Laudo médico não encontrado."),
                },
            },
        },
        "/api/rh/employees/{employee_id}/medical-report/{report_id}": {
            "delete": {
                "tags": ["Recursos Humanos"],
                "summary": "Remover Laudo Específico do Funcionário",
                "description": "Remove um laudo médico específico do servidor pelo seu ID.",
                "parameters": [
                    _path_int_param("employee_id", "ID único do funcionário"),
                    _path_int_param("report_id", "ID único do laudo médico"),
                ],
                "responses": {
                    "204": {"description": "Laudo removido com sucesso (sem corpo)"},
                    "400": _err_400_response("report_id", "Identificador inválido."),
                    "404": _err_404_response("Laudo médico não encontrado."),
                },
            }
        },
        "/api/rh/employees/{employee_id}/medical-report/{report_id}/download": {
            "get": {
                "tags": ["Recursos Humanos"],
                "summary": "Download Binário de Laudo Médico do Funcionário",
                "description": "Retorna o arquivo original (PDF/PNG/JPEG) do servidor.",
                "parameters": [
                    _path_int_param("employee_id", "ID único do funcionário"),
                    _path_int_param("report_id", "ID único do laudo médico"),
                ],
                "responses": {
                    "200": {"description": "Arquivo binário do laudo"},
                    "400": _err_400_response("report_id", "Identificador inválido."),
                    "404": _err_404_response("Laudo médico não encontrado."),
                },
            }
        },
        **build_aee_openapi_paths(
            _err_400_response,
            _err_404_response,
            _err_409_response,
            _path_int_param,
            _json_body,
        ),
    },
}


def _apply_authentication_docs(spec: Dict[str, Any]) -> None:
    """
    Documenta a autenticação a partir da mesma tabela de permissões usada pelo servidor
    (``auth_service.PERMISSION_RULES``), para que a documentação não divirja da implementação.
    """
    import re as _re
    from src.application.auth_service import get_allowed_roles, is_public_route

    spec["paths"]["/api/auth/me"] = {
        "get": {
            "tags": ["Autenticação"],
            "summary": "Usuário da Sessão Atual",
            "description": "Retorna o usuário identificado pelo token JWT enviado no cabeçalho Authorization.",
            "responses": {
                "200": {
                    "description": "Usuário autenticado",
                    "content": {
                        "application/json": {
                            "example": {
                                "user": {"id": 1, "name": "Maria Silva Oliveira", "email": "maria.silva@email.com", "role": "PARENT"},
                                "auth_mode": "enforced",
                                "expires_at": 1798148832,
                            }
                        }
                    },
                },
            },
        }
    }
    error_401 = {
        "description": "Token ausente, inválido ou expirado",
        "content": {"application/json": {"example": {
            "error": "Autenticação obrigatória. Envie o cabeçalho Authorization: Bearer <token>.",
            "mensagem": "Autenticação obrigatória para acessar este recurso.",
            "code": 401,
        }}},
    }
    error_403 = {
        "description": "Perfil sem permissão para a operação ou dado de estudante sem vínculo com o usuário",
        "content": {"application/json": {"example": {
            "error": "Você não tem permissão para acessar dados deste estudante.",
            "mensagem": "Você não tem permissão para acessar dados deste estudante.",
            "code": 403,
        }}},
    }
    for path, item in spec["paths"].items():
        concrete = _re.sub(r"\{[^}]+\}", "1", path)
        for method, operation in item.items():
            if method not in ("get", "post", "put", "delete") or not isinstance(operation, dict):
                continue
            if is_public_route(method.upper(), concrete):
                operation["security"] = []
                continue
            operation["security"] = [{"BearerAuth": []}]
            roles = get_allowed_roles(method.upper(), concrete) or []
            note = "**Perfis autorizados:** " + ", ".join(f"`{r}`" for r in roles) + "."
            description = operation.get("description", "")
            if "Perfis autorizados" not in description:
                operation["description"] = f"{description}\n\n{note}".strip()
            responses = operation.setdefault("responses", {})
            responses.setdefault("401", error_401)
            responses.setdefault("403", error_403)


_apply_authentication_docs(OPENAPI_SPEC)


def _apply_text_limits(spec: Dict[str, Any]) -> None:
    """BE-12: publica em `maxLength` os mesmos limites de texto aplicados pelo validador."""
    from src.presentation.validators import default_max_length

    def visit(node: Any) -> None:
        if isinstance(node, dict):
            props = node.get("properties")
            if isinstance(props, dict):
                for prop_name, prop in props.items():
                    if (
                        isinstance(prop, dict)
                        and prop.get("type") == "string"
                        and "enum" not in prop
                        and "maxLength" not in prop
                        and prop.get("format") not in ("date", "date-time", "time", "binary", "byte")
                    ):
                        prop["maxLength"] = default_max_length(prop_name)
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for item in node:
                visit(item)

    visit(spec.get("components", {}))
    visit(spec.get("paths", {}))


_apply_text_limits(OPENAPI_SPEC)


# ─── BE-06 / DOC-01: contrato utilizável direto no Swagger UI ─────────────────────────────────

def _future_weekday_iso(days_ahead: int = 14) -> str:
    """Data futura em dia útil, calculada quando a especificação é carregada."""
    from datetime import date, timedelta

    day = date.today() + timedelta(days=days_ahead)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day.isoformat()


# Exemplos dos PUT parciais: só os campos que mudam (os demais são mantidos pela API)
_PUT_EXAMPLES: Dict[str, Dict[str, Any]] = {
    "/api/students/{student_id}": {"phone": "(88) 97777-0001"},
    "/api/parents/{parent_id}": {"phone": "(88) 97777-0002"},
    "/api/classrooms/{classroom_id}": {"teacher_id": 1},
    "/api/teacher/assessments/{id}": {"title": "Prova bimestral revisada"},
    "/api/teacher/announcements/{id}": {"title": "Reunião de pais remarcada para quinta-feira"},
    "/api/secretaria/students/{student_id}": {"phone": "(88) 97777-0003"},
    "/api/rh/employees/{employee_id}": {"phone": "(88) 97777-0004"},
    "/api/aee/professionals/schedules/{schedule_id}": {"notes": "Atendimento também por chamada de vídeo."},
    "/api/aee/support-types/{type_id}": {"description": "Atividades com leitura ampliada e leitor de tela."},
    "/api/aee/students/{student_id}": {"weekly_frequency": 3},
    "/api/aee/student-schedules/{item_id}": {"room": "Sala de Recursos 2"},
    "/api/aee/slots/{slot_id}": {"notes": "Trazer o último boletim."},
    "/api/aee/appointments/{appointment_id}": {"status": "CONFIRMADO", "team_response": "Confirmado. Até lá!"},
    "/api/aee/documents/{doc_id}": {"accessibility_status": "EM_ADAPTACAO"},
    "/api/aee/sessions/{session_id}": {"evolution_notes": "Leu o enunciado sem apoio pela primeira vez."},
    "/api/aee/pei/{pei_id}": {"monitoring_notes": "Revisão bimestral realizada com a família."},
    "/api/aee/pei-annual-reports/{report_id}": {"persistent_challenges": "Leitura de textos longos sem pausa."},
    "/api/aee/inclusive-practices/{practice_id}": {"observations": "Participou da atividade em dupla."},
    "/api/aee/students/{student_id}/disability-profile": {"has_learning_need": True, "learning_needs": ["TDAH"]},
    "/api/aee/final-strategy-reports/{report_id}": {"recommendations_next_year": "Manter material ampliado."},
}

_PARTIAL_PUT_NOTE = (
    "Atualização parcial (PUT): envie só os campos que deseja alterar; os demais mantêm o valor atual. "
    "Campos obrigatórios no cadastro não aceitam `null` nem texto vazio. Registro inexistente: `404`."
)

# Valores de exemplo que funcionam numa instalação nova sem editar (não colidem com a carga inicial)
_SCHEMA_EXAMPLE_OVERRIDES: Dict[str, Dict[str, Any]] = {
    "AEEStudentEnrollmentCreateInput": {"student_id": 2},
    "AEEAvailabilitySlotInput": {"slot_date": _future_weekday_iso(14)},
    "AEEMessageInput": {"appointment_id": None},
    "PEIPlanInput": {
        "academic_year": 2027,
        "case_study_anamnesis": "Estudante com baixa visão; participa bem oralmente e precisa de rotina estruturada.",
        "student_strengths": "Raciocínio lógico-matemático e interesse por tecnologia.",
        "barriers_identified": "Textos impressos em fonte pequena e enunciados longos sem mediação.",
        "aee_plan_strategies": "Material ampliado (18 pt), alto contraste e roteiros visuais.",
        "short_term_goals": "Ler com autonomia enunciados curtos em material ampliado.",
    },
    "PEIAnnualReportInput": {
        "initial_cognitive_synthesis": "Compreensão adequada com apoio visual; leitura lenta de textos longos.",
        "pei_objectives_summary": "Autonomia na leitura de enunciados e uso do leitor de tela.",
        "aee_actions_and_resources": "Atendimento semanal na Sala de Recursos com material ampliado e NVDA.",
        "academic_progress": "Passou a resolver problemas de Matemática sem apoio individual.",
    },
    "InclusivePracticeInput": {"adapted_methodology": "Enunciados em fonte ampliada e leitura em dupla."},
    "FinalStrategyReportInput": {
        "strategies_summary": "Material ampliado, leitura em dupla e tempo adicional nas avaliações.",
        "curricular_flexibilizations_applied": "Redução do número de questões com os mesmos objetivos.",
        "evaluation_adaptations_applied": "Prova em fonte 18 pt com leitura do enunciado.",
        "results_achieved": "Média do bimestre passou de 5,8 para 7,4.",
    },
}

# Corpos completos de POST quando os exemplos por campo não bastam
_POST_EXAMPLES: Dict[str, Dict[str, Any]] = {
    "/api/aee/appointments": {
        "requester_role": "PARENT",
        "requester_name": "Maria Silva Oliveira",
        "student_id": 1,
        "slot_id": 1,
        "requested_service": "REUNIAO",
        "justification": "Conversar sobre a adaptação das provas de Matemática.",
    },
}


def _camel(text: str) -> str:
    return "".join(piece[:1].upper() + piece[1:] for piece in re.split(r"[^0-9A-Za-z]+", text) if piece)


def _apply_contract_docs(spec: Dict[str, Any]) -> None:
    schemas = spec.setdefault("components", {}).setdefault("schemas", {})

    # 1. operationId estável em todas as operações (ex.: putSecretariaStudentsByStudentId)
    used: set = set()
    for path, item in spec.get("paths", {}).items():
        for method, op in item.items():
            if method not in ("get", "post", "put", "delete") or not isinstance(op, dict):
                continue
            words = []
            for seg in path.split("/"):
                if not seg or seg == "api":
                    continue
                words.append("By" + _camel(seg[1:-1]) if seg.startswith("{") else _camel(seg))
            op_id = method + ("".join(words) or "Root")
            while op_id in used:
                op_id += "Alt"
            used.add(op_id)
            op.setdefault("operationId", op_id)

    # 2. exemplos que funcionam sem edição
    for name, overrides in _SCHEMA_EXAMPLE_OVERRIDES.items():
        for prop, value in overrides.items():
            if name in schemas and prop in schemas[name].get("properties", {}):
                schemas[name]["properties"][prop]["example"] = value

    def visit(node: Any) -> None:
        if isinstance(node, dict):
            for prop, sub in (node.get("properties") or {}).items():
                if (
                    isinstance(sub, dict)
                    and sub.get("type") == "integer"
                    and (prop == "id" or prop.endswith("_id"))
                    and "example" not in sub
                ):
                    sub["example"] = 1
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(schemas)
    visit(spec.get("paths", {}))

    # 3. PUT parcial: esquema sem `required`, explicação e exemplo curto
    for path, item in spec.get("paths", {}).items():
        op = item.get("put")
        # PUT sem ID no caminho (ex.: /api/teacher/schedules) grava o recurso inteiro: não é parcial
        if not isinstance(op, dict) or "requestBody" not in op or "{" not in path:
            continue
        content = op["requestBody"].setdefault("content", {}).setdefault("application/json", {})
        schema = content.get("schema", {})
        if "$ref" in schema:
            base_name = schema["$ref"].rsplit("/", 1)[-1]
            update_name = base_name if base_name.endswith("UpdateInput") else f"{base_name.replace('Input', '')}UpdateInput"
            if update_name not in schemas:
                copy = json.loads(json.dumps(schemas[base_name]))
                copy.pop("required", None)
                schemas[update_name] = copy
            schemas[update_name].pop("required", None)
            schemas[update_name]["description"] = _PARTIAL_PUT_NOTE
            content["schema"] = {"$ref": f"#/components/schemas/{update_name}"}
        else:
            schema.pop("required", None)
            schema["description"] = _PARTIAL_PUT_NOTE
        if path in _PUT_EXAMPLES:
            content["example"] = _PUT_EXAMPLES[path]
        if _PARTIAL_PUT_NOTE not in op.get("description", ""):
            op["description"] = f"{op.get('description', '')}\n\n{_PARTIAL_PUT_NOTE}".strip()

    # Operações cujo exemplo precisa de um estudante novo (na carga inicial os três já estão
    # vinculados à responsável e enturmados): o ID de exemplo é o do primeiro estudante criado
    for path in ("/api/parents/{parent_id}/students/{student_id}", "/api/secretaria/students/{student_id}/enrollments"):
        op = spec["paths"][path]["post"]
        for prm in op.get("parameters", []):
            if isinstance(prm, dict) and prm.get("name") == "student_id":
                prm = dict(prm)
                prm["example"] = 4
                op["parameters"] = [prm if p.get("name") == "student_id" else p for p in op["parameters"]]
                break
        note = (
            "Na carga inicial os três estudantes já estão vinculados e enturmados (a operação responde `409`). "
            "Para testar, use o `student_id` devolvido por `POST /api/students` (4 numa instalação nova)."
        )
        if note not in op.get("description", ""):
            op["description"] = (op.get("description", "") + "\n\n" + note).strip()

    for path, example in _POST_EXAMPLES.items():
        spec["paths"][path]["post"]["requestBody"]["content"]["application/json"]["example"] = example

    # 3b. POST sem exemplo próprio: exemplo completo e explícito (o mesmo que o Swagger UI monta),
    # sem campos opcionais que ficariam com valor genérico ("string", 0)
    def resolve(schema: Any) -> Dict[str, Any]:
        while isinstance(schema, dict) and "$ref" in schema:
            schema = schemas.get(schema["$ref"].rsplit("/", 1)[-1], {})
        return schema if isinstance(schema, dict) else {}

    placeholder = object()

    def build(schema: Any, required: bool = True) -> Any:
        schema = resolve(schema)
        if "example" in schema:
            return schema["example"]
        if "default" in schema:
            return schema["default"]
        if "enum" in schema:
            return schema["enum"][0]
        if schema.get("type") == "object" or "properties" in schema:
            needed = set(schema.get("required", []))
            result = {}
            for key, sub in schema.get("properties", {}).items():
                value = build(sub, key in needed)
                if value is not placeholder:
                    result[key] = value
            return result
        if schema.get("type") == "array":
            item = build(schema.get("items", {}), required)
            if item is placeholder:
                return [] if required else placeholder
            return [item]
        if schema.get("format") == "date":
            return _future_weekday_iso(14)
        return placeholder if not required else {"integer": 1, "number": 1, "boolean": False}.get(schema.get("type"), "texto")

    for path, item in spec.get("paths", {}).items():
        op = item.get("post")
        if not isinstance(op, dict) or "requestBody" not in op:
            continue
        content = op["requestBody"].get("content", {}).get("application/json", {})
        if "example" not in content and content.get("schema"):
            example = build(content["schema"])
            if isinstance(example, dict) and example:
                content["example"] = example

    # 4. corpos de POST sem campo obrigatório: explicado na descrição
    for path, item in spec.get("paths", {}).items():
        op = item.get("post")
        if not isinstance(op, dict) or "requestBody" not in op:
            continue
        schema = op["requestBody"].get("content", {}).get("application/json", {}).get("schema", {})
        target = schemas.get(schema["$ref"].rsplit("/", 1)[-1], {}) if "$ref" in schema else schema
        if not target.get("required"):
            target.setdefault("description", "Nenhum campo é obrigatório nesta operação.")


_apply_contract_docs(OPENAPI_SPEC)


def _err_415_response() -> Dict[str, Any]:
    return {
        "description": "Tipo de mídia não suportado: o corpo deve ser enviado como `application/json`",
        "content": {
            "application/json": {
                "example": {
                    "error": "Content-Type 'text/plain' não suportado. Utilize 'application/json'.",
                    "mensagem": "Tipo de mídia não suportado. Envie o cabeçalho 'Content-Type: application/json'.",
                    "code": 415,
                },
            }
        },
    }


def _apply_status_completeness(spec: Dict[str, Any]) -> None:
    """Reauditoria final: documenta os status que a API devolve e a OpenAPI omitia.

    Achados cruzando todas as respostas das baterias de teste com as respostas declaradas
    (``re_status_documentados.py``): a Swagger UI mostrava esses códigos como "Undocumented".
    """
    for item in spec.get("paths", {}).values():
        for method in ("post", "put"):
            op = item.get(method)
            if isinstance(op, dict) and "requestBody" in op:
                op["responses"].setdefault("413", _err_413_response())
                op["responses"].setdefault("415", _err_415_response())
    especificos = {
        ("/api/students", "post", "409"): _err_409_response("Já existe um estudante com este e-mail."),
        ("/api/parents", "post", "409"): _err_409_response("Já existe um responsável com este CPF."),
        ("/api/classrooms", "post", "409"): _err_409_response("Já existe uma turma cadastrada com este ano, identificador e turno."),
        ("/api/aee/pei", "post", "409"): _err_409_response("Já existe PEI cadastrado para este estudante neste ano letivo."),
        ("/api/aee/support-types", "post", "409"): _err_409_response("Já existe um tipo de suporte/atividade com este nome."),
        ("/api/teacher/classes", "get", "404"): _err_404_response("Professor não encontrado."),
        ("/api/aee/sessions", "get", "400"): _err_400_response("month", "Mês inválido."),
        ("/api/aee/messages", "post", "404"): _err_404_response("Estudante não encontrado."),
    }
    for (path, method, status), response in especificos.items():
        op = spec["paths"].get(path, {}).get(method)
        if isinstance(op, dict):
            op["responses"].setdefault(status, response)
    # Qualquer rota recusa um parâmetro de consulta que não aceita (BE-33): 400 em toda operação
    parametro_desconhecido = {
        "description": "Parâmetro de consulta não aceito nesta rota (a mensagem lista os aceitos)",
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ValidationError400"},
                "example": {
                    "error": "Parâmetro de consulta não reconhecido: search. Parâmetros aceitos nesta rota: q.",
                    "mensagem": "Parâmetro de consulta não reconhecido: search. Parâmetros aceitos nesta rota: q.",
                    "errors": {"search": "Parâmetro não aceito nesta rota."},
                    "code": 400,
                },
            }
        },
    }
    for item in spec.get("paths", {}).values():
        for method in ("get", "post", "put", "delete"):
            op = item.get(method)
            if isinstance(op, dict):
                op["responses"].setdefault("400", parametro_desconhecido)
    # Saúde: 503 quando o banco ou o armazenamento de arquivos falham
    health = spec["paths"].get("/api/health", {}).get("get")
    if isinstance(health, dict):
        health["responses"].setdefault("503", {
            "description": "Banco de dados ou armazenamento de arquivos indisponível",
            "content": {"application/json": {"example": {
                "status": "degraded", "checks": {"database": "error", "storage": "ok"}}}},
        })


_apply_status_completeness(OPENAPI_SPEC)


def get_swagger_html(spec_url: str = "/openapi.json") -> str:
    """Gera o HTML interativo com o Swagger UI embedado (versão pinada e sem scripts ociosos)."""
    swagger_version = "5.36.0"
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Swagger UI — TrAcEs API RESTful</title>
  <link rel="stylesheet" type="text/css" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@{swagger_version}/swagger-ui.css">
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>🎓</text></svg>">
  <style>
    body {{
      margin: 0;
      padding: 0;
      background: #fafafa;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }}
    .custom-header {{
      background: linear-gradient(135deg, #1B4F8A 0%, #0F3B6C 100%);
      color: white;
      padding: 24px;
      text-align: center;
      border-bottom: 3px solid #FEF08A;
    }}
    .custom-header h1 {{
      margin: 0 0 8px 0;
      font-size: 1.8rem;
    }}
    .custom-header p {{
      margin: 0;
      opacity: 0.92;
      font-size: 0.95rem;
    }}
    .badge {{
      display: inline-block;
      background: #FEF08A;
      color: #1A2332;
      font-weight: bold;
      padding: 2px 8px;
      border-radius: 12px;
      font-size: 0.75rem;
      margin-left: 8px;
      text-transform: uppercase;
    }}
    .offline-fallback {{
      max-width: 720px;
      margin: 32px auto;
      padding: 20px 24px;
      background: #ffffff;
      border: 1px solid #d1d5db;
      border-left: 4px solid #1B4F8A;
      border-radius: 8px;
      color: #1A2332;
    }}
    /* FE-05: embutido no TrAcEs, a página do sistema já tem o título */
    .embedded .custom-header {{ display: none; }}
    .embedded body {{ margin: 0; }}
  </style>
</head>
<body>
  <script>
    if (window.self !== window.top) {{
      document.documentElement.classList.add("embedded");
      // informa a altura do conteúdo para a página que embute (sem rolagem dentro de rolagem)
      var avisarAltura = function () {{
        window.parent.postMessage({{ type: "traces-swagger-height", height: document.documentElement.scrollHeight }}, "*");
      }};
      window.addEventListener("load", function () {{
        if (window.ResizeObserver) new ResizeObserver(avisarAltura).observe(document.body);
        avisarAltura();
      }});
    }}
  </script>
  <header class="custom-header">
    <h1>TrAcEs — Documentação Interativa da API <span class="badge">Swagger UI / OpenAPI 3.0.3</span></h1>
    <p>Trilha de Acompanhamento Estudantil · Clean Architecture + Python 3.12 + SQLite 3 + React 18</p>
  </header>

  <div id="swagger-ui"></div>

  <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@{swagger_version}/swagger-ui-bundle.js" crossorigin></script>
  <script>
    window.onload = function() {{
      if (typeof SwaggerUIBundle === "undefined") {{
        document.getElementById("swagger-ui").innerHTML =
          '<main class="offline-fallback">' +
          '<h2>Swagger UI indisponível offline</h2>' +
          '<p>Não foi possível carregar os scripts do Swagger UI via CDN. ' +
          'A especificação OpenAPI 3.0.3 completa continua disponível localmente em ' +
          '<a href="{spec_url}"><code>{spec_url}</code></a>.</p></main>';
        return;
      }}
      window.ui = SwaggerUIBundle({{
        url: "{spec_url}",
        dom_id: '#swagger-ui',
        deepLinking: true,
        presets: [
          SwaggerUIBundle.presets.apis
        ],
        layout: "BaseLayout",
        defaultModelsExpandDepth: 1,
        defaultModelExpandDepth: 3,
        docExpansion: "none",
        persistAuthorization: true,
        filter: true,
        showExtensions: true,
        showCommonExtensions: true,
        supportedSubmitMethods: ["get", "post", "put", "delete", "head", "options"],
        onComplete: function() {{
          // Garante hierarquia semântica com único título principal h1 na página
          var innerH1s = document.querySelectorAll("#swagger-ui h1");
          innerH1s.forEach(function(h1) {{
            var h2 = document.createElement("h2");
            h2.className = h1.className;
            h2.innerHTML = h1.innerHTML;
            h1.parentNode.replaceChild(h2, h1);
          }});
          // Atribui id/name ao campo de filtro do Swagger para evitar alertas de acessibilidade
          var filterInput = document.querySelector(".operation-filter-input");
          if (filterInput) {{
            filterInput.id = "swagger-operation-filter";
            filterInput.name = "swagger_operation_filter";
            filterInput.setAttribute("aria-label", "Filtrar endpoints da API por tag ou caminho");
          }}
        }}
      }});
    }};
  </script>
</body>
</html>
"""


def build_static_swagger_html() -> str:
    """Gera o HTML estático do Swagger UI com a especificação JSON embutida para uso offline."""
    import json

    spec_json = json.dumps(OPENAPI_SPEC, ensure_ascii=False, indent=2)
    html = get_swagger_html("/openapi.json")
    return html.replace(
        'url: "/openapi.json",',
        f"spec: {spec_json},",
    )
