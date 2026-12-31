## Detector bench for real hardware (Jetson, Radxa, Orange Pi, a laptop). The device connects over TCP, gets
## frames of the on-board camera and answers with boxes; the simulator knows the truth and measures delay and quality.
##
##  sim -> device:  u32 length of JSON (LE), JSON {"frame","t","w","h","jpg": bytes}, JPEG
##  device -> sim:  one JSON per line: {"hello": "name"} first, then {"frame": n, "ms": inference, "boxes": [{"name","conf","box":[x0,y0,x1,y1]}]}
class_name BenchServer
extends Node

var server := TCPServer.new()
var peer: StreamPeerTCP
var device := ""
var cam: SensorCamera
var get_pose: Callable             # -> Transform3D of the camera
var frame := 0
var sent := {}                     # frame -> [t_send ms]
var log_f: FileAccess
var dir := ""
var target_fps := 20.0
var own_inst := 0                  # the carrier itself is not a target
var stats := {"frames": 0, "answers": 0, "latency_ms": 0.0, "infer_ms": 0.0}
var _acc := 0.0
var _inbuf := PackedByteArray()
var _busy := false
var _t0 := 0.0


func open(port: int, lan: bool) -> int:
	return server.listen(port, "*" if lan else "127.0.0.1")


func connected() -> bool:
	return peer != null


func _process(dt: float) -> void:
	if server.is_listening() and server.is_connection_available():
		var p := server.take_connection()
		if peer != null:
			p.disconnect_from_host()
		else:
			peer = p
			peer.set_no_delay(true)
			device = ""
			_inbuf.clear()
	if peer == null:
		return
	peer.poll()
	if peer.get_status() != StreamPeerTCP.STATUS_CONNECTED:
		_close()
		return
	var n := peer.get_available_bytes()
	if n > 0:
		_inbuf.append_array(peer.get_data(n)[1])
		var nl := _inbuf.find(10)
		while nl >= 0:
			_line(_inbuf.slice(0, nl).get_string_from_utf8())
			_inbuf = _inbuf.slice(nl + 1)
			nl = _inbuf.find(10)
		if _inbuf.size() > 1 << 20:
			push_warning("bench: device sends garbage")
			_close()
			return
	_acc += dt
	if device != "" and not _busy and sent.size() < 2 and _acc >= 1.0 / target_fps:
		_acc = 0.0
		_shoot()


func _line(s: String) -> void:
	var d = JSON.parse_string(s)
	if not (d is Dictionary):
		return
	if d.has("hello"):
		device = str(d["hello"]).left(60)
		frame = 0
		sent.clear()
		stats = {"frames": 0, "answers": 0, "latency_ms": 0.0, "infer_ms": 0.0}
		dir = AppPaths.runs().path_join("bench_" + Time.get_datetime_string_from_system().replace(":", "-"))
		DirAccess.make_dir_recursive_absolute(dir.path_join("frames"))
		log_f = FileAccess.open(dir.path_join("bench.jsonl"), FileAccess.WRITE)
		var m := FileAccess.open(dir.path_join("meta.json"), FileAccess.WRITE)
		m.store_string(JSON.stringify({"type": "bench", "device": device, "width": cam.width, "height": cam.height, "target_fps": target_fps,
			"started": Time.get_datetime_string_from_system()}, "\t"))
		_t0 = Time.get_ticks_usec() / 1000.0
	elif d.has("frame") and sent.has(int(d["frame"])):
		var f := int(d["frame"])
		var e: Dictionary = sent[f]
		sent.erase(f)
		var lat: float = Time.get_ticks_usec() / 1000.0 - e["t"]
		stats["answers"] += 1
		stats["latency_ms"] = lerpf(stats["latency_ms"], lat, 0.1 if stats["answers"] > 1 else 1.0)
		stats["infer_ms"] = lerpf(stats["infer_ms"], float(d.get("ms", 0.0)), 0.1 if stats["answers"] > 1 else 1.0)
		e["row"].merge({"latency_ms": snappedf(lat, 0.01), "infer_ms": d.get("ms", null), "det": d.get("boxes", [])})
		_flush(e)


func _flush(e: Dictionary) -> void:
	if log_f and e["row"].has("gt") and e["row"].has("det"):
		log_f.store_line(JSON.stringify(e["row"]))
		if int(e["row"]["frame"]) % 20 == 0:
			log_f.flush()


func _shoot() -> void:
	_busy = true
	cam.set_pose(get_pose.call())
	var cap: Array = await cam.capture()
	if peer == null:
		_busy = false
		return
	var jpg: PackedByteArray = cap[0].save_jpg_to_buffer(0.88)
	var f := frame
	frame += 1
	var h := JSON.stringify({"frame": f, "t": Time.get_ticks_usec() / 1e6, "w": cam.width, "h": cam.height, "jpg": jpg.size()}).to_utf8_buffer()
	var head := PackedByteArray([0, 0, 0, 0])
	head.encode_u32(0, h.size())
	var e := {"t": Time.get_ticks_usec() / 1000.0, "row": {"frame": f, "t_ms": snappedf(Time.get_ticks_usec() / 1000.0 - _t0, 0.1)}}
	sent[f] = e
	peer.put_data(head + h + jpg)
	stats["frames"] += 1
	if f % 15 == 0:
		var fl := FileAccess.open(dir.path_join("frames/%06d.jpg" % f), FileAccess.WRITE)
		fl.store_buffer(jpg)
	_busy = false
	var res := {}
	var objs := Labeler.object_classes()
	objs.erase(own_inst)
	var w := cam.width
	var hh := cam.height
	var task := WorkerThreadPool.add_task(func() -> void: res.merge(Labeler.analyze(cap[1], w, hh, objs, false, 30)))
	while not WorkerThreadPool.is_task_completed(task):
		await get_tree().process_frame
	WorkerThreadPool.wait_for_task_completion(task)
	e["row"]["gt"] = res["boxes"]
	_flush(e)


func _close() -> void:
	if log_f:
		log_f.close()
		log_f = null
	peer = null
	device = ""
	sent.clear()
