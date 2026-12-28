#!/usr/bin/env python3
"""Mutation tests: plant one defect in a temporary copy and require the engine test to FAIL on it.
usage: python3 tools/mutate.py <godot binary>      (project must be imported)
       python3 tools/mutate.py --check             (only checks that every mutation still applies)"""
import os,shutil,subprocess,sys,tempfile
M=[ # name, expected failing check (prefix), [(old,new),...] in main.gd
 ("no_absorb","land_absorb",[("var drop=absorb_amp*e","var drop=0.0")]),
 ("frozen_legs_on_landing","slide_land_",[("play(n,.1 if start else blend,sp/nat[n] if n in nat else 1.0)","play(n,.1 if start else blend,(0.0 if absorb_t>=0 else sp/nat[n]) if n in nat else 1.0)")]),
 ("sunk_model","penetration",[("model.position.y=0.0\n","model.position.y=-0.05\n\tif true: return\n")]),
 ("floating_model","float",[("model.position.y=0.0\n","model.position.y=0.06\n")]),
 ("sliding_walk","slide_walk",[('{"walk":1.4','{"walk":4.0')]),
 ("no_camera_collision","camera_",[("arm.shape=SphereShape3D.new();arm.shape.radius=.25;","arm.collision_mask=0;")]),
 ("low_camera_pivot","camera_height",[("body.position+Vector3(0,1.5,0)","body.position+Vector3(0,.9,0)")]),
 ("no_dead_zone","deadzone",[("const DEAD=.12","const DEAD=.0")]),
 ("back_ignores_licenses","back",[("if info_bg.visible: close_licenses()\n\t\telse:","if false: pass\n\t\telse:")]),
 ("focus_keeps_input","focus",[("NOTIFICATION_APPLICATION_FOCUS_OUT: release_all()","NOTIFICATION_APPLICATION_FOCUS_OUT: pass")]),
 ("ignores_safe_area","safe_area",[("var x=safe.end.x-190","var x=get_viewport().get_visible_rect().end.x-190")]),
 ("knob_eats_touch","touch_knob",[("knob.mouse_filter=Control.MOUSE_FILTER_IGNORE;","")]),
 ("broken_save","save",[("f.store_string(JSON.stringify(r))",'f.store_string("x")')]),
 ("slow_run","speed_run",[("const RUN=4.8","const RUN=4.0")]),
 ("fast_walk","speed_walk",[("const WALK=1.4","const WALK=2.0")]),
]
def mutated(src,edits):
    for old,new in edits:
        assert src.count(old)==1,"mutation no longer applies: %r"%old
        src=src.replace(old,new)
    return src
def run(godot,folder):
    try:
        p=subprocess.run([godot,"--headless","--path",folder,"--fixed-fps","60","-s","res://tools/test_states.gd"],capture_output=True,text=True,timeout=300)
    except subprocess.TimeoutExpired:
        return "TIMEOUT",False
    out=p.stdout+p.stderr
    return out,p.returncode==0 and "RESULT PASS" in out and "SCRIPT ERROR" not in out
def main():
    root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src=open(os.path.join(root,"main.gd"),encoding="utf-8").read()
    muts=[(n,t,mutated(src,e)) for n,t,e in M]
    if sys.argv[1]=="--check":
        print("all",len(muts),"mutations apply");return 0
    godot=os.path.abspath(sys.argv[1]);ok=True
    out,passed=run(godot,root)
    if not passed: print(out);print("BASELINE FAIL: mutation tests not run");return 1
    for name,tag,code in muts:
        with tempfile.TemporaryDirectory() as tmp:
            copy=os.path.join(tmp,"p");shutil.copytree(root,copy,ignore=shutil.ignore_patterns("*.apk","*.jks"))
            open(os.path.join(copy,"main.gd"),"w",encoding="utf-8").write(code)
            out,passed=run(godot,copy)
        caught=not passed and "check failed: "+tag in out and "SCRIPT ERROR" not in out
        ok&=caught;print(("CAUGHT " if caught else "MISSED ")+name+" (expects "+tag+")",flush=True)
        if not caught: print(out[-2000:])
    out,passed=run(godot,root)
    print("BASELINE after mutations:","PASS" if passed else "FAIL")
    return 0 if ok and passed else 1
if __name__=="__main__": sys.exit(main())
