#!/usr/bin/env python3
"""
Lista registros de frequência "órfãos" (BE-11): lançamentos de um estudante sem matrícula ativa ou,
quando a disciplina tem grade cadastrada, sem matrícula ativa em nenhuma turma que tenha essa
disciplina. Até a correção do BE-11, a chamada em lote aceitava estudantes de outras turmas; este
script aponta o que ficou gravado antes da correção.

Somente leitura: o banco é aberto em modo `ro` e nada é alterado.

Uso:
    python scripts/verificar_frequencia_orfa.py
    python scripts/verificar_frequencia_orfa.py --db caminho/para/school.db
Código de saída: 0 sem órfãos, 1 com órfãos, 2 se o banco não for encontrado.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[1] / "backend" / "src" / "infrastructure" / "school.db"

QUERY = """
SELECT a.attendance_id, a.attendance_date, a.subject, s.student_id, s.name, s.registration
FROM attendance a
JOIN students s ON s.student_id = a.student_id
WHERE NOT EXISTS (
    -- sem nenhuma matrícula ativa
    SELECT 1 FROM classroom_enrollments ce WHERE ce.student_id = a.student_id AND ce.status = 'ACTIVE'
)
OR (
    -- a disciplina tem grade cadastrada, mas em nenhuma turma em que o estudante está matriculado
    EXISTS (SELECT 1 FROM classroom_schedules cs WHERE cs.subject = a.subject)
    AND NOT EXISTS (
        SELECT 1
        FROM classroom_enrollments ce
        JOIN classroom_schedules cs ON cs.classroom_id = ce.classroom_id AND cs.subject = a.subject
        WHERE ce.student_id = a.student_id AND ce.status = 'ACTIVE'
    )
)
ORDER BY s.name, a.subject, a.attendance_date
"""


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="arquivo SQLite (padrão: banco do backend)")
    args = parser.parse_args()
    if not args.db.exists():
        print(f"Banco não encontrado: {args.db}")
        return 2

    conn = sqlite3.connect(f"file:{args.db.as_posix()}?mode=ro", uri=True)
    try:
        rows = conn.execute(QUERY).fetchall()
    finally:
        conn.close()

    if not rows:
        print("Nenhum registro de frequência órfão encontrado.")
        return 0
    print(f"{len(rows)} registro(s) de frequência sem matrícula ativa em turma com a disciplina:")
    for att_id, att_date, subject, student_id, name, registration in rows:
        print(f"  #{att_id:<5} {att_date}  {subject:<14} {name} (id {student_id}, matrícula {registration})")
    print("Revise com a coordenação antes de excluir (DELETE /api/teacher/attendance/{id}).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
