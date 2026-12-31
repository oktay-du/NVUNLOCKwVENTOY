import settings_model as sm, registry_scripts as rs

def test_status_ok_missing_incorrect():
    st=sm.defaults()
    actual={"reg_game_mode":1,"reg_hags":1,"reg_rtd3":0}
    rows={r["key"]:r for r in rs.status_rows(st,actual)}
    assert rows["reg_game_mode"]["status"]=="OK"
    assert rows["reg_hags"]["status"]=="incorrect"
    assert rows["reg_cpu_priority"]["status"]=="missing"
    assert "reg_rebar_profile" not in rows  # rc7 disables the alternative by default
    st["enabled"]["reg_rebar_profile"] = True
    assert any(r["key"] == "reg_rebar_profile" and r["status"] == "check-only" for r in rs.status_rows(st,actual))
    s=rs.summary(list(rows.values())); assert s["todo"]>=2 and not s["all_ok"]

def test_before_usb():
    st=sm.defaults(); rows=rs.status_rows(st,{"reg_game_mode":1})
    assert rs.before_usb_decision(rows,True)=="apply_before_usb"
    assert rs.before_usb_decision(rows,False)=="skip_confirmed"
    full={k:v[3] for k,v in rs.READ_MAP.items()}; full["reg_rtd3"]=0
    rows2=rs.status_rows(st,full)
    # Optional on, risky off -> Everything is OK
    assert rs.before_usb_decision(rows2,True)=="no_action_needed", rows2

def test_page_and_scripts():
    txt=rs.render_page(sm.defaults(),{"reg_game_mode":1})
    assert "Registry and Scripts" in txt and "[OK]" in txt and "Apply-RegistryMods" in txt
    assert any("Nahimic" in n for n,_,_ in rs.SCRIPTS)
