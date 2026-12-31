## Truth, autopilot estimate, UWB and SLAM side by side, 20 Hz per vehicle -> runs/<name>/flight_<i>.csv
class_name FlightLog
extends RefCounted

const HEAD := "t,e,n,u,ve,vn,vu,roll,pitch,yaw,ekf_e,ekf_n,ekf_u,ekf_roll,ekf_pitch,ekf_yaw,uwb_e,uwb_n,uwb_u,uwb_used,uwb_los,slam_e,slam_n,slam_yaw,slam_q,out1,out2,out3,out4,airspeed,wind_n,wind_e,mode,armed,rtf"

var dir := ""
var files := {}
var last := {}
var t_start := 0
var rows := 0


func start(name: String, meta: Dictionary) -> void:
	dir = AppPaths.runs().path_join(name)
	DirAccess.make_dir_recursive_absolute(dir)
	files.clear()
	last.clear()
	rows = 0
	t_start = Time.get_ticks_msec()
	meta["started"] = Time.get_datetime_string_from_system()
	var f := FileAccess.open(dir.path_join("meta.json"), FileAccess.WRITE)
	f.store_string(JSON.stringify(meta, "\t"))


func active() -> bool:
	return dir != ""


func write(v: Vehicle, wind: Vector3, rtf: float) -> void:
	if v.steps == 0 or v.t - last.get(v.idx, -1.0) < 0.05:
		return
	last[v.idx] = v.t
	if not files.has(v.idx):
		files[v.idx] = FileAccess.open(dir.path_join("flight_%d.csv" % (v.idx + 1)), FileAccess.WRITE)
		files[v.idx].store_line(HEAD)
	var s := v.phys.st
	var r := s.rpy()
	var o := v.spawn
	var c: Array = ["%.3f" % v.t]
	for x in [s.pe - o.y, s.pn - o.x, o.z - s.pd, s.v.y, s.v.x, -s.v.z, r.x, r.y, r.z]:
		c.append("%.4f" % x)
	var m := v.ap.mav
	if m.ekf.size() == 6 and v.ap.online():
		for x in [m.ekf[1], m.ekf[0], -m.ekf[2], m.attitude.x, m.attitude.y, m.attitude.z]:
			c.append("%.4f" % x)
	else:
		c.append_array(["", "", "", "", "", ""])
	if v.uwb.valid:
		c.append_array(["%.3f" % (v.uwb.pos.x - o.y), "%.3f" % (-v.uwb.pos.z - o.x), "%.3f" % (v.uwb.pos.y + o.z)])
	else:
		c.append_array(["", "", ""])
	c.append(str(v.uwb.used))
	c.append(str(v.uwb.ranges.filter(func(x): return x[1]).size()))
	if v.slam.ok:
		c.append_array(["%.3f" % (v.slam.pose.x - o.y), "%.3f" % (v.slam.pose.y - o.x), "%.4f" % (PI / 2 - v.slam.pose.z)])
	else:
		c.append_array(["", "", ""])
	c.append("%.2f" % v.slam.quality)
	for i in 4:
		c.append(str(v.link.pwm[i]))
	c.append_array(["%.2f" % v.frame.airspeed, "%.2f" % wind.x, "%.2f" % wind.y, v.ap.mode_name(), "1" if m.armed else "0", "%.2f" % rtf])
	files[v.idx].store_line(",".join(PackedStringArray(c)))
	rows += 1


func stop() -> String:
	var d := dir
	files.clear()
	dir = ""
	return d
