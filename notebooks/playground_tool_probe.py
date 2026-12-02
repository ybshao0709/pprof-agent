# Databricks notebook source
# MAGIC %md
# MAGIC # Playground tool probe
# MAGIC
# MAGIC Where do Playground tools run, and could pprof_py run there? This notebook registers one test function,
# MAGIC `cdr_prod.cdr_pda_desy.pprof_env_probe`, which reads no data and only reports its own environment:
# MAGIC whether `/dbfs/mnt/...` is visible, which pprof_py dependencies are installed, and whether PyPI / GitHub are
# MAGIC reachable.
# MAGIC
# MAGIC Attach **Serverless** (CPU, not GPU) and click Run all. The SQL Editor cannot create it: its warehouse is a
# MAGIC classic SQL warehouse, which does not support Python functions.

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE FUNCTION cdr_prod.cdr_pda_desy.pprof_env_probe()
# MAGIC RETURNS STRING
# MAGIC LANGUAGE PYTHON
# MAGIC COMMENT 'Test tool: reports whether this environment can see the DBFS mounts, which pprof_py dependencies are installed, and internet access. Returns JSON; reads no data.'
# MAGIC AS $$
# MAGIC import json, os, sys, platform, importlib.util, importlib.metadata, urllib.request
# MAGIC out = {"python": sys.version.split()[0], "machine": platform.machine()}
# MAGIC out["dbfs_exists"] = os.path.isdir("/dbfs")
# MAGIC for p in ["/dbfs/mnt/measures", "/dbfs/mnt/oversight"]:
# MAGIC     try:
# MAGIC         out[p] = str(len(os.listdir(p))) + " entries"
# MAGIC     except Exception as e:
# MAGIC         out[p] = type(e).__name__ + ": " + str(e)[:150]
# MAGIC pk = {}
# MAGIC for name in ["numpy", "pandas", "scipy", "numba", "fast_poibin", "matplotlib", "pprof_py"]:
# MAGIC     try:
# MAGIC         pk[name] = importlib.metadata.version(name) if importlib.util.find_spec(name) else "not installed"
# MAGIC     except Exception:
# MAGIC         pk[name] = "installed, version unknown"
# MAGIC out["packages"] = pk
# MAGIC net = {}
# MAGIC for name, url in [("PyPI", "https://pypi.org/simple/pip/"), ("GitHub", "https://github.com")]:
# MAGIC     try:
# MAGIC         net[name] = "HTTP " + str(urllib.request.urlopen(url, timeout=5).status)
# MAGIC     except Exception as e:
# MAGIC         net[name] = type(e).__name__ + ": " + str(e)[:120]
# MAGIC out["internet"] = net
# MAGIC return json.dumps(out)
# MAGIC $$;

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT cdr_prod.cdr_pda_desy.pprof_env_probe() AS probe;

# COMMAND ----------

# MAGIC %md
# MAGIC ## Next: call it from Playground (the environment we actually care about)
# MAGIC
# MAGIC AI/ML → Playground → choose a model (e.g. Claude Sonnet 4.6) → add the function
# MAGIC `cdr_prod.cdr_pda_desy.pprof_env_probe` as a tool → ask: *Call pprof_env_probe and show me its output exactly.*
# MAGIC
# MAGIC When done, delete the function (run this in any SQL cell):
# MAGIC
# MAGIC ```
# MAGIC DROP FUNCTION IF EXISTS cdr_prod.cdr_pda_desy.pprof_env_probe;
# MAGIC ```
