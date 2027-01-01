import settings_model as sm, pathlib
def test_fields_visible_default_all_off():
 c=sm.defaults()["config"]["unlocker_pass1"]
 assert c["gpc_unlock"]=="all-off" and c["tpc_unlock"]=="all-off"
 assert "gpc_unlock" in pathlib.Path("src/settings_model.py").read_text(encoding='utf-8')
def test_2080_both_passes():
 for pas in (1,2):
  t=sm.render_tx_ini("D",sm.defaults(),pas)
  assert "gpc_unlock = all-off" in t and "tpc_unlock = all-off" in t
def test_4060_never():
 for pas in (1,2):
  t=sm.render_tx_ini("E",sm.defaults(),pas)
  assert "gpc_unlock" not in t and "tpc_unlock" not in t
def test_off_omits():
 st=sm.defaults();st["config"]["unlocker_pass1"]["gpc_unlock"]="off"
 t=sm.render_tx_ini("D",st,1);assert "gpc_unlock" not in t and "tpc_unlock = all-off" in t
def test_verify_tx_content(tmp_path=None):
 import tempfile, verify_usb
 with tempfile.TemporaryDirectory() as d:
  base=pathlib.Path(d)/"p1";nv=pathlib.Path(d)/"nv"
  for p in (base/"ventoy",base/"Profiles",base/"GPU-Tools",base/"EFI/NVUNLOCK2",nv/"EFI/BOOT"):p.mkdir(parents=True)
  for rel in ("ventoy/ventoy.json","ventoy/ventoy_grub.cfg","Profiles/selection.json","GPU-Tools/session.json","Start.txt","EFI/NVUNLOCK2/BOOTX64.EFI","ssdiag.exe","tx.bin"): (base/rel).write_bytes(b"x")
  (base/"BIOS-Tools").mkdir();(base/"BIOS-Tools/manifest.json").write_text("[]")
  for rel in ("EFI/BOOT/BOOTX64.EFI","ssdiag.exe","tx.bin"):(nv/rel).write_bytes(b"x")
  (base/"tx.ini").write_text("gpc_unlock = all-off\ntpc_unlock = all-off\n")
  (nv/"tx.ini").write_text("gpc_unlock = all-off\n")
  ok,lines=verify_usb.verify_usb(base,nv_root=nv,bins=("tx.bin",),tx_expect=("gpc_unlock = all-off","tpc_unlock = all-off"))
  assert not ok and any("tx.ini P3" in x and "MISSING" in x for x in lines)
