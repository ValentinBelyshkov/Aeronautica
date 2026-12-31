## Local control: one JSON object per line, one JSON answer per line. Used by py/aeronautica.py and the MCP server.
class_name ApiServer
extends Node

var server := TCPServer.new()
var peers: Array = []              # [StreamPeerTCP, PackedByteArray]
var handler: Callable              # async (Dictionary) -> Dictionary


func open(port: int) -> int:
	return server.listen(port, "127.0.0.1")


func _process(_dt: float) -> void:
	while server.is_listening() and server.is_connection_available():
		peers.append([server.take_connection(), PackedByteArray()])
	for p in peers.duplicate():
		var c: StreamPeerTCP = p[0]
		c.poll()
		if c.get_status() != StreamPeerTCP.STATUS_CONNECTED:
			peers.erase(p)
			continue
		var n := c.get_available_bytes()
		if n <= 0:
			continue
		p[1].append_array(c.get_data(n)[1])
		var nl: int = p[1].find(10)
		while nl >= 0:
			_one(c, p[1].slice(0, nl).get_string_from_utf8())
			p[1] = p[1].slice(nl + 1)
			nl = p[1].find(10)


func _one(c: StreamPeerTCP, s: String) -> void:
	var d = JSON.parse_string(s)
	var a: Dictionary = {"ok": false, "error": "нужен JSON-объект с полем cmd"}
	if d is Dictionary and d.has("cmd"):
		a = await handler.call(d)
	if c.get_status() == StreamPeerTCP.STATUS_CONNECTED:
		c.put_data((JSON.stringify(a) + "\n").to_utf8_buffer())
