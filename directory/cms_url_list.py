"""CMS marketplace issuer directory collector, adapted December 22, 2026.
The standalone command validates a public workbook. Publishing requires a separate
caller to supply a storage client to save(). See LICENSE for AGPL v3.
"""
import argparse
import csv
import datetime
import hashlib
import io
import json
import urllib.request
import re



URL = "https://data.healthcare.gov/datafile/py{year}/machine_readable_PUF.xlsx"
RAW = "raw/cms/marketplace-url-list/py{year}/{day}_{sha12}.xlsx"
TABLE = "data/marketplace/url_list_py{year}.csv"
NOTE = "data/marketplace/url_list_py{year}.json"
FIELDS = ["state", "issuer_id", "index_url", "tech_contact_email", "plan_year", "source_sheet", "source_url",
          "source_sha256", "fetched_on"]
COLUMNS = {"state": "state", "issuer id": "issuer_id", "url submitted": "index_url", "tech poc email": "tech_contact_email"}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "files.healthcare price-files-bot (public data collection)"})
    with urllib.request.urlopen(req, timeout=120) as r:
        body = r.read()
    if not body.startswith(b"PK"):   # an .xlsx is a zip; an error page is not
        raise RuntimeError(f"{url} did not return a spreadsheet (first bytes {body[:20]!r})")
    return body


def rows_of(body, year, url, sha, day):
    """The sheet's rows as dicts. Columns are matched by name, so a new column order does not shift the data."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(body), read_only=True)
    ws = wb[wb.sheetnames[0]]
    it = ws.iter_rows(values_only=True)
    head = [str(c or "").strip().lower() for c in next(it)]
    missing = [c for c in COLUMNS if c not in head]
    if missing:
        raise RuntimeError(f"the sheet has no column {missing}; columns are {head}")
    at = {COLUMNS[c]: head.index(c) for c in COLUMNS}
    out = []
    for r in it:
        if not any(r):
            continue
        d = {k: ("" if r[i] is None else str(r[i]).strip()) for k, i in at.items()}
        d.update(plan_year=str(year), source_sheet=wb.sheetnames[0], source_url=url, source_sha256=sha, fetched_on=day)
        out.append(d)
    return out


def save(s3, bucket, year, body, url, day):
    """Save one year's file. Returns what was done. The raw copy is written only when its fingerprint is new."""
    sha = hashlib.sha256(body).hexdigest()
    rows = rows_of(body, year, url, sha, day)
    if not rows:
        raise RuntimeError(f"{url} has no rows")
    note_key = NOTE.format(year=year)
    try:
        last = json.loads(s3.get_object(Bucket=bucket, Key=note_key)["Body"].read())
    except Exception as e:
        if str((getattr(e, "response", None) or {}).get("Error", {}).get("Code", "")) not in ("NoSuchKey", "404", "NotFound"):
            raise      # storage did not answer: stop, do not treat it as "never saved"
        last = {}
    if last.get("sha256") == sha:
        return dict(year=year, changed=False, sha256=sha, rows=len(rows), raw_key=last.get("raw_key", ""))
    raw_key = RAW.format(year=year, day=day, sha12=sha[:12])
    s3.put_object(Bucket=bucket, Key=raw_key, Body=body,
                  ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(rows)
    s3.put_object(Bucket=bucket, Key=TABLE.format(year=year), Body=buf.getvalue().encode(), ContentType="text/csv")
    note = dict(year=year, sha256=sha, rows=len(rows), raw_key=raw_key, table_key=TABLE.format(year=year),
                source_url=url, fetched_on=day, bytes=len(body), previous_sha256=last.get("sha256", ""))
    s3.put_object(Bucket=bucket, Key=note_key, Body=json.dumps(note, indent=1).encode(), ContentType="application/json")
    return dict(note, changed=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", default="2026", help="plan years, comma separated")
    ap.add_argument("--dry", action="store_true", required=True, help="only validate the public directory")
    a = ap.parse_args()
    if not re.fullmatch(r"20[0-9]{2}(,20[0-9]{2}){0,3}", a.years):
        ap.error("Supply one to four four-digit years")
    day = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    for year in a.years.split(","):
        url = URL.format(year=year)
        body = fetch(url)
        sha = hashlib.sha256(body).hexdigest()
        rows = rows_of(body, year, url, sha, day)
        if not rows:
            raise RuntimeError("Empty directory")
        print(f"Validated {year} directory with {len(rows)} rows and SHA-256 {sha}")


if __name__ == "__main__":
    main()
