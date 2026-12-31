## A drone made of parts: what it weighs, whether it lifts, for how long, what burns first and how to fix it.
## Part data are typical for the size class, not of a particular brand. Accuracy of such an estimate is about 15-20 %.
class_name Build
extends RefCounted

const RHO := 1.225
const G := 9.80665

# n motors, r: centre to motor m, prop: largest inches, g: mass, max_kg: what the frame carries, elec: electronics and wiring g
const FRAMES := {
	"q3": {"t": "Квадро 3″, 140 мм", "n": 4, "r": 0.070, "prop": 3.1, "g": 38.0, "max_kg": 0.45, "elec": 36.0, "twr": 4.0},
	"q5": {"t": "Квадро 5″, 225 мм", "n": 4, "r": 0.1125, "prop": 5.2, "g": 115.0, "max_kg": 1.8, "elec": 130.0, "twr": 6.0},
	"q7": {"t": "Квадро 7″, 320 мм", "n": 4, "r": 0.160, "prop": 7.5, "g": 190.0, "max_kg": 3.2, "elec": 160.0, "twr": 4.0},
	"q10": {"t": "Квадро 10″, 430 мм", "n": 4, "r": 0.215, "prop": 10.5, "g": 380.0, "max_kg": 6.5, "elec": 200.0, "twr": 3.0},
	"q17": {"t": "Квадро 17″, 700 мм", "n": 4, "r": 0.350, "prop": 18.0, "g": 1100.0, "max_kg": 12.0, "elec": 320.0},
	"h10": {"t": "Гекса 10″, 550 мм", "n": 6, "r": 0.275, "prop": 10.5, "g": 720.0, "max_kg": 8.0, "elec": 220.0},
	"h18": {"t": "Гекса 18″, 1000 мм", "n": 6, "r": 0.500, "prop": 18.5, "g": 2400.0, "max_kg": 28.0, "elec": 550.0},
	"h30": {"t": "Гекса 30″, 1650 мм", "n": 6, "r": 0.825, "prop": 31.0, "g": 7800.0, "max_kg": 75.0, "elec": 1500.0},
	"h63": {"t": "Гекса 63″, 3,6 м, с кабиной", "n": 6, "r": 1.800, "prop": 64.0, "g": 52000.0, "max_kg": 420.0, "elec": 9000.0},
	"o18": {"t": "Окто 18″, 1300 мм", "n": 8, "r": 0.650, "prop": 18.5, "g": 3600.0, "max_kg": 40.0, "elec": 750.0},
	"o63": {"t": "Окто 63″, 4,5 м, с кабиной", "n": 8, "r": 2.250, "prop": 64.0, "g": 68000.0, "max_kg": 560.0, "elec": 11000.0},
}
# kv, r: winding Ohm, i0: idle A, a: longest current, g, s: cells min-max, p: propeller inches min-max
const MOTORS := {
	"1404_3800": {"t": "1404, 3800 KV", "kv": 3800.0, "r": 0.17, "i0": 0.6, "a": 13.0, "g": 10.0, "s": [2, 4], "p": [2.5, 4.0]},
	"2207_1950": {"t": "2207, 1950 KV", "kv": 1950.0, "r": 0.060, "i0": 1.3, "a": 45.0, "g": 33.0, "s": [5, 6], "p": [4.5, 6.0]},
	"2207_2650": {"t": "2207, 2650 KV", "kv": 2650.0, "r": 0.040, "i0": 1.7, "a": 42.0, "g": 33.0, "s": [3, 4], "p": [4.5, 5.5]},
	"2807_1300": {"t": "2807, 1300 KV", "kv": 1300.0, "r": 0.060, "i0": 1.4, "a": 42.0, "g": 50.0, "s": [5, 6], "p": [6.0, 8.0]},
	"3115_900": {"t": "3115, 900 KV", "kv": 900.0, "r": 0.045, "i0": 1.6, "a": 62.0, "g": 112.0, "s": [5, 8], "p": [8.0, 11.0]},
	"4114_340": {"t": "4114, 340 KV", "kv": 340.0, "r": 0.095, "i0": 0.8, "a": 36.0, "g": 150.0, "s": [5, 8], "p": [13.0, 18.0]},
	"6215_180": {"t": "6215, 180 KV", "kv": 180.0, "r": 0.075, "i0": 1.1, "a": 45.0, "g": 340.0, "s": [10, 14], "p": [17.0, 24.0]},
	"8318_100": {"t": "8318, 100 KV", "kv": 100.0, "r": 0.050, "i0": 1.6, "a": 90.0, "g": 820.0, "s": [12, 14], "p": [26.0, 32.0]},
	"154_30": {"t": "Класс 20 кВт, 30 KV", "kv": 30.0, "r": 0.014, "i0": 4.0, "a": 270.0, "g": 5400.0, "s": [20, 28], "p": [54.0, 64.0]},
}
const PROPS := {
	"3x2x3": [3.0, 2.0, 3, 1.6], "5x3x3": [5.1, 3.1, 3, 4.0], "5x43x3": [5.1, 4.3, 3, 4.4], "7x4x2": [7.0, 4.0, 2, 7.0], "7x35x3": [7.0, 3.5, 3, 9.0], "10x45x2": [10.0, 4.5, 2, 14.0],
	"10x5x3": [10.0, 5.0, 3, 20.0], "15x5x2": [15.0, 5.0, 2, 24.0], "17x58x2": [17.0, 5.8, 2, 32.0], "18x61x2": [18.0, 6.1, 2, 36.0], "22x7x2": [22.0, 7.0, 2, 62.0],
	"30x10x2": [30.0, 10.0, 2, 150.0], "63x22x2": [63.0, 22.0, 2, 1150.0]}      # inches, pitch, blades, g
const ESCS := {"15": [15.0, 4, 2.5], "35": [35.0, 6, 8.0], "55": [55.0, 6, 13.0], "65": [65.0, 8, 22.0], "80hv": [80.0, 14, 85.0], "120hv": [120.0, 14, 150.0], "300uhv": [300.0, 28, 1100.0]}   # A, cells, g
const CELLS := [1, 2, 3, 4, 5, 6, 8, 10, 12, 14, 20, 24, 28]
const MAH := [300, 450, 650, 850, 1300, 1500, 2200, 3300, 5000, 8000, 10000, 16000, 22000, 30000, 44000, 66000, 100000, 150000, 200000]
const CHEM := {"lipo": {"t": "LiPo", "whkg": 160.0, "k": 0.55}, "liion": {"t": "Li-ion", "whkg": 235.0, "k": 0.6}}
const C_RATES := {"lipo": [25, 45, 75, 100, 120], "liion": [5, 10, 15]}
const PRESETS := {
	"fpv5": ["FPV 5″, гонки и трюки", {"frame": "q5", "motor": "2207_1950", "prop": "5x43x3", "esc": "55", "s": 6, "mah": 1300, "chem": "lipo", "c": 100, "load": 0.0}],
	"fpv3": ["FPV 3″, лёгкий", {"frame": "q3", "motor": "1404_3800", "prop": "3x2x3", "esc": "15", "s": 4, "mah": 650, "chem": "lipo", "c": 75, "load": 0.0}],
	"fpv7": ["FPV 7″, дальний", {"frame": "q7", "motor": "2807_1300", "prop": "7x35x3", "esc": "55", "s": 6, "mah": 8000, "chem": "liion", "c": 15, "load": 0.0}],
	"fpv10": ["10″, несёт 2 кг", {"frame": "q10", "motor": "3115_900", "prop": "10x45x2", "esc": "65", "s": 6, "mah": 8000, "chem": "lipo", "c": 45, "load": 2.0}],
	"cam17": ["Квадро 17″ с камерой", {"frame": "q17", "motor": "4114_340", "prop": "17x58x2", "esc": "55", "s": 6, "mah": 16000, "chem": "lipo", "c": 25, "load": 0.6}],
	"hexa18": ["Гекса 1 м, несёт 5 кг", {"frame": "h18", "motor": "6215_180", "prop": "18x61x2", "esc": "80hv", "s": 12, "mah": 16000, "chem": "lipo", "c": 25, "load": 5.0}],
	"hexa30": ["Гекса агро, несёт 20 кг", {"frame": "h30", "motor": "8318_100", "prop": "30x10x2", "esc": "120hv", "s": 14, "mah": 44000, "chem": "lipo", "c": 25, "load": 20.0}],
	"man63": ["Гекса с человеком", {"frame": "h63", "motor": "154_30", "prop": "63x22x2", "esc": "300uhv", "s": 24, "mah": 150000, "chem": "lipo", "c": 25, "load": 85.0}],
	"octo63": ["Окто с человеком", {"frame": "o63", "motor": "154_30", "prop": "63x22x2", "esc": "300uhv", "s": 24, "mah": 200000, "chem": "lipo", "c": 25, "load": 85.0}],
	"joke": ["Гекса на 1S: не взлетит", {"frame": "h18", "motor": "6215_180", "prop": "18x61x2", "esc": "80hv", "s": 1, "mah": 1300, "chem": "lipo", "c": 75, "load": 0.0}],
}

var d := {}
# derived
var n := 4
var arm := 0.1
var mass := 1.0
var tip_mass := 0.05
var dia := 0.127
var ct := 0.1
var cp := 0.05
var kt := 0.005                     # N m / A
var kv := 1000.0
var rm := 0.05
var i0 := 1.0
var r_bat := 0.01
var tau := 0.03


## "" or what is wrong with the description (it may come from the API)
static func check(b: Dictionary) -> String:
	for k in [["frame", FRAMES], ["motor", MOTORS], ["prop", PROPS], ["esc", ESCS], ["chem", CHEM]]:
		if not k[1].has(str(b.get(k[0], ""))):
			return "нет такой детали: %s = %s" % [k[0], b.get(k[0], "")]
	for k in [["s", 1.0, 28.0], ["mah", 100.0, 400000.0], ["c", 1.0, 200.0], ["load", 0.0, 400.0]]:
		if not (b.get(k[0]) is float or b.get(k[0]) is int) or b[k[0]] < k[1] or b[k[0]] > k[2]:
			return "%s: число от %d до %d" % [k[0], k[1], k[2]]
	return ""


static func create(b: Dictionary) -> Build:
	var o := Build.new()
	o.d = b.duplicate()
	o._derive()
	return o


static func bat_mass(b: Dictionary) -> float:
	return float(b["s"]) * 3.7 * float(b["mah"]) / 1000.0 / float(CHEM[b["chem"]]["whkg"]) + 0.012


func _derive() -> void:
	var f: Dictionary = FRAMES[d["frame"]]
	var m: Dictionary = MOTORS[d["motor"]]
	var p: Array = PROPS[d["prop"]]
	n = f["n"]
	arm = f["r"]
	tip_mass = (float(m["g"]) + p[3] + float(ESCS[d["esc"]][2]) + float(f["g"]) * 0.45 / n * 0.5) / 1000.0
	mass = (float(f["g"]) + float(f["elec"]) + n * (float(m["g"]) + p[3] + float(ESCS[d["esc"]][2]))) / 1000.0 + bat_mass(d) + float(d["load"])
	dia = p[0] * 0.0254
	var pd: float = p[1] / p[0]
	ct = 0.15 * pow(10.0 / maxf(10.0, p[0]), 0.1) * sqrt(pd) * pow(p[2] / 2.0, 0.7)
	var fm := clampf(0.47 + 0.22 * log(p[0] / 3.0) / log(10.0) - maxf(pd - 0.75, 0.0) * 0.3 - (p[2] - 2) * 0.02, 0.4, 0.72)
	cp = 0.798 * pow(ct, 1.5) / fm
	kv = m["kv"]
	kt = 60.0 / (TAU * kv)
	rm = float(m["r"]) + 0.003
	i0 = m["i0"]
	r_bat = float(d["s"]) * float(CHEM[d["chem"]]["k"]) / (float(d["c"]) * float(d["mah"]) / 1000.0)
	tau = 0.012 + 0.0045 * pow(p[0], 0.8)


## Motor with propeller at duty u and battery voltage v: [thrust N, motor current A, rev/s, torque N m]
func motor(u: float, v: float) -> Array:
	var cq := cp * RHO * pow(dia, 5) / TAU
	var a := rm * cq / kt
	var b := 60.0 / kv
	var c := rm * i0 - u * v
	if c >= 0.0:
		return [0.0, 0.0, 0.0, 0.0]
	var w := (-b + sqrt(b * b - 4.0 * a * c)) / (2.0 * a)
	var q := cq * w * w
	return [ct * RHO * w * w * pow(dia, 4), q / kt + i0, w, q]


## All motors at duty u from a battery with this cell voltage: [motor(), battery V, battery A]
func point(u: float, cell: float) -> Array:
	var v := cell * float(d["s"])
	var m := []
	var amp := 0.0
	for i in 14:
		m = motor(u, v)
		amp = lerpf(amp, n * m[1] * u, 0.6)
		v = maxf(cell * float(d["s"]) - amp * r_bat, 0.1)
	return [m, v, amp]


static func cell_v(soc: float) -> float:
	const T := [[0.0, 3.0], [0.05, 3.45], [0.2, 3.68], [0.5, 3.83], [0.8, 4.0], [1.0, 4.18]]
	for i in range(1, T.size()):
		if soc <= T[i][0]:
			return remap(soc, T[i - 1][0], T[i][0], T[i - 1][1], T[i][1])
	return 4.18


## Numbers only
func numbers() -> Dictionary:
	var full := point(1.0, 4.0)
	var need := mass * G / n
	var lo := 0.0
	var hi := 1.0
	var h := full
	var lifts: bool = full[0][0] > need
	if lifts:
		for i in 18:
			var u := (lo + hi) / 2.0
			h = point(u, 3.83)
			if h[0][0] < need:
				lo = u
			else:
				hi = u
	var ah := float(d["mah"]) / 1000.0
	return {"mass": mass, "twr": full[0][0] / need, "thrust_kg": full[0][0] * n / G, "lifts": lifts and hi < 0.995, "hover": hi if lifts else 1.0,
		"i_hover": h[2], "i_max": full[2], "motor_a": full[0][1], "minutes": 0.8 * ah * 60.0 / maxf(h[2] + 0.4, 0.05) if lifts else 0.0,
		"c_load": full[2] / (ah * float(d["c"])), "mach": full[0][2] * PI * dia / 340.0, "rpm": full[0][2] * 60.0, "watt": h[1] * h[2],
		"bat_kg": bat_mass(d), "g_w": mass * 1000.0 / maxf(h[1] * h[2], 0.1), "sag": 1.0 - full[1] / (4.0 * float(d["s"]))}


static func _with(b: Dictionary, k: Dictionary) -> Dictionary:
	return b.merged(k, true)


## [bad count, warnings, thrust shortage] for comparing builds
static func _rank(b: Dictionary) -> float:
	var o := create(b)
	var r := o.numbers()
	var s := 0.0
	for i in o._rules(r):
		s += {"bad": 100.0, "warn": 8.0, "tip": 0.0}[i["level"]]
	return s + o._wish(r)


## Small preferences: enough thrust for the class, flight time, a battery of a sane size
func _wish(r: Dictionary) -> float:
	var want: float = FRAMES[d["frame"]].get("twr", 2.2)
	return maxf(2.0 - r["twr"], 0.0) * 20.0 + maxf(want - r["twr"], 0.0) * 2.5 - minf(r["minutes"], 40.0) * 0.12 + maxf(r["bat_kg"] / r["mass"] - 0.42, 0.0) * 40.0


func _rules(r: Dictionary) -> Array:
	var out := []
	var f: Dictionary = FRAMES[d["frame"]]
	var m: Dictionary = MOTORS[d["motor"]]
	var e: Array = ESCS[d["esc"]]
	var p: Array = PROPS[d["prop"]]
	var s := int(d["s"])
	var add := func(l: String, k: String, t: String) -> void: out.append({"level": l, "key": k, "text": t})
	if not r["lifts"]:
		add.call("bad", "lift", "Не взлетит: вес %s, а вся тяга %s" % [kg(mass), kg(r["thrust_kg"])])
	elif r["twr"] < 1.4:
		add.call("bad", "lift", "Еле отрывается: запас тяги %.1f. Порыв ветра или манёвр, и он упадёт" % r["twr"])
	elif r["twr"] < 1.9:
		add.call("warn", "lift", "Мало тяги: запас %.1f, для уверенного полёта нужно от 2" % r["twr"])
	if p[0] > float(f["prop"]):
		add.call("bad", "prop", "Винты %.0f″ не помещаются: соседние заденут друг друга, на раму входит до %.0f″" % [p[0], f["prop"]])
	if s > int(e[1]):
		add.call("bad", "esc", "Регулятор сгорит при подключении: он до %dS, а батарея %dS" % [e[1], s])
	if s > int(m["s"][1]):
		add.call("bad", "volt", "Мотор не рассчитан на %dS, его предел %dS: перегрев" % [s, m["s"][1]])
	elif s < int(m["s"][0]):
		add.call("warn", "volt", "Для этого мотора мало напряжения: он рассчитан на %d-%dS, стоит %dS. Обороты будут низкими" % [m["s"][0], m["s"][1], s])
	if r["motor_a"] > float(e[0]) * 1.2:
		add.call("bad", "esc", "Регулятор сгорит на полном газу: ток %.0f А при пределе %.0f А" % [r["motor_a"], e[0]])
	elif r["motor_a"] > float(e[0]) * 1.06:
		add.call("warn", "esc", "Регулятор на пределе: ток до %.0f А, рассчитан на %.0f А" % [r["motor_a"], e[0]])
	if r["motor_a"] > float(m["a"]) * 1.25:
		add.call("bad", "motor", "Мотор сгорит на полном газу: ток %.0f А при пределе %.0f А" % [r["motor_a"], m["a"]])
	elif r["motor_a"] > float(m["a"]) * 1.08:
		add.call("warn", "motor", "Мотор перегреется при долгом полном газе: %.0f А, предел %.0f А" % [r["motor_a"], m["a"]])
	if p[0] < float(m["p"][0]) * 0.92 or p[0] > float(m["p"][1]) * 1.05:
		add.call("warn", "match", "Винт %.0f″ не подходит этому мотору, для него %s-%s″" % [p[0], num(m["p"][0]), num(m["p"][1])])
	if r["c_load"] > 1.9:
		add.call("bad", "bat", "Батарея не даст такой ток: нужно %.0f А, она отдаёт %.0f А. Вздуется или загорится" % [r["i_max"], r["i_max"] / r["c_load"]])
	elif r["c_load"] > 1.0:
		add.call("warn", "bat", "Батарея перегружена на полном газу: %.0f А при допустимых %.0f А" % [r["i_max"], r["i_max"] / r["c_load"]])
	if mass > float(f["max_kg"]):
		add.call("bad" if mass > float(f["max_kg"]) * 1.2 else "warn", "frame", "Рама перегружена: взлётный вес %s, она держит до %s" % [kg(mass), kg(f["max_kg"])])
	if r["mach"] > 0.75:
		add.call("warn", "mach", "Концы винтов идут на %.0f%% скорости звука: шум и потеря тяги. Нужен меньший KV или меньше банок" % (r["mach"] * 100))
	if s < 2:
		add.call("warn", "volt2", "1S не питает полётник и видеопередатчик без повышающего преобразователя: им нужно 5 В и больше")
	if r["lifts"] and r["minutes"] < 4.0:
		add.call("warn", "time", "Полёт всего %.1f мин на висении" % r["minutes"])
	if r["lifts"] and r["hover"] < 0.16:
		add.call("warn", "over", "Тяги слишком много: висит на %.0f%% газа, управлять будет резко и трудно" % (r["hover"] * 100))
	if r["lifts"] and r["bat_kg"] > mass * 0.55:
		add.call("tip", "bat2", "Больше половины веса занимает батарея (%.0f%%): ещё больше ёмкости почти не прибавит времени" % (100 * r["bat_kg"] / mass))
	if float(d["load"]) >= 40.0:
		add.call("warn" if r["twr"] * (n - 1) / n < 1.5 or n < 8 else "tip", "man", "Для человека на борту расчёта симулятора мало. Нужны запас на отказ мотора (лучше 8 моторов и больше), две батареи, парашют и сертификация")
	return out


## Numbers, warnings with ready fixes, advice
func report() -> Dictionary:
	var r := numbers()
	var iss := _rules(r)
	var base := _rank(d)
	var opts := _single_changes()
	for i in iss:
		if i["level"] == "tip" or i["key"] == "man":
			continue
		var best := {}
		var score := base - 4.0
		for o in opts:
			if o["rank"] < score and not o["keys"].has(i["key"]):
				score = o["rank"]
				best = o
		if not best.is_empty():
			i["fix"] = best["change"]
			i["fix_text"] = best["text"]
	var bad := iss.any(func(x): return x["level"] == "bad")
	# better flight time without new warnings
	if r["lifts"] and not bad:
		var top := {}
		for o in opts:
			if o["rank"] <= base + 1.0 and not o["change"].has("load") and o["minutes"] > r["minutes"] * 1.12 and o["minutes"] > float(top.get("minutes", 0.0)):
				top = o
		if not top.is_empty():
			iss.append({"level": "tip", "key": "better", "text": "Можно летать дольше: %.0f мин вместо %.0f" % [top["minutes"], r["minutes"]], "fix": top["change"], "fix_text": top["text"]})
	iss.sort_custom(func(a, b): return ["bad", "warn", "tip"].find(a["level"]) < ["bad", "warn", "tip"].find(b["level"]))
	r["issues"] = iss
	r["ok"] = not bad
	return r


func _single_changes() -> Array:
	var c := []
	for s in CELLS:
		if s != int(d["s"]):
			c.append([{"s": s}, "батарея %dS" % s])
			for k in ESCS:
				if int(d["s"]) > ESCS[k][1] or s > ESCS[d["esc"]][1]:
					c.append([{"s": s, "esc": k}, "батарея %dS и регулятор %s" % [s, esc_title(k)]])
	var at := 0
	for i in MAH.size():
		if MAH[i] <= int(d["mah"]):
			at = i
	for i in range(maxi(at - 4, 0), mini(at + 6, MAH.size())):
		if MAH[i] != int(d["mah"]):
			c.append([{"mah": MAH[i]}, "батарея %d мА·ч" % MAH[i]])
	for k in C_RATES[d["chem"]]:
		if k > int(d["c"]):
			c.append([{"c": k}, "батарея %dC" % k])
	for k in MOTORS:
		if k != d["motor"]:
			c.append([{"motor": k}, "мотор %s" % MOTORS[k]["t"]])
	for k in PROPS:
		if k != d["prop"] and PROPS[k][0] <= FRAMES[d["frame"]]["prop"]:
			c.append([{"prop": k}, "винт %s" % prop_title(k)])
	for k in ESCS:
		if k != d["esc"]:
			c.append([{"esc": k}, "регулятор %s" % esc_title(k)])
	if float(d["load"]) > 0.0:
		c.append([{"load": snappedf(float(d["load"]) * 0.5, 0.05)}, "груз вдвое меньше"])
	# a battery both bigger and with more cells, for hopeless cases
	for s in CELLS:
		if s >= int(MOTORS[d["motor"]]["s"][0]) and s <= int(MOTORS[d["motor"]]["s"][1]) and s <= int(ESCS[d["esc"]][1]):
			for a in [2200, 5000, 10000, 16000, 22000, 44000, 100000, 150000]:
				c.append([{"s": s, "mah": a, "c": maxi(int(d["c"]), 25) if d["chem"] == "lipo" else int(d["c"])}, "батарея %dS %d мА·ч" % [s, a]])
	var out := []
	for x in c:
		var b := _with(d, x[0])
		var o := create(b)
		var r := o.numbers()
		var keys := {}
		var s := o._wish(r)
		for i in o._rules(r):
			keys[i["key"]] = true
			s += {"bad": 100.0, "warn": 8.0, "tip": 0.0}[i["level"]]
		out.append({"change": x[0], "text": x[1], "rank": s, "keys": keys, "minutes": r["minutes"]})
	return out


## Motor, propeller, regulator and battery for this frame and load
static func suggest(b: Dictionary) -> Dictionary:
	var best := b
	var score := _rank(b)
	var f: Dictionary = FRAMES[b["frame"]]
	var pr := PROPS.keys().filter(func(k): return PROPS[k][0] <= f["prop"] and PROPS[k][0] > float(f["prop"]) * 0.7)
	for m in MOTORS:
		var mo: Dictionary = MOTORS[m]
		for p in pr:
			if PROPS[p][0] < mo["p"][0] or PROPS[p][0] > mo["p"][1]:
				continue
			for s in [mo["s"][1], mo["s"][0]]:
				var esc := ""
				for e in ESCS:
					if esc == "" and ESCS[e][1] >= s and ESCS[e][0] >= mo["a"]:
						esc = e
				if esc == "":
					continue
				for a in MAH:
					var kgs: float = s * 3.7 * a / 160000.0
					if kgs > float(f["max_kg"]) * 0.5 or kgs < float(f["max_kg"]) * 0.06:
						continue
					var c := _with(b, {"motor": m, "prop": p, "s": s, "esc": esc, "mah": a, "chem": "lipo", "c": 100 if a < 3000 else 45 if a < 12000 else 25})
					var k := _rank(c)
					if k < score:
						score = k
						best = c
	return best


static func prop_title(k: String) -> String:
	var p: Array = PROPS[k]
	return "%s×%s, %d лоп." % [num(p[0]), num(p[1]), p[2]]


static func esc_title(k: String) -> String:
	return "%d А, до %dS" % [ESCS[k][0], ESCS[k][1]]


static func num(x: float) -> String:
	return ("%.1f" % x).trim_suffix(".0").replace(".", ",")


static func kg(x: float) -> String:
	return "%d г" % roundi(x * 1000) if x < 1.0 else ("%.1f кг" % x).replace(".", ",") if x < 100.0 else "%d кг" % roundi(x)


# --- for the simulator

## [forward, right, yaw torque sign] in the motor order of ArduPilot, X layout
func motors() -> Array:
	var a: Array = {4: [[45, 1], [-135, 1], [-45, -1], [135, -1]], 6: [[90, -1], [-90, 1], [-30, -1], [150, 1], [30, 1], [-150, -1]],
		8: [[22.5, -1], [-157.5, -1], [67.5, 1], [157.5, 1], [-22.5, 1], [-112.5, 1], [-67.5, -1], [112.5, -1]]}[n]
	return a.map(func(x): return [cos(deg_to_rad(x[0])) * arm, sin(deg_to_rad(x[0])) * arm, float(x[1])])


func body_r() -> float:
	return maxf(arm * 0.30, 0.03)


func inertia() -> Vector3:
	var mc := maxf(mass - n * tip_mass, mass * 0.1)
	var rc := body_r() * (1.0 if float(d["load"]) < 40.0 else 0.8)
	var i := Vector3(1, 1, 1.4) * 0.35 * mc * rc * rc
	for m in motors():
		i += Vector3(m[1] * m[1], m[0] * m[0], m[0] * m[0] + m[1] * m[1]) * tip_mass
	return i


func gear() -> float:
	return clampf(arm * 0.42, 0.045, 0.75)


## Autopilot settings: control gains follow from inertia, thrust and how fast the propellers spin up
func params() -> String:
	var r := numbers()
	var full := point(1.0, 3.95)
	var half := point(0.5, 3.95)
	var tm: float = full[0][0]
	var i := inertia()
	var mm := motors()
	var ym := 0.0
	var xm := 0.0
	for m in mm:
		ym = maxf(ym, absf(m[1]))
		xm = maxf(xm, absf(m[0]))
	var tr := 0.0
	var tp := 0.0
	var ty := 0.0
	for m in mm:
		tr += 0.5 * m[1] * m[1] / ym * tm
		tp += 0.5 * m[0] * m[0] / xm * tm
		ty += 0.5 * full[0][3]
	var ar := tr / i.x
	var ap := tp / i.y
	var ay := ty / i.z
	var wc := minf((0.3 + clampf((tau - 0.05) * 2.0, 0.0, 0.15)) / tau, 14.0)
	var k := wc / 12.3
	var ang := 4.5 * minf(k, 1.0)
	var pr := wc / ar
	var pp := wc / ap
	var py := minf(1.4 * minf(k * 1.3, 1.0) / ay, 1.5)
	var vel := minf(2.0, ang * 0.45)
	var vz := minf(5.0, 0.16 / tau)
	var hov := clampf(r["hover"], 0.12, 0.8)
	var ac := minf(0.1 * hov * minf(1.0, 0.045 / tau), 0.1)
	var expo := clampf((0.5 - half[0][0] / maxf(tm, 0.001)) / 0.25, 0.0, 0.95)
	var lines := {"FRAME_CLASS": {4: 1, 6: 2, 8: 3}[n], "FRAME_TYPE": 1, "MOT_THST_EXPO": expo, "MOT_THST_HOVER": hov, "MOT_SPIN_ARM": 0.06, "MOT_SPIN_MIN": 0.08,
		"MOT_SPOOL_TIME": clampf(tau * 12.0, 0.4, 2.0), "ATC_RAT_RLL_P": pr, "ATC_RAT_RLL_I": pr * minf(k, 1.0), "ATC_RAT_RLL_D": pr * tau * 0.8, "ATC_RAT_PIT_P": pp, "ATC_RAT_PIT_I": pp * minf(k, 1.0), "ATC_RAT_PIT_D": pp * tau * 0.8,
		"ATC_RAT_YAW_P": py, "ATC_RAT_YAW_I": py * 0.1, "ATC_ANG_RLL_P": ang, "ATC_ANG_PIT_P": ang, "ATC_ANG_YAW_P": minf(4.5, ang), "ACRO_BAL_ROLL": minf(1.0, ang * 0.9), "ACRO_BAL_PITCH": minf(1.0, ang * 0.9), "ATC_ACC_R_MAX": clampf(ar * 0.45 * 57.3, 15.0, 1700.0), "ATC_ACC_P_MAX": clampf(ap * 0.45 * 57.3, 15.0, 1700.0),
		"ATC_ACC_Y_MAX": clampf(ay * 0.4 * 57.3, 5.0, 360.0), "ATC_INPUT_TC": clampf(0.1 / k, 0.08, 0.5), "INS_GYRO_FILTER": 60 if tau < 0.03 else 30, "ATC_RAT_RLL_FLTD": 30 if tau < 0.03 else 15, "ATC_RAT_PIT_FLTD": 30 if tau < 0.03 else 15,
		"PSC_NE_VEL_P": vel, "PSC_NE_VEL_I": minf(vel * 0.5, vel * vel * 0.3), "PSC_NE_VEL_D": vel * 0.12, "PSC_NE_POS_P": minf(1.0, vel * 0.45), "PSC_D_VEL_P": vz, "PSC_D_POS_P": minf(1.0, vz * 0.5), "PSC_D_ACC_P": ac, "PSC_D_ACC_I": ac * 2.0,
		"WP_ACC": clampf(2.5 * k, 0.8, 2.5), "PSC_NE_JERK": clampf(5.0 * k, 1.0, 5.0), "LOIT_BRK_ACC_M": clampf(2.5 * k, 0.8, 2.5), "LOIT_ACC_MAX_M": clampf(5.0 * k, 1.5, 5.0)}
	var s := ""
	for x in lines:
		s += "%s %.6f\n" % [x, lines[x]]
	return s
