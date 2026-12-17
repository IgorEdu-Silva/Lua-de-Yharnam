"""Cria um lançador no menu do Linux para esta cópia do editor."""

import os
import sys
from pathlib import Path


def quoted(path):
    raw = str(path)
    if any(c in raw for c in "\n\r\t"):
        raise ValueError("Caminho incompatível com o formato Desktop Entry.")
    escaped = "".join("\\" + c if c in '\\"$`' else c for c in raw)
    return '"' + escaped.replace("\\", "\\\\").replace("%", "%%") + '"'


def main():
    if not sys.platform.startswith("linux"):
        raise SystemExit(
            "No Windows, use iniciar-windows.cmd ou crie um atalho para o arquivo .exe."
        )
    root = Path(__file__).resolve().parent
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    entry = data / "applications/lua-de-yharnam-local.desktop"
    entry.parent.mkdir(exist_ok=True, parents=True)
    icon = str(root / "lua.svg").replace("\\", "\\\\")
    content = f"""[Desktop Entry]
Type=Application
Name=Lua de Yharnam (local)
GenericName=Editor de saves de Bloodborne
Exec={quoted(sys.executable)} -B {quoted(root / "editor.py")}
Icon={icon}
Terminal=false
Categories=Utility;
Keywords=Bloodborne;Recomp;ShadPS4;
"""
    entry.write_text(content, encoding="utf-8")
    print(f"Atalho criado em {entry}")


if __name__ == "__main__":
    main()
