"""
Servidor HTTP REST nativo do sistema TrAcEs.
Roteador desacoplado com suporte total a CORS, verbos GET/POST/PUT/DELETE e payloads JSON padronizados.
"""
import gzip
import logging
import os
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse

# Garantir path raiz e encoding UTF-8 no Windows
if sys.platform == "win32":
    if sys.stdout.encoding != "utf-8":
        reconfig = getattr(sys.stdout, "reconfigure", None)
        if reconfig:
            reconfig(encoding="utf-8")

backend_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.application.auth_service import (
    demo_accounts_enabled,
    get_allowed_roles,
    get_auth_mode,
    using_default_jwt_secret,
    verify_jwt_token,
)
from src.presentation.access_control import AEE_ACTOR_ROLE, AccessControl, forbidden
from src.presentation.aee_controller import AEEController
from src.presentation.controllers import (
    AppContext,
    AuthController,
    ClassroomController,
    HRController,
    ParentController,
    SecretaryController,
    StudentController,
    TeacherController,
)
from src.application.aee_documents import get_school_name
from src.presentation.openapi_spec import OPENAPI_SPEC, get_swagger_html
from src.presentation.seed_data import ensure_database_initialized
from src.presentation.serializers import from_json, to_json
from src.presentation.validators import not_found_response, validation_error_response


MAX_REQUEST_BODY_BYTES = 8 * 1024 * 1024  # 8 MB (suporta anexo 5 MB Base64 + JSON)
DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
)
ALLOWED_DOC_MIME_TYPES = {
    ".md": "text/markdown; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
}
ALLOWED_HTTP_METHODS = "GET, POST, PUT, DELETE, HEAD, OPTIONS"


def _build_query_param_index(spec: dict) -> list:
    """
    BE-33: parâmetros de consulta aceitos por rota, lidos da própria OpenAPI (fonte única).
    Cada item: (regex do caminho, método, conjunto de nomes aceitos).
    """
    index = []
    for template, item in spec.get("paths", {}).items():
        segments = ["[^/]+" if seg.startswith("{") else re.escape(seg) for seg in template.split("/")]
        regex = re.compile("^" + "/".join(segments) + "/?$")
        shared = {p["name"] for p in item.get("parameters", []) if isinstance(p, dict) and p.get("in") == "query"}
        for method, op in item.items():
            if method in ("get", "post", "put", "delete") and isinstance(op, dict):
                names = shared | {
                    p["name"] for p in op.get("parameters", []) if isinstance(p, dict) and p.get("in") == "query"
                }
                index.append((regex, method.upper(), frozenset(names)))
    return index


_QUERY_PARAM_INDEX = _build_query_param_index(OPENAPI_SPEC)


def unknown_query_params_error(method: str, path: str, params: dict) -> Optional[dict]:
    """Responde 400 quando a consulta traz um parâmetro que a rota não aceita (antes era ignorado)."""
    if not params:
        return None
    for regex, op_method, allowed in _QUERY_PARAM_INDEX:
        if op_method == method and regex.match(path):
            unknown = sorted(set(params) - allowed)
            if not unknown:
                return None
            aceitos = ", ".join(sorted(allowed)) if allowed else "nenhum"
            message = (
                f"Parâmetro de consulta não reconhecido: {', '.join(unknown)}. "
                f"Parâmetros aceitos nesta rota: {aceitos}."
            )
            return {
                "error": message,
                "mensagem": message,
                "errors": {name: "Parâmetro não aceito nesta rota." for name in unknown},
                "code": 400,
            }
    return None


def _resolve_schema(spec: dict, schema: Any) -> dict:
    """Resolve `$ref` locais (#/components/schemas/...) de um esquema da OpenAPI."""
    seen = 0
    while isinstance(schema, dict) and "$ref" in schema and seen < 10:
        name = schema["$ref"].rsplit("/", 1)[-1]
        schema = spec.get("components", {}).get("schemas", {}).get(name, {})
        seen += 1
    return schema if isinstance(schema, dict) else {}


def _project_to_schema(spec: dict, value: Any, schema: dict) -> Any:
    """Recorta um valor de saída da API para o formato de entrada descrito pelo esquema."""
    schema = _resolve_schema(spec, schema)
    if isinstance(value, dict) and isinstance(schema.get("properties"), dict):
        projected = {}
        for key, sub_schema in schema["properties"].items():
            if key in value and value[key] is not None:
                projected[key] = _project_to_schema(spec, value[key], sub_schema)
        return projected
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        return [_project_to_schema(spec, item, schema["items"]) for item in value]
    return value


# BE-14 / BE-31 / BE-05 (decisão D3): rotas de PUT parcial. "merge" = os campos não enviados
# mantêm o valor atual; "exists" = a rota já é parcial e só ganha o 404 antes da validação.
_PARTIAL_PUT_ROUTES = (
    ("/api/students/{student_id}", "merge"),
    ("/api/parents/{parent_id}", "merge"),
    ("/api/classrooms/{classroom_id}", "merge"),
    ("/api/secretaria/students/{student_id}", "merge"),
    ("/api/rh/employees/{employee_id}", "merge"),
    ("/api/aee/professionals/schedules/{schedule_id}", "merge"),
    ("/api/aee/support-types/{type_id}", "merge"),
    ("/api/aee/student-schedules/{item_id}", "merge"),
    ("/api/aee/slots/{slot_id}", "merge"),
    ("/api/aee/documents/{doc_id}", "merge"),
    ("/api/aee/sessions/{session_id}", "merge"),
    ("/api/aee/pei/{pei_id}", "merge"),
    ("/api/aee/pei-annual-reports/{report_id}", "merge"),
    ("/api/aee/inclusive-practices/{practice_id}", "merge"),
    ("/api/aee/final-strategy-reports/{report_id}", "merge"),
    ("/api/aee/appointments/{appointment_id}", "exists"),
)


def _put_body_schema(spec: dict, template: str) -> dict:
    content = spec.get("paths", {}).get(template, {}).get("put", {}).get("requestBody", {}).get("content", {})
    return _resolve_schema(spec, content.get("application/json", {}).get("schema", {}))


class _FlushingStreamHandler(logging.StreamHandler):
    """StreamHandler com flush imediato para observabilidade em tempo real."""

    def emit(self, record):
        super().emit(record)
        self.flush()


def _configure_api_logger() -> logging.Logger:
    api_logger = logging.getLogger("traces.api")
    if not api_logger.handlers:
        handler = _FlushingStreamHandler(sys.stdout)
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] [API TrAcEs] %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        handler.setFormatter(formatter)
        api_logger.addHandler(handler)
        api_logger.setLevel(logging.INFO)
        api_logger.propagate = False
    return api_logger


API_LOGGER = _configure_api_logger()


class TracesAPIHandler(BaseHTTPRequestHandler):
    """Handler HTTP para requisições da API REST."""

    # Oculta versão interna do Python / BaseHTTP no cabeçalho Server
    server_version = "TrAcEs-API/1.0"
    sys_version = ""

    def version_string(self) -> str:
        """Cabeçalho `Server` sem o espaço final que o BaseHTTP acrescenta."""
        return self.server_version

    # Contexto compartilhado da aplicação
    ctx: Optional[AppContext] = None
    auth_ctrl: Optional[AuthController] = None
    student_ctrl: Optional[StudentController] = None
    parent_ctrl: Optional[ParentController] = None
    classroom_ctrl: Optional[ClassroomController] = None
    teacher_ctrl: Optional[TeacherController] = None
    secretary_ctrl: Optional[SecretaryController] = None
    rh_ctrl: Optional[HRController] = None
    aee_ctrl: Optional[AEEController] = None
    access: Optional[AccessControl] = None

    def handle_one_request(self):
        """Registra início da requisição para cálculo de latência nos logs."""
        self._req_start = time.perf_counter()
        self._last_status_code = None
        self.current_user = None
        self._list_filter = None
        super().handle_one_request()

    @classmethod
    def setup_context(cls, db_path: Optional[str] = None):
        cls.ctx = AppContext(db_path)
        cls.access = AccessControl(cls.ctx)
        cls.auth_ctrl = AuthController(cls.ctx)
        cls.student_ctrl = StudentController(cls.ctx)
        cls.parent_ctrl = ParentController(cls.ctx)
        cls.classroom_ctrl = ClassroomController(cls.ctx)
        cls.teacher_ctrl = TeacherController(cls.ctx)
        cls.secretary_ctrl = SecretaryController(cls.ctx)
        cls.rh_ctrl = HRController(cls.ctx)
        cls.aee_ctrl = AEEController(cls.ctx)

    @staticmethod
    def _allowed_cors_origins() -> Tuple[str, ...]:
        raw = os.getenv("TRACES_CORS_ORIGINS", "").strip()
        if not raw:
            return DEFAULT_CORS_ORIGINS
        if raw == "*":
            return ("*",)
        return tuple(o.strip() for o in raw.split(",") if o.strip())

    def _set_security_and_cors_headers(self, content_type: Optional[str] = None):
        """Aplica Security Headers defensivos e CORS com allowlist configurável."""
        allowed = self._allowed_cors_origins()
        req_origin = (self.headers.get("Origin") or "").strip() if self.headers else ""
        if "*" in allowed:
            self.send_header("Access-Control-Allow-Origin", "*")
        elif req_origin and req_origin in allowed:
            self.send_header("Access-Control-Allow-Origin", req_origin)
            self.send_header("Vary", "Origin")

        self.send_header("Access-Control-Allow-Methods", ALLOWED_HTTP_METHODS)
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Requested-With")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "no-referrer")
        if content_type is not None:
            self.send_header("Content-Type", content_type)

    def _set_cors_headers(self):
        self._set_security_and_cors_headers("application/json; charset=utf-8")

    def _authorize_request(self, method: str, path: str) -> Optional[dict]:
        """BE-03: Middleware de autenticação JWT (HS256) e autorização RBAC."""
        allowed_roles = get_allowed_roles(method, path)
        if allowed_roles is None:
            return None

        auth_header = (self.headers.get("Authorization") or "").strip() if self.headers else ""
        if auth_header:
            if not auth_header.lower().startswith("bearer "):
                return {
                    "error": "Cabeçalho Authorization inválido. Utilize 'Bearer <token>'.",
                    "mensagem": "Cabeçalho Authorization inválido. Utilize 'Bearer <token>'.",
                    "code": 401,
                }
            token = auth_header[7:].strip()
            payload, err = verify_jwt_token(token)
            if err or not payload:
                return {
                    "error": err or "Token JWT inválido ou expirado.",
                    "mensagem": err or "Token JWT inválido ou expirado.",
                    "code": 401,
                }
            if payload.get("role") not in allowed_roles:
                return {
                    "error": f"Perfil '{payload.get('role')}' não autorizado para {method} {path}.",
                    "mensagem": "Você não tem permissão para acessar este recurso.",
                    "code": 403,
                }
            self.current_user = payload
            return None

        if get_auth_mode() == "enforced":
            return {
                "error": "Autenticação obrigatória. Envie o cabeçalho Authorization: Bearer <token>.",
                "mensagem": (
                    "Autenticação obrigatória para acessar este recurso. Obtenha o token em POST /api/auth/login"
                    + (" (conta de demonstração: dev@traces.edu.br / traces123)" if demo_accounts_enabled() else "")
                    + " e, no Swagger UI, clique em Authorize."
                ),
                "code": 401,
            }

        self.current_user = None
        return None

    _AEE_RECORD_TABLES = {
        "appointments": ("aee_appointments", "appointment_id"),
        "messages": ("aee_messages", "message_id"),
        "documents": ("aee_shared_documents", "doc_id"),
        "pei": ("aee_pei_plans", "pei_id"),
        "pei-annual-reports": ("aee_pei_annual_reports", "report_id"),
    }

    def _find_aee_record(self, kind: str, record_id: Optional[int]) -> Optional[dict]:
        """Busca um registro do AEE pelo ID apenas para verificar vínculo e autoria."""
        table = self._AEE_RECORD_TABLES.get(kind)
        if not table or record_id is None:
            return None
        conn = self.ctx.db.get_connection()
        try:
            row = conn.execute(f"SELECT * FROM {table[0]} WHERE {table[1]} = ?", (record_id,)).fetchone()
        finally:
            conn.close()
        return dict(row) if row else None

    def _authorize_scope(self, method: str, parts: list, params: dict) -> Optional[dict]:
        """
        Autorização por vínculo, após a autorização por perfil (BE-02, BE-10, BE-18, BE-25).
        Responsável acessa apenas os dependentes; estudante, apenas a si mesmo. Em listas, o
        filtro é aplicado na resposta (``_list_filter``). Registros inexistentes seguem para o
        roteador, que responde 404.
        """
        user = getattr(self, "current_user", None)
        if not user:
            return None
        acc = self.access
        role = user.get("role")

        def _int(value: Any) -> Optional[int]:
            try:
                return int(value)
            except (TypeError, ValueError):
                return None

        def _check_student(student_id: Optional[int]) -> Optional[dict]:
            return None if acc.can_access_student(user, student_id) else forbidden()

        if method == "GET" and "medical-report" in parts and parts[-1] == "download":
            API_LOGGER.info(
                "Download de laudo: /%s por perfil %s (id %s)", "/".join(parts), role, user.get("sub")
            )

        # BE-25: mensagem só pode ser excluída por quem a enviou (equipe AEE e DEV sem restrição)
        if method == "DELETE" and len(parts) == 4 and parts[:3] == ["api", "aee", "messages"]:
            if role in ("AEE", "DEV"):
                return None
            message = self._find_aee_record("messages", _int(parts[3]))
            if message is None:
                return None
            own = acc.owns_aee_record(user, message, "sender") or (
                message.get("sender_id") is None
                and message.get("sender_role") == AEE_ACTOR_ROLE.get(role)
                and acc.is_family(user)
                and acc.can_access_student(user, message.get("student_id"))
            )
            return None if own else forbidden("Somente quem enviou a mensagem pode excluí-la.")

        if not acc.is_family(user):
            return None

        q_student = _int((params.get("student_id") or [None])[0])

        if method == "GET":
            if parts == ["api", "students"]:
                self._list_filter = acc.list_filter(user, student_keys=("student_id", "id"))
                return None
            if len(parts) in (3, 4) and parts[:2] == ["api", "students"]:
                return _check_student(_int(parts[2]))
            if parts == ["api", "parents"]:
                self._list_filter = acc.parent_list_filter(user)
                return None
            if len(parts) == 3 and parts[:2] == ["api", "parents"]:
                return None if _int(parts[2]) in acc.parent_scope(user) else forbidden(
                    "Você não tem permissão para acessar dados deste responsável."
                )
            if parts == ["api", "parent", "announcements"] and q_student is not None:
                return _check_student(q_student)
            if len(parts) >= 4 and parts[:3] in (["api", "aee", "students"], ["api", "secretaria", "students"]):
                return _check_student(_int(parts[3]))
            aee_lists = ("students", "appointments", "messages", "documents", "student-schedules", "pei", "pei-annual-reports")
            if len(parts) == 3 and parts[:2] == ["api", "aee"] and parts[2] in aee_lists:
                if q_student is not None:
                    err = _check_student(q_student)
                    if err:
                        return err
                owner_prefix = {"appointments": "requester", "messages": "sender", "documents": "sender"}.get(parts[2])
                keys = ("student_id", "id") if parts[2] == "students" else ("student_id",)
                self._list_filter = acc.list_filter(user, student_keys=keys, owner_prefix=owner_prefix)
                return None
            if len(parts) >= 4 and parts[:2] == ["api", "aee"] and parts[2] in ("pei", "pei-annual-reports", "documents", "appointments"):
                record = self._find_aee_record(parts[2], _int(parts[3]))
                if record is None:
                    return None
                prefix = {"documents": "sender", "appointments": "requester"}.get(parts[2])
                if prefix and acc.owns_aee_record(user, record, prefix):
                    return None
                return _check_student(record.get("student_id"))
            return None

        if method == "POST" and len(parts) == 5 and parts[:3] == ["api", "aee", "messages"] and parts[4] == "read":
            message = self._find_aee_record("messages", _int(parts[3]))
            if message is None or acc.owns_aee_record(user, message, "sender"):
                return None
            return _check_student(message.get("student_id"))

        return None

    def _apply_aee_actor(self, kind: str, body: dict) -> Optional[dict]:
        """
        Criação de agendamento, mensagem ou documento no AEE: o autor vem do token, não do corpo
        (impede que um responsável se identifique como equipe AEE), e a família só registra
        itens dos próprios estudantes.
        """
        user = getattr(self, "current_user", None)
        if not user or not isinstance(body, dict):
            return None
        actor = AEE_ACTOR_ROLE.get(user.get("role"))
        if actor is None:
            return None
        prefix = "requester" if kind == "appointments" else "sender"
        body[f"{prefix}_role"] = actor
        body[f"{prefix}_id"] = self.access.subject_id(user)
        if self.access.is_family(user):
            student_id = body.get("student_id")
            if user.get("role") == "STUDENT" and student_id is None:
                body["student_id"] = self.access.subject_id(user)
            elif student_id is not None and not self.access.can_access_student(user, student_id):
                return forbidden()
        return None

    def _check_appointment_update(self, appointment_id: int, body: dict) -> Optional[dict]:
        """BE-24: quem solicitou (família ou docente) só pode cancelar a própria solicitação."""
        user = getattr(self, "current_user", None)
        if not user or user.get("role") in ("AEE", "DEV"):
            return None
        record = self._find_aee_record("appointments", appointment_id)
        if record is None:
            return None
        acc = self.access
        is_owner = acc.owns_aee_record(user, record, "requester") or (
            acc.is_family(user) and acc.can_access_student(user, record.get("student_id"))
        )
        if not is_owner:
            return forbidden("Você só pode alterar as suas próprias solicitações de agendamento.")
        changes = {k: v for k, v in (body or {}).items() if v is not None}
        if set(changes) != {"status"} or changes.get("status") != "CANCELADO":
            return forbidden(
                "Somente a equipe do AEE pode confirmar, concluir ou responder agendamentos. "
                "Você pode apenas cancelar a sua solicitação."
            )
        return None

    def _send_internal_error(self, context_msg: str):
        """Registra stack trace completo no log e devolve erro 500 sanitizado."""
        API_LOGGER.exception("%s (%s %s)", context_msg, getattr(self, "command", "?"), getattr(self, "path", "?"))
        return self._send_json(
            {
                "error": "Erro interno no servidor.",
                "mensagem": "Erro interno no servidor. Consulte os logs da aplicação para mais detalhes.",
                "code": 500,
            },
            500,
        )

    def _send_method_not_allowed(self):
        """Responde 405 Method Not Allowed em JSON padronizado com header Allow."""
        method = getattr(self, "command", "UNKNOWN")
        body = to_json({
            "error": f"Método HTTP '{method}' não é permitido neste endpoint.",
            "mensagem": f"Método HTTP '{method}' não é permitido. Utilize um dos métodos suportados: {ALLOWED_HTTP_METHODS}.",
            "code": 405,
        }).encode("utf-8")
        self.send_response(405)
        self._set_security_and_cors_headers("application/json; charset=utf-8")
        self.send_header("Allow", ALLOWED_HTTP_METHODS)
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_PATCH(self):
        """Rejeita PATCH com 405 JSON padronizado."""
        self._send_method_not_allowed()

    def do_TRACE(self):
        """Rejeita TRACE com 405 JSON padronizado."""
        self._send_method_not_allowed()

    def do_CONNECT(self):
        """Rejeita CONNECT com 405 JSON padronizado."""
        self._send_method_not_allowed()

    def do_OPTIONS(self):
        """Trata requisições preflight do CORS (204 sem Content-Type)."""
        self.send_response(204)
        self._set_security_and_cors_headers(content_type=None)
        self.end_headers()

    def _send_json(self, data: Any, status_code: int = 200, *, allow_gzip: bool = False):
        list_filter = getattr(self, "_list_filter", None)
        if list_filter is not None and status_code == 200 and isinstance(data, list):
            data = list_filter(data)
        body = to_json(data).encode("utf-8")
        use_gzip = (
            allow_gzip
            and self.headers is not None
            and "gzip" in (self.headers.get("Accept-Encoding") or "").lower()
        )
        if use_gzip:
            body = gzip.compress(body)
        self.send_response(status_code)
        self._set_security_and_cors_headers("application/json; charset=utf-8")
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_no_content(self):
        """Envia resposta HTTP 204 No Content rigorosamente sem corpo e sem Content-Type."""
        self.send_response(204)
        self._set_security_and_cors_headers(content_type=None)
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.end_headers()

    def _send_html(self, html_content: str, status_code: int = 200):
        body = html_content.encode("utf-8")
        self.send_response(status_code)
        self._set_security_and_cors_headers("text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_binary(self, content: bytes, mime_type: str, file_name: str):
        """Envia conteúdo binário para download de laudos e atestados."""
        self.send_response(200)
        self._set_security_and_cors_headers(mime_type)
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Content-Disposition", f'attachment; filename="{file_name}"')
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _check_health_status(self) -> Tuple[dict, int]:
        """Verifica saúde real do SQLite (SELECT 1) e diretório de uploads."""
        db_ok = False
        storage_ok = False
        try:
            conn = self.ctx.db.get_connection()
            try:
                row = conn.execute("SELECT 1 AS ok").fetchone()
                db_ok = bool(row and row["ok"] == 1)
            finally:
                conn.close()
        except Exception:
            API_LOGGER.exception("Falha na verificação de saúde do SQLite")
            db_ok = False

        try:
            uploads_dir = Path(self.ctx.medical_storage.base_dir)
            uploads_dir.mkdir(parents=True, exist_ok=True)
            storage_ok = uploads_dir.is_dir() and os.access(uploads_dir, os.R_OK | os.W_OK)
        except Exception:
            API_LOGGER.exception("Falha na verificação de saúde do armazenamento")
            storage_ok = False

        healthy = db_ok and storage_ok
        payload = {
            "status": "ok" if healthy else "degraded",
            "system": "TrAcEs — Trilha de Acompanhamento Estudantil API",
            "version": "1.0.0",
            "auth_mode": get_auth_mode(),
            "demo_accounts": demo_accounts_enabled(),
            "school_name": get_school_name(),  # IA-03: rodapé institucional
            "checks": {
                "database": "ok" if db_ok else "error",
                "storage": "ok" if storage_ok else "error",
            },
            "docs_url": "/docs",
            "apidocs_url": "/apidocs/",
            "openapi_url": "/openapi.json",
        }
        return payload, (200 if healthy else 503)

    def do_HEAD(self):
        """Trata requisições HTTP HEAD (monitores de saúde, Docker e proxies)."""
        parsed_url = urlparse(self.path)
        path = parsed_url.path
        try:
            if path == "/":
                body = to_json({
                    "status": "ok",
                    "mensagem": "API TrAcEs em funcionamento",
                    "system": "TrAcEs — Trilha de Acompanhamento Estudantil API",
                    "version": "1.0.0",
                    "docs_url": "/docs",
                    "apidocs_url": "/apidocs/",
                    "openapi_url": "/openapi.json",
                    "apispec_url": "/apispec_1.json",
                }).encode("utf-8")
                self.send_response(200)
                self._set_security_and_cors_headers("application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return

            if path in ["/api/health", "/api"]:
                payload, code = self._check_health_status()
                body = to_json(payload).encode("utf-8")
                self.send_response(code)
                self._set_security_and_cors_headers("application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return

            if path in ["/openapi.json", "/api/openapi.json", "/apispec_1.json"]:
                body = to_json(OPENAPI_SPEC).encode("utf-8")
                self.send_response(200)
                self._set_security_and_cors_headers("application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return

            if path in [
                "/docs", "/swagger", "/docs/", "/swagger/",
                "/apidocs", "/apidocs/",
                "/api/docs", "/api/swagger", "/api/docs/", "/api/swagger/",
            ]:
                body = get_swagger_html("/openapi.json").encode("utf-8")
                self.send_response(200)
                self._set_security_and_cors_headers("text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return

            self.send_response(404)
            self._set_security_and_cors_headers("application/json; charset=utf-8")
            self.send_header("Content-Length", "0")
            self.end_headers()
        except Exception:
            API_LOGGER.exception("Erro interno em HEAD %s", path)
            self.send_response(500)
            self._set_security_and_cors_headers("application/json; charset=utf-8")
            self.send_header("Content-Length", "0")
            self.end_headers()

    def _existing_for_put(self, template: str, item_id: int) -> Tuple[Optional[dict], Optional[dict]]:
        """Registro atual no formato de saída da API, ou o 404 do próprio recurso."""
        getters = {
            "/api/students/{student_id}": self.student_ctrl.get_student,
            "/api/parents/{parent_id}": self.parent_ctrl.get_parent,
            "/api/classrooms/{classroom_id}": self.classroom_ctrl.get_classroom,
            "/api/secretaria/students/{student_id}": self.secretary_ctrl.get_student,
            "/api/rh/employees/{employee_id}": self.rh_ctrl.get_employee,
            "/api/aee/professionals/schedules/{schedule_id}": self.aee_ctrl.get_professional_schedule,
            "/api/aee/support-types/{type_id}": self.aee_ctrl.get_support_type,
            "/api/aee/student-schedules/{item_id}": self.aee_ctrl.get_student_schedule,
            "/api/aee/slots/{slot_id}": self.aee_ctrl.get_slot,
            "/api/aee/documents/{doc_id}": self.ctx.aee_repo.find_shared_document,
            "/api/aee/sessions/{session_id}": self.aee_ctrl.get_session,
            "/api/aee/pei/{pei_id}": self.aee_ctrl.get_pei_plan,
            "/api/aee/pei-annual-reports/{report_id}": self.aee_ctrl.get_annual_report,
            "/api/aee/inclusive-practices/{practice_id}": self.aee_ctrl.get_inclusive_practice,
            "/api/aee/final-strategy-reports/{report_id}": self.aee_ctrl.get_final_strategy_report,
            "/api/aee/appointments/{appointment_id}": self.aee_ctrl.get_appointment,
        }
        found = getters[template](item_id)
        if isinstance(found, dict) and found.get("code") == 404:
            return None, found
        if not isinstance(found, dict):
            return None, not_found_response("Registro não encontrado para atualização.")
        return found, None

    def _prepare_partial_put(self, path: str, body: Any) -> Tuple[Any, Optional[dict]]:
        """
        BE-05: 404 para registro inexistente antes de validar o corpo.
        BE-14 / BE-31 (D3): PUT parcial em toda a API — os campos enviados são validados junto com os
        valores atuais dos demais (campos obrigatórios continuam sem aceitar `null` ou vazio).
        """
        for template, mode in _PARTIAL_PUT_ROUTES:
            segments = ["[^/]+" if seg.startswith("{") else re.escape(seg) for seg in template.split("/")]
            if not re.match("^" + "/".join(segments) + "/?$", path):
                continue
            raw_id = path.rstrip("/").rsplit("/", 1)[-1]
            if not raw_id.isdigit() or int(raw_id) < 1:
                return body, None  # o roteamento responde o 400 de identificador inválido
            existing, missing = self._existing_for_put(template, int(raw_id))
            if missing is not None:
                return body, missing
            if mode == "exists" or not isinstance(body, dict):
                return body, None
            if template == "/api/secretaria/students/{student_id}":
                enrollment = existing.get("current_enrollment") or {}
                existing = {
                    **existing,
                    "classroom_id": enrollment.get("classroom_id"),
                    "academic_year": enrollment.get("academic_year"),
                }
            base = _project_to_schema(OPENAPI_SPEC, existing, _put_body_schema(OPENAPI_SPEC, template))
            return {**base, **body}, None
        return body, None

    MAX_DISCARD_BYTES = 64 * 1024 * 1024

    def parse_request(self):
        # Cada requisição começa com o corpo ainda não lido (ver send_response)
        self._body_consumed = False
        self._close_after_discard = False
        return super().parse_request()

    def send_response(self, code, message=None):
        """Antes de responder, esvazia o corpo que ninguém leu.

        Reauditoria final (resíduo do BE-04): uma recusa antecipada — 401 sem token, 403, 404 —
        respondia sem ler o corpo; com um corpo grande o cliente recebia "conexão anulada" em vez
        do JSON. Agora qualquer resposta lê e descarta o corpo pendente e encerra a conexão.
        """
        if not getattr(self, "_body_consumed", True):
            try:
                headers = getattr(self, "headers", None)
                pending = int(headers.get("Content-Length") or 0) if headers is not None else 0
            except ValueError:
                pending = 0
            if pending > 0:
                self._discard_body(pending)
            else:
                self._body_consumed = True
        super().send_response(code, message)
        if getattr(self, "_close_after_discard", False):
            self._close_after_discard = False
            self.send_header("Connection", "close")

    def _discard_body(self, content_length: int) -> None:
        """Lê e descarta o corpo recusado e encerra a conexão depois da resposta."""
        self._body_consumed = True
        self._close_after_discard = True
        self.close_connection = True
        remaining = min(content_length, self.MAX_DISCARD_BYTES)
        previous_timeout = self.connection.gettimeout()
        # Cliente que anuncia o tamanho mas não envia os bytes não pode prender o servidor
        self.connection.settimeout(2.0)
        try:
            while remaining > 0:
                chunk = self.rfile.read1(min(65536, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
        except OSError:
            pass
        finally:
            try:
                self.connection.settimeout(previous_timeout)
            except OSError:
                pass

    def _parse_body(self) -> tuple:
        """Lê e valida o corpo JSON da requisição, retornando (dados, erro)."""
        raw_len = self.headers.get("Content-Length", "0")
        try:
            content_length = int(raw_len)
        except ValueError:
            return None, validation_error_response(
                "Cabeçalho Content-Length inválido.",
                {"_body": "Content-Length inválido."},
            )

        if content_length < 0:
            return None, validation_error_response(
                "Cabeçalho Content-Length não pode ser negativo.",
                {"_body": "Content-Length deve ser um inteiro maior ou igual a zero."},
            )

        if content_length == 0:
            return {}, None
        if content_length > MAX_REQUEST_BODY_BYTES:
            # BE-04: esvazia o corpo antes de responder, para o cliente receber o JSON 413 em vez de
            # "conexão reiniciada" (o navegador mostraria "falha de rede")
            self._discard_body(content_length)
            return None, {
                "error": "Corpo da requisição excede o limite máximo de 8 MB.",
                "mensagem": "Corpo da requisição excede o limite máximo de 8 MB.",
                "code": 413,
            }

        raw_ct = (self.headers.get("Content-Type") or "").strip().lower()
        media_type = raw_ct.split(";", 1)[0].strip() if raw_ct else ""
        if media_type and media_type != "application/json":
            self._discard_body(content_length)
            return None, {
                "error": f"Content-Type '{media_type}' não suportado. Utilize 'application/json'.",
                "mensagem": "Tipo de mídia não suportado. Envie o cabeçalho 'Content-Type: application/json'.",
                "code": 415,
            }

        self._body_consumed = True
        raw_body = self.rfile.read(content_length).decode("utf-8", errors="replace")
        if not raw_body.strip():
            return {}, None

        try:
            parsed = from_json(raw_body)
        except Exception:
            return None, validation_error_response(
                "JSON malformado no corpo da requisição.",
                {"_body": "Envie um JSON sintaticamente válido."},
            )

        if not isinstance(parsed, dict):
            return None, validation_error_response(
                "O corpo da requisição deve ser um objeto JSON.",
                {"_body": "O payload raiz deve ser um objeto JSON ({...})."},
            )

        return parsed, None

    @staticmethod
    def _parse_int_id(raw_value: str, field_name: str = "id") -> Tuple[Optional[int], Optional[dict]]:
        try:
            val = int(raw_value)
            if val <= 0:
                raise ValueError
            return val, None
        except ValueError:
            return None, validation_error_response(
                f"Parâmetro '{field_name}' inválido na URL.",
                {field_name: f"O identificador '{field_name}' deve ser um número inteiro positivo."},
            )

    @staticmethod
    def _parse_query_int(params: dict, key: str, default: int) -> Tuple[Optional[int], Optional[dict]]:
        raw = params.get(key, [None])[0]
        if raw is None or raw == "":
            return default, None
        try:
            return int(raw), None
        except ValueError:
            return None, validation_error_response(
                f"Parâmetro de consulta '{key}' inválido.",
                {key: f"O parâmetro '{key}' deve ser um número inteiro."},
            )

    def _dispatch_result(self, res: Optional[dict], success_code: int = 200):
        if res is None:
            return self._send_no_content()
        if isinstance(res, dict) and "error" in res:
            return self._send_json(res, res.get("code", 400))
        return self._send_json(res, success_code)

    @staticmethod
    def _parse_bool_query(params: dict, key: str) -> Tuple[Optional[bool], Optional[dict]]:
        raw = params.get(key, [None])[0]
        if raw is None or raw == "":
            return None, None
        norm = raw.strip().lower()
        if norm in ("true", "1", "sim"):
            return True, None
        if norm in ("false", "0", "nao", "não"):
            return False, None
        return None, validation_error_response(
            f"Parâmetro de consulta '{key}' inválido.",
            {key: f"O parâmetro '{key}' deve ser booleano (true/false ou 1/0)."},
        )

    def _handle_medical_report_get(self, ctrl: Any, owner_id: int, params: dict, report_id: Optional[int] = None):
        """Despacha listagem ou download binário de laudos médicos."""
        if report_id is not None:
            content, meta, dl_err = ctrl.download_medical_report(owner_id, report_id)
            if dl_err:
                return self._dispatch_result(dl_err, 200)
            return self._send_binary(content, meta["mime_type"], meta["file_name"])

        raw_rid = params.get("report_id", [None])[0]
        if raw_rid is not None:
            rid, rerr = self._parse_query_int(params, "report_id", 1)
            if rerr:
                return self._send_json(rerr, 400)
            content, meta, dl_err = ctrl.download_medical_report(owner_id, rid)
            if dl_err:
                return self._dispatch_result(dl_err, 200)
            return self._send_binary(content, meta["mime_type"], meta["file_name"])

        return self._dispatch_result(ctrl.list_medical_reports(owner_id), 200)

    def _handle_medical_report_delete(self, ctrl: Any, owner_id: int, params: dict, report_id: Optional[int] = None):
        """Despacha remoção de laudo médico por path ID ou query param."""
        target_rid = report_id
        if target_rid is None and params.get("report_id", [None])[0] is not None:
            target_rid, rerr = self._parse_query_int(params, "report_id", 1)
            if rerr:
                return self._send_json(rerr, 400)
        return self._dispatch_result(ctrl.delete_medical_report(owner_id, target_rid), 204)

    def _optional_int_query(self, params: dict, key: str) -> Tuple[Optional[int], Optional[dict]]:
        if params.get(key, [None])[0] is None or params.get(key, [""])[0] == "":
            return None, None
        return self._parse_query_int(params, key, 1)

    def _parse_session_filters(self, params: dict) -> Tuple[Optional[dict], Optional[dict]]:
        filters: dict = {}
        for key in (
            "student_id",
            "classroom_id",
            "academic_year",
            "month",
            "bimester",
            "semester",
            "support_type_id",
            "professional_id",
        ):
            val, err = self._optional_int_query(params, key)
            if err:
                return None, err
            if val is not None:
                filters[key] = val
        # BE-34: Validar faixas válidas para filtros temporais
        if "month" in filters and not (1 <= filters["month"] <= 12):
            return None, validation_error_response("Mês inválido.", {"month": "Informe 'month' entre 1 e 12."})
        if "bimester" in filters and not (1 <= filters["bimester"] <= 4):
            return None, validation_error_response("Bimestre inválido.", {"bimester": "Informe 'bimester' entre 1 e 4."})
        if "semester" in filters and not (1 <= filters["semester"] <= 2):
            return None, validation_error_response("Semestre inválido.", {"semester": "Informe 'semester' entre 1 e 2."})
        present_val, berr = self._parse_bool_query(params, "present")
        if berr:
            return None, berr
        if present_val is not None:
            filters["present"] = present_val
        for skey in ("series_year", "disability_category"):
            if params.get(skey, [""])[0]:
                filters[skey] = params[skey][0]
        return filters, None

    def _send_export_result(self, export_tuple: tuple):
        content, mime, fname, err = export_tuple
        if err:
            return self._dispatch_result(err, 200)
        return self._send_binary(content, mime, fname)

    def _handle_aee_get(self, parts: list, params: dict, path: str):
        if parts == ["api", "aee", "catalog"]:
            return self._send_json(self.aee_ctrl.get_catalog())

        if parts == ["api", "aee", "professionals"]:
            return self._send_json(self.aee_ctrl.list_professionals())

        if parts == ["api", "aee", "professionals", "schedules"]:
            eid, err = self._optional_int_query(params, "employee_id")
            if err:
                return self._send_json(err, 400)
            return self._send_json(self.aee_ctrl.list_professional_schedules(eid))

        if len(parts) == 5 and parts[:4] == ["api", "aee", "professionals", "schedules"]:
            sid, err = self._parse_int_id(parts[4], "schedule_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.get_professional_schedule(sid), 200)

        if parts == ["api", "aee", "support-types"]:
            active_only, berr = self._parse_bool_query(params, "active_only")
            if berr:
                return self._send_json(berr, 400)
            return self._send_json(self.aee_ctrl.list_support_types(bool(active_only)))

        if len(parts) == 4 and parts[:3] == ["api", "aee", "support-types"]:
            tid, err = self._parse_int_id(parts[3], "type_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.get_support_type(tid), 200)

        if parts == ["api", "aee", "students"]:
            filters = {}
            for k in ("q", "status", "disability_category"):
                if params.get(k, [""])[0]:
                    filters[k] = params[k][0]
            return self._send_json(self.aee_ctrl.list_students(filters))

        if len(parts) == 4 and parts[:3] == ["api", "aee", "students"]:
            sid, err = self._parse_int_id(parts[3], "student_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.get_student(sid), 200)

        if len(parts) == 5 and parts[:3] == ["api", "aee", "students"] and parts[4] == "medical-report":
            sid, err = self._parse_int_id(parts[3], "student_id")
            if err:
                return self._send_json(err, 400)
            return self._handle_medical_report_get(self.aee_ctrl, sid, params)

        if (
            len(parts) == 7
            and parts[:3] == ["api", "aee", "students"]
            and parts[4] == "medical-report"
            and parts[6] == "download"
        ):
            sid, serr = self._parse_int_id(parts[3], "student_id")
            if serr:
                return self._send_json(serr, 400)
            rid, rerr = self._parse_int_id(parts[5], "report_id")
            if rerr:
                return self._send_json(rerr, 400)
            return self._handle_medical_report_get(self.aee_ctrl, sid, params, rid)

        if parts == ["api", "aee", "student-schedules"]:
            sid, serr = self._optional_int_query(params, "student_id")
            if serr:
                return self._send_json(serr, 400)
            eid, eerr = self._optional_int_query(params, "employee_id")
            if eerr:
                return self._send_json(eerr, 400)
            return self._send_json(self.aee_ctrl.list_student_schedules(sid, eid))

        if len(parts) == 4 and parts[:3] == ["api", "aee", "student-schedules"]:
            iid, err = self._parse_int_id(parts[3], "item_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.get_student_schedule(iid), 200)

        if parts == ["api", "aee", "slots"]:
            avail, berr = self._parse_bool_query(params, "available_only")
            if berr:
                return self._send_json(berr, 400)
            stype = params.get("service_type", [None])[0] or None
            return self._send_json(self.aee_ctrl.list_slots(bool(avail), stype))

        if len(parts) == 4 and parts[:3] == ["api", "aee", "slots"]:
            slot_id, err = self._parse_int_id(parts[3], "slot_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.get_slot(slot_id), 200)

        if parts == ["api", "aee", "appointments"]:
            sid, serr = self._optional_int_query(params, "student_id")
            if serr:
                return self._send_json(serr, 400)
            filters = {
                "student_id": sid,
                "requester_role": params.get("requester_role", [None])[0] or None,
                "status": params.get("status", [None])[0] or None,
            }
            return self._send_json(self.aee_ctrl.list_appointments(filters))

        if len(parts) == 4 and parts[:3] == ["api", "aee", "appointments"]:
            aid, err = self._parse_int_id(parts[3], "appointment_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.get_appointment(aid), 200)

        if parts == ["api", "aee", "messages"]:
            sid, serr = self._optional_int_query(params, "student_id")
            if serr:
                return self._send_json(serr, 400)
            role = params.get("role", [None])[0] or None
            return self._send_json(self.aee_ctrl.list_messages(sid, role))

        if parts == ["api", "aee", "documents"]:
            sid, serr = self._optional_int_query(params, "student_id")
            if serr:
                return self._send_json(serr, 400)
            srole = params.get("sender_role", [None])[0] or None
            return self._send_json(self.aee_ctrl.list_documents(sid, srole))

        if len(parts) == 5 and parts[:3] == ["api", "aee", "documents"] and parts[4] == "download":
            did, err = self._parse_int_id(parts[3], "doc_id")
            if err:
                return self._send_json(err, 400)
            content, meta, dl_err = self.aee_ctrl.download_document(did)
            if dl_err:
                return self._dispatch_result(dl_err, 200)
            return self._send_binary(content, meta["mime_type"], meta["file_name"])

        if parts == ["api", "aee", "sessions"]:
            filters, ferr = self._parse_session_filters(params)
            if ferr:
                return self._send_json(ferr, 400)
            return self._send_json(self.aee_ctrl.list_sessions(filters))

        if len(parts) == 4 and parts[:3] == ["api", "aee", "sessions"]:
            sid, err = self._parse_int_id(parts[3], "session_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.get_session(sid), 200)

        if parts == ["api", "aee", "reports", "attendances"]:
            filters, ferr = self._parse_session_filters(params)
            if ferr:
                return self._send_json(ferr, 400)
            return self._send_json(self.aee_ctrl.get_attendance_report(filters))

        if parts == ["api", "aee", "pei"]:
            sid, serr = self._optional_int_query(params, "student_id")
            if serr:
                return self._send_json(serr, 400)
            yr, yerr = self._optional_int_query(params, "academic_year")
            if yerr:
                return self._send_json(yerr, 400)
            return self._send_json(self.aee_ctrl.list_pei_plans(sid, yr))

        if len(parts) == 4 and parts[:3] == ["api", "aee", "pei"]:
            pid, err = self._parse_int_id(parts[3], "pei_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.get_pei_plan(pid), 200)

        if len(parts) == 5 and parts[:3] == ["api", "aee", "pei"] and parts[4] == "export":
            pid, err = self._parse_int_id(parts[3], "pei_id")
            if err:
                return self._send_json(err, 400)
            fmt = params.get("format", ["html"])[0]
            return self._send_export_result(self.aee_ctrl.export_pei_plan(pid, fmt))

        if parts == ["api", "aee", "pei-annual-reports"]:
            sid, serr = self._optional_int_query(params, "student_id")
            if serr:
                return self._send_json(serr, 400)
            yr, yerr = self._optional_int_query(params, "academic_year")
            if yerr:
                return self._send_json(yerr, 400)
            return self._send_json(self.aee_ctrl.list_annual_reports(sid, yr))

        if len(parts) == 4 and parts[:3] == ["api", "aee", "pei-annual-reports"]:
            rid, err = self._parse_int_id(parts[3], "report_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.get_annual_report(rid), 200)

        if len(parts) == 5 and parts[:3] == ["api", "aee", "pei-annual-reports"] and parts[4] == "export":
            rid, err = self._parse_int_id(parts[3], "report_id")
            if err:
                return self._send_json(err, 400)
            fmt = params.get("format", ["html"])[0]
            return self._send_export_result(self.aee_ctrl.export_annual_report(rid, fmt))

        if parts == ["api", "aee", "teacher", "students-with-disabilities"]:
            tid, terr = self._optional_int_query(params, "teacher_id")
            if terr:
                return self._send_json(terr, 400)
            return self._dispatch_result(self.aee_ctrl.list_teacher_students_with_disabilities(tid), 200)

        if parts == ["api", "aee", "inclusive-practices"]:
            sid, serr = self._optional_int_query(params, "student_id")
            if serr:
                return self._send_json(serr, 400)
            tid, terr = self._optional_int_query(params, "teacher_id")
            if terr:
                return self._send_json(terr, 400)
            return self._send_json(self.aee_ctrl.list_inclusive_practices(sid, tid))

        if len(parts) == 4 and parts[:3] == ["api", "aee", "inclusive-practices"]:
            pid, err = self._parse_int_id(parts[3], "practice_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.get_inclusive_practice(pid), 200)

        if parts == ["api", "aee", "final-strategy-reports"]:
            sid, serr = self._optional_int_query(params, "student_id")
            if serr:
                return self._send_json(serr, 400)
            tid, terr = self._optional_int_query(params, "teacher_id")
            if terr:
                return self._send_json(terr, 400)
            return self._send_json(self.aee_ctrl.list_final_strategy_reports(sid, tid))

        if len(parts) == 4 and parts[:3] == ["api", "aee", "final-strategy-reports"]:
            rid, err = self._parse_int_id(parts[3], "report_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.get_final_strategy_report(rid), 200)

        if len(parts) == 5 and parts[:3] == ["api", "aee", "final-strategy-reports"] and parts[4] == "export":
            rid, err = self._parse_int_id(parts[3], "report_id")
            if err:
                return self._send_json(err, 400)
            fmt = params.get("format", ["html"])[0]
            return self._send_export_result(self.aee_ctrl.export_final_strategy_report(rid, fmt))

        return self._send_json(not_found_response(f"Endpoint não encontrado: {path}"), 404)

    def _handle_aee_post(self, parts: list, body: dict, path: str):
        if parts == ["api", "aee", "professionals", "schedules"]:
            return self._dispatch_result(self.aee_ctrl.create_professional_schedule(body), 201)

        if parts == ["api", "aee", "support-types"]:
            return self._dispatch_result(self.aee_ctrl.create_support_type(body), 201)

        if parts == ["api", "aee", "students"]:
            return self._dispatch_result(self.aee_ctrl.enroll_student(body), 201)

        if len(parts) == 5 and parts[:3] == ["api", "aee", "students"] and parts[4] == "medical-report":
            sid, err = self._parse_int_id(parts[3], "student_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.upload_medical_report(sid, body), 201)

        if parts == ["api", "aee", "student-schedules"]:
            return self._dispatch_result(self.aee_ctrl.create_student_schedule(body), 201)

        if parts == ["api", "aee", "slots"]:
            return self._dispatch_result(self.aee_ctrl.create_slot(body), 201)

        if parts == ["api", "aee", "appointments"]:
            actor_err = self._apply_aee_actor("appointments", body)
            if actor_err is not None:
                return self._send_json(actor_err, actor_err["code"])
            return self._dispatch_result(self.aee_ctrl.create_appointment(body), 201)

        if parts == ["api", "aee", "messages"]:
            actor_err = self._apply_aee_actor("messages", body)
            if actor_err is not None:
                return self._send_json(actor_err, actor_err["code"])
            return self._dispatch_result(self.aee_ctrl.create_message(body), 201)

        if len(parts) == 5 and parts[:3] == ["api", "aee", "messages"] and parts[4] == "read":
            mid, err = self._parse_int_id(parts[3], "message_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.mark_message_read(mid), 200)

        if parts == ["api", "aee", "documents"]:
            actor_err = self._apply_aee_actor("documents", body)
            if actor_err is not None:
                return self._send_json(actor_err, actor_err["code"])
            return self._dispatch_result(self.aee_ctrl.upload_document(body), 201)

        if parts == ["api", "aee", "sessions"]:
            return self._dispatch_result(self.aee_ctrl.create_session(body), 201)

        if parts == ["api", "aee", "pei"]:
            return self._dispatch_result(self.aee_ctrl.create_pei_plan(body), 201)

        if parts == ["api", "aee", "pei-annual-reports"]:
            return self._dispatch_result(self.aee_ctrl.create_annual_report(body), 201)

        if parts == ["api", "aee", "inclusive-practices"]:
            return self._dispatch_result(self.aee_ctrl.create_inclusive_practice(body), 201)

        if parts == ["api", "aee", "final-strategy-reports"]:
            return self._dispatch_result(self.aee_ctrl.create_final_strategy_report(body), 201)

        return self._send_json(not_found_response(f"Endpoint não encontrado: {path}"), 404)

    def _handle_aee_put(self, parts: list, body: dict, path: str):
        if len(parts) == 5 and parts[:4] == ["api", "aee", "professionals", "schedules"]:
            sid, err = self._parse_int_id(parts[4], "schedule_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.update_professional_schedule(sid, body), 200)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "support-types"]:
            tid, err = self._parse_int_id(parts[3], "type_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.update_support_type(tid, body), 200)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "students"]:
            sid, err = self._parse_int_id(parts[3], "student_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.update_student_enrollment(sid, body), 200)

        if len(parts) == 5 and parts[:3] == ["api", "aee", "students"] and parts[4] == "disability-profile":
            sid, err = self._parse_int_id(parts[3], "student_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.update_student_disability_profile(sid, body), 200)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "student-schedules"]:
            iid, err = self._parse_int_id(parts[3], "item_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.update_student_schedule(iid, body), 200)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "slots"]:
            slot_id, err = self._parse_int_id(parts[3], "slot_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.update_slot(slot_id, body), 200)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "appointments"]:
            aid, err = self._parse_int_id(parts[3], "appointment_id")
            if err:
                return self._send_json(err, 400)
            upd_err = self._check_appointment_update(aid, body)
            if upd_err is not None:
                return self._send_json(upd_err, upd_err["code"])
            return self._dispatch_result(self.aee_ctrl.update_appointment(aid, body), 200)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "documents"]:
            did, err = self._parse_int_id(parts[3], "doc_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.update_document(did, body), 200)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "sessions"]:
            sid, err = self._parse_int_id(parts[3], "session_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.update_session(sid, body), 200)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "pei"]:
            pid, err = self._parse_int_id(parts[3], "pei_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.update_pei_plan(pid, body), 200)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "pei-annual-reports"]:
            rid, err = self._parse_int_id(parts[3], "report_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.update_annual_report(rid, body), 200)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "inclusive-practices"]:
            pid, err = self._parse_int_id(parts[3], "practice_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.update_inclusive_practice(pid, body), 200)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "final-strategy-reports"]:
            rid, err = self._parse_int_id(parts[3], "report_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.update_final_strategy_report(rid, body), 200)

        return self._send_json(not_found_response(f"Endpoint PUT não encontrado: {path}"), 404)

    def _handle_aee_delete(self, parts: list, params: dict, path: str):
        if len(parts) == 5 and parts[:4] == ["api", "aee", "professionals", "schedules"]:
            sid, err = self._parse_int_id(parts[4], "schedule_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.delete_professional_schedule(sid), 204)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "support-types"]:
            tid, err = self._parse_int_id(parts[3], "type_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.delete_support_type(tid), 204)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "students"]:
            sid, err = self._parse_int_id(parts[3], "student_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.remove_student_enrollment(sid), 204)

        if len(parts) == 5 and parts[:3] == ["api", "aee", "students"] and parts[4] == "medical-report":
            sid, err = self._parse_int_id(parts[3], "student_id")
            if err:
                return self._send_json(err, 400)
            return self._handle_medical_report_delete(self.aee_ctrl, sid, params)

        if len(parts) == 6 and parts[:3] == ["api", "aee", "students"] and parts[4] == "medical-report":
            sid, serr = self._parse_int_id(parts[3], "student_id")
            if serr:
                return self._send_json(serr, 400)
            rid, rerr = self._parse_int_id(parts[5], "report_id")
            if rerr:
                return self._send_json(rerr, 400)
            return self._handle_medical_report_delete(self.aee_ctrl, sid, params, rid)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "student-schedules"]:
            iid, err = self._parse_int_id(parts[3], "item_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.delete_student_schedule(iid), 204)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "slots"]:
            slot_id, err = self._parse_int_id(parts[3], "slot_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.delete_slot(slot_id), 204)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "appointments"]:
            aid, err = self._parse_int_id(parts[3], "appointment_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.delete_appointment(aid), 204)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "messages"]:
            mid, err = self._parse_int_id(parts[3], "message_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.delete_message(mid), 204)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "documents"]:
            did, err = self._parse_int_id(parts[3], "doc_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.delete_document(did), 204)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "sessions"]:
            sid, err = self._parse_int_id(parts[3], "session_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.delete_session(sid), 204)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "pei"]:
            pid, err = self._parse_int_id(parts[3], "pei_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.delete_pei_plan(pid), 204)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "pei-annual-reports"]:
            rid, err = self._parse_int_id(parts[3], "report_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.delete_annual_report(rid), 204)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "inclusive-practices"]:
            pid, err = self._parse_int_id(parts[3], "practice_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.delete_inclusive_practice(pid), 204)

        if len(parts) == 4 and parts[:3] == ["api", "aee", "final-strategy-reports"]:
            rid, err = self._parse_int_id(parts[3], "report_id")
            if err:
                return self._send_json(err, 400)
            return self._dispatch_result(self.aee_ctrl.delete_final_strategy_report(rid), 204)

        return self._send_json(not_found_response(f"Endpoint DELETE não encontrado: {path}"), 404)

    def do_GET(self):
        """Trata requisições HTTP GET."""
        parsed_url = urlparse(self.path)
        path = parsed_url.path
        params = parse_qs(parsed_url.query)
        parts = [p for p in path.strip("/").split("/") if p]

        auth_err = self._authorize_request("GET", path)
        if auth_err is not None:
            return self._send_json(auth_err, auth_err["code"])
        query_err = unknown_query_params_error("GET", path, params)
        if query_err is not None:
            return self._send_json(query_err, 400)
        scope_err = self._authorize_scope("GET", parts, params)
        if scope_err is not None:
            return self._send_json(scope_err, scope_err["code"])

        try:
            # 0. Rota raiz da API (Status)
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

            # 1. Documentação Interativa Swagger UI & OpenAPI Specification
            if path in [
                "/docs", "/swagger", "/docs/", "/swagger/",
                "/apidocs", "/apidocs/",
                "/api/docs", "/api/swagger", "/api/docs/", "/api/swagger/",
            ]:
                return self._send_html(get_swagger_html("/openapi.json"))

            if path in ["/openapi.json", "/api/openapi.json", "/apispec_1.json"]:
                return self._send_json(OPENAPI_SPEC, 200, allow_gzip=True)

            if path.startswith("/docs/") and path not in ["/docs", "/docs/"]:
                raw_rel = unquote(path[len("/docs/"):]).lstrip("/\\")
                docs_dir = (Path(__file__).resolve().parents[3] / "docs").resolve()
                try:
                    target_path = (docs_dir / raw_rel).resolve()
                except Exception:
                    return self._send_json(
                        {
                            "error": "Caminho de documentação inválido.",
                            "mensagem": "Caminho de documentação inválido.",
                            "code": 400,
                        },
                        400,
                    )
                if not target_path.is_relative_to(docs_dir):
                    return self._send_json(
                        {
                            "error": "Acesso negado fora do diretório de documentação.",
                            "mensagem": "Acesso negado fora do diretório de documentação.",
                            "code": 403,
                        },
                        403,
                    )
                if not target_path.exists() or not target_path.is_file():
                    return self._send_json(not_found_response(f"Documento não encontrado: {path}"), 404)
                ext = target_path.suffix.lower()
                mime_type = ALLOWED_DOC_MIME_TYPES.get(ext)
                if not mime_type:
                    return self._send_json(
                        {
                            "error": f"Tipo de arquivo '{ext}' não permitido em /docs/.",
                            "mensagem": "Tipo de arquivo não permitido para leitura em /docs/.",
                            "code": 403,
                        },
                        403,
                    )
                body = target_path.read_bytes()
                self.send_response(200)
                self._set_security_and_cors_headers(mime_type)
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            # 2. Health check real (SQLite + armazenamento)
            if path in ["/api/health", "/api"]:
                payload, code = self._check_health_status()
                return self._send_json(payload, code)

            # Sessão atual: GET /api/auth/me
            if parts == ["api", "auth", "me"]:
                user = getattr(self, "current_user", None)
                if not user:
                    return self._send_json(
                        {
                            "error": "Nenhum usuário autenticado.",
                            "mensagem": "Envie o cabeçalho Authorization: Bearer <token> obtido em /api/auth/login.",
                            "code": 401,
                        },
                        401,
                    )
                return self._send_json({
                    "user": {
                        "id": self.access.subject_id(user),
                        "name": user.get("name"),
                        "email": user.get("email"),
                        "role": user.get("role"),
                    },
                    "auth_mode": get_auth_mode(),
                    "expires_at": user.get("exp"),
                })

            # 3. Estudantes: GET /api/students e GET /api/students/{student_id}
            if parts == ["api", "students"]:
                return self._send_json(self.student_ctrl.list_students())

            if len(parts) == 3 and parts[:2] == ["api", "students"]:
                student_id, err = self._parse_int_id(parts[2], "student_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.student_ctrl.get_student(student_id), 200)

            # 4. Boletim, Notas Detalhadas e Frequência de Estudante
            if len(parts) == 4 and parts[:2] == ["api", "students"]:
                student_id, err = self._parse_int_id(parts[2], "student_id")
                if err:
                    return self._send_json(err, 400)

                subresource = parts[3]
                if subresource == "report-card":
                    year, qerr = self._parse_query_int(params, "year", 2026)
                    if qerr:
                        return self._send_json(qerr, 400)
                    return self._dispatch_result(self.parent_ctrl.get_report_card(student_id, year), 200)

                if subresource == "assessments":
                    subject = params.get("subject", ["Matemática"])[0]
                    year, qerr = self._parse_query_int(params, "year", 2026)
                    if qerr:
                        return self._send_json(qerr, 400)
                    return self._dispatch_result(self.parent_ctrl.get_detailed_assessments(student_id, subject, year), 200)

                if subresource == "attendance":
                    subject = params.get("subject", ["Matemática"])[0]
                    month, merr = self._parse_query_int(params, "month", 3)
                    if merr:
                        return self._send_json(merr, 400)
                    year, yerr = self._parse_query_int(params, "year", 2026)
                    if yerr:
                        return self._send_json(yerr, 400)
                    if not (1 <= month <= 12):
                        return self._send_json(
                            validation_error_response("Mês inválido.", {"month": "Informe um mês entre 1 e 12."}),
                            400,
                        )
                    return self._dispatch_result(self.parent_ctrl.get_attendance_calendar(student_id, subject, month, year), 200)

            # 5. Responsáveis: GET /api/parents e GET /api/parents/{parent_id}
            if parts == ["api", "parents"]:
                return self._send_json(self.parent_ctrl.list_parents())

            if len(parts) == 3 and parts[:2] == ["api", "parents"]:
                parent_id, err = self._parse_int_id(parts[2], "parent_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.parent_ctrl.get_parent(parent_id), 200)

            # 6. Dependentes e Avisos do Responsável
            if parts == ["api", "parent", "dependents"]:
                # BE-10: o responsável vem do token; não há mais responsável padrão
                user = getattr(self, "current_user", None)
                role = (user or {}).get("role")
                requested = params.get("parent_id", [None])[0]
                if role == "PARENT":
                    own_id = self.access.subject_id(user)
                    if requested is not None and str(requested).strip() != str(own_id):
                        return self._send_json(
                            forbidden("Você só pode consultar os seus próprios dependentes."), 403
                        )
                    return self._send_json(self.parent_ctrl.get_dependents(own_id))
                if role == "STUDENT":
                    own_id = self.access.subject_id(user)
                    for pid in sorted(self.access.parent_scope(user)):
                        mine = [d for d in self.parent_ctrl.get_dependents(pid) if d.get("student_id") == own_id]
                        if mine:
                            return self._send_json(mine)
                    return self._send_json([])
                if requested is None:
                    return self._send_json(
                        validation_error_response(
                            "Informe o responsável a consultar.",
                            {"parent_id": "Parâmetro obrigatório para este perfil."},
                        ),
                        400,
                    )
                parent_id, qerr = self._parse_query_int(params, "parent_id", 1)
                if qerr:
                    return self._send_json(qerr, 400)
                return self._send_json(self.parent_ctrl.get_dependents(parent_id))

            if parts == ["api", "parent", "announcements"]:
                student_id = None
                parent_id = None
                if params.get("student_id", [None])[0] is not None:
                    student_id, serr = self._parse_query_int(params, "student_id", 1)
                    if serr:
                        return self._send_json(serr, 400)
                if params.get("parent_id", [None])[0] is not None:
                    parent_id, perr = self._parse_query_int(params, "parent_id", 1)
                    if perr:
                        return self._send_json(perr, 400)
                user = getattr(self, "current_user", None)
                if (user or {}).get("role") == "PARENT":
                    own_id = self.access.subject_id(user)
                    if parent_id is not None and parent_id != own_id:
                        return self._send_json(forbidden("Você só pode consultar os seus próprios avisos."), 403)
                    if student_id is None:
                        parent_id = own_id
                elif (user or {}).get("role") == "STUDENT" and student_id is None:
                    student_id = self.access.subject_id(user)
                return self._dispatch_result(
                    self.parent_ctrl.get_announcements(student_id=student_id, parent_id=parent_id),
                    200,
                )

            # 7. Turmas: GET /api/classrooms, GET /api/classrooms/{id} e GET /api/teacher/classes
            if parts == ["api", "classrooms"]:
                return self._send_json(self.classroom_ctrl.list_classrooms())

            if len(parts) == 3 and parts[:2] == ["api", "classrooms"]:
                classroom_id, err = self._parse_int_id(parts[2], "classroom_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.classroom_ctrl.get_classroom(classroom_id), 200)

            if parts == ["api", "teacher", "classes"]:
                teacher_id = None
                if params.get("teacher_id", [None])[0] is not None:
                    teacher_id, qerr = self._parse_query_int(params, "teacher_id", 1)
                    if qerr:
                        return self._send_json(qerr, 400)
                return self._dispatch_result(self.teacher_ctrl.get_classes(teacher_id), 200)

            # 7b. Notas consolidadas por turma (elimina N+1), Chamada real e Horários Docentes
            if len(parts) == 5 and parts[:3] == ["api", "teacher", "classrooms"] and parts[4] == "grades":
                classroom_id, err = self._parse_int_id(parts[3], "classroom_id")
                if err:
                    return self._send_json(err, 400)
                subject = params.get("subject", ["Matemática"])[0]
                year, yerr = self._parse_query_int(params, "year", 2026)
                if yerr:
                    return self._send_json(yerr, 400)
                return self._dispatch_result(
                    self.teacher_ctrl.get_classroom_grades(classroom_id, subject, year),
                    200,
                )

            if parts == ["api", "teacher", "attendance"]:
                classroom_id, cerr = self._parse_query_int(params, "classroom_id", 1)
                if cerr:
                    return self._send_json(cerr, 400)
                subject = params.get("subject", ["Matemática"])[0]
                date_str = params.get("date", [""])[0]
                if not date_str:
                    return self._send_json(
                        validation_error_response("Parâmetro 'date' é obrigatório.", {"date": "Informe date=YYYY-MM-DD."}),
                        400,
                    )
                return self._dispatch_result(
                    self.teacher_ctrl.get_attendance_by_date(classroom_id, subject, date_str),
                    200,
                )

            if parts == ["api", "teacher", "attendance", "monthly"]:
                classroom_id, cerr = self._parse_query_int(params, "classroom_id", 1)
                if cerr:
                    return self._send_json(cerr, 400)
                subject = params.get("subject", ["Matemática"])[0]
                month, merr = self._parse_query_int(params, "month", 3)
                if merr:
                    return self._send_json(merr, 400)
                year, yerr = self._parse_query_int(params, "year", 2026)
                if yerr:
                    return self._send_json(yerr, 400)
                return self._dispatch_result(
                    self.teacher_ctrl.get_monthly_attendance(classroom_id, subject, month, year),
                    200,
                )

            if parts == ["api", "teacher", "attendance", "consolidated"]:
                classroom_id, cerr = self._parse_query_int(params, "classroom_id", 1)
                if cerr:
                    return self._send_json(cerr, 400)
                subject = params.get("subject", ["Matemática"])[0]
                month, merr = self._parse_query_int(params, "month", 3)
                if merr:
                    return self._send_json(merr, 400)
                year, yerr = self._parse_query_int(params, "year", 2026)
                if yerr:
                    return self._send_json(yerr, 400)
                return self._dispatch_result(
                    self.teacher_ctrl.get_consolidated_attendance(classroom_id, subject, month, year),
                    200,
                )

            if parts == ["api", "teacher", "schedules"]:
                classroom_id, cerr = self._parse_query_int(params, "classroom_id", 1)
                if cerr:
                    return self._send_json(cerr, 400)
                subject = params.get("subject", ["Matemática"])[0]
                return self._dispatch_result(self.teacher_ctrl.get_schedule(classroom_id, subject), 200)

            # 8. Avaliações: GET /api/teacher/assessments e GET /api/teacher/assessments/{id}
            if parts == ["api", "teacher", "assessments"]:
                subject = params.get("subject", ["Matemática"])[0]
                bimester = params.get("bimester", [None])[0]
                year, qerr = self._parse_query_int(params, "year", 2026)
                if qerr:
                    return self._send_json(qerr, 400)
                return self._send_json(self.teacher_ctrl.get_assessments_by_scope(subject, bimester, year))

            if (len(parts) == 4 and parts[:3] == ["api", "teacher", "assessments"]) or (
                len(parts) == 3 and parts[:2] == ["api", "assessments"]
            ):
                av_id, err = self._parse_int_id(parts[-1], "id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.teacher_ctrl.get_assessment(av_id), 200)

            # 9. Avisos do Docente: GET /api/teacher/announcements e GET /api/teacher/announcements/{id}
            if parts == ["api", "teacher", "announcements"]:
                classroom_id = None
                teacher_id = None
                if params.get("classroom_id", [None])[0] is not None:
                    classroom_id, cerr = self._parse_query_int(params, "classroom_id", 1)
                    if cerr:
                        return self._send_json(cerr, 400)
                if params.get("teacher_id", [None])[0] is not None:
                    teacher_id, terr = self._parse_query_int(params, "teacher_id", 1)
                    if terr:
                        return self._send_json(terr, 400)
                return self._send_json(self.teacher_ctrl.get_announcements(classroom_id=classroom_id, teacher_id=teacher_id))

            if len(parts) == 4 and parts[:3] == ["api", "teacher", "announcements"]:
                ann_id, err = self._parse_int_id(parts[3], "id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.teacher_ctrl.get_announcement(ann_id), 200)

            # 10. Secretaria: Catálogo, Listagem, Dossiê e Laudos
            if parts == ["api", "secretaria", "catalog"]:
                return self._send_json(self.secretary_ctrl.get_catalog())

            if parts == ["api", "secretaria", "students"]:
                filters: dict = {}
                if params.get("q", [""])[0]:
                    filters["q"] = params["q"][0]
                if params.get("classroom_id", [None])[0]:
                    cid, cerr = self._parse_query_int(params, "classroom_id", 1)
                    if cerr:
                        return self._send_json(cerr, 400)
                    filters["classroom_id"] = cid
                if params.get("disability_category", [""])[0]:
                    filters["disability_category"] = params["disability_category"][0]
                if params.get("accessibility_resource", [""])[0]:
                    filters["accessibility_resource"] = params["accessibility_resource"][0]
                if params.get("active", [None])[0] is not None:
                    bval, berr = self._parse_bool_query(params, "active")
                    if berr:
                        return self._send_json(berr, 400)
                    if bval is not None:
                        filters["active"] = bval
                for pkey in ("page", "limit"):
                    if params.get(pkey, [None])[0] is not None:
                        pval, perr = self._parse_query_int(params, pkey, 1)
                        if perr or pval < 1:
                            return self._send_json(
                                validation_error_response(f"Parâmetro '{pkey}' inválido.", {pkey: f"Informe '{pkey}' >= 1."}),
                                400,
                            )
                        filters[pkey] = pval
                return self._send_json(self.secretary_ctrl.list_students(filters))

            if len(parts) == 4 and parts[:3] == ["api", "secretaria", "students"]:
                student_id, err = self._parse_int_id(parts[3], "student_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.secretary_ctrl.get_student(student_id), 200)

            if len(parts) == 5 and parts[:3] == ["api", "secretaria", "students"] and parts[4] == "medical-report":
                student_id, err = self._parse_int_id(parts[3], "student_id")
                if err:
                    return self._send_json(err, 400)
                return self._handle_medical_report_get(self.secretary_ctrl, student_id, params)

            if (
                len(parts) == 7
                and parts[:3] == ["api", "secretaria", "students"]
                and parts[4] == "medical-report"
                and parts[6] == "download"
            ):
                student_id, serr = self._parse_int_id(parts[3], "student_id")
                if serr:
                    return self._send_json(serr, 400)
                report_id, rerr = self._parse_int_id(parts[5], "report_id")
                if rerr:
                    return self._send_json(rerr, 400)
                return self._handle_medical_report_get(self.secretary_ctrl, student_id, params, report_id)

            # 11. Recursos Humanos: Catálogo, Listagem, Ficha e Laudos
            if parts == ["api", "rh", "catalog"]:
                return self._send_json(self.rh_ctrl.get_catalog())

            if parts == ["api", "rh", "employees"]:
                filters = {}
                for qkey in ("q", "role", "employment_link", "contract_type", "disability_category"):
                    if params.get(qkey, [""])[0]:
                        filters[qkey] = params[qkey][0]
                for bkey in ("is_aee_teacher", "is_multifunctional_room_teacher", "active"):
                    bval, berr = self._parse_bool_query(params, bkey)
                    if berr:
                        return self._send_json(berr, 400)
                    if bval is not None:
                        filters[bkey] = bval
                for pkey in ("page", "limit"):
                    if params.get(pkey, [None])[0] is not None:
                        pval, perr = self._parse_query_int(params, pkey, 1)
                        if perr or pval < 1:
                            return self._send_json(
                                validation_error_response(f"Parâmetro '{pkey}' inválido.", {pkey: f"Informe '{pkey}' >= 1."}),
                                400,
                            )
                        filters[pkey] = pval
                return self._send_json(self.rh_ctrl.list_employees(filters))

            if len(parts) == 4 and parts[:3] == ["api", "rh", "employees"]:
                employee_id, err = self._parse_int_id(parts[3], "employee_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.rh_ctrl.get_employee(employee_id), 200)

            if len(parts) == 5 and parts[:3] == ["api", "rh", "employees"] and parts[4] == "medical-report":
                employee_id, err = self._parse_int_id(parts[3], "employee_id")
                if err:
                    return self._send_json(err, 400)
                return self._handle_medical_report_get(self.rh_ctrl, employee_id, params)

            if (
                len(parts) == 7
                and parts[:3] == ["api", "rh", "employees"]
                and parts[4] == "medical-report"
                and parts[6] == "download"
            ):
                employee_id, eerr = self._parse_int_id(parts[3], "employee_id")
                if eerr:
                    return self._send_json(eerr, 400)
                report_id, rerr = self._parse_int_id(parts[5], "report_id")
                if rerr:
                    return self._send_json(rerr, 400)
                return self._handle_medical_report_get(self.rh_ctrl, employee_id, params, report_id)

            # 12. Módulo AEE (Atendimento Educacional Especializado)
            if len(parts) >= 3 and parts[:2] == ["api", "aee"]:
                return self._handle_aee_get(parts, params, path)

            # Rota não encontrada
            return self._send_json(not_found_response(f"Endpoint não encontrado: {path}"), 404)

        except Exception:
            return self._send_internal_error("Erro interno em GET")

    def do_POST(self):
        """Trata requisições HTTP POST."""
        parsed_url = urlparse(self.path)
        path = parsed_url.path
        parts = [p for p in path.strip("/").split("/") if p]
        auth_err = self._authorize_request("POST", path)
        if auth_err is not None:
            return self._send_json(auth_err, auth_err["code"])
        query_err = unknown_query_params_error("POST", path, parse_qs(parsed_url.query))
        if query_err is not None:
            return self._send_json(query_err, 400)
        scope_err = self._authorize_scope("POST", parts, parse_qs(parsed_url.query))
        if scope_err is not None:
            return self._send_json(scope_err, scope_err["code"])
        body, body_err = self._parse_body()
        if body_err is not None:
            return self._send_json(body_err, body_err.get("code", 400))

        try:
            # 1. Login: POST /api/auth/login
            if parts == ["api", "auth", "login"]:
                return self._dispatch_result(self.auth_ctrl.login(body), 200)

            # 2. Cadastro de Estudante: POST /api/students
            if parts == ["api", "students"]:
                return self._dispatch_result(self.student_ctrl.create_student(body), 201)

            # 3. Cadastro de Responsável: POST /api/parents
            if parts == ["api", "parents"]:
                return self._dispatch_result(self.parent_ctrl.create_parent(body), 201)

            # 4. Vínculo Responsável-Estudante: POST /api/parents/{parent_id}/students/{student_id}
            if len(parts) == 5 and parts[:2] == ["api", "parents"] and parts[3] == "students":
                parent_id, perr = self._parse_int_id(parts[2], "parent_id")
                if perr:
                    return self._send_json(perr, 400)
                student_id, serr = self._parse_int_id(parts[4], "student_id")
                if serr:
                    return self._send_json(serr, 400)
                return self._dispatch_result(self.parent_ctrl.link_student(parent_id, student_id, body), 201)

            # 5. Cadastro de Turma: POST /api/classrooms
            if parts == ["api", "classrooms"]:
                return self._dispatch_result(self.classroom_ctrl.create_classroom(body), 201)

            # 6. Lançamento de Notas em Lote (Docente): POST /api/teacher/grades/bulk
            if parts == ["api", "teacher", "grades", "bulk"]:
                return self._dispatch_result(self.teacher_ctrl.bulk_save_grades(body), 201)

            # 7. Registro de Chamada em Lote (Docente): POST /api/teacher/attendance/bulk
            if parts == ["api", "teacher", "attendance", "bulk"]:
                return self._dispatch_result(self.teacher_ctrl.bulk_save_attendance(body), 201)

            # 7b. Exceção de Grade Horária (Docente): POST /api/teacher/schedules/exceptions
            if parts == ["api", "teacher", "schedules", "exceptions"]:
                return self._dispatch_result(self.teacher_ctrl.create_schedule_exception(body), 201)

            # 8. Adicionar Nova Avaliação Sequencial: POST /api/teacher/assessments/add ou POST /api/assessments
            if parts in (["api", "teacher", "assessments", "add"], ["api", "assessments"]):
                return self._dispatch_result(self.teacher_ctrl.add_assessment(body), 201)

            # 9. Criar Novo Aviso / Comunicado: POST /api/teacher/announcements
            if parts == ["api", "teacher", "announcements"]:
                return self._dispatch_result(self.teacher_ctrl.create_announcement(body), 201)

            # 10. Marcar Aviso como Lido: POST /api/parent/announcements/{id}/read
            if len(parts) == 5 and parts[:3] == ["api", "parent", "announcements"] and parts[4] == "read":
                ann_id, err = self._parse_int_id(parts[3], "id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.parent_ctrl.mark_announcement_as_read(ann_id), 200)

            # 11. Atualizar Avaliação via POST de compatibilidade
            if parts == ["api", "teacher", "assessments", "update"] or (
                len(parts) == 4 and parts[:3] == ["api", "teacher", "assessments"]
            ):
                av_id = body.get("assessment_id")
                if not av_id and len(parts) == 4:
                    av_id, err = self._parse_int_id(parts[3], "id")
                    if err:
                        return self._send_json(err, 400)
                if not av_id:
                    return self._send_json(
                        validation_error_response("assessment_id é obrigatório.", {"assessment_id": "Informe assessment_id."}),
                        400,
                    )
                update_data = {k: v for k, v in body.items() if k != "assessment_id"}
                return self._dispatch_result(self.teacher_ctrl.update_assessment(int(av_id), update_data), 200)

            # 12. Secretaria: Cadastro de Aluno (matrícula gerada), Enturmação e Laudo Médico
            if parts == ["api", "secretaria", "students"]:
                return self._dispatch_result(self.secretary_ctrl.create_student(body), 201)

            if len(parts) == 5 and parts[:3] == ["api", "secretaria", "students"] and parts[4] == "enrollments":
                student_id, err = self._parse_int_id(parts[3], "student_id")
                if err:
                    return self._send_json(err, 400)
                # BE-20: enturmação nova cria um vínculo -> 201
                return self._dispatch_result(self.secretary_ctrl.enroll_student(student_id, body), 201)

            if len(parts) == 5 and parts[:3] == ["api", "secretaria", "students"] and parts[4] == "medical-report":
                student_id, err = self._parse_int_id(parts[3], "student_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.secretary_ctrl.upload_medical_report(student_id, body), 201)

            # 13. Recursos Humanos: Cadastro de Funcionário/Professor e Laudo Médico
            if parts == ["api", "rh", "employees"]:
                return self._dispatch_result(self.rh_ctrl.create_employee(body), 201)

            if len(parts) == 5 and parts[:3] == ["api", "rh", "employees"] and parts[4] == "medical-report":
                employee_id, err = self._parse_int_id(parts[3], "employee_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.rh_ctrl.upload_medical_report(employee_id, body), 201)

            # 14. Módulo AEE
            if len(parts) >= 3 and parts[:2] == ["api", "aee"]:
                return self._handle_aee_post(parts, body, path)

            return self._send_json(not_found_response(f"Endpoint não encontrado: {path}"), 404)

        except Exception:
            return self._send_internal_error("Erro interno no processamento")

    def do_PUT(self):
        """Trata requisições HTTP PUT."""
        parsed_url = urlparse(self.path)
        path = parsed_url.path
        parts = [p for p in path.strip("/").split("/") if p]
        auth_err = self._authorize_request("PUT", path)
        if auth_err is not None:
            return self._send_json(auth_err, auth_err["code"])
        query_err = unknown_query_params_error("PUT", path, parse_qs(parsed_url.query))
        if query_err is not None:
            return self._send_json(query_err, 400)
        scope_err = self._authorize_scope("PUT", parts, parse_qs(parsed_url.query))
        if scope_err is not None:
            return self._send_json(scope_err, scope_err["code"])
        body, body_err = self._parse_body()
        if body_err is not None:
            return self._send_json(body_err, body_err.get("code", 400))
        body, missing_err = self._prepare_partial_put(path, body)
        if missing_err is not None:
            return self._send_json(missing_err, 404)

        try:
            # 1. Atualizar Estudante: PUT /api/students/{student_id}
            if len(parts) == 3 and parts[:2] == ["api", "students"]:
                student_id, err = self._parse_int_id(parts[2], "student_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.student_ctrl.update_student(student_id, body), 200)

            # 2. Atualizar Responsável: PUT /api/parents/{parent_id}
            if len(parts) == 3 and parts[:2] == ["api", "parents"]:
                parent_id, err = self._parse_int_id(parts[2], "parent_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.parent_ctrl.update_parent(parent_id, body), 200)

            # 3. Atualizar Turma: PUT /api/classrooms/{classroom_id}
            if len(parts) == 3 and parts[:2] == ["api", "classrooms"]:
                classroom_id, err = self._parse_int_id(parts[2], "classroom_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.classroom_ctrl.update_classroom(classroom_id, body), 200)

            # 4. Atualizar Avaliação: PUT /api/teacher/assessments/{id} ou PUT /api/assessments/{id}
            if (len(parts) == 4 and parts[:3] == ["api", "teacher", "assessments"]) or (
                len(parts) == 3 and parts[:2] == ["api", "assessments"]
            ):
                av_id, err = self._parse_int_id(parts[-1], "id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.teacher_ctrl.update_assessment(av_id, body), 200)

            # 5. Atualizar Aviso: PUT /api/teacher/announcements/{id}
            if len(parts) == 4 and parts[:3] == ["api", "teacher", "announcements"]:
                ann_id, err = self._parse_int_id(parts[3], "id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.teacher_ctrl.update_announcement(ann_id, body), 200)

            # 5b. Salvar Grade Horária Semanal: PUT /api/teacher/schedules
            if parts == ["api", "teacher", "schedules"]:
                return self._dispatch_result(self.teacher_ctrl.save_schedule(body), 200)

            # 6. Secretaria: Atualizar Dossiê do Aluno (mantendo matrícula vitalícia imutável)
            if len(parts) == 4 and parts[:3] == ["api", "secretaria", "students"]:
                student_id, err = self._parse_int_id(parts[3], "student_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.secretary_ctrl.update_student(student_id, body), 200)

            # 7. Recursos Humanos: Atualizar Funcionário/Professor (mantendo matrícula FUN-... imutável)
            if len(parts) == 4 and parts[:3] == ["api", "rh", "employees"]:
                employee_id, err = self._parse_int_id(parts[3], "employee_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.rh_ctrl.update_employee(employee_id, body), 200)

            # 8. Módulo AEE
            if len(parts) >= 3 and parts[:2] == ["api", "aee"]:
                return self._handle_aee_put(parts, body, path)

            return self._send_json(not_found_response(f"Endpoint PUT não encontrado: {path}"), 404)
        except Exception:
            return self._send_internal_error("Erro interno no processamento")

    def do_DELETE(self):
        """Trata requisições HTTP DELETE retornando 204 (sem corpo) ou 404/409."""
        parsed_url = urlparse(self.path)
        path = parsed_url.path
        params = parse_qs(parsed_url.query)
        parts = [p for p in path.strip("/").split("/") if p]

        auth_err = self._authorize_request("DELETE", path)
        if auth_err is not None:
            return self._send_json(auth_err, auth_err["code"])
        query_err = unknown_query_params_error("DELETE", path, params)
        if query_err is not None:
            return self._send_json(query_err, 400)
        scope_err = self._authorize_scope("DELETE", parts, params)
        if scope_err is not None:
            return self._send_json(scope_err, scope_err["code"])

        try:
            # 1. Excluir Estudante: DELETE /api/students/{student_id}
            if len(parts) == 3 and parts[:2] == ["api", "students"]:
                student_id, err = self._parse_int_id(parts[2], "student_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.student_ctrl.delete_student(student_id), 204)

            # 2. Excluir Responsável: DELETE /api/parents/{parent_id}
            if len(parts) == 3 and parts[:2] == ["api", "parents"]:
                parent_id, err = self._parse_int_id(parts[2], "parent_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.parent_ctrl.delete_parent(parent_id), 204)

            # 3. Desvincular Responsável e Estudante: DELETE /api/parents/{parent_id}/students/{student_id}
            if len(parts) == 5 and parts[:2] == ["api", "parents"] and parts[3] == "students":
                parent_id, perr = self._parse_int_id(parts[2], "parent_id")
                if perr:
                    return self._send_json(perr, 400)
                student_id, serr = self._parse_int_id(parts[4], "student_id")
                if serr:
                    return self._send_json(serr, 400)
                return self._dispatch_result(self.parent_ctrl.unlink_student(parent_id, student_id), 204)

            # 4. Excluir Turma: DELETE /api/classrooms/{classroom_id}
            if len(parts) == 3 and parts[:2] == ["api", "classrooms"]:
                classroom_id, err = self._parse_int_id(parts[2], "classroom_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.classroom_ctrl.delete_classroom(classroom_id), 204)

            # 5. Excluir Avaliação: DELETE /api/teacher/assessments/{id} ou DELETE /api/assessments/{id}
            if (len(parts) == 4 and parts[:3] == ["api", "teacher", "assessments"]) or (
                len(parts) == 3 and parts[:2] == ["api", "assessments"]
            ):
                av_id, err = self._parse_int_id(parts[-1], "id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.teacher_ctrl.delete_assessment(av_id), 204)

            # 6. Excluir Nota: DELETE /api/teacher/grades/{grade_id}
            if len(parts) == 4 and parts[:3] == ["api", "teacher", "grades"]:
                grade_id, err = self._parse_int_id(parts[3], "id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.teacher_ctrl.delete_grade(grade_id), 204)

            # 7. Excluir Registro de Frequência: DELETE /api/teacher/attendance/{attendance_id}
            if len(parts) == 4 and parts[:3] == ["api", "teacher", "attendance"]:
                att_id, err = self._parse_int_id(parts[3], "id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.teacher_ctrl.delete_attendance(att_id), 204)

            # 8. Excluir Aviso: DELETE /api/teacher/announcements/{id}
            if len(parts) == 4 and parts[:3] == ["api", "teacher", "announcements"]:
                ann_id, err = self._parse_int_id(parts[3], "id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.teacher_ctrl.delete_announcement(ann_id), 204)

            # 8b. Excluir Exceção de Grade Horária: DELETE /api/teacher/schedules/exceptions/{exception_id}
            if len(parts) == 5 and parts[:4] == ["api", "teacher", "schedules", "exceptions"]:
                exc_id, err = self._parse_int_id(parts[4], "exception_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.teacher_ctrl.delete_schedule_exception(exc_id), 204)

            # 9. Secretaria: Excluir Aluno ou Laudo Médico
            if len(parts) == 4 and parts[:3] == ["api", "secretaria", "students"]:
                student_id, err = self._parse_int_id(parts[3], "student_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.secretary_ctrl.delete_student(student_id), 204)

            if len(parts) == 5 and parts[:3] == ["api", "secretaria", "students"] and parts[4] == "medical-report":
                student_id, err = self._parse_int_id(parts[3], "student_id")
                if err:
                    return self._send_json(err, 400)
                return self._handle_medical_report_delete(self.secretary_ctrl, student_id, params)

            if len(parts) == 6 and parts[:3] == ["api", "secretaria", "students"] and parts[4] == "medical-report":
                student_id, serr = self._parse_int_id(parts[3], "student_id")
                if serr:
                    return self._send_json(serr, 400)
                report_id, rerr = self._parse_int_id(parts[5], "report_id")
                if rerr:
                    return self._send_json(rerr, 400)
                return self._handle_medical_report_delete(self.secretary_ctrl, student_id, params, report_id)

            # 10. Recursos Humanos: Excluir Funcionário ou Laudo Médico
            if len(parts) == 4 and parts[:3] == ["api", "rh", "employees"]:
                employee_id, err = self._parse_int_id(parts[3], "employee_id")
                if err:
                    return self._send_json(err, 400)
                return self._dispatch_result(self.rh_ctrl.delete_employee(employee_id), 204)

            if len(parts) == 5 and parts[:3] == ["api", "rh", "employees"] and parts[4] == "medical-report":
                employee_id, err = self._parse_int_id(parts[3], "employee_id")
                if err:
                    return self._send_json(err, 400)
                return self._handle_medical_report_delete(self.rh_ctrl, employee_id, params)

            if len(parts) == 6 and parts[:3] == ["api", "rh", "employees"] and parts[4] == "medical-report":
                employee_id, eerr = self._parse_int_id(parts[3], "employee_id")
                if eerr:
                    return self._send_json(eerr, 400)
                report_id, rerr = self._parse_int_id(parts[5], "report_id")
                if rerr:
                    return self._send_json(rerr, 400)
                return self._handle_medical_report_delete(self.rh_ctrl, employee_id, params, report_id)

            # 11. Módulo AEE
            if len(parts) >= 3 and parts[:2] == ["api", "aee"]:
                return self._handle_aee_delete(parts, params, path)

            return self._send_json(not_found_response(f"Endpoint DELETE não encontrado: {path}"), 404)
        except Exception:
            return self._send_internal_error("Erro interno no processamento")

    def log_message(self, format, *args):
        """Log estruturado com timestamp ISO-8601, latência em ms e flush imediato."""
        start = getattr(self, "_req_start", None)
        elapsed_ms = (time.perf_counter() - start) * 1000.0 if start is not None else 0.0
        API_LOGGER.info("%s - %s (%.1f ms)", self.address_string(), format % args, elapsed_ms)


def create_server(
    host: Optional[str] = None,
    port: Optional[int] = None,
    db_path: Optional[str] = None
) -> ThreadingHTTPServer:
    """Cria instância multithreaded configurada do servidor HTTP."""
    server_host = host if host is not None else os.getenv("HOST", "0.0.0.0")
    server_port = port if port is not None else int(os.getenv("PORT", "8000"))
    if get_auth_mode() == "demo" and server_host not in ("127.0.0.1", "localhost", "::1"):
        # BE-03: sem autenticação, a API nunca fica exposta na rede local
        API_LOGGER.warning(
            "Modo demo (API sem autenticação obrigatória): escutando apenas em 127.0.0.1 em vez de %s.",
            server_host or "0.0.0.0",
        )
        server_host = "127.0.0.1"
    TracesAPIHandler.setup_context(db_path)
    return ThreadingHTTPServer((server_host, server_port), TracesAPIHandler)


def run_api_server(
    host: Optional[str] = None,
    port: Optional[int] = None,
    db_path: Optional[str] = None
):
    """Inicializa banco e executa o servidor em loop contínuo (compatível com local, Docker e Codespaces)."""
    server_host = host if host is not None else os.getenv("HOST", "0.0.0.0")
    server_port = port if port is not None else int(os.getenv("PORT", "8000"))

    display_host = "127.0.0.1" if server_host in ("0.0.0.0", "") else server_host

    print("=" * 65, flush=True)
    print("🚀 INICIALIZANDO SERVIDOR REST TRACES (CLEAN ARCHITECTURE)", flush=True)
    print("=" * 65, flush=True)
    ensure_database_initialized(db_path)
    server = create_server(server_host, server_port, db_path)
    bound_host = server.server_address[0]
    display_host = "127.0.0.1" if bound_host in ("0.0.0.0", "") else bound_host
    print(f"📡 Servidor API REST ativo em http://{display_host}:{server_port} (bind: {bound_host}:{server_port})", flush=True)
    if get_auth_mode() == "demo":
        print("⚠️  MODO DEMO: API sem autenticação obrigatória — acessível apenas nesta máquina (127.0.0.1).", flush=True)
    else:
        print("🔒 Autenticação obrigatória (modo enforced): envie Authorization: Bearer <token> obtido em POST /api/auth/login.", flush=True)
    if demo_accounts_enabled():
        print("👥 Contas de demonstração ativas (ENV=development); senha documentada no README.", flush=True)
    else:
        print("👥 Contas de demonstração desativadas (ENV=production).", flush=True)
    if using_default_jwt_secret():
        print("⚠️  TRACES_JWT_SECRET não definido: usando o segredo de desenvolvimento. Defina um segredo próprio fora do ambiente local.", flush=True)
    print(f"🔗 Status / Healthcheck: http://{display_host}:{server_port}/  |  /api/health", flush=True)
    print(f"📖 Swagger UI Live: http://{display_host}:{server_port}/docs  |  /apidocs/", flush=True)
    print(f"📄 OpenAPI Spec JSON: http://{display_host}:{server_port}/openapi.json  |  /apispec_1.json", flush=True)
    print("Pressione Ctrl+C para encerrar.", flush=True)
    print("=" * 65, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n🛑 Servidor encerrado.", flush=True)
        server.server_close()


if __name__ == "__main__":
    run_api_server()
