"""Split the CMS publisher across two prefix-restricted clients. No credentials are stored here."""
import re


class MarketplaceStorage:
    def __init__(self, bucket, year, raw, table):
        if not bucket or not re.fullmatch(r"20[0-9]{2}", str(year)):
            raise ValueError("Expected a bucket and four-digit plan year")
        self.bucket = bucket
        self.raw = raw
        self.table = table
        self.note = f"data/marketplace/url_list_py{year}.json"
        self.csv = f"data/marketplace/url_list_py{year}.csv"
        self.archive = re.compile(rf"raw/cms/marketplace-url-list/py{year}/[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}_[a-f0-9]{{12}}\.xlsx")

    def get_object(self, *, Bucket, Key):
        if Bucket != self.bucket or Key != self.note:
            raise PermissionError("Read outside this year's CMS metadata")
        return self.table.get_object(Bucket=Bucket, Key=Key)

    def put_object(self, *, Bucket, Key, Body, ContentType):
        if Bucket != self.bucket:
            raise PermissionError("Unexpected bucket")
        if Key in (self.note, self.csv):
            client = self.table
        elif self.archive.fullmatch(Key):
            client = self.raw
        else:
            raise PermissionError("Unexpected CMS destination")
        return client.put_object(Bucket=Bucket, Key=Key, Body=Body, ContentType=ContentType)
