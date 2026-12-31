## Several simulators in one airspace. Every computer flies its own vehicles and shows the others as ghosts;
## the host sends its place and weather, so everybody sees the same scene.
class_name MultiplayerLink
extends Node

signal world_info(info: Dictionary)

var ghosts := {}                   # "peer:idx" -> {"node","pos","q","thr","t","name"}
var get_states: Callable           # -> Array of [idx, kind, name, pos, quat, throttle]
var get_world: Callable            # -> Dictionary
var world: SimWorld
var role := ""
var _acc := 0.0


func _ready() -> void:
	multiplayer.peer_connected.connect(_joined)
	multiplayer.peer_disconnected.connect(_left)
	multiplayer.server_disconnected.connect(func(): role = "связь потеряна"; _clear())


func host(port: int) -> int:
	var p := ENetMultiplayerPeer.new()
	var e := p.create_server(port, 16)
	if e == OK:
		multiplayer.multiplayer_peer = p
		role = "хост"
	return e


func join(ip: String, port: int) -> int:
	var p := ENetMultiplayerPeer.new()
	var e := p.create_client(ip, port)
	if e == OK:
		multiplayer.multiplayer_peer = p
		role = "клиент"
	return e


func active() -> bool:
	return role in ["хост", "клиент"]


func peers() -> int:
	return multiplayer.get_peers().size() if active() else 0


func _joined(id: int) -> void:
	print("[net] peer %d joined" % id)
	if multiplayer.is_server():
		_world.rpc_id(id, get_world.call())


func _left(id: int) -> void:
	print("[net] peer %d left" % id)
	for k in ghosts.keys():
		if k.begins_with("%d:" % id):
			ghosts[k]["node"].queue_free()
			ghosts.erase(k)


func _clear() -> void:
	for k in ghosts:
		ghosts[k]["node"].queue_free()
	ghosts.clear()


@rpc("authority", "call_remote", "reliable")
func _world(info: Dictionary) -> void:
	world_info.emit(info)


@rpc("any_peer", "call_remote", "unreliable_ordered")
func _states(list: Array) -> void:
	var id := multiplayer.get_remote_sender_id()
	for s in list.slice(0, 64):
		if not (s is Array) or s.size() != 6 or not (s[1] in Airframe.KINDS) or not (s[3] is Vector3) or not (s[4] is Quaternion):
			continue
		var k := "%d:%d" % [id, int(s[0])]
		if not ghosts.has(k):
			var node := Node3D.new()
			node.add_child(Models.vehicle(s[1], int(s[0]) + id % 5))
			world.add_child(node)
			node.position = s[3]
			ghosts[k] = {"node": node, "name": str(s[2]).left(40)}
			print("[net] ghost %s (%s)" % [k, s[1]])
		ghosts[k].merge({"pos": s[3], "q": s[4], "thr": float(s[5]), "t": Time.get_ticks_msec()}, true)


func _process(dt: float) -> void:
	for k in ghosts.keys():
		var g: Dictionary = ghosts[k]
		if Time.get_ticks_msec() - g["t"] > 5000:
			g["node"].queue_free()
			ghosts.erase(k)
			continue
		var n: Node3D = g["node"]
		var a := clampf(dt * 14.0, 0.0, 1.0)
		n.position = n.position.lerp(g["pos"], a)
		n.quaternion = n.quaternion.slerp(g["q"].normalized(), a)
		Models.spin(n.get_child(0), g["thr"], dt)
	if not active() or peers() == 0:
		return
	_acc += dt
	if _acc > 1.0 / 30.0:
		_acc = 0.0
		_states.rpc(get_states.call())
