# Databricks notebook source
# MAGIC %md
# MAGIC # Mount access check (control for the App mount probe)
# MAGIC
# MAGIC Run on the **classic cluster you use for production code**. It runs, as you, the same checks the App
# MAGIC `app_mount_probe` runs as its own identity, so the two results can be compared:
# MAGIC
# MAGIC - **A** `/dbfs/mnt/...` paths, the way the production code reads them;
# MAGIC - **B** the DBFS REST API, called with your notebook token;
# MAGIC - **C** the Files API, called with your notebook token.
# MAGIC
# MAGIC Only directory listings and the first 4 bytes of one parquet file are read (compared with "PAR1", not shown).
# MAGIC Nothing is copied or written.

# COMMAND ----------

import base64, json, os
import requests

MOUNT_DIRS = [
    "/mnt/measures",
    "/mnt/oversight",
    "/mnt/measures/Archive/DATA/QDFC/202410_release/SRR",
    "/mnt/oversight/DATA/FACREP_py/FY2027/AOH",
]
READ_FILE = "/mnt/oversight/DATA/FACREP_py/FY2027/AOH/aoh_y1_limit.parquet"


def short(e, n=300):
    return f"{type(e).__name__}: {str(e)[:n]}"


def show(title, d):
    print(f"\n== {title}")
    for k, v in d.items():
        print(f"  {k}: {v}")

# COMMAND ----------

# A. /dbfs paths, as the production code reads them
a = {}
for p in MOUNT_DIRS:
    try:
        a[f"list /dbfs{p}"] = f"{len(os.listdir('/dbfs' + p))} entries"
    except Exception as e:
        a[f"list /dbfs{p}"] = short(e)
try:
    target = "/dbfs" + READ_FILE
    if os.path.isdir(target):  # Spark writes a parquet "file" as a folder of part files
        target = os.path.join(target, sorted(n for n in os.listdir(target) if n.endswith(".parquet"))[0])
    with open(target, "rb") as f:
        a[f"read 4 bytes /dbfs{READ_FILE}"] = f"{os.path.basename(target)}: parquet magic matches: {f.read(4) == b'PAR1'}"
except Exception as e:
    a[f"read 4 bytes /dbfs{READ_FILE}"] = short(e)
show("A /dbfs on this cluster", a)

# COMMAND ----------

# B and C. REST APIs with the notebook token
ctx = dbutils.notebook.entry_point.getDbutils().notebook().getContext()
HOST = ctx.apiUrl().get()
HEADERS = {"Authorization": f"Bearer {ctx.apiToken().get()}"}


def call(path, params=None):
    try:
        r = requests.get(HOST.rstrip("/") + path, headers=HEADERS, params=params, timeout=60)
    except Exception as e:
        return False, short(e), None
    try:
        body = r.json()
    except Exception:
        body = None
    if r.status_code != 200:
        detail = body if body is not None else r.text[:300]
        return False, f"HTTP {r.status_code}: {json.dumps(detail)[:300]}", None
    return True, "HTTP 200", body


b = {}
ok, msg, body = call("/api/2.0/preview/scim/v2/Me")
b["identity"] = f"{body.get('userName')}" if ok else msg
for p in MOUNT_DIRS:
    ok, msg, body = call("/api/2.0/dbfs/get-status", {"path": p})
    b[f"B dbfs get-status {p}"] = f"is_dir={body.get('is_dir')}" if ok else msg
    ok, msg, body = call("/api/2.0/dbfs/list", {"path": p})
    if ok:
        names = [os.path.basename(f.get("path", "")) for f in (body or {}).get("files", [])]
        b[f"B dbfs list {p}"] = f"{len(names)} entries, e.g. {names[:10]}"
    else:
        b[f"B dbfs list {p}"] = msg
ok, msg, body = call("/api/2.0/dbfs/read", {"path": READ_FILE, "offset": 0, "length": 4})
b[f"B dbfs read 4 bytes {READ_FILE}"] = (
    f"parquet magic matches: {base64.b64decode((body or {}).get('data', '')) == b'PAR1'}" if ok else msg)
for p in MOUNT_DIRS[:2]:
    ok, msg, body = call("/api/2.0/fs/directories" + p)
    b[f"C files-api list {p}"] = f"{len((body or {}).get('contents', []))} entries" if ok else msg
show("B/C REST as you", b)

# COMMAND ----------

# How the two mounts are configured (mount point and storage source only)
for m in dbutils.fs.mounts():
    if m.mountPoint in ("/mnt/measures", "/mnt/oversight"):
        print(m.mountPoint, "->", m.source)
