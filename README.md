# pprof Agent

A provider-profiling agent for analysts working inside the CMS Databricks workspace. It runs in the
analyst's own notebook session on their classic cluster, as the analyst: it reads the data in place on the
DBFS mounts (`/dbfs/mnt/...`), calls a Databricks-hosted model endpoint, and computes with pprof (R) through a
harness that only lets the model call verified tools.

## Layout

```
notebooks/   Databricks notebooks (source format), synced to the workspace through a Git folder
  ui_test_inline_chat.py   UI test N1: chat box inside the notebook (passed 2026-11-27)
  ui_test_proxy_page.py    UI test N2b: full chat page served from the analyst's cluster
  engine_check.py          pprof installed on the cluster, driven from Python through Rscript
  mount_access_check.py    control for app_mount_probe: the same mount checks, run as you on your cluster
  serverless_gpu_check.py  can Serverless GPU read the DBFS mounts; GPU, R, internet, preinstalled packages
  playground_tool_probe.py registers a test function to see where Playground tools run (DBFS, pprof_py deps, internet)
app_mount_probe/   Databricks App that checks whether an App can read the DBFS mounts (as its own identity)
r_tools/     R scripts the harness runs through Rscript (JSON in, JSON out, no row-level data out)
```

## Rules for this repository

- Code only. Never commit data, extracts, or notebook outputs (Git folders commit notebooks without outputs).
- Tests and examples use simulated data only. Access checks on real paths read only directory listings and file
  headers, and never show file contents.
