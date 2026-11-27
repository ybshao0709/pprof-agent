# Databricks notebook source
# MAGIC %md
# MAGIC # UI test N2: full-page chat served from your own cluster
# MAGIC
# MAGIC Run on a **classic cluster**. The chat page runs on your cluster as **you**; open it with the link that
# MAGIC the last cell prints. If the link gives 404 or 502, the workspace does not allow pages served from a
# MAGIC cluster, and the inline chat (N1) is the interface.

# COMMAND ----------

# MAGIC %pip install -q gradio==4.44.1

# COMMAND ----------

import gradio as gr
from databricks.sdk import WorkspaceClient

ctx = dbutils.notebook.entry_point.getDbutils().notebook().getContext()
w = WorkspaceClient(host=ctx.apiUrl().get(), token=ctx.apiToken().get())   # your own identity
ENDPOINT = "databricks-claude-sonnet-4-6"


def respond(message, history):
    msgs = []
    for user, bot in history:
        msgs += [{"role": "user", "content": user}, {"role": "assistant", "content": bot}]
    msgs.append({"role": "user", "content": message})
    r = w.api_client.do("POST", f"/serving-endpoints/{ENDPOINT}/invocations",
                        body={"messages": msgs, "max_tokens": 500})
    return r["choices"][0]["message"]["content"]


port = 7860
org = ctx.tags().get("orgId").get()
cluster = spark.conf.get("spark.databricks.clusterUsageTags.clusterId")
root = f"/driver-proxy/o/{org}/{cluster}/{port}"
demo = gr.ChatInterface(respond, title="pprof Agent (UI test)")
demo.launch(server_name="0.0.0.0", server_port=port, root_path=root, prevent_thread_lock=True)
workspace = spark.conf.get("spark.databricks.workspaceUrl")
displayHTML(f'<a href="https://{workspace}{root}/" target="_blank">Open the chat in a new tab</a>')
