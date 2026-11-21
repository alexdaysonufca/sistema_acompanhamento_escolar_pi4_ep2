"""
Controle de acesso por vínculo (reauditoria UX/QA — BE-02, BE-10, BE-24, BE-25).

A autorização acontece em duas camadas:

1. **Perfil** (`auth_service.PERMISSION_RULES`): quais perfis podem usar cada método e rota.
2. **Vínculo** (este módulo): restringe a família aos próprios dados.
   - `PARENT`  → somente os estudantes vinculados em `student_parent`;
   - `STUDENT` → somente o próprio registro.
   - Docentes e equipe escolar (`TEACHER`, `SECRETARY`, `HR`, `AEE`, `DEV`) não são
     restringidos por vínculo: o modelo de dados não associa docente a turma, e as escritas
     sensíveis já são limitadas por perfil.

Sem usuário autenticado (apenas no modo `demo`, explicitamente habilitado) nenhuma restrição
de vínculo é aplicada.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List, Optional, Set

FAMILY_ROLES = ("PARENT", "STUDENT")

# Papel gravado em agendamentos, mensagens e documentos do AEE para cada perfil do token.
AEE_ACTOR_ROLE = {
    "PARENT": "PARENT",
    "STUDENT": "STUDENT",
    "TEACHER": "TEACHER",
    "AEE": "AEE_TEACHER",
}

FORBIDDEN_MESSAGE = "Você não tem permissão para acessar dados deste estudante."


def forbidden(detail: str = FORBIDDEN_MESSAGE, error: Optional[str] = None) -> Dict[str, Any]:
    return {"error": error or detail, "mensagem": detail, "code": 403}


class AccessControl:
    """Resolve o escopo de dados do usuário autenticado."""

    def __init__(self, ctx: Any):
        self.ctx = ctx

    # ─── Identidade ────────────────────────────────────────────────────────────
    @staticmethod
    def role(user: Optional[Dict[str, Any]]) -> Optional[str]:
        return (user or {}).get("role")

    @staticmethod
    def subject_id(user: Optional[Dict[str, Any]]) -> Optional[int]:
        try:
            return int((user or {}).get("sub"))
        except (TypeError, ValueError):
            return None

    def is_family(self, user: Optional[Dict[str, Any]]) -> bool:
        return self.role(user) in FAMILY_ROLES

    # ─── Escopos ───────────────────────────────────────────────────────────────
    def student_scope(self, user: Optional[Dict[str, Any]]) -> Optional[Set[int]]:
        """Conjunto de estudantes acessíveis; ``None`` significa sem restrição por vínculo."""
        role = self.role(user)
        sub = self.subject_id(user)
        if role == "PARENT":
            return set(self.ctx.parent_repo.get_students(sub)) if sub else set()
        if role == "STUDENT":
            return {sub} if sub else set()
        return None

    def parent_scope(self, user: Optional[Dict[str, Any]]) -> Optional[Set[int]]:
        """Responsáveis acessíveis: o próprio (PARENT) ou os do estudante (STUDENT)."""
        role = self.role(user)
        sub = self.subject_id(user)
        if role == "PARENT":
            return {sub} if sub else set()
        if role == "STUDENT":
            if not sub:
                return set()
            conn = self.ctx.db.get_connection()
            try:
                rows = conn.execute(
                    "SELECT parent_id FROM student_parent WHERE student_id = ?", (sub,)
                ).fetchall()
            finally:
                conn.close()
            return {r["parent_id"] for r in rows}
        return None

    def can_access_student(self, user: Optional[Dict[str, Any]], student_id: Optional[int]) -> bool:
        scope = self.student_scope(user)
        return scope is None or (student_id is not None and student_id in scope)

    # ─── Filtros de listas ─────────────────────────────────────────────────────
    def owns_aee_record(self, user: Optional[Dict[str, Any]], item: Dict[str, Any], prefix: str) -> bool:
        """Registro do AEE criado pelo próprio usuário (``requester_*`` ou ``sender_*``)."""
        actor = AEE_ACTOR_ROLE.get(self.role(user) or "")
        return (
            actor is not None
            and item.get(f"{prefix}_role") == actor
            and item.get(f"{prefix}_id") is not None
            and item.get(f"{prefix}_id") == self.subject_id(user)
        )

    def list_filter(
        self,
        user: Optional[Dict[str, Any]],
        *,
        student_keys: Iterable[str] = ("student_id",),
        owner_prefix: Optional[str] = None,
    ) -> Optional[Callable[[List[Any]], List[Any]]]:
        """Filtro de resposta em lista para a família; ``None`` quando não há restrição."""
        scope = self.student_scope(user)
        if scope is None:
            return None
        keys = tuple(student_keys)

        def _filter(items: List[Any]) -> List[Any]:
            kept = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                sid = next((item.get(k) for k in keys if item.get(k) is not None), None)
                if sid in scope or (owner_prefix and self.owns_aee_record(user, item, owner_prefix)):
                    kept.append(item)
            return kept

        return _filter

    def parent_list_filter(self, user: Optional[Dict[str, Any]]) -> Optional[Callable[[List[Any]], List[Any]]]:
        scope = self.parent_scope(user)
        if scope is None:
            return None
        return lambda items: [
            i for i in items if isinstance(i, dict) and (i.get("parent_id") or i.get("id")) in scope
        ]
