import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from bot import refresh_list as hospitals, index_headers as indexes


class Check(unittest.TestCase):
    def test_registry(self):
        with TemporaryDirectory() as folder, patch.object(hospitals, "LIST", Path(folder)/"registry.csv"):
            hospitals.LIST.write_text("ccn,name,city,state,type,index_domain\n000001,Existing,Dallas,TX,General,example.org\n")
            def source(key):
                if key == "xubh-q36u":
                    return [dict(zip(["Facility ID","Facility Name","City/Town","State","Hospital Type","Hospital Ownership"],
                                     [code,"Demo","Dallas","TX","General",owner]))
                            for code,owner in [("000001","Other"),("000002","Other"),("000003","Department of Defense")]]
                return [{"CMS Certification Number (CCN)":code,"Provider Name":"Demo","City/Town":"Dallas","State":"TX"}
                        for code in ["013025","012010","01T025"]]
            with patch.object(hospitals, "get", source):
                hospitals.main()
                before = hospitals.LIST.read_bytes()
                hospitals.main()
                self.assertEqual(before, hospitals.LIST.read_bytes())
                rows = list(csv.DictReader(io.StringIO(before.decode())))
                self.assertEqual([r["ccn"] for r in rows], ["000001","000002","012010","013025"])
                self.assertEqual(rows[0]["index_domain"], "example.org")

    def test_index_headers(self):
        class Reply(io.BytesIO):
            headers = {"Content-Length":"123"}
            status = 200
            def read(self, *args):
                raise AssertionError("body read")
        def fetch(request, timeout):
            self.assertEqual(request.get_method(), "HEAD")
            return Reply()
        for url in (indexes.ROOT/"data/indexes.txt").read_text().splitlines():
            self.assertEqual(indexes.collect(url, fetch)["size"], "123")
        with self.assertRaises(ValueError):
            indexes.collect("https://example.org/mrf/index", fetch)
