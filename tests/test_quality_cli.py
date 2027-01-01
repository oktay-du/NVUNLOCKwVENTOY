import json, subprocess, sys
import cli, mcp_server, perf
def test_cli_list(capsys=None):
    assert cli.main(["list"])==0
def test_mcp_tools():
    r=mcp_server.handle({"jsonrpc":"2.0","id":1,"method":"tools/list"})
    assert {t["name"] for t in r["result"]["tools"] if t["name"] not in mcp_server.CONTROL} == {"diagnostic_history","diagnostic_compare","model_list", "model_answer", "model_summary", "capabilities", "ui_routes", "list_mods", "defaults", "gpu_config", "gpu_compare", "gpu_mods","mod_library","mod_plan", "tx_ini", "ventoy_cfg", "registry_plan", "perf", "partition_plan"}
    r=mcp_server.handle({"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"tx_ini","arguments":{"letter":"D"}}})
    assert "gpc_unlock" in r["result"]["content"][0]["text"]
def test_perf_hash(tmp_path=None):
    import tempfile, os
    with tempfile.NamedTemporaryFile(delete=False) as f: f.write(b"nvmod"); p=f.name
    assert len(perf.sha256_file(p))==64; os.unlink(p)
if __name__=="__main__":
    test_cli_list(); test_mcp_tools(); test_perf_hash(); print("quality-cli tests OK")
