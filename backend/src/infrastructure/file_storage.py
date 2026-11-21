"""
Armazenamento local seguro de laudos e atestados médicos (sem dependências externas).
Compatível com recepção JSON (Base64) via BaseHTTPRequestHandler e download binário.
"""
from __future__ import annotations

import base64
import hashlib
import re
import uuid
from pathlib import Path
from typing import Dict, Tuple

MAX_MEDICAL_REPORT_BYTES = 5 * 1024 * 1024  # 5 MB

ALLOWED_MIME_TYPES: Dict[str, str] = {
    "application/pdf": ".pdf",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
}

ALLOWED_DOCUMENT_MIME_TYPES: Dict[str, str] = {
    **ALLOWED_MIME_TYPES,
    "text/plain": ".txt",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
}


def sanitize_filename(file_name: str) -> str:
    """Remove diretórios e caracteres inseguros preservando nome legível."""
    base = Path(file_name or "").name.strip()
    cleaned = re.sub(r"[^a-zA-Z0-9._-]", "_", base)
    return cleaned or "laudo_medico"


def normalize_mime_type(mime_type: str) -> str:
    """Normaliza tipos MIME equivalentes (ex.: image/jpg -> image/jpeg)."""
    norm = (mime_type or "").split(";")[0].strip().lower()
    if norm == "image/jpg":
        return "image/jpeg"
    return norm


def _validate_magic_bytes(raw_bytes: bytes, mime_type: str) -> None:
    """Confere assinatura binária básica para evitar arquivos mascarados."""
    if mime_type == "application/pdf":
        if not raw_bytes.startswith(b"%PDF-"):
            raise ValueError("Conteúdo não corresponde a um documento PDF válido.")
    elif mime_type == "image/png":
        if not raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Conteúdo não corresponde a uma imagem PNG válida.")
    elif mime_type == "image/jpeg":
        if not raw_bytes.startswith(b"\xff\xd8\xff"):
            raise ValueError("Conteúdo não corresponde a uma imagem JPEG válida.")
    elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        if not raw_bytes.startswith(b"PK\x03\x04"):
            raise ValueError("Conteúdo não corresponde a um documento DOCX válido.")
    elif mime_type == "text/plain":
        try:
            raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Arquivo TXT deve utilizar codificação UTF-8 válida.") from exc


def decode_base64_payload(content_base64: str) -> bytes:
    """Decodifica string Base64 (aceitando data URL opcional) para bytes brutos."""
    if not content_base64 or not isinstance(content_base64, str):
        raise ValueError("Conteúdo do arquivo (content_base64) é obrigatório.")

    raw_b64 = content_base64.strip()
    if raw_b64.startswith("data:") and "," in raw_b64:
        raw_b64 = raw_b64.split(",", 1)[1]

    try:
        decoded = base64.b64decode(raw_b64, validate=True)
    except Exception as exc:
        raise ValueError("Conteúdo Base64 inválido para o anexo médico.") from exc

    if not decoded:
        raise ValueError("O arquivo enviado está vazio.")
    if len(decoded) > MAX_MEDICAL_REPORT_BYTES:
        raise ValueError("O arquivo excede o tamanho máximo permitido de 5 MB.")
    return decoded


class MedicalReportStorage:
    """Gerencia gravação, leitura e remoção segura de laudos médicos em disco."""

    def __init__(self, base_dir: Path | str | None = None):
        if base_dir is None:
            default_root = Path(__file__).resolve().parents[2] / "uploads" / "medical_reports"
            self.base_dir = default_root
        else:
            self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _save_binary_file(
        self,
        *,
        owner_kind: str,
        owner_id: int,
        file_name: str,
        mime_type: str,
        content_base64: str,
        allowed_mimes: Dict[str, str],
        unsupported_msg: str,
    ) -> Tuple[str, str, str, int, str]:
        """Valida assinatura binária e grava anexo em disco com isolamento contra path traversal."""
        norm_mime = normalize_mime_type(mime_type)
        if norm_mime not in allowed_mimes:
            raise ValueError(unsupported_msg)

        raw_bytes = decode_base64_payload(content_base64)
        _validate_magic_bytes(raw_bytes, norm_mime)

        safe_name = sanitize_filename(file_name)
        ext = allowed_mimes[norm_mime]
        if not safe_name.lower().endswith(ext) and not (ext == ".jpg" and safe_name.lower().endswith(".jpeg")):
            safe_name = f"{safe_name}{ext}"

        kind_slug = owner_kind.strip().lower()
        sub_dir = self.base_dir / kind_slug / str(int(owner_id))
        sub_dir.mkdir(parents=True, exist_ok=True)

        stored_file = f"{uuid.uuid4().hex}_{safe_name}"
        full_path = (sub_dir / stored_file).resolve()
        if not full_path.is_relative_to(self.base_dir.resolve()):
            raise ValueError("Caminho de arquivo inválido.")

        full_path.write_bytes(raw_bytes)
        digest = hashlib.sha256(raw_bytes).hexdigest()
        rel_path = str(full_path.relative_to(self.base_dir.resolve())).replace("\\", "/")
        return safe_name, norm_mime, rel_path, len(raw_bytes), digest

    def save_report(
        self,
        *,
        owner_kind: str,
        owner_id: int,
        file_name: str,
        mime_type: str,
        content_base64: str,
    ) -> Tuple[str, str, str, int, str]:
        """Valida e grava laudo médico (PDF/PNG/JPEG), retornando metadados."""
        return self._save_binary_file(
            owner_kind=owner_kind,
            owner_id=owner_id,
            file_name=file_name,
            mime_type=mime_type,
            content_base64=content_base64,
            allowed_mimes=ALLOWED_MIME_TYPES,
            unsupported_msg="Tipo de arquivo não suportado. Envie PDF (application/pdf), PNG (image/png) ou JPEG (image/jpeg).",
        )

    def save_shared_document(
        self,
        *,
        owner_id: int,
        file_name: str,
        mime_type: str,
        content_base64: str,
    ) -> Tuple[str, str, str, int, str]:
        """Valida e grava documento/material didático do módulo AEE (PDF/PNG/JPEG/TXT/DOCX)."""
        return self._save_binary_file(
            owner_kind="aee_shared_documents",
            owner_id=owner_id,
            file_name=file_name,
            mime_type=mime_type,
            content_base64=content_base64,
            allowed_mimes=ALLOWED_DOCUMENT_MIME_TYPES,
            unsupported_msg="Formato não suportado para documento AEE. Envie PDF, PNG, JPEG, TXT ou DOCX.",
        )

    def read_report(self, storage_path: str) -> bytes:
        """Lê os bytes de um laudo armazenado validando limites do diretório base."""
        base_resolved = self.base_dir.resolve()
        target = (base_resolved / storage_path).resolve()
        if not target.is_relative_to(base_resolved) or not target.is_file():
            raise FileNotFoundError("Arquivo de laudo médico não encontrado em disco.")
        return target.read_bytes()

    def delete_report(self, storage_path: str) -> bool:
        """Remove o arquivo físico do disco caso exista dentro do diretório base."""
        base_resolved = self.base_dir.resolve()
        target = (base_resolved / storage_path).resolve()
        if target.is_relative_to(base_resolved) and target.is_file():
            target.unlink()
            return True
        return False
