"""Casos artificiais. Os testes não dependem de uma instalação do jogo."""

import os
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtCore import QTimer

import catalog
import editor
import inventory
import savefile as sf
from test_editor import editor_settings, fixture

POS = 0x9000
START = POS + 468
BASE = 7000000
UID = 0x80800050
C = catalog.CLOSED


def sample_catalog():
    levels = {BASE + 100 * v: "Lâmina de teste" for v in range(11)}
    layouts = {
        k: tuple(1 if k >= BASE + 100 * i else C for i in (1, 3, 6, 12, 15))
        for k in levels
    }
    return catalog.Catalog(
        {1000: ("Frasco de teste", 20), 1110: ("Pílula", 10), 120: ("Único", 1)},
        levels,
        layouts,
    )


def sample():
    data = fixture()
    x, y = bytearray(data[sf.A]), bytearray(data[sf.B])
    x[START + 34028 : START + 34032] = b"FACE"
    for idx, uid, code, num in [
        (0, UID, BASE + 300, 1),
        (1, UID + 1, BASE + 300, 1),
        (2, 0xB00003E8, 0x400003E8, 8),
        (3, 0xB0000456, 0x40000456, 2),
        (4, 0xB0000078, 0x40000078, 1),
    ]:
        struct.pack_into("<4I", x, START + idx * 16, idx + 64, uid, code, num)
        if idx < 2:
            at = 2048 + 60 * idx
            struct.pack_into("<II", x, at, uid, code)
            for j, val in enumerate(sample_catalog().sockets[code]):
                sf.put(x, at + 20 + 8 * j, val)
    sf.put(x, POS + 388, UID)
    sf.put(y, 0x11DC, BASE + 300)
    return {**data, sf.A: bytes(x), sf.B: bytes(y)}


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.c = sample_catalog()
        self.data = sample()

    def modify(self, changes):
        return inventory.apply(self.data, changes, self.c)

    def test_stack_only(self):
        out = self.modify({2: 20})
        expected = bytearray(self.data[sf.A])
        sf.put(expected, START + 2 * 16 + 12, 20)
        self.assertEqual(out, {**self.data, sf.A: bytes(expected)})

    def test_every_level_and_duplicate_instances(self):
        for v in range(11):
            new = self.modify({0: v, 2: 10, 3: 9})
            rows = inventory.scan(new, self.c)
            self.assertEqual(rows[0].value, v)
            self.assertEqual(rows[1].value, 3)
            self.assertEqual(sf.u(new[sf.B], 0x11DC), BASE + v * 100)
            self.assertEqual(sf.u(new[sf.A], 2048 + 36), 1 if v >= 6 else C)
            self.assertEqual(
                inventory.apply(new, {0: 3, 2: 8, 3: 2}, self.c), self.data
            )
        self.assertEqual(self.modify({1: 10})[sf.B], self.data[sf.B])

    def test_occupied_socket(self):
        buf = bytearray(self.data[sf.A])
        sf.put(buf, 2048 + 32, 0xC0800053)
        self.data[sf.A] = bytes(buf)
        self.assertEqual(inventory.scan(self.data, self.c)[0].minimum, 3)
        with self.assertRaises(ValueError):
            self.modify({0: 2})
        self.assertEqual(sf.u(self.modify({0: 10})[sf.A], 2080), 0xC0800053)

    def test_reject_ambiguous(self):
        buf = bytearray(self.data[sf.A])
        buf[4096:4104] = buf[2048:2056]
        self.data[sf.A] = bytes(buf)
        with self.assertRaises(ValueError):
            self.modify({0: 4})

    def test_bad_index(self):
        buf = bytearray(self.data[sf.B])
        sf.put(buf, 0x11DC, BASE)
        self.data[sf.B] = bytes(buf)
        with self.assertRaises(ValueError):
            self.modify({0: 4})

    def test_limits(self):
        for change in [
            {0: 11},
            {0: -1},
            {2: 0},
            {2: 21},
            {4: 1},
            {4: 3},
            {3: True},
            {3: 1.5},
            {15: 1},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.modify(change)

    def test_defensive_read(self):
        with self.assertRaises(ValueError):
            inventory.scan(fixture(), self.c)
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample"
            p.write_bytes(b"not a binder")
            with self.assertRaises(ValueError):
                list(catalog.binder(p))

    def test_ui_transaction(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        profile = root / "slot"
        profile.mkdir()
        for k, v in self.data.items():
            (profile / k).write_bytes(v)
        for ctx in [
            patch.object(sf, "DIRS", {"Teste": profile}),
            patch.object(sf, "BACKUPS", root / "backups"),
            patch.object(sf, "guard"),
            patch.object(catalog, "find_root", return_value=root),
            patch.object(catalog, "load", return_value=self.c),
            patch.object(editor, "QSettings", lambda *_: editor_settings(root)),
        ]:
            self.enterContext(ctx)
        app = editor.QApplication.instance() or editor.app()
        w = editor.Editor()
        self.addCleanup(w.deleteLater)
        w.show()
        app.processEvents()
        self.assertEqual(w.tabs.count(), 4)
        w.items.search.setText("pilula")
        w.items.fill.click()
        self.assertEqual(w.pending_inventory(), {3: 10})
        w.weapons.fields[0].setValue(7)
        w.fields[6].setValue(50000)
        self.assertTrue(w.dirty())
        QTimer.singleShot(0, lambda: app.activeModalWidget().reject())
        w.save.click()
        self.assertEqual(sf.read("Teste"), self.data)
        w.reset.click()
        self.assertFalse(w.dirty())
        w.weapons.fields[0].setValue(10)
        w.items.fields[2].setValue(18)
        w.fields[6].setValue(20000)
        QTimer.singleShot(0, lambda: app.activeModalWidget().accept())
        w.save.click()
        app.processEvents()
        self.assertFalse(w.dirty())
        self.assertEqual(w.entries[0].value, 10)
        self.assertEqual(w.entries[2].value, 18)
        self.assertEqual(w.hero.values[6], 20000)
        self.assertEqual(w.history.grid.rowCount(), 1)
        previous = next(sf.backup_folder("Teste").glob("*.zip"))
        with patch.object(w, "confirm", return_value=True):
            w.restore(previous)
        self.assertEqual(sf.read("Teste"), self.data)
        self.assertEqual(w.history.grid.rowCount(), 2)
        w.history.manual.click()
        self.assertEqual(w.history.grid.rowCount(), 3)
        w.close()
