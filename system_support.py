"""Caminhos e bloqueio local para Linux e Windows."""

import os
from contextlib import contextmanager
from pathlib import Path

import psutil


def paths(home, windows, env):
    recomp = home / "Games/Recomp Library/bloodborne-pc"
    if windows:
        local = Path(env.get("LOCALAPPDATA") or home / "AppData/Local")
        roaming = Path(env.get("APPDATA") or home / "AppData/Roaming")
        roots = {
            "Recomp": recomp,
            "Windows": local / "bbport",
            "ShadPS4": roaming / "shadPS4",
        }
        backups = local / "LuaDeYharnam/backups"
    else:
        roots = {
            "Recomp": recomp,
            "Linux": home / ".local/share/bbport",
            "ShadPS4": home / ".local/share/shadPS4",
        }
        backups = home / ".local/share/lua-de-yharnam/backups"
    link = home / "Games/bloodborne-jogo"
    if link.is_symlink():
        location = link.resolve()
        if (
            location.parent.name == "games"
            and (location.parent.parent / "user/savedata").is_dir()
        ):
            roots["ShadPS4"] = location.parent.parent
    return roots, backups


def save_paths(roots):
    folders = {}
    for profile, root in roots.items():
        base = root / "user/savedata/1"
        standard = base / "CUSA00207/SPRJ0005"
        # Se houver várias regiões, não troque silenciosamente de personagem.
        matches = [
            p
            for p in base.glob("CUSA*/SPRJ0005")
            if (p / "userdata0000").is_file() and (p / "userdata0010").is_file()
        ]
        folders[profile] = (
            matches[0] if len(matches) == 1 and not standard.exists() else standard
        )
    return folders


def game_running():
    names = (
        "bloodborne",
        "play bloodborne",
        "shadps4",
        "bbport",
        "eboot.bin",
        "sdlps4",
    )
    try:
        for process in psutil.process_iter(["name"], ad_value=None):
            name = process.info.get("name") or ""
            if name.casefold().startswith(names):
                return True
    except (OSError, psutil.Error) as error:
        raise ValueError("Não foi possível verificar se o jogo está aberto.") from error
    return False


@contextmanager
def exclusive(path):
    """Trava liberada pelo sistema operacional mesmo se o editor fechar inesperadamente."""
    with path.open("a+b", buffering=0) as handle:
        if os.name == "nt":
            import msvcrt

            if os.fstat(handle.fileno()).st_size == 0:
                handle.write(b"\0")
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise ValueError(
                    "Outra gravação está em andamento ou o arquivo está inacessível."
                ) from error
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise ValueError("Outra gravação está em andamento.") from error
            yield
