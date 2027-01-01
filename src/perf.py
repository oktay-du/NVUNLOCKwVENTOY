"""Performance layer for NVUNLOCKwVENTOY. Optional accelerators only when
already installed (orjson/msgspec, RapidFuzz, httpx); stdlib fallback always.
Nothing here installs or changes packages."""
from __future__ import annotations
import hashlib, importlib, json as _json, os, sys, threading, time
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
_START = time.perf_counter()

def jit_enabled():
    return getattr(getattr(sys, "_jit", None), "is_enabled", lambda: False)()


def runtime_status():
    return {"python": sys.version.split()[0], "jit_enabled": jit_enabled(),
            "jit_available": getattr(getattr(sys, "_jit", None), "is_available", lambda: False)(),
            "gil_enabled": getattr(sys, "_is_gil_enabled", lambda: True)(),
            "frozen": bool(getattr(sys, "frozen", False))}


def optional_status():
    out={**runtime_status(), "jit_env":os.getenv("PYTHON_JIT") == "1", "json_backend":json_backend()}
    for name in ("orjson","msgspec","rapidfuzz","httpx","numpy"):
        try:
            from importlib.metadata import version
            out[name]=version(name)
        except Exception: out[name]=None
    return out

def lazy(name):
    class _Lazy:
        _mod=None
        def __getattr__(self,item):
            if self._mod is None: self._mod=importlib.import_module(name)
            return getattr(self._mod,item)
    return _Lazy()

def memoize(fn): return lru_cache(maxsize=8192)(fn)

class TTLCache:
    __slots__=("ttl","_data","_lock")
    def __init__(self,ttl=300.0): self.ttl=ttl;self._data={};self._lock=threading.Lock()
    def get(self,key,factory=None):
        now=time.monotonic()
        with self._lock:
            hit=self._data.get(key)
            if hit and hit[0]>now: return hit[1]
        if factory is None: return None
        value=factory()
        with self._lock: self._data[key]=(now+self.ttl,value)
        return value
    def clear(self):
        with self._lock: self._data.clear()

@lru_cache(maxsize=1)
def _json_impl():
    try:
        import orjson; return ("orjson",orjson.loads,lambda o:orjson.dumps(o).decode())
    except Exception: pass
    try:
        import msgspec; d,e=msgspec.json.Decoder(),msgspec.json.Encoder()
        return ("msgspec",d.decode,lambda o:e.encode(o).decode())
    except Exception:
        return ("stdlib",_json.loads,lambda o:_json.dumps(o,ensure_ascii=False))

def json_backend(): return _json_impl()[0]
def fast_loads(data,**kw):
    return _json.loads(data,**kw) if kw else _json_impl()[1](data)
def fast_dumps(obj,indent=None):
    if indent is not None: return _json.dumps(obj,ensure_ascii=False,indent=indent)
    try: return _json_impl()[2](obj)
    except (TypeError,ValueError): return _json.dumps(obj,ensure_ascii=False,default=str)

@lru_cache(maxsize=256)
def _read_json_cached(path,size,mtime_ns): return fast_loads(Path(path).read_bytes().removeprefix(b"\xef\xbb\xbf"))
def read_json_cached(path):
    st=os.stat(path); return _read_json_cached(os.path.abspath(path),st.st_size,st.st_mtime_ns)

def sha256_file(path):
    # Never accept a digest solely from file length and mtime.
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def hash_many(paths, workers=None):
    paths = list(dict.fromkeys(map(str, paths)))
    # file_digest releases the GIL for large buffers. No spawned GUI processes.
    digests = parallel_io(sha256_file, paths, workers=max(1, min(workers or 4, 8)))
    return dict(zip(paths, digests))


def parallel_io(fn,items,workers=8):
    items=list(items)
    if len(items)<2: return [fn(x) for x in items]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=min(workers,len(items))) as ex: return list(ex.map(fn,items))

_opener=None; _httpx_client=None
def _get_opener():
    global _opener
    if _opener is None:
        import urllib.request
        _opener=urllib.request.build_opener()
        _opener.addheaders=[("User-Agent","NVUNLOCKwVENTOY/0.78.8")]
    return _opener

@contextmanager
def http_open(url,timeout=35):
    """Pooled HTTP: httpx keep-alive when installed, else reused urllib opener."""
    global _httpx_client
    try:
        import httpx
        if _httpx_client is None:
            _httpx_client=httpx.Client(follow_redirects=True,timeout=timeout,
                limits=httpx.Limits(max_connections=16,max_keepalive_connections=8),
                headers={"User-Agent":"NVUNLOCKwVENTOY/0.78.8"})
        with _httpx_client.stream("GET",url) as resp:
            resp.raise_for_status()
            class _Resp:
                url=str(resp.url)
                _it=resp.iter_bytes(65536); _buf=b""
                def read(self,n=-1):
                    if n is None or n<0:
                        data=self._buf+b"".join(self._it); self._buf=b""; return data
                    while len(self._buf)<n:
                        try: self._buf+=next(self._it)
                        except StopIteration: break
                    data,self._buf=self._buf[:n],self._buf[n:]; return data
            yield _Resp()
        return
    except ImportError: pass
    import urllib.request
    req=urllib.request.Request(url,headers={"User-Agent":"NVUNLOCKwVENTOY/0.78.8"})
    with _get_opener().open(req,timeout=timeout) as resp: yield resp

def _search_text(item):
    parts=[str(item.get(k,"")) for k in ("key","name","label","os")]
    parts+=[str(x) for x in item.get("assessment",[])]
    return " ".join(parts).lower()

class SearchIndex:
    __slots__=("items","texts","_fuzz")
    def __init__(self,items):
        self.items=list(items); self.texts=[_search_text(x) for x in self.items]
        try:
            from rapidfuzz import fuzz; self._fuzz=fuzz
        except Exception: self._fuzz=None
    def search(self,query,limit=None):
        q=(query or "").strip().lower()
        if not q: return list(self.items)
        from difflib import SequenceMatcher
        scored=[]
        for item,text in zip(self.items,self.texts):
            if q in text: score=100.0
            elif self._fuzz is not None: score=self._fuzz.partial_ratio(q,text)
            else: score=SequenceMatcher(None,q,text).ratio()*100
            if score>=55: scored.append((score,item))
        scored.sort(key=lambda s:-s[0]); out=[i for _,i in scored]
        return out[:limit] if limit else out

def build_sqlite_index(db_path,items):
    import sqlite3
    con=sqlite3.connect(db_path)
    try:
        con.executescript("DROP TABLE IF EXISTS catalog;"
            "CREATE TABLE catalog(key TEXT PRIMARY KEY,name TEXT,os TEXT,text TEXT);"
            "CREATE INDEX idx_catalog_os ON catalog(os);"
            "CREATE INDEX idx_catalog_name ON catalog(name);")
        con.executemany("INSERT OR REPLACE INTO catalog VALUES(?,?,?,?)",
            [(x.get("key",""),x.get("name",x.get("label","")),x.get("os",""),_search_text(x)) for x in items])
        con.commit()
    finally: con.close()
    return str(db_path)

def search_sqlite_index(db_path,query,oscode=None):
    import sqlite3
    con=sqlite3.connect(f"file:{db_path}?mode=ro",uri=True)
    try:
        sql="SELECT key FROM catalog WHERE text LIKE ?"; args=[f"%{(query or '').lower()}%"]
        if oscode: sql+=" AND os LIKE ?"; args.append(f"%{oscode}%")
        return [r[0] for r in con.execute(sql,args)]
    finally: con.close()

class Debouncer:
    __slots__=("widget","delay_ms","_job")
    def __init__(self,widget,delay_ms=180): self.widget=widget;self.delay_ms=delay_ms;self._job=None
    def call(self,fn):
        if self._job is not None:
            try: self.widget.after_cancel(self._job)
            except Exception: pass
        self._job=self.widget.after(self.delay_ms,fn)

def virtual_window(rows,offset,page_size=200):
    if not isinstance(rows, (list, tuple, range)): rows=list(rows)
    offset=max(0,offset)
    return list(rows[offset:offset+page_size]),len(rows),offset+page_size<len(rows)

def timed_import(name):
    t0=time.perf_counter(); mod=importlib.import_module(name)
    return mod,round((time.perf_counter()-t0)*1000,2)

def startup_report(modules=("settings_model","categories","incompatible")):
    report={"since_process_start_ms":round((time.perf_counter()-_START)*1000,2),
            **optional_status(),"imports_ms":{}}
    for name in modules:
        try: report["imports_ms"][name]=timed_import(name)[1]
        except Exception as exc: report["imports_ms"][name]=f"error: {exc}"
    return report

def benchmark(fn,rounds=5):
    times=[]
    for _ in range(rounds):
        t0=time.perf_counter(); fn(); times.append(time.perf_counter()-t0)
    return {"rounds":rounds,"min_ms":round(min(times)*1000,3),
            "median_ms":round(sorted(times)[len(times)//2]*1000,3)}
