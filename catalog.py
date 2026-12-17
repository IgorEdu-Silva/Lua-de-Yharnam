"""Catálogo de nomes, limites e encaixes lido localmente nos arquivos do jogador."""

import os
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

CLOSED = 0x80000000
PARAM = Path("param/gameparam/gameparam.parambnd.dcx")
TEXT = Path("msg/porbr/item.msgbnd.dcx")
MAX_SIZE = 64 * 1024**2


@dataclass(frozen=True)
class Catalog:
    goods: dict
    weapons: dict
    sockets: dict


def require(ok):
    if not ok:
        raise ValueError("Tabelas do jogo incompatíveis com o formato 1.09.")


def number(data, off):
    return struct.unpack_from("<I", data, off)[0]


def string(data, start):
    require(0 < start < len(data))
    for i in range(start, min(len(data) - 1, start + 1024), 2):
        if data[i : i + 2] == b"\0\0":
            return data[start:i].decode("utf-16le")
    raise ValueError("Texto do jogo incompleto.")


def binder(file):
    require(file.stat().st_size <= MAX_SIZE)
    packed = file.read_bytes()
    require(packed[:4] == b"DCX\0" and packed[40:44] == b"DFLT")
    size, n = struct.unpack_from(">II", packed, 28)
    require(64 <= size <= MAX_SIZE and n == len(packed) - 76)
    decoder = zlib.decompressobj()
    data = decoder.decompress(packed[76:], size + 1)
    require(
        decoder.eof
        and len(data) == size
        and data[:4] == b"BND4"
        and number(data, 32) == 36
    )
    count = number(data, 12)
    require(64 + 36 * count <= len(data) and count <= 4096)
    for i in range(count):
        length, off, key, loc = struct.unpack_from("<Q8xIII", data, 72 + 36 * i)
        require(off + length <= len(data))
        yield key, string(data, loc).split("\\")[-1], data[off : off + length]


def table(data, expected, stride):
    require(data[12:44].split(b"\0")[0] == expected)
    count = struct.unpack_from("<H", data, 10)[0]
    start = struct.unpack_from("<Q", data, 72)[0]
    require(
        count > 0 and 64 + count * 24 <= start and start + stride * count <= len(data)
    )
    for i in range(count):
        key, p = struct.unpack_from("<QQ", data, 64 + 24 * i)
        require(p == start + i * stride)
        yield key, data[p : p + stride]


def names(data):
    count, total, _, offset = struct.unpack_from("<IIIQ", data, 12)
    require(
        len(data) >= 40 + count * 16
        and offset + total * 8 <= len(data)
        and total <= 50000
    )
    out = {}
    for i in range(count):
        idx, first, last = struct.unpack_from("<III", data, 40 + 16 * i)
        require(first <= last and idx + last - first < total)
        for k in range(first, last + 1):
            loc = struct.unpack_from("<Q", data, offset + (idx + k - first) * 8)[0]
            if loc:
                value = string(data, loc).strip()
                if value and value.isprintable():
                    out[k] = value
    return out


def load(directory):
    root = Path(directory)
    if (root / "dvdroot_ps4").is_dir():
        root = root / "dvdroot_ps4"
    texts = {i: names(d) for i, _, d in binder(root / TEXT) if i in (10, 11)}
    ids = {"EquipParamGoods.param", "EquipParamWeapon.param", "WeaponGenParam.param"}
    params = {name: d for _, name, d in binder(root / PARAM) if name in ids}
    goods = {}
    for k, row in table(params["EquipParamGoods.param"], b"EQUIP_PARAM_GOODS_ST", 108):
        limit = struct.unpack_from("<H", row, 54)[0]
        if k in texts[10] and 1 <= limit <= 999:
            goods[k] = (texts[10][k], limit)
    weapons = {
        k: texts[11].get(k // 100000 * 100000) or texts[11].get(k)
        for k, _ in table(
            params["EquipParamWeapon.param"], b"EQUIP_PARAM_WEAPON_ST", 316
        )
    }
    sockets = {}
    for k, row in table(params["WeaponGenParam.param"], b"WEAPON_GEN_PARAM_ST", 48):
        if number(row, 0) != k or k not in weapons:
            continue
        shapes = tuple(number(row, 4 + 8 * j) for j in range(5))
        if all(s in (1, 2, 4, 8, 0x80000100, CLOSED) for s in shapes):
            sockets[k] = tuple(CLOSED if v == 0x80000100 else v for v in shapes)
    require(goods and sockets)
    return Catalog(goods, weapons, sockets)


def find_root(preferred=None):
    if preferred:
        return Path(preferred)
    choices = [
        Path.home() / "Games/bloodborne-jogo",
        Path.home() / "Games/Recomp Library/bloodborne-pc/game",
    ]
    if os.name == "nt":
        choices.append(
            Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData/Local")
            / "bbport/game"
        )
    else:
        choices.append(Path.home() / ".local/share/bbport/game")
    for p in choices:
        if (p / "dvdroot_ps4" / PARAM).is_file():
            return p / "dvdroot_ps4"
    return None
