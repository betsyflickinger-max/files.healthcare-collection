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
