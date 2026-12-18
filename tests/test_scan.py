"""Testes da varredura somente leitura com uma árvore falsa."""

from __future__ import annotations

import hashlib
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from larp_save_manager.cli import main
from larp_save_manager.scan import render_report, scan_root


USER = "0009000000000001"
CONFIG = "00000000-0000-0000-0000-00007952987a"
TITLE = "7952987A"


def _write(path: Path, content: bytes = b"fake") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def _container(base: Path, name: str, versions: list[int], filename: str) -> None:
    for number in versions:
        _write(base / name / f"v{number}" / filename, f"{name}-v{number}".encode())


def build_fake_root(root: Path) -> None:
    (root / "Game").mkdir()
    (root / "Launcher").mkdir()
    (root / "vodka-win64").mkdir()
    (root / "README-NEO.txt").write_text("readme falso\n", encoding="utf-8")

    # Extração nova: sem pasta data.
    (root / "larp-more-better-v0.6.3").mkdir()

    # Instalação antiga Larp, com título extra 00000000.
    old_saves = root / "Larp" / "data" / TITLE / "saves" / USER / CONFIG
    _container(old_saves, "Player~AAAA1111", [1, 12], "player.bin")
    _container(old_saves, "SARC0015~BBBB2222", [3, 40], "sarc.bin")
    (root / "Larp" / "data" / TITLE / "storage").mkdir(parents=True)
    _write(root / "Larp" / "data" / "00000000" / "saves" / USER / CONFIG / "Player~CCCC3333" / "v1" / "player.bin")

    # Instalação ativa 0.7.0.
    active = root / "larp-more-better-v0.7.0-hotfix2" / "data" / TITLE
    active_saves = active / "saves" / USER / CONFIG
    _container(active_saves, "Player~DDDD4444", [1, 58], "player.bin")
    _container(active_saves, "SARC0000~EEEE5555", [2, 10], "sarc.bin")
    _container(active_saves, "SARC0015~FFFF6666", [100, 1524], "sarc.bin")
    _container(active_saves, "SettingsProfileSettings~ABCD7777", [1, 4], "settings.bin")
    (active / "storage").mkdir(parents=True)
    _write(active / "storage" / "local.bin", b"storage")
    backup_saves = active / "save-backups" / "20261218-182200" / "saves" / USER / CONFIG
    _container(backup_saves, "Player~DDDD4444", [50], "player.bin")
    moved = active / "saves-antes-restauracao-20261218" / USER / CONFIG
    _container(moved, "Player~DDDD4444", [40], "player.bin")

    # LarpNeo com pasta data, mas saves ainda vazios.
    (root / "LarpNeo" / "data" / TITLE / "saves").mkdir(parents=True)


def snapshot_tree(root: Path) -> dict[str, tuple[str, int, int]]:
    """Caminho relativo -> (tipo, tamanho, mtime_ns)."""
    snap: dict[str, tuple[str, int, int]] = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        current = Path(dirpath)
        rel_dir = str(current.relative_to(root)).replace("\\", "/")
        stat = current.stat()
        snap[rel_dir] = ("dir", 0, stat.st_mtime_ns)
        for name in filenames:
            path = current / name
            rel = str(path.relative_to(root)).replace("\\", "/")
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            st = path.stat()
            snap[rel] = (digest, st.st_size, st.st_mtime_ns)
        dirnames.sort()
        filenames.sort()
    return snap


class ScanTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "GTA.6.Recomp-InsaneRamZes"
        self.root.mkdir()
        build_fake_root(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_detects_installs_and_skips_siblings(self) -> None:
        report = scan_root(self.root)
        names = {install.name for install in report.installs}
        self.assertEqual(
            names,
            {
                "Larp",
                "LarpNeo",
                "larp-more-better-v0.6.3",
                "larp-more-better-v0.7.0-hotfix2",
            },
        )
        sibling_names = {item.name for item in report.siblings}
        self.assertEqual(sibling_names, {"Game", "Launcher", "vodka-win64"})
        self.assertIn("README-NEO.txt", report.root_files)

    def test_fresh_extract_reports_missing_saves(self) -> None:
        report = scan_root(self.root)
        fresh = next(i for i in report.installs if i.name == "larp-more-better-v0.6.3")
        self.assertEqual(fresh.status, "sem pasta de saves")
        self.assertFalse(fresh.has_data_dir)

    def test_active_install_latest_versions(self) -> None:
        report = scan_root(self.root)
        active = next(
            i for i in report.installs if i.name == "larp-more-better-v0.7.0-hotfix2"
        )
        self.assertEqual(active.status, "ok")
        title = next(t for t in active.titles if t.title_id == TITLE)
        self.assertTrue(title.has_saves)
        self.assertIsNotNone(title.saves_path)
        self.assertTrue(str(title.saves_path).endswith(str(Path("data") / TITLE / "saves")))
        containers = {
            c.prefix: c
            for user in title.users
            for config in user.configs
            for c in config.containers
        }
        self.assertEqual(containers["Player"].latest_version, 58)
        self.assertEqual(containers["SARC0015"].latest_version, 1524)
        self.assertIsNotNone(title.storage_path)
        kinds = {b.kind for b in title.backups}
        self.assertIn("save-backups", kinds)
        self.assertIn("moved-aside", kinds)
        moved_names = {b.name for b in title.backups if b.kind == "moved-aside"}
        self.assertIn("saves-antes-restauracao-20261218", moved_names)

    def test_old_larp_has_second_title(self) -> None:
        report = scan_root(self.root)
        old = next(i for i in report.installs if i.name == "Larp")
        title_ids = {t.title_id for t in old.titles}
        self.assertEqual(title_ids, {"00000000", TITLE})

    def test_scan_is_read_only(self) -> None:
        before = snapshot_tree(self.root)
        scan_root(self.root)
        render_report(scan_root(self.root))
        after = snapshot_tree(self.root)
        self.assertEqual(before, after)

    def test_cli_scan_and_unimplemented(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            self.assertEqual(main(["scan", str(self.root)]), 0)
            self.assertEqual(main([str(self.root)]), 0)
            self.assertEqual(main(["backup", str(self.root)]), 2)
            self.assertEqual(main(["list", str(self.root)]), 2)
        self.assertIn("somente leitura", stdout.getvalue())
        self.assertIn("ainda não está implementado", stderr.getvalue())

    def test_root_can_be_install_folder(self) -> None:
        install = self.root / "larp-more-better-v0.7.0-hotfix2"
        report = scan_root(install)
        self.assertTrue(report.root_is_install)
        self.assertEqual(len(report.installs), 1)
        self.assertEqual(report.installs[0].name, "larp-more-better-v0.7.0-hotfix2")


if __name__ == "__main__":
    unittest.main()
