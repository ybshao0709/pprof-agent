# Databricks notebook source
# MAGIC %md
# MAGIC # UI test N1: chat box inside the notebook
# MAGIC
# MAGIC Run on a **classic cluster**. The chat box calls a model endpoint as **you** and lets the model use one
# MAGIC tool that reads a Unity Catalog table in place with Spark. Nothing is copied.
# MAGIC
# MAGIC Ask: *How many rows and providers are in cdr_prod.cdr_pda_desy.pprof_agent_test? The provider column is provider_id.*
# MAGIC Expected: 25132 rows, 150 providers, and a `[tool]` line.

# COMMAND ----------

import json
import ipywidgets as widgets
from IPython.display import display
from databricks.sdk import WorkspaceClient

ctx = dbutils.notebook.entry_point.getDbutils().notebook().getContext()
w = WorkspaceClient(host=ctx.apiUrl().get(), token=ctx.apiToken().get())   # your own identity
ENDPOINT = "databricks-claude-sonnet-4-6"
TOOLS = [{"type": "function", "function": {
    "name": "describe_table",
    "description": "Number of rows, the columns, and the number of distinct values of one column of a Unity Catalog table.",
    "parameters": {"type": "object", "properties": {
        "table": {"type": "string", "description": "catalog.schema.table"},
        "group_column": {"type": "string", "description": "column whose distinct values to count, e.g. the provider id"}},
        "required": ["table"]}}}]


def describe_table(table, group_column=None):
    df = spark.table(table)
    out = {"rows": df.count(), "columns": df.columns}
    if group_column:
        out[f"distinct {group_column}"] = df.select(group_column).distinct().count()
    return out


history = [{"role": "system", "content": "You help analysts profile health care providers. "
                                         "Use the tool to look at tables; report only numbers the tool returned."}]
log = widgets.Output(layout={"border": "1px solid #ccc", "height": "320px", "overflow_y": "auto", "padding": "6px"})
box = widgets.Text(placeholder="Ask a question", layout={"width": "85%"})
send = widgets.Button(description="Send", button_style="primary")


def ask(_):
    question = box.value.strip()
    if not question:
        return
    box.value = ""
    history.append({"role": "user", "content": question})
    with log:
        print("You:", question)
        try:
            for _ in range(5):
                r = w.api_client.do("POST", f"/serving-endpoints/{ENDPOINT}/invocations",
                                    body={"messages": history, "tools": TOOLS, "max_tokens": 800})
                msg = r["choices"][0]["message"]
                history.append(msg)
                if not msg.get("tool_calls"):
                    print("Agent:", msg.get("content"), "\n")
                    break
                for call in msg["tool_calls"]:
                    args = json.loads(call["function"]["arguments"] or "{}")
                    print(f"  [tool] describe_table({args})")
                    history.append({"role": "tool", "tool_call_id": call["id"],
                                    "content": json.dumps(describe_table(**args))})
        except Exception as e:
            print("FAILED:", type(e).__name__, str(e)[:400])


send.on_click(ask)
display(widgets.VBox([log, widgets.HBox([box, send])]))
