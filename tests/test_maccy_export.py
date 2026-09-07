import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import maccy_export


class MaccyExportTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / "Storage.sqlite"
        with sqlite3.connect(self.db) as connection:
            connection.executescript(
                """
                CREATE TABLE ZHISTORYITEM (
                    Z_PK INTEGER PRIMARY KEY,
                    ZLASTCOPIEDAT TIMESTAMP
                );
                CREATE TABLE ZHISTORYITEMCONTENT (
                    Z_PK INTEGER PRIMARY KEY,
                    ZITEM INTEGER,
                    ZTYPE VARCHAR,
                    ZVALUE BLOB
                );
                """
            )
            connection.executemany(
                "INSERT INTO ZHISTORYITEM VALUES (?, ?)",
                [(1, 100.0), (2, 200.0), (3, 300.0)],
            )
            connection.executemany(
                "INSERT INTO ZHISTORYITEMCONTENT VALUES (?, ?, ?, ?)",
                [
                    (10, 2, "public.png", b"\x89PNG\r\n\x1a\nsecond"),
                    (11, 1, "public.jpeg", b"\xff\xd8\xfffirst"),
                    (12, 3, "public.utf8-plain-text", b"not an image"),
                ],
            )

    def tearDown(self):
        self.temp.cleanup()

    def test_loads_only_images_in_copy_order(self):
        clips = maccy_export.load_image_clips(self.db)
        self.assertEqual([clip.content_id for clip in clips], [11, 10])

    def test_database_connection_is_read_only(self):
        uri = maccy_export.sqlite_readonly_uri(self.db)
        with sqlite3.connect(uri, uri=True) as connection:
            with self.assertRaises(sqlite3.OperationalError):
                connection.execute(
                    "INSERT INTO ZHISTORYITEM VALUES (?, ?)", (4, 400.0)
                )

    def test_load_uses_read_only_uri_connection(self):
        connect = sqlite3.connect
        with mock.patch.object(maccy_export.sqlite3, "connect", wraps=connect) as patched:
            maccy_export.load_image_clips(self.db)

        patched.assert_called_once_with(
            maccy_export.sqlite_readonly_uri(self.db), uri=True
        )

    def test_exports_supported_files(self):
        clips = maccy_export.load_image_clips(self.db)
        output = self.root / "output"
        exported, errors = maccy_export.export_clips(
            clips, output, keep_original=False, overwrite=False
        )
        self.assertEqual(errors, [])
        self.assertEqual([path.suffix for path in exported], [".jpg", ".png"])
        self.assertEqual(len(list(output.iterdir())), 2)

    def test_core_data_timestamp_is_converted_to_local_time(self):
        expected = maccy_export.datetime.fromtimestamp(
            maccy_export.MAC_EPOCH_UNIX_SECONDS + 100.0
        ).strftime("%Y%m%d-%H%M%S")
        self.assertEqual(maccy_export.clip_timestamp(100.0), expected)

    def test_refuses_non_empty_output_without_overwrite(self):
        output = self.root / "output"
        output.mkdir()
        (output / "existing.png").write_bytes(b"x")
        with self.assertRaises(RuntimeError):
            maccy_export.export_clips([], output, keep_original=False, overwrite=False)


if __name__ == "__main__":
    unittest.main()
