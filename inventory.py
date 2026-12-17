"""Edição limitada aos registros já existentes no inventário do primeiro personagem."""

import struct
from dataclasses import dataclass

import savefile as sf
from catalog import CLOSED


@dataclass(frozen=True)
class Entry:
    slot: int
    name: str
    value: int
    minimum: int
    maximum: int
    offset: int
    base: int = 0
    record: int = 0
    equipped: tuple = ()
    reason: str = ""

    @property
    def weapon(self):
        return self.base != 0

    @property
    def editable(self):
        return not self.reason and self.minimum < self.maximum


def scan(data, catalog):
    hero = sf.parse(data)
    buf, index = data[sf.A], data[sf.B]
    start = hero.pos + 468
    sf.check(
        buf[start + 34028 : start + 34032] == b"FACE",
        "Inventário incompatível. A edição do personagem continua disponível.",
    )
    refs = struct.unpack_from("<4I", buf, hero.pos + 388)
    menu = struct.unpack_from("<4I", index, 0x11DC)
    result = {}
    # A seção de itens-chave começa logo após os 1.983 registros comuns.
    for slot in range(1983):
        off = start + slot * 16
        _, uid, code, count = struct.unpack_from("<4I", buf, off)
        if count == 0:
            continue
        if uid >> 24 == 0xB0 and code >> 24 == 0x40:
            key = code & 0xFFFFFF
            if uid & 0xFFFFFF != key or key not in catalog.goods:
                continue
            label, cap = catalog.goods[key]
            why = (
                "Unidade única"
                if cap == 1
                else ("Acima do limite base" if count > cap else "")
            )
            result[slot] = Entry(slot, label, count, 1, cap, off + 12, reason=why)
            continue
        if (
            uid >> 24 != 0x80
            or count != 1
            or code % 100
            or not catalog.weapons.get(code)
        ):
            continue
        base = code // 10000 * 10000
        if (
            not base
            or code - base > 1000
            or not all(base + i * 100 in catalog.sockets for i in range(11))
        ):
            continue
        variant = {0: "", 1: " • Estranha", 2: " • Perdida"}.get(base // 10000 % 10)
        if variant is None:
            continue
        label = catalog.weapons[code] + variant
        level = (code - base) // 100
        pair = struct.pack("<2I", uid, code)
        pos = buf.find(pair, 0, hero.pos - 148)
        equip = tuple(j for j, ref in enumerate(refs) if ref == uid)
        why = ""
        floor = 0
        if pos < 0 or pos + 60 > hero.pos - 148 or buf.count(pair) != 2 or pos % 4:
            why = "Registro ambíguo"
        elif any(menu[j] != code for j in equip):
            why = "Índice divergente"
        else:
            shapes = tuple(sf.u(buf, pos + 20 + 8 * j) for j in range(5))
            if shapes != catalog.sockets[code]:
                why = "Encaixes personalizados"
            else:
                for j, shape in enumerate(shapes):
                    if sf.u(buf, pos + 24 + 8 * j):
                        if shape == CLOSED:
                            why = "Gema incompatível"
                            break
                        # Never remove or transform an occupied socket.
                        for k in range(level - 1, -1, -1):
                            if catalog.sockets[base + 100 * k][j] != shape:
                                floor = max(floor, k + 1)
                                break
        result[slot] = Entry(
            slot, label, level, floor, 10, off + 8, base, pos, equip, why
        )
    return result


def apply(data, changes, catalog):
    sf.check(
        catalog is not None, "Selecione a pasta do jogo antes de editar o inventário."
    )
    entries = scan(data, catalog)
    buf, index = bytearray(data[sf.A]), bytearray(data[sf.B])
    for slot, value in changes.items():
        sf.check(
            type(slot) is int and slot in entries,
            "O registro não está mais no inventário.",
        )
        e = entries[slot]
        sf.check(
            e.editable and type(value) is int and e.minimum <= value <= e.maximum,
            f"Valor inválido ou registro protegido para {e.name}.",
        )
        if not e.weapon:
            sf.put(buf, e.offset, value)
            continue
        code = e.base + 100 * value
        for j, new_shape in enumerate(catalog.sockets[code]):
            loc = e.record + 20 + 8 * j
            if sf.u(buf, loc) != new_shape:
                sf.check(
                    not sf.u(buf, loc + 4),
                    "Remova a gema no jogo antes de reduzir o reforço.",
                )
                sf.put(buf, loc, new_shape)
        sf.put(buf, e.record + 4, code)
        sf.put(buf, e.offset, code)
        for j in e.equipped:
            sf.put(index, 0x11DC + 4 * j, code)
    changed = {**data, sf.A: bytes(buf), sf.B: bytes(index)}
    after = scan(changed, catalog)
    sf.check(
        after.keys() == entries.keys()
        and all(
            after[i].value == changes.get(i, e.value)
            and after[i].reason == e.reason
            and after[i].name == e.name
            and after[i].equipped == e.equipped
            for i, e in entries.items()
        ),
        "Falha ao conferir o inventário. Nenhum arquivo foi alterado.",
    )
    return changed
