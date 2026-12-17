"""Leitura e gravação local do primeiro personagem, formato SPRJ0005 1.09."""

import hashlib
import json
import os
import re
import stat
import struct
import tempfile
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import system_support

HOME = Path.home()
ROOTS, BACKUPS = system_support.paths(HOME, os.name == "nt", os.environ)
DIRS = system_support.save_paths(ROOTS)
A, B = "userdata0000", "userdata0010"
LABELS = [
    "Vitalidade",
    "Resistência",
    "Força",
    "Habilidade",
    "Matiz de sangue",
    "Arcano",
    "Ecos de Sangue",
]
OFF = [104, 96, 80, 72, 64, 56, 20]
# Posições relativas ao início UTF-16 do nome. Referência: Noxde/Bloodborne-save-editor, offsets.json.
# Valores base por atributo: bloodborne-wiki.com/2015/05/{vitality,endurance}.html
HP = [
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    511,
    530,
    552,
    573,
    594,
    616,
    638,
    658,
    682,
    698,
    718,
    742,
    766,
    792,
    821,
    849,
    878,
    908,
    938,
    970,
    1001,
    1034,
    1066,
    1100,
    1123,
    1147,
    1170,
    1193,
    1216,
    1239,
    1261,
    1283,
    1304,
    1325,
    1346,
    1366,
    1386,
    1405,
    1424,
    1442,
    1458,
    1474,
    1489,
    1500,
    1508,
    1517,
    1526,
    1535,
    1544,
    1553,
    1562,
    1571,
    1580,
    1588,
    1597,
    1606,
    1615,
    1623,
    1632,
    1641,
    1649,
    1658,
    1666,
    1675,
    1683,
    1692,
    1700,
    1709,
    1717,
    1725,
    1734,
    1742,
    1750,
    1758,
    1767,
    1775,
    1783,
    1791,
    1799,
    1807,
    1814,
    1822,
    1830,
    1837,
    1845,
    1852,
    1860,
    1867,
    1874,
    1881,
    1888,
    1894,
    1900,
]
ST = (
    [0] * 8
    + [
        88,
        90,
        91,
        93,
        95,
        97,
        98,
        100,
        102,
        104,
        106,
        108,
        110,
        112,
        115,
        117,
        119,
        121,
        124,
        126,
        129,
        131,
        133,
        136,
        139,
        141,
        144,
        146,
        149,
        152,
        154,
        157,
    ]
    + [160 + (i - 40) // 6 for i in range(40, 99)]
    + [170]
)
ORIGINS = [
    (10, 9, 12, 10, 9, 10),
    (14, 11, 11, 10, 7, 7),
    (9, 14, 9, 13, 6, 9),
    (12, 11, 15, 9, 6, 7),
    (9, 12, 9, 15, 7, 8),
    (10, 10, 14, 13, 7, 6),
    (7, 8, 9, 13, 14, 9),
    (10, 12, 10, 9, 5, 14),
    (10, 9, 10, 9, 7, 9),
]


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def u(b, i):
    return struct.unpack_from("<I", b, i)[0]


def put(b, i, x):
    struct.pack_into("<I", b, i, x)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def level(v):
    return sum(v[:6]) - 50


@dataclass(frozen=True)
class Hero:
    name: str
    pos: int
    values: tuple
    origin: int

    @property
    def minimum(self):
        return ORIGINS[self.origin] + (0,)


def parse(d):
    """Cruza nome e nível com o índice do menu para localizar um único registro."""
    x, y = d[A], d[B]
    check(
        len(x) == 1310720
        and len(y) == 262144
        and u(x, 0) == 65
        and u(y, 0) == 26
        and y[0x10D0:0x10D4] == b"FACE",
        "Formato de save incompatível.",
    )
    key = y[0x1096:0x10B6]
    name = key.decode("utf-16le").split("\0")[0]
    check(name and name.isprintable(), "Primeiro personagem ausente ou inválido.")
    pos = x.find(key)
    found = []
    while pos != -1:
        if 148 <= pos < len(x) - 40:
            v = tuple(u(x, pos - n) for n in OFF)
            origin = x[pos + 38]
            if (
                origin < len(ORIGINS)
                and all(lo <= n <= 99 for lo, n in zip(ORIGINS[origin], v))
                and level(v) == u(x, pos - 24) == u(y, 0x10B8)
                and v[-1] <= 999999999
            ):
                found.append(Hero(name, pos, v, origin))
        pos = x.find(key, pos + 1)
    check(
        len(found) == 1,
        "Os arquivos do personagem e do menu não conferem. Feche o jogo e recarregue.",
    )
    return found[0]


def edit(d, values):
    h = parse(d)
    v = tuple(values)
    check(
        len(v) == 7
        and all(
            type(n) == int and lo <= n <= hi
            for lo, n, hi in zip(h.minimum, v, [99] * 6 + [999999999])
        ),
        "Valor fora do limite permitido.",
    )
    x, y = bytearray(d[A]), bytearray(d[B])
    for n, off in zip(v, OFF):
        put(x, h.pos - off, n)
    for j, (table, off) in enumerate(((HP, 148), (ST, 120))):
        if v[j] == h.values[j]:
            continue
        i = h.pos - off
        cur, cap, base = struct.unpack_from("<3I", x, i)
        check(
            base == table[h.values[j]] and 0 <= cur <= cap and base <= cap <= base * 2,
            "Vida ou vigor incompatível. Nenhum valor foi gravado.",
        )
        new = table[v[j]]
        limit = round(cap * new / base)
        struct.pack_into("<3I", x, i, round(cur * limit / cap), limit, new)
    put(x, h.pos - 24, level(v))
    put(y, 0x10B8, level(v))
    result = {**d, A: bytes(x), B: bytes(y)}
    check(parse(result).values == v, "Erro ao validar a edição.")
    return result


def read(k):
    p = DIRS[k]
    check(p.is_dir() and not p.is_symlink(), "Pasta do save indisponível.")
    d = {}
    for f in p.iterdir():
        if not re.fullmatch(r"(userdata|backup)\d{4}", f.name):
            continue
        check(
            f.is_file() and not f.is_symlink() and f.stat().st_size <= 2**21,
            "Arquivo inesperado na pasta de saves.",
        )
        d[f.name] = f.read_bytes()
    check(A in d and B in d, "Save incompleto.")
    return d


def guard():
    check(
        not system_support.game_running(),
        "Feche Bloodborne e o emulador antes de gravar ou restaurar.",
    )


@contextmanager
def lock():
    BACKUPS.mkdir(parents=True, exist_ok=True, mode=0o700)
    with system_support.exclusive(BACKUPS / ".lock"):
        yield


def backup_folder(k):
    """Separa pastas diferentes selecionadas no mesmo perfil."""
    key = digest(os.fsencode(os.path.normcase(DIRS[k].resolve())))[:16]
    return BACKUPS / k / key


def unpack(k, path):
    check(path.parent == backup_folder(k) and not path.is_symlink(), "Backup inválido.")
    with zipfile.ZipFile(path) as z:
        check(
            sum(i.file_size for i in z.infolist()) < 64000000,
            "Tamanho de backup inesperado.",
        )
        meta = json.loads(z.read("dados.json"))
        check(meta["perfil"] == k, "Este backup é de outro perfil.")
        d = {n: z.read(n) for n in meta["sha256"]}
        check(
            all(digest(data) == meta["sha256"][n] for n, data in d.items()),
            "Backup danificado.",
        )
        parse(d)
        return d


def backup(k, d):
    h = parse(d)
    folder = backup_folder(k)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = folder / (
        datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f") + f"_Nv{level(h.values)}.zip"
    )
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as z:
        for n, b in d.items():
            z.writestr(n, b)
        z.writestr(
            "dados.json",
            json.dumps({"perfil": k, "sha256": {n: digest(b) for n, b in d.items()}}),
        )
    with path.open("r+b") as f:
        os.fsync(f.fileno())
    check(unpack(k, path) == d, "Falha ao verificar o backup.")
    return path


def replace(f, data):
    pending = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=f.parent, prefix=".lua-", delete=False
        ) as out:
            pending = Path(out.name)
            out.write(data)
            out.flush()
            if os.name != "nt":
                os.fchmod(out.fileno(), stat.S_IMODE(f.stat().st_mode) & 0o777)
            os.fsync(out.fileno())
        os.replace(pending, f)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def commit(k, old, values=None, restore=None, changes=None, catalog=None):
    """Valida o snapshot, cria o backup e tenta reverter gravações parciais."""
    with lock():
        guard()
        check(
            read(k) == old,
            "O save mudou desde a leitura. Recarregue antes de continuar.",
        )
        if restore is None:
            new = edit(old, values) if values is not None else old
            if changes:
                import inventory

                new = inventory.apply(new, changes, catalog)
        else:
            target = unpack(k, restore)
            check(
                all(
                    old.get(n) == target.get(n)
                    for n in set(old) | set(target)
                    if n.startswith("userdata") and n not in (A, B)
                ),
                "Outros personagens mudaram. Restauração bloqueada para protegê-los.",
            )
            new = {**old, A: target[A], B: target[B]}
        check(old != new, "O save já contém esses valores.")
        path = backup(k, old)
        guard()
        check(read(k) == old, "O jogo alterou o save. Recarregue antes de continuar.")
        done = []
        try:
            for n in (A, B):
                if new[n] != old[n]:
                    replace(DIRS[k] / n, new[n])
                    done.append(n)
            check(read(k) == new, "Falha na conferência da gravação.")
        except Exception as exc:
            for n in reversed(done):
                f = DIRS[k] / n
                if f.read_bytes() == new[n]:
                    replace(f, old[n])
            raise ValueError(
                f"Gravação interrompida. Confira o backup em {path}.\n{exc}"
            ) from exc
        return path
