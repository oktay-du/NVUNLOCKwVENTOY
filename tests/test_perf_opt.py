import os, tempfile, perf
def test_fast_json_roundtrip():
    assert perf.fast_loads(perf.fast_dumps({"a":[1,2],"ü":"ß"}))=={"a":[1,2],"ü":"ß"}
    assert perf.fast_loads('{"a":1}',object_pairs_hook=lambda p:dict(p))=={"a":1}
def test_search_index_fuzzy_and_substring():
    idx=perf.SearchIndex([{"key":"usb","name":"nv-uefi-unlocker rc7","os":"WL"},
                          {"key":"lact","name":"LACT monitoring","os":"L"}])
    assert idx.search("unlocker")[0]["key"]=="usb"
    assert idx.search("")[0]["key"]=="usb"
def test_sqlite_index():
    with tempfile.TemporaryDirectory() as d:
        db=os.path.join(d,"c.db")
        perf.build_sqlite_index(db,[{"key":"usb","name":"Unlocker","os":"WL"}])
        assert perf.search_sqlite_index(db,"unlock")==["usb"]
        assert perf.search_sqlite_index(db,"unlock","L")==["usb"]
def test_ttl_and_virtual_and_parallel():
    c=perf.TTLCache(60); assert c.get("k",lambda:42)==42 and c.get("k")==42
    assert perf.virtual_window(range(500),0,200)[2] is True
    assert perf.parallel_io(lambda x:x*2,[1,2,3])==[2,4,6]
def test_hash_many_and_startup():
    with tempfile.TemporaryDirectory() as d:
        paths=[]
        for i in range(10):
            p=os.path.join(d,f"{i}.bin"); open(p,"wb").write(b"x"*i); paths.append(p)
        assert len(perf.hash_many(paths))==10
    r=perf.startup_report(); assert "json_backend" in r and "imports_ms" in r
def test_property_virtual_window():
    # Property: pages partition the list without loss (Hypothesis config in pyproject)
    for n in (0,1,7,200,201,1000):
        rows=list(range(n)); got=[]; off=0
        while True:
            page,total,more=perf.virtual_window(rows,off,200); got+=page
            if not more: break
            off+=200
        assert got==rows

def test_hash_rechecks_same_timestamp(tmp_path):
    p = tmp_path / "test.bin"
    p.write_bytes(b"123")
    original = perf.sha256_file(p)
    stamp = p.stat().st_mtime_ns
    p.write_bytes(b"456")
    os.utime(p, ns=(stamp, stamp))
    assert perf.sha256_file(p) != original


def test_runtime(monkeypatch):
    monkeypatch.setenv("PYTHON_JIT", "1")
    monkeypatch.setattr(perf.sys, "_jit", None, raising=False)
    assert not perf.runtime_status()["jit_enabled"]
    assert not perf.runtime_status()["jit_available"]
