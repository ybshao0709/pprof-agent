# Databricks notebook source
# MAGIC %md
# MAGIC # Engine check: pprof (R) behind the Python harness
# MAGIC
# MAGIC Run on a **classic cluster**, as yourself.
# MAGIC 1. Installs pprof from GitHub into a library on this cluster's local disk (first run only; may take several minutes).
# MAGIC 2. Reads the test table in place with Spark and hands it to an R process that runs pprof and returns a JSON summary.
# MAGIC
# MAGIC The data stay on this cluster: in memory and in a temporary file on its local disk, deleted at the end of the cell.
# MAGIC
# MAGIC Expected (same as a local run of pprof 2.0.12 on the same simulated data): 25132 rows, 150 providers,
# MAGIC beta x1 0.542192, x2 -0.304363, x3 0.220175; score-test flags {-1: 19, 0: 108, 1: 23};
# MAGIC after the empirical null {-1: 4, 0: 138, 1: 8}.

# COMMAND ----------

import json
import os
import shutil
import subprocess
import tempfile
import time

PPROF_REF = "UM-KevinHe/pprof@d780cf5"   # pprof 2.0.12
WORK = "/local_disk0/pprof_agent"
LIB = f"{WORK}/Rlib"
os.makedirs(LIB, exist_ok=True)
ENV = dict(os.environ, R_LIBS=LIB)
ctx = dbutils.notebook.entry_point.getDbutils().notebook().getContext()
REPO = "/Workspace" + ctx.notebookPath().get().rsplit("/notebooks/", 1)[0]
print("repo:", REPO)

t0 = time.time()
install = f'''
lib <- "{LIB}"
cat(R.version.string, "| repos:", getOption("repos"), "\\n")
need <- c("remotes", "jsonlite")
miss <- need[!vapply(need, requireNamespace, logical(1), quietly = TRUE)]
if (length(miss)) install.packages(miss, lib = lib)
if (!requireNamespace("pprof", quietly = TRUE)) remotes::install_github("{PPROF_REF}", lib = lib, upgrade = "never")
library(pprof)
cat("pprof", as.character(packageVersion("pprof")), "from", find.package("pprof"), "\\n")
'''
r = subprocess.run(["Rscript", "-e", install], env=ENV, capture_output=True, text=True, timeout=3600)
print(r.stdout[-2000:])
if r.returncode != 0:
    print(r.stderr[-4000:])
print(f"exit {r.returncode}, {time.time() - t0:.0f} s")

# COMMAND ----------

TABLE = "cdr_prod.cdr_pda_desy.pprof_agent_test"
t0 = time.time()
pdf = spark.table(TABLE).toPandas()
tmp = tempfile.mkdtemp(dir=WORK)
try:
    spec = {"data_file": f"{tmp}/data.csv", "out_file": f"{tmp}/result.json", "y": "y",
            "x": ["x1", "x2", "x3"], "provider": "provider_id", "cutoff": 10, "statistic": "score",
            "n_groups": 4}
    pdf.to_csv(spec["data_file"], index=False)
    r = subprocess.run(["Rscript", f"{REPO}/r_tools/profile_check.R", json.dumps(spec)],
                       env=ENV, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        print(r.stderr[-4000:])
    else:
        with open(spec["out_file"]) as f:
            print(json.dumps(json.load(f), indent=1))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print(f"read + R round trip: {time.time() - t0:.1f} s")
