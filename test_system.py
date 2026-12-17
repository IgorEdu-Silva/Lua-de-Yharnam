"""Testes de plataforma isolados dos arquivos reais do jogador."""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import savefile as sf
import system_support as support


class SystemTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "Perfil de teste ç"
        self.root.mkdir()

    def test_locations(self):
        home = self.root
        env = {"APPDATA": str(home / "roaming"), "LOCALAPPDATA": str(home / "local")}
        roots, folder = support.paths(home, True, env)
        self.assertEqual(folder, home / "local/LuaDeYharnam/backups")
        self.assertEqual(roots["ShadPS4"], home / "roaming/shadPS4")
        self.assertNotIn("Linux", roots)
        roots, folder = support.paths(home, False, env)
        self.assertEqual(folder, home / ".local/share/lua-de-yharnam/backups")
        self.assertEqual(roots["Linux"], home / ".local/share/bbport")
        self.assertNotIn("Windows", roots)

    def test_region(self):
        root = self.root / "user/savedata/1"
        other = root / "CUSA03173/SPRJ0005"
        other.mkdir(parents=True)
        for n in (sf.A, sf.B):
            (other / n).touch()
        self.assertEqual(support.save_paths({"X": self.root})["X"], other)
        original = root / "CUSA00207/SPRJ0005"
        original.mkdir(parents=True)
        self.assertEqual(support.save_paths({"X": self.root})["X"], original)

    def test_exclusive(self):
        with patch.object(sf, "BACKUPS", self.root):
            with sf.lock(), self.assertRaises(ValueError), sf.lock():
                self.fail("Uma segunda gravação obteve o bloqueio")
            with sf.lock():
                pass

    def test_process_names(self):
        with patch.object(support.psutil, "process_iter") as iterator:
            for name in ("Bloodborne.exe", "shadPS4", "BBPORT.EXE", "eboot.bin"):
                iterator.return_value = [SimpleNamespace(info={"name": name})]
                with self.assertRaisesRegex(ValueError, "Feche"):
                    sf.guard()
            iterator.return_value = [
                SimpleNamespace(info={"name": None}),
                SimpleNamespace(info={"name": "LuaDeYharnam.exe"}),
            ]
            sf.guard()
            iterator.side_effect = OSError("test")
            with self.assertRaisesRegex(ValueError, "verificar"):
                sf.guard()

    def test_replace_and_cleanup(self):
        p = self.root / "slot"
        p.write_bytes(b"old")
        with (
            patch.object(os, "replace", side_effect=OSError("test")),
            self.assertRaises(OSError),
        ):
            sf.replace(p, b"new")
        self.assertEqual(list(self.root.iterdir()), [p])
        self.assertEqual(p.read_bytes(), b"old")
        sf.replace(p, b"new")
        self.assertEqual(p.read_bytes(), b"new")
