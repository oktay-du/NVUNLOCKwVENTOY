"""Device-specific GPU config (0.67.0).

why were only two GPUs (MSI RTX 4060 Laptop /
ASUS RTX 2080 Max-Q, hard-coded profiles E/D) selectable with a
correct config?  Find the right config for ALL GPUs, device
specific, not only generation/model.

Resolution is by exact PCI device ID (+ subsystem board ID when
known), never by drive letter and never by family name alone:

  route   PCI device-ID range (upstream nv-uefi-unlocker routing)
  tu10x   1E02-1F80  Turing TU102/104/106 (RTX 20, CMP 40/50HX,
                     TU106-build GTX 1650/1660) -> gpc+tpc all-off,
                     rebar=auto, quadro=true, GSP recommended
  tu11x   1F81-1FFF, 2182-21D1  Turing TU116/117 (GTX 16,
                     CMP 30HX) -> tpc all-off only (no whole-GPC
                     default, per-card candidate upstream),
                     rebar=auto, quadro=false (no Tensor/Quadro)
  ga102   2200-223F, 2400-25FF  Ampere GA10x -> no gpc/tpc
                     (DSOV blocks TPC re-sense), ReBAR native,
                     quadro=true
  ad102   2600-28FF  Ada -> no gpc/tpc (Turing-only keys),
                     ReBAR native, quadro=true
  none    Pascal/GA100/Blackwell/AMD/Intel -> rc7 unsupported,
                     no tx.ini lines invented

Mobile/Max-Q/Laptop (from the exact model name, variant or a
subsystem-specific model label) makes RTD3=0 mandatory (hybrid
graphics parks the dGPU and drops the unlock); desktop does not
need it.  A subsystem only refines the displayed board name; it
never changes the route, because upstream routes by chip family
and a routed ID is not an individual hardware test.
"""
import re

ROUTES = (
    # (lo, hi, route, maker_family, arch)
    (0x1E02, 0x1F80, "tu10x", "20", "Turing TU102/104/106"),
    (0x1F81, 0x1FFF, "tu11x", "16", "Turing TU116/117"),
    (0x2182, 0x21D1, "tu11x", "16", "Turing TU116/117"),
    (0x2200, 0x223F, "ga102", "30", "Ampere GA10x"),
    (0x2400, 0x25FF, "ga102", "30", "Ampere GA10x"),
    (0x2600, 0x28FF, "ad102", "40", "Ada AD10x"),
)

def _norm_dev(dev):
    s = str(dev or "").strip().upper()
    return s if re.fullmatch(r"[0-9A-F]{4}", s) else ""


def _norm_sub(sub):
    s = str(sub or "").strip().upper()
    return s if re.fullmatch(r"[0-9A-F]{8}", s) else ""


def route_for(dev):
    """(route, maker_family, arch) or (None, None, '')."""
    d = _norm_dev(dev)
    if not d:
        return None, None, ""
    x = int(d, 16)
    for lo, hi, route, fam, arch in ROUTES:
        if lo <= x <= hi:
            return route, fam, arch
    return None, None, ""


def resolve(dev="", sub="", name="", variant="", vram="", models=None):
    """Full device-specific config dict for one exact GPU.

    dev/sub: PCI device / subsystem IDs (hex).  name/variant/vram:
    picker labels.  models: models.json dict (device and
    'DEV:VVVV:DDDD' subsystem labels) for the exact board name.
    """
    dev = _norm_dev(dev)
    sub = _norm_sub(sub)
    models = models or {}
    exact_name = ""
    if dev and sub:
        # models.json subsystem key: DEV:subvendor:subdevice,
        # subsystem ID itself is subdevice+subvendor.
        exact_name = models.get(f"{dev}:{sub[4:]}:{sub[:4]}", "")
    if not exact_name and dev:
        exact_name = models.get(dev, "")
    display = exact_name or str(name or "").strip() or dev or "Unknown"
    route, fam, arch = route_for(dev)
    if route is None and not dev:
        # No device ID chosen yet: fall back to the series in the
        # name only for display/defaults, marked not device-exact.
        m = re.search(r"\b(?:RTX|GTX)\s*([1-5][0-9])[0-9]{2}\b",
                      display, re.I)
        fam = m.group(1) if m else None
        route = {"16": "tu11x", "20": "tu10x", "30": "ga102",
                 "40": "ad102"}.get(fam or "")
        arch = {"tu11x": "Turing TU116/117",
                "tu10x": "Turing TU102/104/106",
                "ga102": "Ampere GA10x",
                "ad102": "Ada AD10x"}.get(route or "", "")
    turing = route in ("tu10x", "tu11x")
    mobile = bool(re.search(r"laptop|max-?q|mobile",
                            f"{display} {variant}", re.I))
    return {
        "dev": dev, "sub": sub, "name": display,
        "variant": str(variant or ""), "vram": str(vram or ""),
        "device_exact": bool(dev),
        "route": route, "maker_family": fam if route else None,
        "arch": arch, "rc7": route is not None,
        # tx.ini defaults for exactly this device:
        "gpc_unlock": "all-off" if route == "tu10x" else None,
        "tpc_unlock": "all-off" if turing else None,
        "rebar_arm": "auto" if turing else None,
        "quadro": route != "tu11x" if route else None,
        # platform prerequisites:
        "mobile": mobile,
        "rtd3_required": bool(mobile and route),
        "gsp_recommended": turing,
        "evidence": ("PCI route only. Boot and runtime state unverified."
                     if route else "rc7 not supported"),
    }


def from_card(card, models=None):
    """gpu_picker.Card (family, variant, memory, dev, sub)."""
    return resolve(dev=getattr(card, "dev", ""),
                   sub=getattr(card, "sub", ""),
                   name=getattr(card, "family", ""),
                   variant=getattr(card, "variant", ""),
                   vram=getattr(card, "memory", ""), models=models)


def tx_expect(cfg, user_cfg=None):
    """tx.ini lines the file check must find for this device."""
    user_cfg = user_cfg or {}
    out = []
    for key in ("gpc_unlock", "tpc_unlock"):
        if cfg.get(key):
            v = str(user_cfg.get(key, cfg[key]) or "").strip().lower()
            if v not in ("", "off", "none", "no"):
                out.append(f"{key} = {v if v == 'all-off' or re.fullmatch(r'(gpc|tpc)[0-9]+', v) else 'all-off'}")
    if cfg.get("rebar_arm"):
        v = str(user_cfg.get("rebar_arm", "auto") or "").strip().lower()
        if v not in ("", "off", "none", "no"):
            out.append(f"rebar = {v if v in ('auto', '13', '7') else 'auto'}")
            out.append("rebar_realloc = best-effort")
    if cfg.get("quadro") is not None:
        q = bool(user_cfg.get("quadro", True)) and cfg["quadro"]
        out.append(f"quadro = {str(q).lower()}")
    return tuple(out)


def tx_forbid(cfg):
    """tx.ini key prefixes that must NOT appear for this device.

    Ada/Ampere: no gpc/tpc/rebar lines (Turing-only keys, ReBAR
    native).  TU116/117: no gpc line.  The file check fails if a
    forbidden line is present, so a tx.ini written for the wrong
    GPU (local 4060 config on a 2080 stick, or the reverse)
    is caught before eject instead of passing on quadro alone.
    """
    out = []
    if not cfg.get("gpc_unlock"):
        out.append("gpc_unlock")
    if not cfg.get("tpc_unlock"):
        out.append("tpc_unlock")
    if not cfg.get("rebar_arm"):
        out.append("rebar")
        out.append("rebar_realloc")
    return tuple(out)


def render(cfg):
    """One preview line naming the exact device and its config."""
    ident = cfg["dev"] or "Without Device ID"
    if cfg["sub"]:
        ident += "/" + cfg["sub"]
    if not cfg["rc7"]:
        return (f"GPU-Config {ident} {cfg['name']}: rc7 is not "
                "Supported (No GPC/tpc/ReBAR arm, no "
                "Wrong Family-40 Payload)")
    parts = [f"Route {cfg['route']}", f"Maker-Family "
             f"{cfg['maker_family']}"]
    parts.append("gpc_unlock=all-off" if cfg["gpc_unlock"]
                 else "omit gpc_unlock")
    parts.append("tpc_unlock=all-off" if cfg["tpc_unlock"]
                 else "omit tpc_unlock")
    parts.append("rebar=auto" if cfg["rebar_arm"]
                 else "ReBAR native, no rebar line")
    parts.append("quadro=" + str(cfg["quadro"]).lower())
    parts.append("RTD3=0 required (mobile or hybrid graphics)"
                 if cfg["rtd3_required"] else "RTD3 is not required")
    if cfg["gsp_recommended"]:
        parts.append("GSP recommended")
    return (f"GPU-Config {ident} {cfg['name']} ({cfg['arch']}): "
            + ", ".join(parts) + f" [{cfg['evidence']}]")
