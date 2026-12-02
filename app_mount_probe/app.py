"""Mount probe: can a Databricks App read the files on the DBFS mounts?

Runs as the App's own service principal. Reads nothing beyond directory listings and the first 4 bytes of one
parquet file (compared with the parquet magic number "PAR1"; the bytes themselves are not shown). Nothing is
copied or written. Uses only the Python standard library plus databricks-sdk and requests, both preinstalled in
Databricks Apps.

Three ways an App could reach a mount, each tested separately:
  A. the /dbfs file system inside the App container (how notebooks and the production code read mounts);
  B. the DBFS REST API (/api/2.0/dbfs/...), called with the App's credentials;
  C. the Files API (/api/2.0/fs/directories/...), called with the App's credentials.
"""

import base64
import html
import json
import os
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import requests

MOUNT_DIRS = [p.strip() for p in os.environ.get("MOUNT_DIRS", "").split(",") if p.strip()]
READ_FILE = os.environ.get("READ_FILE", "").strip()
PORT = int(os.environ.get("DATABRICKS_APP_PORT", "8000"))


def short(e, n=300):
    return f"{type(e).__name__}: {str(e)[:n]}"


# ---------------------------------------------------------------- A. /dbfs inside the container
def fuse_checks():
    out = {"/dbfs exists": os.path.isdir("/dbfs"), "/dbfs/mnt exists": os.path.isdir("/dbfs/mnt")}
    try:
        out["/dbfs/mnt entries"] = sorted(os.listdir("/dbfs/mnt"))[:20]
    except Exception as e:
        out["/dbfs/mnt entries"] = short(e)
    for p in MOUNT_DIRS:
        try:
            out[f"list /dbfs{p}"] = f"{len(os.listdir('/dbfs' + p))} entries"
        except Exception as e:
            out[f"list /dbfs{p}"] = short(e)
    if READ_FILE:
        try:
            target = "/dbfs" + READ_FILE
            if os.path.isdir(target):  # Spark writes a parquet "file" as a folder of part files
                parts = sorted(n for n in os.listdir(target) if n.endswith(".parquet"))
                target = os.path.join(target, parts[0])
            with open(target, "rb") as f:
                out[f"read 4 bytes /dbfs{READ_FILE}"] = (
                    f"{os.path.basename(target)}: parquet magic matches: {f.read(4) == b'PAR1'}")
        except Exception as e:
            out[f"read 4 bytes /dbfs{READ_FILE}"] = short(e)
    try:
        with open("/proc/mounts") as f:
            lines = [l.strip() for l in f if "dbfs" in l or "fuse" in l]
        out["fuse/dbfs lines in /proc/mounts"] = lines[:5] or "none"
    except Exception as e:
        out["fuse/dbfs lines in /proc/mounts"] = short(e)
    return out


# ---------------------------------------------------------------- B and C. REST APIs
def call(host, headers, path, params=None):
    try:
        r = requests.get(host.rstrip("/") + path, headers=headers, params=params, timeout=60)
    except Exception as e:
        return False, short(e), None
    try:
        body = r.json()
    except Exception:
        body = None
    if r.status_code != 200:
        detail = body if body is not None else r.text[:300]
        return False, f"HTTP {r.status_code}: {json.dumps(detail)[:300]}", None
    return True, f"HTTP 200", body


def rest_checks(host, headers):
    out = {}
    ok, msg, body = call(host, headers, "/api/2.0/preview/scim/v2/Me")
    out["identity"] = (f"{body.get('userName')} ({body.get('displayName')})" if ok else msg)

    for p in MOUNT_DIRS:
        ok, msg, body = call(host, headers, "/api/2.0/dbfs/get-status", {"path": p})
        out[f"B dbfs get-status {p}"] = (f"is_dir={body.get('is_dir')}" if ok else msg)
        ok, msg, body = call(host, headers, "/api/2.0/dbfs/list", {"path": p})
        if ok:
            names = [os.path.basename(f.get("path", "")) for f in (body or {}).get("files", [])]
            out[f"B dbfs list {p}"] = f"{len(names)} entries, e.g. {names[:10]}"
        else:
            out[f"B dbfs list {p}"] = msg
    if READ_FILE:
        ok, msg, body = call(host, headers, "/api/2.0/dbfs/read", {"path": READ_FILE, "offset": 0, "length": 4})
        if ok:
            data = base64.b64decode((body or {}).get("data", ""))
            out[f"B dbfs read 4 bytes {READ_FILE}"] = f"parquet magic matches: {data == b'PAR1'}"
        else:
            out[f"B dbfs read 4 bytes {READ_FILE}"] = msg

    for p in MOUNT_DIRS[:2]:
        ok, msg, body = call(host, headers, "/api/2.0/fs/directories" + p)
        if ok:
            n = len((body or {}).get("contents", []))
            out[f"C files-api list {p}"] = f"{n} entries"
        else:
            out[f"C files-api list {p}"] = msg
    return out


def run_all():
    result = {"config": {"MOUNT_DIRS": MOUNT_DIRS, "READ_FILE": READ_FILE}}
    result["A /dbfs inside the App"] = fuse_checks()
    try:
        from databricks.sdk import WorkspaceClient

        w = WorkspaceClient()
        result["B/C REST as the App"] = rest_checks(w.config.host, w.config.authenticate())
    except Exception:
        result["B/C REST as the App"] = {"error": traceback.format_exc()[-800:]}
    return result


def render(result):
    rows = []
    for section, items in result.items():
        rows.append(f"<tr><th colspan=2 style='text-align:left;padding-top:14px'>{html.escape(section)}</th></tr>")
        for k, v in items.items():
            rows.append(f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>")
    return ("<!doctype html><meta charset=utf-8><title>Mount probe</title>"
            "<body style='font-family:sans-serif;max-width:1100px;margin:30px auto'>"
            "<h2>Can this App read the DBFS mounts?</h2><p>Reload the page to run the checks again.</p>"
            "<table border=1 cellpadding=6 style='border-collapse:collapse;font-size:14px'>"
            + "".join(rows) + "</table></body>")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        result = run_all()
        print(json.dumps(result, default=str), flush=True)
        if self.path.startswith("/json"):
            body, ctype = json.dumps(result, indent=2, default=str).encode(), "application/json"
        else:
            body, ctype = render(result).encode(), "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"mount probe listening on {PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
