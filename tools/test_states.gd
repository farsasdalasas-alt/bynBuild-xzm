extends SceneTree
# Engine test (not a phone test). Touch events go through Input.parse_input_event, the real path.
# Feet are judged from the shoe MESH skinned here; nothing is read from main.gd's GUARD data.
const WANT=["idle","walk","run","walk","idle",
	"unarmed_jump","fall","land:idle","idle","walk",
	"unarmed_jump","fall","land:walk","walk","run",
	"unarmed_jump","fall","land:run","run","walk","idle"]
var m
var size:Vector2
var bad=[]
var seen=[]
var recording=false
var quits=0
var mesh_skin:Skin
var verts:PackedVector3Array
var bones:PackedInt32Array
var weights:PackedFloat32Array
var is_left=[]
var prev=PackedVector3Array()
var prev_body=Vector3.ZERO
var lowest=0.0
var worst=INF
var last_sp=0.0
var steady=0
var last_anim=""
var window=""
var slip={}
var hips=[]
func _initialize():
	Engine.max_fps=0
	m=load("res://main.tscn").instantiate();root.add_child(m)
	run_all()
func fail(tag,info=""):
	if not tag in bad: bad.append(tag);print("check failed: ",tag," ",info)
func check(ok,tag,info=""):
	if not ok: fail(tag,info)
# ---------- real input path ----------
func send(e):
	Input.parse_input_event(e);Input.flush_buffered_events()
func touch(id,pos,down):
	var e=InputEventScreenTouch.new();e.index=id;e.position=root.get_final_transform()*pos;e.pressed=down;send(e)
func drag(id,pos,rel=Vector2.ZERO):
	var t=root.get_final_transform()
	var e=InputEventScreenDrag.new();e.index=id;e.position=t*pos;e.relative=t.basis_xform(rel);send(e)
func left()->Vector2:
	return Vector2(size.x*.2,size.y*.6)
func right()->Vector2:
	return Vector2(size.x*.65,size.y*.4)
func move(y):
	if m.move_id<0: touch(0,left(),true)
	drag(0,left()+Vector2(0,y*100))
func stop():
	touch(0,left(),false)
func hold(n,id):
	touch(id,m.buttons[n].get_center(),true)
func lift(id):
	touch(id,Vector2.ZERO,false)
func tap(n):
	hold(n,2);lift(2)
# ---------- independent foot oracle ----------
func find_shoes():
	for mi in m.model.find_children("*","MeshInstance3D",true,false):
		for s in mi.mesh.get_surface_count():
			var mat=mi.mesh.surface_get_material(s)
			if mat!=null and "shoes" in mat.resource_name.to_lower():
				var a=mi.mesh.surface_get_arrays(s)
				verts=a[Mesh.ARRAY_VERTEX];bones=a[Mesh.ARRAY_BONES];weights=a[Mesh.ARRAY_WEIGHTS];mesh_skin=mi.skin
				var per=int(bones.size()/verts.size())
				for v in verts.size():
					var best=0
					for k in per:
						if weights[v*per+k]>weights[v*per+best]: best=k
					is_left.append("Left" in bind_bone_name(bones[v*per+best]))
				return true
	return false
func bind_index(i)->int:
	var b=mesh_skin.get_bind_bone(i)
	return b if b>=0 else m.skel.find_bone(mesh_skin.get_bind_name(i))
func bind_bone_name(i)->String:
	return m.skel.get_bone_name(bind_index(i))
func skinned()->PackedVector3Array:
	var mats=[]
	for i in mesh_skin.get_bind_count():
		mats.append(m.skel.global_transform*m.skel.get_bone_global_pose(bind_index(i))*mesh_skin.get_bind_pose(i))
	var per=int(bones.size()/verts.size())
	var out=PackedVector3Array();out.resize(verts.size())
	for v in verts.size():
		var p=Vector3.ZERO
		for k in per:
			var w=weights[v*per+k]
			if w>0.0: p+=(mats[bones[v*per+k]]*verts[v])*w
		out[v]=p
	return out
# ---------- per frame ----------
func sample():
	var now=skinned()
	var body_pos:Vector3=m.body.position
	var grounded:bool=m.body.is_on_floor()
	var a=str(m.anim.current_animation)
	if m.absorb_t>=0: a="land:"+a
	hips.append((m.skel.global_transform*m.skel.get_bone_global_pose(m.skel.find_bone("Hips"))).origin.y-body_pos.y)
	if hips.size()>48: hips.pop_front()
	var sp=Vector2(m.body.velocity.x,m.body.velocity.z).length()
	var support=-1
	lowest=INF
	for v in now.size():
		if now[v].y<lowest: lowest=now[v].y;support=v
	worst=min(worst,lowest)
	check(lowest>=-.01,"penetration","%s %.4f"%[a,lowest])
	steady=steady+1 if grounded and a==last_anim else 0
	last_anim=a
	if steady>=20 and a in ["idle","walk","land:idle","land:walk"]: check(lowest<=.03,"float","%s %.4f"%[a,lowest])
	check(abs(sp-last_sp)<=.2,"speed_step");last_sp=sp
	# slide: horizontal motion of the lowest vertex of the support foot while it touches the floor
	if window!="" and prev.size()==now.size() and now[support].y<.03 and prev[support].y<.03:
		var d=now[support]-prev[support]
		var bd=Vector2(body_pos.x-prev_body.x,body_pos.z-prev_body.z).length()
		if not slip.has(window): slip[window]=[0.0,0.0,0]
		slip[window][0]+=Vector2(d.x,d.z).length();slip[window][1]+=bd;slip[window][2]+=1
	prev=now;prev_body=body_pos
	if recording and (seen.is_empty() or seen[-1]!=a): seen.append(a)
func step(n):
	for i in n:
		await physics_frame
		sample()
func reset():
	for id in 4: lift(id)
	m.body.position=Vector3.ZERO;m.body.velocity=Vector3.ZERO;m.yaw=0.0;m.pitch=-.25
	prev=PackedVector3Array();last_sp=0.0;steady=0
	await step(40)
func land_after_jump(win,kind):
	# lowest hips of a full gait cycle before the jump, to compare the landing against
	var before=hips.min()
	tap("JUMP")
	var left_floor=false
	for i in 120:
		await step(1)
		if not m.body.is_on_floor(): left_floor=true
		elif left_floor:
			window=win
			var deepest=INF
			for k in 30:
				await step(1);deepest=min(deepest,hips[-1])
			window=""
			check(before-deepest>.04,"land_absorb","%s before %.3f deepest %.3f"%[kind,before,deepest])
			check(abs(hips[-1]-before)<.08,"land_recover",kind)
			return
	fail("jump","did not leave and return to floor")
func check_still(name,limit):
	# metres the support foot moved, for windows where the body barely travels
	if not slip.has(name) or slip[name][2]<4:
		fail("slide_"+name,"not enough floor contact");return
	print("SLIDE ",name," metres ",slip[name][0]," samples ",slip[name][2])
	check(slip[name][0]<limit,"slide_"+name,str(slip[name][0]))
func check_slide(name,limit):
	if not slip.has(name) or slip[name][2]<4 or slip[name][1]<=0.0:
		fail("slide_"+name,"not enough floor contact");return
	var ratio=slip[name][0]/slip[name][1]
	print("SLIDE ",name," ratio ",ratio," samples ",slip[name][2])
	check(ratio<limit,"slide_"+name,str(ratio))
# ---------- scenarios ----------
func run_all():
	for i in 10: await physics_frame
	if m.anim==null or m.skel==null or not find_shoes():
		print("RESULT FAIL scene not ready or shoe mesh not found");quit(1);return
	m.quit_fn=func(): quits+=1
	size=m.get_viewport().get_visible_rect().size
	await step(5)
	check(m.model.global_basis.z.dot(-m.cam.global_basis.z)>.9,"camera_behind")
	var keys=m.buttons.keys()
	for i in keys.size():
		for k in range(i+1,keys.size()):
			check(not m.buttons[keys[i]].intersects(m.buttons[keys[k]]),"buttons_overlap")
	# a touch exactly on the stick knob must reach the game
	touch(0,m.home,true);await step(2)
	check(m.move_id==0,"touch_knob");lift(0);await step(2)
	# main sequence: stand, walk, run, jumps while standing, walking and running
	await reset();recording=true;await step(20)
	move(1);await step(40);window="walk";await step(40);window=""
	check(abs(last_sp-1.4)<.05,"speed_walk",str(last_sp))
	hold("RUN",1);await step(30);window="run";await step(40);window=""
	check(abs(last_sp-4.8)<.05,"speed_run",str(last_sp))
	lift(1);await step(30);stop();await step(40)
	await land_after_jump("land_stand","stand");await step(30)
	move(-1);await step(40)
	await land_after_jump("land_walk","walk");await step(10)
	hold("RUN",1);await step(30)
	await land_after_jump("land_run","run");await step(10)
	lift(1);stop();await step(60)
	recording=false
	check(seen==WANT,"states",str(seen))
	check_slide("walk",.35);check_slide("run",.35);check_still("land_stand",.08);check_slide("land_walk",.3);check_slide("land_run",.3)
	# start walking at different moments of a standing landing: still landing, feet planted
	for after in [3,8,15]:
		await reset();tap("JUMP")
		var landed=false
		for i in 120:
			await step(1)
			if m.absorb_t>=0: landed=true;break
		check(landed,"land_standing")
		await step(after)
		var name="stand_then_walk%d"%after
		window=name;move(-1);await step(30);window=""
		check(str(m.anim.current_animation)=="walk","land_standing","did not go on to walk")
		check_still(name,.1);stop()
	# dead zone
	await reset();move(.10);await step(30)
	check(last_sp<.01 and str(m.anim.current_animation)=="idle","deadzone",str(last_sp))
	move(.20);await step(30)
	check(abs(last_sp-.28)<.03,"deadzone","above zone %f"%last_sp);stop()
	# three fingers: move + RUN + 360 degree camera turn
	await reset();move(1);hold("RUN",1);touch(3,right(),true);var yaw0=m.yaw
	for i in 60:
		drag(3,right(),Vector2(-TAU/.006/60,0));await step(1)
	check(abs(m.yaw-yaw0-TAU)<.05,"turn_360")
	check(m.run and m.stick.length()>.9 and m.look_id==3,"multitouch")
	drag(3,right(),Vector2(0,2000));check(is_equal_approx(m.pitch,-1.0),"pitch_limit")
	drag(3,right(),Vector2(0,-2000));check(is_equal_approx(m.pitch,.35),"pitch_limit")
	lift(0);lift(1);lift(3)
	check(not m.run and m.stick==Vector2.ZERO and m.look_id<0,"release")
	# camera height in open space: normal limit, then beyond it so only collision can save it
	await reset();m.pitch=.35;await step(60)
	check(m.cam.global_position.y>.30 and m.cam.global_position.y<.55,"camera_height",str(m.cam.global_position.y))
	m.pitch=.9;await step(60)
	check(m.cam.global_position.y>.15,"camera_floor",str(m.cam.global_position.y))
	await reset();m.body.position=Vector3(-7,0,0);m.yaw=-PI/2;await step(80)
	check(m.cam.global_position.x>=-7.75,"camera_wall",str(m.cam.global_position.x))
	# focus loss and pause release every control
	for what in [Node.NOTIFICATION_APPLICATION_FOCUS_OUT,Node.NOTIFICATION_APPLICATION_PAUSED]:
		await reset();move(1);hold("RUN",1);await step(5)
		check(m.run and m.move_id>=0,"input_path")
		root.propagate_notification(what);await step(2)
		check(not m.run and m.run_id<0 and m.move_id<0 and m.stick==Vector2.ZERO,"focus")
	# Android back: closes licenses first, quits only when nothing is open
	await reset();tap("LICENSES");await step(2)
	check(m.info_bg.visible,"input_path","licenses did not open")
	root.propagate_notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST);await step(2)
	check(not m.info_bg.visible and quits==0,"back")
	root.propagate_notification(Node.NOTIFICATION_WM_GO_BACK_REQUEST);await step(2)
	check(quits==1,"back","quit calls %d"%quits)
	# SAVE and SHARE (the Android share sheet itself cannot run here)
	for n in ["SAVE","SHARE"]:
		DirAccess.remove_absolute("user://report.json");m.note=""
		tap(n);await step(2)
		var r=JSON.parse_string(FileAccess.get_file_as_string("user://report.json")) if FileAccess.file_exists("user://report.json") else null
		check(m.note=="SAVED" and r is Dictionary and r.get("version")=="0.1.7","save",n)
	# safe-area margins with a simulated notch and gesture bar
	var safe:Rect2=m.safe_rect(Rect2(Vector2.ZERO,size),Rect2(120,40,size.x-200,size.y-100),size)
	m.layout(safe);await step(2)
	for n in m.buttons: check(safe.encloses(m.buttons[n]),"safe_area",n)
	check(safe.encloses(m.base.get_rect()),"safe_area","stick")
	check(safe.has_point(m.label.position),"safe_area","label")
	check(safe.encloses(m.info_bg.get_rect()),"safe_area","licenses")
	tap("LICENSES");await step(2);check(m.info_bg.visible,"safe_area","tap after layout")
	print("STATES ",seen)
	print("WORST_SHOE_M ",worst)
	print("RESULT ","PASS" if bad.is_empty() else "FAIL "+str(bad))
	quit(0 if bad.is_empty() else 1)
