# pprof Agent

A provider-profiling agent for analysts working inside the CMS Databricks workspace. It runs in the
analyst's own notebook session on their classic cluster, as the analyst: it reads Unity Catalog tables in
place, calls a Databricks-hosted model endpoint, and computes with pprof through a harness that only lets
the model call verified tools.

## Layout

```
notebooks/   Databricks notebooks (source format), synced to the workspace through a Git folder
```

## Rules for this repository

- Code only. Never commit data, extracts, or notebook outputs (Git folders commit notebooks without outputs).
- Tests and examples use simulated data only.
