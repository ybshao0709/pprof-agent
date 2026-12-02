# Databricks notebook source
# MAGIC %md
# MAGIC # Serverless GPU check
# MAGIC
# MAGIC Attach to **Serverless GPU → 1xA10** (the smallest GPU), click Run all, then detach right away: GPU time is billed
# MAGIC while attached. The same notebook can be run on your classic cluster for comparison.
# MAGIC
# MAGIC 1. **Data**: can this compute read the DBFS mounts our code uses? Three ways: `/dbfs/mnt` paths, `dbutils.fs.ls`,
# MAGIC    and Spark. Only folder listings, a 4-byte file-header check and a row count are read; no data are shown,
# MAGIC    copied or written.
# MAGIC 2. **Environment**: is there really a GPU, is R installed, can it reach the internet (PyPI, Hugging Face,
# MAGIC    GitHub, CRAN), and which deep-learning packages are preinstalled (to judge whether Qwen3 could run here).

# COMMAND ----------

import importlib.metadata, importlib.util, os, platform, shutil, subprocess, sys

MOUNT_DIRS = [
    "/mnt/measures",
    "/mnt/oversight",
    "/mnt/measures/Archive/DATA/QDFC/202410_release/SRR",
    "/mnt/oversight/DATA/FACREP_py/FY2027/AOH",
]
PARQUET = "/mnt/oversight/DATA/FACREP_py/FY2027/AOH/aoh_y1_limit.parquet"


def short(e, n=250):
    return f"{type(e).__name__}: {str(e).splitlines()[0][:n] if str(e) else ''}"


def show(title, d):
    print(f"\n== {title}")
    for k, v in d.items():
        print(f"  {k}: {v}")

# COMMAND ----------

# 1. Data on the DBFS mounts
a = {}
for p in MOUNT_DIRS:  # (i) /dbfs paths, the way our R and Python code reads them
    try:
        a[f"/dbfs list {p}"] = f"{len(os.listdir('/dbfs' + p))} entries"
    except Exception as e:
        a[f"/dbfs list {p}"] = short(e)
try:
    target = "/dbfs" + PARQUET
    if os.path.isdir(target):  # Spark writes parquet as a folder of part files
        target = os.path.join(target, sorted(n for n in os.listdir(target) if n.endswith(".parquet"))[0])
    with open(target, "rb") as f:
        a["/dbfs read 4 bytes"] = f"parquet header ok: {f.read(4) == b'PAR1'}"
except Exception as e:
    a["/dbfs read 4 bytes"] = short(e)

for p in MOUNT_DIRS[:2]:  # (ii) dbutils
    try:
        a[f"dbutils.fs.ls dbfs:{p}"] = f"{len(dbutils.fs.ls('dbfs:' + p))} entries"
    except Exception as e:
        a[f"dbutils.fs.ls dbfs:{p}"] = short(e)

try:  # (iii) Spark
    n = spark.read.parquet("dbfs:" + PARQUET).limit(1).count()
    a["spark read parquet (limit 1)"] = f"ok, {n} row"
except Exception as e:
    a["spark read parquet (limit 1)"] = short(e)
show("1. DBFS mounts", a)

# COMMAND ----------

# 2. Environment
b = {"python": sys.version.split()[0], "machine": platform.machine()}
try:
    b["nvidia-smi"] = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
        capture_output=True, text=True, timeout=30).stdout.strip() or "no output"
except Exception as e:
    b["nvidia-smi"] = short(e)
b["Rscript"] = shutil.which("Rscript") or "not installed"
for pkg in ["torch", "transformers", "accelerate", "vllm", "databricks-sdk"]:
    try:
        b[f"package {pkg}"] = importlib.metadata.version(pkg)
    except Exception:
        b[f"package {pkg}"] = "not installed"
try:
    import torch
    b["torch sees GPU"] = f"{torch.cuda.is_available()} ({torch.cuda.device_count()} device(s))"
except Exception as e:
    b["torch sees GPU"] = short(e)
for k in ["PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL", "HF_ENDPOINT"]:
    b[f"env {k}"] = os.environ.get(k, "not set")

import requests
for name, url in [("PyPI", "https://pypi.org/simple/pip/"), ("Hugging Face", "https://huggingface.co"),
                  ("GitHub", "https://github.com"), ("CRAN", "https://cloud.r-project.org")]:
    try:
        b[f"internet {name}"] = f"HTTP {requests.get(url, timeout=8).status_code}"
    except Exception as e:
        b[f"internet {name}"] = short(e, 120)
show("2. Environment", b)
