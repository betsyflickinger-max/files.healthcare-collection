"""Record response headers from the listed public sources without fetching rate data."""
from pathlib import Path
import json
from datetime import datetime, timezone
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def collect(url, fetch):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc != "mrf.arkansasbluecross.com" or not parts.path.startswith("/mrf/") or parts.query or parts.fragment:
        raise ValueError("Unexpected index address")
    result = dict(url=url, checked=datetime.now(timezone.utc).isoformat())
    try:
        with fetch(Request(url, method="HEAD"), timeout=20) as response:
            result.update(status=response.status, size=response.headers.get("Content-Length"),
                          modified=response.headers.get("Last-Modified"), etag=response.headers.get("ETag"))
    except HTTPError as err:
        result.update(status=err.code)
        err.close()
    except (URLError, TimeoutError, OSError):
        result.update(status=None)
    return result


if __name__ == "__main__":
    fetch = build_opener(NoRedirect()).open
    sources = (ROOT / "data/indexes.txt").read_text().splitlines()
    rows = [collect(url, fetch) for url in sources]
    print(json.dumps(rows, indent=2))
    if any(row["status"] != 200 for row in rows):
        raise SystemExit(1)
