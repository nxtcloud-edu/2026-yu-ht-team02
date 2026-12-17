"""마이그레이션 실행기를 확인한다. 적용은 임시 PostgreSQL DB에만 한다."""

import pathlib
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
sys.path.insert(0, str(pathlib.Path(__file__).parent))

import db  # noqa: E402
import migrate  # noqa: E402
import pg  # noqa: E402


class MigrateTest(unittest.TestCase):
    def folder(self, files):
        path = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, path)
        for name, text in files.items():
            (path / name).write_bytes(text.encode("utf-8"))
        return path

    def test_file_names_are_checked(self):
        with self.assertRaises(migrate.MigrationError):
            migrate.files(self.folder({"0001_app.sql": "", "app.sql": ""}))
        with self.assertRaises(migrate.MigrationError):
            migrate.files(self.folder({"0001_app.sql": "", "0001_other.sql": ""}))
        self.assertEqual([p.name for p in migrate.files(self.folder({"0002_b.sql": "", "0001_a.sql": ""}))],
                         ["0001_a.sql", "0002_b.sql"])

    def test_checksum_ignores_line_endings(self):
        folder = self.folder({"0001_a.sql": "SELECT 1;\r\nSELECT 2;\r\n", "0002_b.sql": "SELECT 1;\nSELECT 2;\n"})
        first, second = migrate.files(folder)
        self.assertEqual(migrate.checksum(first), migrate.checksum(second))

    def test_applied_migrations_are_not_applied_again(self):
        with db.connect(pg.database()) as conn:
            self.assertEqual(migrate.pending(conn), [])
            self.assertEqual(migrate.migrate(conn), [])
            self.assertEqual(sorted(migrate.applied(conn)), [p.name[:4] for p in migrate.files()])

    def test_changed_applied_file_stops(self):
        with db.connect(pg.database()) as conn:
            with self.assertRaises(migrate.MigrationError):
                migrate.pending(conn, self.folder({"0001_app.sql": "-- 바뀐 내용\n"}))


if __name__ == "__main__":
    unittest.main()
