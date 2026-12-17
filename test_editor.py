"""Testes locais com dados binários sintéticos e diretórios isolados."""

import os
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import editor
import savefile as sf


def fixture():
    """Amostra mínima, sem conteúdo extraído do jogo. Não é um save jogável."""
    x, y = bytearray(1310720), bytearray(262144)
    name = "Aurora".encode("utf-16le")
    pos = 0x9000
    x[pos : pos + len(name)] = name
    y[0x1096 : 0x1096 + len(name)] = name
    x[0] = 65
    y[0] = 26
    y[0x10D0:0x10D4] = b"FACE"
    x[pos + 38] = 5
    for offset, value in zip(
        (104, 96, 80, 72, 64, 56, 20, 24), (20, 15, 18, 14, 7, 6, 12500, 30)
    ):
        struct.pack_into("<I", x, pos - offset, value)
    struct.pack_into("<3I", x, pos - 148, 792, 792, 792)
    struct.pack_into("<3I", x, pos - 120, 100, 100, 100)
    struct.pack_into("<I", y, 0x10B8, 30)
    return {sf.A: bytes(x), sf.B: bytes(y), "userdata0001": b"outro personagem"}


class TestEditor(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.folder = root / "SPRJ0005"
        self.folder.mkdir()
        self.d = fixture()
        for n, b in self.d.items():
            (self.folder / n).write_bytes(b)
        self.v = (50,) * 6 + (1000000,)
        self.enterContext(patch.object(sf, "DIRS", {"Recomp": self.folder}))
        self.enterContext(patch.object(sf, "BACKUPS", root / "backups"))
        self.enterContext(patch.object(sf, "guard"))
        self.enterContext(
            patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root / "config")})
        )
        self.enterContext(
            patch.object(editor, "QSettings", lambda *_: editor_settings(root))
        )

    def test_round_trip(self):
        path = sf.commit("Recomp", self.d, values=self.v)
        current = sf.read("Recomp")
        self.assertEqual(sf.parse(current).values, self.v)
        self.assertEqual(sf.u(current[sf.B], 0x10B8), 250)
        self.assertEqual(sf.u(current[sf.A], 0x9000 - 140), 1500)
        self.assertEqual(sf.u(current[sf.A], 0x9000 - 112), 161)
        self.assertEqual(sf.unpack("Recomp", path), self.d)
        with self.assertRaisesRegex(ValueError, "mudou"):
            sf.commit("Recomp", self.d, values=self.v)
        sf.commit("Recomp", current, restore=path)
        self.assertEqual(sf.read("Recomp"), self.d)

    def test_backup_isolation(self):
        path = sf.commit("Recomp", self.d, values=self.v)
        sf.DIRS["Recomp"] = self.folder.parent / "outra"
        with self.assertRaisesRegex(ValueError, "Backup inválido"):
            sf.unpack("Recomp", path)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            sf.edit(self.d, (100,) * 7)
        with self.assertRaises(ValueError):
            sf.parse({**self.d, sf.B: b"erro"})

    def test_echoes_only(self):
        v = sf.parse(self.d).values[:6] + (10000000,)
        result = sf.edit(self.d, v)
        expected = bytearray(self.d[sf.A])
        struct.pack_into("<I", expected, 0x9000 - 20, 10000000)
        self.assertEqual(result, {**self.d, sf.A: bytes(expected)})

    def test_second_write_failure(self):
        real = sf.replace

        def fail(f, b):
            if f.name == sf.B:
                raise OSError("falha simulada")
            real(f, b)

        with (
            patch.object(sf, "replace", fail),
            self.assertRaisesRegex(ValueError, "interrompida"),
        ):
            sf.commit("Recomp", self.d, values=self.v)
        self.assertEqual(sf.read("Recomp"), self.d)

    def test_ui(self):
        app = editor.QApplication.instance() or editor.app()
        w = editor.Editor()
        self.addCleanup(w.deleteLater)
        self.assertEqual(w.name.text(), "Aurora")
        w.preset(99)
        self.assertEqual(w.lv.text(), "544")
        w.reset_values()
        self.assertEqual(w.lv.text(), "30")
        with (
            patch.object(
                editor.QFileDialog,
                "getExistingDirectory",
                return_value=str(self.folder),
            ),
            patch.object(w, "confirm", return_value=True),
        ):
            w.pick_folder()
        self.assertEqual(w.settings.value("pastas/Recomp"), str(self.folder))
        app.processEvents()
        self.assertFalse(w.dirty())


def editor_settings(root):
    from PySide6.QtCore import QSettings

    return QSettings(str(root / "test.ini"), QSettings.IniFormat)


if __name__ == "__main__":
    unittest.main()
