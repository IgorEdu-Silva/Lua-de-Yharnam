"""Gera e testa o pacote do sistema atual. Nenhuma operação de publicação."""

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
NAME = "LuaDeYharnam"
WINDOWS = sys.platform == "win32"


def run(args, **kwargs):
    print(">", *args, flush=True)
    subprocess.run([str(v) for v in args], check=True, **kwargs)


def icon(work):
    from PIL import Image
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    pix = QImage(512, 512, QImage.Format_RGBA8888)
    pix.fill(0)
    painter = QPainter(pix)
    renderer = QSvgRenderer(str(ROOT / "lua.svg"))
    renderer.render(painter)
    painter.end()
    if not renderer.isValid() or not pix.save(str(work / "lua.png")):
        raise RuntimeError("Falha ao preparar o ícone.")
    if WINDOWS:
        with Image.open(work / "lua.png") as img:
            img.save(
                work / "lua.ico", sizes=[(k, k) for k in (16, 24, 32, 48, 64, 128, 256)]
            )


def appimage_asset(project, filename, work):
    # Só se conecta ao GitHub para ler os dois binários oficiais de empacotamento.
    target = work / filename
    with urllib.request.urlopen(
        f"https://api.github.com/repos/AppImage/{project}/releases/tags/continuous",
        timeout=35,
    ) as res:
        assets = json.load(res)["assets"]
    asset = next(entry for entry in assets if entry["name"] == filename)
    url = asset["browser_download_url"]
    if not url.startswith(f"https://github.com/AppImage/{project}/releases/download/"):
        raise ValueError("Origem inesperada para o AppImage.")
    with urllib.request.urlopen(url, timeout=90) as res, target.open("wb") as f:
        shutil.copyfileobj(res, f)
    if "sha256:" + hashlib.sha256(target.read_bytes()).hexdigest() != asset.get(
        "digest"
    ):
        raise ValueError(f"SHA-256 inválido para {filename}.")
    target.chmod(0o755)
    return target


def appimage(work, output):
    bundle = work / "Lua.AppDir"
    bundle.mkdir()
    shutil.move(work / "output" / NAME, bundle / "app")
    shutil.copyfile(work / "lua.png", bundle / "lua.png")
    (bundle / "lua.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Lua de Yharnam\n"
        "Exec=LuaDeYharnam\nIcon=lua\nCategories=Utility;\nTerminal=false\n",
        encoding="utf-8",
    )
    app = bundle / "AppRun"
    app.write_text(
        '#!/bin/sh\nexec "$(dirname "$0")/app/LuaDeYharnam" "$@"\n', encoding="utf-8"
    )
    app.chmod(0o755)
    tool = os.getenv("APPIMAGETOOL")
    runtime = os.getenv("APPIMAGE_RUNTIME")
    if not tool:
        image = appimage_asset("appimagetool", "appimagetool-x86_64.AppImage", work)
        run([image, "--appimage-extract"], cwd=work, stdout=subprocess.DEVNULL)
        tool = work / "squashfs-root/AppRun"
    if not runtime:
        runtime = appimage_asset("type2-runtime", "runtime-x86_64", work)
    run(
        [tool, "--no-appstream", "--runtime-file", runtime, bundle, output],
        env={**os.environ, "ARCH": "x86_64"},
    )
    output.chmod(0o755)


def main():
    if (
        sys.platform not in {"linux", "win32"}
        or platform.machine().lower() not in {"amd64", "x86_64"}
        or sys.maxsize < 2**32
    ):
        raise SystemExit("Use Linux ou Windows x86-64 com Python de 64 bits.")
    os.chdir(ROOT)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    run([sys.executable, "-B", "-m", "unittest", "-v"])
    run([sys.executable, "-B", "editor.py", "--self-test"], timeout=45)
    DIST.mkdir(exist_ok=True)
    filename = NAME + ("-Windows-x64.exe" if WINDOWS else "-Linux-x86_64.AppImage")
    with tempfile.TemporaryDirectory(prefix="lua-build-", dir=ROOT) as folder:
        work = Path(folder)
        icon(work)
        cmd = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--noupx",
            "--windowed",
            "--name",
            NAME,
            "--specpath",
            work,
            "--distpath",
            work / "output",
            "--workpath",
            work / "build",
            "--add-data",
            f"{ROOT / 'lua.svg'}{os.pathsep}.",
            "--hidden-import",
            "PySide6.QtSvg",
        ]
        if WINDOWS:
            cmd.extend(["--onefile", "--icon", work / "lua.ico"])
        else:
            cmd.append("--onedir")
        run([*cmd, ROOT / "editor.py"])
        output = work / filename
        if WINDOWS:
            shutil.move(work / "output" / (NAME + ".exe"), output)
            run([output, "--self-test"], timeout=90)
        else:
            appimage(work, output)
            run([output, "--appimage-extract-and-run", "--self-test"], timeout=90)
        output.replace(DIST / filename)
    digest = hashlib.sha256((DIST / filename).read_bytes()).hexdigest()
    (DIST / (filename + ".sha256")).write_text(
        f"{digest}  {filename}\n", encoding="ascii"
    )
    print("Pacote verificado em", DIST / filename)


if __name__ == "__main__":
    main()
