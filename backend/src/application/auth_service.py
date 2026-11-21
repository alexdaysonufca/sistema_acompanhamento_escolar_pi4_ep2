"""
Serviço de Autenticação Segura (PBKDF2-HMAC-SHA256) e Autorização RBAC via JWT (HS256).
Implementado 100% com a biblioteca padrão Python (sem dependências externas).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_JWT_SECRET = "traces-dev-jwt-secret-change-in-production-2026"
DEFAULT_TOKEN_TTL_SECONDS = 24 * 3600
VALID_ROLES = ("PARENT", "STUDENT", "TEACHER", "SECRETARY", "HR", "AEE", "DEV")


def get_auth_mode() -> str:
    """
    Retorna o modo de autenticação (BE-03 / decisão D2).

    - ``enforced`` (padrão): toda rota não pública exige ``Authorization: Bearer <token>``.
    - ``demo``: somente quando ``TRACES_AUTH_MODE=demo`` for definido explicitamente; aceita
      requisições anônimas e o servidor passa a escutar apenas em ``127.0.0.1``.
    """
    mode = (os.getenv("TRACES_AUTH_MODE") or "enforced").strip().lower()
    return "demo" if mode == "demo" else "enforced"


def demo_accounts_enabled() -> bool:
    """
    Contas de demonstração (senha pública documentada no README) só existem fora de produção
    (decisão D1): ``ENV=development`` (padrão) habilita; ``ENV=production`` desabilita.
    """
    return (os.getenv("ENV") or "development").strip().lower() != "production"


def using_default_jwt_secret() -> bool:
    """Indica se o segredo de assinatura JWT ainda é o valor padrão de desenvolvimento."""
    return not os.getenv("TRACES_JWT_SECRET")


def _jwt_secret() -> bytes:
    return (os.getenv("TRACES_JWT_SECRET") or DEFAULT_JWT_SECRET).encode("utf-8")


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Gera hash PBKDF2-HMAC-SHA256 no formato pbkdf2_sha256$<iters>$<salt>$<hex>."""
    iterations = 100_000
    salt_val = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_val.encode("utf-8"), iterations)
    return f"pbkdf2_sha256${iterations}${salt_val}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifica senha em tempo constante contra hash PBKDF2-HMAC-SHA256."""
    if not password or not stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
    except ValueError:
        return False
    salt_val = parts[2]
    expected_hex = parts[3]
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_val.encode("utf-8"), iterations)
    return hmac.compare_digest(dk.hex(), expected_hex)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def create_jwt_token(
    *,
    subject_id: int,
    role: str,
    name: str,
    email: str,
    ttl_seconds: int = DEFAULT_TOKEN_TTL_SECONDS,
) -> str:
    """Emite um JWT HS256 assinado."""
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(subject_id),
        "role": role.upper(),
        "name": name,
        "email": email,
        "iat": now,
        "exp": now + ttl_seconds,
    }
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(_jwt_secret(), signing_input, hashlib.sha256).digest()
    s_b64 = _b64url_encode(sig)
    return f"{h_b64}.{p_b64}.{s_b64}"


def verify_jwt_token(token: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Valida assinatura e expiração de um token JWT HS256."""
    if not token or not isinstance(token, str):
        return None, "Token ausente."
    segments = token.strip().split(".")
    if len(segments) != 3:
        return None, "Formato de token JWT inválido."

    h_b64, p_b64, s_b64 = segments
    try:
        header = json.loads(_b64url_decode(h_b64).decode("utf-8"))
        if header.get("alg") != "HS256":
            return None, "Algoritmo JWT não suportado."
        signing_input = f"{h_b64}.{p_b64}".encode("ascii")
        expected_sig = hmac.new(_jwt_secret(), signing_input, hashlib.sha256).digest()
        provided_sig = _b64url_decode(s_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None, "Assinatura JWT inválida."
        payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
    except Exception:
        return None, "Token JWT corrompido ou ilegível."

    exp = payload.get("exp")
    if isinstance(exp, (int, float)) and time.time() > exp:
        return None, "Token JWT expirado."
    if payload.get("role") not in VALID_ROLES:
        return None, "Papel de autorização inválido no token."
    return payload, None


def is_public_route(method: str, path: str) -> bool:
    """Define rotas públicas que não exigem autenticação JWT."""
    if method in ("OPTIONS", "HEAD"):
        return True
    if path in (
        "/",
        "/api",
        "/api/health",
        "/docs",
        "/docs/",
        "/swagger",
        "/swagger/",
        "/apidocs",
        "/apidocs/",
        "/api/docs",
        "/api/docs/",
        "/api/swagger",
        "/api/swagger/",
        "/openapi.json",
        "/api/openapi.json",
        "/apispec_1.json",
        "/api/auth/login",
    ):
        return True
    if path.startswith("/docs/"):
        return True
    return False


# ─── Tabela explícita de permissões por perfil (BE-02 / BE-09) ────────────────
# Cada regra: (métodos, expressão regular do caminho, perfis autorizados). A primeira regra
# compatível vale. A verificação "por vínculo" (responsável → dependentes; estudante → a si
# mesmo) é feita depois, em ``presentation/access_control.py``.
_ALL = ("PARENT", "STUDENT", "TEACHER", "SECRETARY", "HR", "AEE", "DEV")
_FAMILY = ("PARENT", "STUDENT")
_READ = ("GET",)
_WRITE = ("POST", "PUT", "DELETE")
_ANY = _READ + _WRITE

PERMISSION_RULES: List[Tuple[Tuple[str, ...], str, Tuple[str, ...]]] = [
    # Sessão
    (_READ, r"^/api/auth/me$", _ALL),
    # Estudantes (cadastro base): leitura com escopo; escrita só Secretaria
    (_READ, r"^/api/students(/\d+)?$", ("PARENT", "STUDENT", "TEACHER", "SECRETARY", "AEE", "DEV")),
    (_READ, r"^/api/students/\d+/(report-card|assessments|attendance)$", ("PARENT", "STUDENT", "TEACHER", "SECRETARY", "AEE", "DEV")),
    (_WRITE, r"^/api/students(/.*)?$", ("SECRETARY", "DEV")),
    # Responsáveis: leitura com escopo; escrita só Secretaria
    (_READ, r"^/api/parents(/\d+)?$", ("PARENT", "STUDENT", "SECRETARY", "AEE", "DEV")),
    (_WRITE, r"^/api/parents(/.*)?$", ("SECRETARY", "DEV")),
    # Portal da família
    (_READ, r"^/api/parent/dependents$", ("PARENT", "STUDENT", "SECRETARY", "AEE", "DEV")),
    (_READ, r"^/api/parent/announcements$", ("PARENT", "STUDENT", "SECRETARY", "DEV")),
    (("POST",), r"^/api/parent/announcements/\d+/read$", ("PARENT", "STUDENT", "DEV")),
    # Turmas
    (_READ, r"^/api/classrooms(/\d+)?$", _ALL),
    (_WRITE, r"^/api/classrooms(/.*)?$", ("SECRETARY", "DEV")),
    # Módulo docente: leitura para docentes e equipe; lançamentos só docente
    (_READ, r"^/api/(teacher|assessments)(/.*)?$", ("TEACHER", "SECRETARY", "AEE", "DEV")),
    (_WRITE, r"^/api/(teacher|assessments)(/.*)?$", ("TEACHER", "DEV")),
    # Secretaria: laudos também para a equipe AEE e o responsável vinculado (BE-18)
    (_READ, r"^/api/secretaria/students/\d+/medical-report(/.*)?$", ("SECRETARY", "AEE", "PARENT", "DEV")),
    (_READ, r"^/api/secretaria(/.*)?$", ("SECRETARY", "AEE", "DEV")),
    (_WRITE, r"^/api/secretaria(/.*)?$", ("SECRETARY", "DEV")),
    # Recursos Humanos
    (_READ, r"^/api/rh(/.*)?$", ("HR", "DEV")),
    (_WRITE, r"^/api/rh(/.*)?$", ("HR", "DEV")),
    # AEE — apoio ao professor regente
    (_ANY, r"^/api/aee/(teacher|inclusive-practices|final-strategy-reports)(/.*)?$", ("TEACHER", "AEE", "DEV")),
    # AEE — laudos (BE-18)
    (_READ, r"^/api/aee/students/\d+/medical-report(/.*)?$", ("AEE", "SECRETARY", "PARENT", "DEV")),
    # AEE — agendamentos, mensagens e documentos (escopo e regras de dono em access_control)
    (("GET", "POST"), r"^/api/aee/(appointments|messages|documents)(/.*)?$", ("AEE", "TEACHER", "PARENT", "STUDENT", "SECRETARY", "DEV")),
    (("PUT",), r"^/api/aee/appointments/\d+$", ("AEE", "TEACHER", "PARENT", "STUDENT", "DEV")),
    (("DELETE",), r"^/api/aee/messages/\d+$", ("AEE", "TEACHER", "PARENT", "STUDENT", "DEV")),
    (_WRITE, r"^/api/aee/(appointments|messages|documents)(/.*)?$", ("AEE", "DEV")),
    # AEE — consultas que a família também usa (com escopo)
    (_READ, r"^/api/aee/(catalog|slots|students|student-schedules|pei|pei-annual-reports)(/.*)?$", ("AEE", "TEACHER", "PARENT", "STUDENT", "SECRETARY", "DEV")),
    # AEE — demais consultas (equipe, sessões e relatórios)
    (_READ, r"^/api/aee(/.*)?$", ("AEE", "TEACHER", "SECRETARY", "DEV")),
    (_WRITE, r"^/api/aee(/.*)?$", ("AEE", "DEV")),
]


def get_allowed_roles(method: str, path: str) -> Optional[List[str]]:
    """Retorna os perfis autorizados para (método, caminho); ``None`` indica rota pública."""
    if is_public_route(method, path):
        return None
    m = method.upper()
    for methods, pattern, roles in PERMISSION_RULES:
        if m in methods and re.match(pattern, path):
            return list(roles)
    # Rotas não mapeadas exigem autenticação; o roteador responde 404 se não existirem.
    return list(VALID_ROLES)
