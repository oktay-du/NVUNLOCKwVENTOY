"""Verify-before-eject: Eject only after copying + File check.

After the complete copying process, check whether all expected files
Really on the stick (Present and not empty). Only if
Everything is OK, let Studio show the ejection dialogue.
"""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath


def _check(lines, label, path):
    p = Path(path)
    ok = p.is_file() and p.stat().st_size > 0
    lines.append(('OK  ' if ok else 'MISSING ') + label + ': ' + str(p)
                 + (f' ({p.stat().st_size} Bytes)' if ok else ''))
    return ok


def verify_usb(base, nv_root=None, bins=(), profile_name=None,
               scripts=(), copied=(), rescue=False, tx_expect=(),
               tx_forbid=()):
    """Reversing (ok, lines). base=P1, nv_root=P3 NVUNLOCK (or None)."""
    base = Path(base)
    lines = []
    ok = True
    # P1 Ventoy + Profile + Packages
    for label, rel in (('Ventoy-Config', 'ventoy/ventoy.json'),
                       ('Ventoy menu', 'ventoy/ventoy_grub.cfg'),
                       ('Profile selection', 'Profiles/selection.json'),
                       ('Package session', 'GPU-Tools/session.json'),
                       ('Start-Info', 'Start.txt')):
        ok = _check(lines, label, base / rel) and ok
    if profile_name:
        ok = _check(lines, 'Profile', base / 'Profiles' / (profile_name + '.json')) and ok
    for s in scripts or ():
        ok = _check(lines, 'Script', s) and ok
    if rescue:
        ok = _check(lines, 'WinPE Rescue.iso', base / 'YUMI/Rescue/Rescue.iso') and ok
        try:
            from recovery import check_first_menu, PE
            from profiles import once, CFG, GRUB
            config = json.loads((base/CFG).read_text(encoding="utf-8-sig"),object_pairs_hook=once)
            check_first_menu(config,(base/GRUB).read_text(encoding="utf-8-sig"),(base/PE).stat().st_size)
            lines.append("OK  Press 9 once in the first boot menu for GPU BIOS Rescue")
        except (OSError, KeyError, TypeError, AttributeError, ValueError) as exc:
            lines.append("Invalid key 9 rescue menu: " + str(exc))
            ok = False
    # BIOS-/Driver library: Manifest + Each copied file
    manifest = base / 'BIOS-Tools' / 'manifest.json'
    ok = _check(lines, 'BIOS-Manifest', manifest) and ok
    missing = [str(p) for p in (copied or ())
               if not (Path(p).is_file() and Path(p).stat().st_size > 0)]
    lines.append(('OK  ' if not missing else 'MISSING ')
                 + f'BIOS-/Driver files: {len(copied or ()) - len(missing)}/{len(copied or ())} Existing'
                 + ('' if not missing else ' - missing: ' + ', '.join(missing[:5])))
    ok = ok and not missing
    if manifest.is_file():
        try:
            entries = json.loads(manifest.read_text(encoding='utf-8'))
            from profiles import safe
            if not isinstance(entries, list):
                raise ValueError("Expected an array in BIOS manifest")
            gone = []
            seen = set()
            for entry in entries:
                rel = PureWindowsPath(entry['path'])
                if rel.anchor or '..' in rel.parts or ':' in str(rel) or rel in seen:
                    raise ValueError("Invalid or duplicate manifest path")
                seen.add(rel)
                file = safe(base, rel.as_posix())
                if not file.is_file() or not file.stat().st_size:
                    gone.append(str(rel))
                    continue
                with file.open('rb') as stream:
                    if hashlib.file_digest(stream, 'sha256').hexdigest() != entry['sha256'].lower():
                        lines.append('SHA256 mismatch: ' + str(rel))
                        gone.append(str(rel))
            if not entries:
                lines.append("INFO BIOS library is empty. No firmware is included.")
            lines.append(('OK  ' if not gone else 'MISSING ')
                         + f'Manifest entries: {len(entries) - len(gone)}/{len(entries)} verified')
            ok = ok and not gone
        except Exception as e:
            lines.append('Invalid manifest: ' + str(e)); ok = False
    if nv_root:
        from rc7_assets import VENTOY, DIRECT, verified, EFI_SHA, DIAG_SHA
        nv = Path(nv_root)
        for label,passed in (("NVUNLOCK rc7 P3",verified(nv/VENTOY,EFI_SHA)),
                             ("No early start before Ventoy",not (nv/DIRECT).exists()),
                             ("SSDiag",verified(nv/"ssdiag.exe",DIAG_SHA)),
                             ("Target on P3", (base/"ventoy/ventoy_grub.cfg").is_file() and
                               "chainloader ($vtoydev,3)/"+VENTOY in (base/"ventoy/ventoy_grub.cfg").read_text(encoding="utf8"))):
            lines.append(("OK  " if passed else "MISSING ")+label)
            ok=ok and passed
        found = sorted(p.name for p in nv.glob('*.bin') if p.stat().st_size > 0)
        want = sorted(bins or found)
        bins_ok = bool(found) and (not want or set(want) <= set(found))
        lines.append(('OK  ' if bins_ok else 'MISSING ')
                     + f'Payload-.bin NVUNLOCK: {len(found)} Existing'
                     + (f', Expected {len(want)}' if want else '')
                     + ('' if bins_ok else ' - ' + ', '.join(found or ['none'])))
        ok = ok and bins_ok
        for label, path in (('tx.ini P3' , nv / 'tx.ini'),):
            try:
                txt = path.read_text(encoding='utf-8', errors='replace')
            except Exception:
                txt = ''
            active = [line.strip() for line in txt.splitlines()
                      if line.strip() and not line.lstrip().startswith(('#', ';'))]
            miss = [x for x in (tx_expect or ()) if x not in active]
            if [v for v in active if v.lower().startswith("chain_target =")] != [r"chain_target = \EFI\Microsoft\Boot\bootmgfw.efi"]:
                miss.append("Windows EFI")
            keys_seen = [line.split('=', 1)[0].strip().lower() for line in active if '=' in line]
            if len(keys_seen) != len(set(keys_seen)):
                miss.append('unique configuration keys')
            # Reject GPC, TPC or ReBAR keys on the wrong GPU.
            # For example, on Ada/Ampere not standing, gpc not on TU116.
            keys = keys_seen
            bad = [k for k in (tx_forbid or ()) if k in keys]
            prob = (['missing ' + ', '.join(miss)] if miss else []) + \
                   (['Forbidden keys: ' + ', '.join(bad)] if bad else [])
            lines.append(('OK  ' if not prob else 'MISSING ') + label + ': '
                         + (', '.join(tx_expect) if tx_expect and not prob
                            else '; '.join(prob) if prob else 'No specification'))
            ok = ok and not prob
    # Empty write cache so that ejecting loses nothing
    try:
        os.sync()
    except Exception:
        pass
    lines.insert(0, 'File check after copying: '
                 + ('ALL FILES PRESENT' if ok else 'ERROR - DO NOT EJECT'))
    return ok, lines
