"""Exercise the publisher contract entirely in memory."""
import io
import unittest
from unittest.mock import patch
from directory import cms_url_list as mod


class StorageError(Exception):
    def __init__(self, code):
        self.response = {"Error": {"Code": code}}


class Memory:
    def __init__(self):
        self.saved = {}
        self.writes = []
        self.error = "NoSuchKey"

    def get_object(self, Bucket, Key):
        if Key not in self.saved:
            raise StorageError(self.error)
        return {"Body": io.BytesIO(self.saved[Key])}

    def put_object(self, Bucket, Key, Body, ContentType):
        self.saved[Key] = Body
        self.writes.append(Key)


class Marketplace(unittest.TestCase):
    def test_publish(self):
        client = Memory()
        def send(body):
            return mod.save(client, "test", "2026", body, "https://example.org", "2026-12-22")
        with patch.object(mod, "rows_of", return_value=[{"issuer_id":"001"}]):
            first = send(b"fixture")
            self.assertEqual(client.writes, [first["raw_key"], "data/marketplace/url_list_py2026.csv",
                                             "data/marketplace/url_list_py2026.json"])
            self.assertFalse(send(b"fixture")["changed"])
            self.assertEqual(len(client.writes), 3)
            self.assertEqual(send(b"changed")["previous_sha256"], first["sha256"])
            self.assertEqual(client.saved[first["raw_key"]], b"fixture")
            client = Memory()
            client.error = "AccessDenied"
            with self.assertRaises(StorageError):
                send(b"blocked")
            self.assertEqual(client.writes, [])
        with patch.object(mod, "rows_of", return_value=[]):
            with self.assertRaises(RuntimeError):
                send(b"empty")
            self.assertEqual(client.writes, [])

    def test_workbook(self):
        import openpyxl
        book = openpyxl.Workbook()
        book.active.append(["URL Submitted", "Tech POC Email", "Issuer ID", "State"])
        book.active.append(["https://example.org", None, "001", "TX"])
        buf = io.BytesIO()
        book.save(buf)
        row, = mod.rows_of(buf.getvalue(), "2026", "test", "fixture", "2026-12-22")
        self.assertEqual((row["issuer_id"],row["state"],row["tech_contact_email"]), ("001","TX",""))


class ScopedStorage(unittest.TestCase):
    def test_scopes(self):
        from directory.marketplace_storage import MarketplaceStorage
        raw, table = Memory(), Memory()
        store = MarketplaceStorage("test", "2026", raw, table)
        with patch.object(mod, "rows_of", return_value=[{"issuer_id":"001"}]):
            args = (store, "test", "2026", b"fixture", "https://example.org", "2026-12-22")
            result = mod.save(*args)
            self.assertFalse(mod.save(*args)["changed"])
        self.assertEqual(raw.writes, [result["raw_key"]])
        self.assertEqual(table.writes, [result["table_key"], "data/marketplace/url_list_py2026.json"])
        for path in [result["raw_key"],result["table_key"],"other"]:
            with self.assertRaises(PermissionError):
                store.get_object(Bucket="test", Key=path)
        for bucket, path in [("wrong", result["table_key"]), ("test", "data/marketplace/url_list_py2025.csv"),
                             ("test", "data/marketplace/url_list_py2026.csv.other"), ("test", "other")]:
            with self.assertRaises(PermissionError):
                store.put_object(Bucket=bucket, Key=path, Body=b"", ContentType="text/csv")
        self.assertEqual(len(raw.writes)+len(table.writes),3)
