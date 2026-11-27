# Databricks notebook source
# MAGIC %md
# MAGIC # UI test N2b: can your cluster serve a full chat page?
# MAGIC
# MAGIC Run on a **classic cluster**. Installs nothing: a small web server from the Python standard library runs on
# MAGIC your cluster, as you. Open the link, type something, press Send. A working page shows
# MAGIC `200 {"echo": ..., "spark_rows": 25132}`, which means the page can send requests back to your cluster and the
# MAGIC cluster can read the table in place for it. A 404 / 502 / 403 means pages served from a cluster are not
# MAGIC reachable in this workspace, and the chat stays inside the notebook (N1).

# COMMAND ----------

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE = """<!doctype html><html><body style="font-family:sans-serif;max-width:640px;margin:40px auto">
<h2>pprof Agent: page served from your cluster</h2>
<p>If you can read this, the cluster can serve pages to your browser.</p>
<input id="q" placeholder="type something" style="width:70%"> <button onclick="send()">Send</button>
<pre id="out"></pre>
<script>
async function send() {
  const r = await fetch("echo", {method: "POST", headers: {"Content-Type": "application/json"},
                                 body: JSON.stringify({text: document.getElementById("q").value})});
  document.getElementById("out").textContent = r.status + " " + await r.text();
}
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, content_type):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(200, PAGE, "text/html; charset=utf-8")

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        text = json.loads(self.rfile.read(length) or b"{}").get("text", "")
        rows = spark.table("cdr_prod.cdr_pda_desy.pprof_agent_test").count()
        self._send(200, json.dumps({"echo": text, "spark_rows": rows}), "application/json")

    def log_message(self, *args):
        pass


if "server" in globals():          # re-running the cell: stop the previous server first
    server.shutdown()
    server.server_close()
port = 7861
server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()

ctx = dbutils.notebook.entry_point.getDbutils().notebook().getContext()
org = ctx.tags().get("orgId").get()
cluster = spark.conf.get("spark.databricks.clusterUsageTags.clusterId")
workspace = spark.conf.get("spark.databricks.workspaceUrl")
url = f"https://{workspace}/driver-proxy/o/{org}/{cluster}/{port}/"
displayHTML(f'<a href="{url}" target="_blank">Open the test page in a new tab</a><br><code>{url}</code>')
