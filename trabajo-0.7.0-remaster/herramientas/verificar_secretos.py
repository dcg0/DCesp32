#!/usr/bin/env python3
"""Detecta credenciales plausibles antes de que entren al repositorio.

El comprobador evita imprimir el contenido coincidente: solo informa ruta y línea.
Está pensado como barrera preventiva, no como sustituto de secret scanning del
proveedor ni como prueba de que un repositorio esté libre de secretos.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

# Patrones de proveedores y credenciales con prefijos reconocibles.
KNOWN_SECRET = re.compile(
    r"(?i)(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{20,}|"
    r"xox[baprs]-[0-9A-Za-z-]{16,}|eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}\.)"
)
ASSIGNMENT = re.compile(
    r"(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|"
    r"password|passwd|secret|private[_-]?key)\b\s*(?:=|:)\s*([\"'])([^\"']{12,})\2"
)
PLACEHOLDER = re.compile(
    r"(?i)^(?:change[-_ ]?me|changeme|example|sample|dummy|placeholder|password|"
    r"your[-_ ]?(?:key|token|secret|password)|<[^>]+>|\$\{[^}]+\}|\{[^}]+\})$"
)
SKIP_PARTS = {".git", "node_modules", "build", "dist", "target", ".venv", "venv"}


def tracked_files(root: Path) -> list[Path]:
    try:
        names = subprocess.check_output(
            ["git", "-C", str(root), "ls-files", "-z"], text=False
        ).split(b"\0")
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"No se pudo listar archivos versionados: {exc}") from exc
    return [root / os_name.decode("utf-8", "replace") for os_name in names if os_name]


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    findings: list[tuple[Path, int, str]] = []
    for path in tracked_files(root):
        if any(part in SKIP_PARTS for part in path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            if KNOWN_SECRET.search(line):
                findings.append((path.relative_to(root), line_no, "prefijo de credencial"))
                continue
            match = ASSIGNMENT.search(line)
            if match and not PLACEHOLDER.fullmatch(match.group(3).strip()):
                findings.append((path.relative_to(root), line_no, "asignación de credencial"))

    if findings:
        print("Posibles credenciales detectadas (valores omitidos):")
        for path, line_no, reason in findings:
            print(f"- {path}:{line_no} ({reason})")
        return 1
    print("OK: no se detectaron credenciales plausibles en archivos versionados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
