"""Car bodies: an implicit surface cut into panels, glass, lamps and openings. Gaps are real grooves with soft edges."""
import math
import numpy as np
from ground_lib import *


def relief(s, T, thick, bev, m, mat="trim", **k):
    """Kept triangles T of an open sheet, given thickness downwards (-Z) with a soft edge"""
    E, te = edges(T); be = E[np.bincount(te.ravel(), minlength=len(E)) == 1]
    N = unit(grad(s.F, s.P)); c = s.P[T].mean(1); opp = np.zeros_like(s.P)
    for i in range(3): np.add.at(opp, T[:, i], s.P[T[:, i]] - c)
    edge = np.zeros(len(s.P), bool); edge[be.ravel()] = True
    opp = unit(opp * [1, 1, 0]); top = s.P.copy(); top[edge, 2] -= bev; N[edge] = unit(N[edge] + opp[edge])
    m.raw(mat, top, N, T, **k); lo = top - [0, 0, thick]
    q = np.stack([top[be[:, 0]], top[be[:, 1]], lo[be[:, 1]], lo[be[:, 0]]], 1).reshape(-1, 3)
    n = np.stack([opp[be[:, 0]], opp[be[:, 1]], opp[be[:, 1]], opp[be[:, 0]]], 1).reshape(-1, 3); i = np.arange(len(be)) * 4
    m.raw(mat, q, n, np.concatenate([np.stack([i, i + 1, i + 2], 1), np.stack([i, i + 2, i + 3], 1)]), **k)
    return fix(m)


def thin(s, reg, passes=8, ang=9.0, far=0.20, tol=0.0002, q0=0.15, bend=0.5):
    """Collapses needless vertices inside panels; a panel border never moves more than tol from where it was cut.
    Inside a panel the shading at a removed point may turn by `bend` degrees at most, otherwise reflections break"""
    N = unit(grad(s.F, s.P)); P = s.P; T = [list(t) for t in s.T.tolist()]; n0 = len(T); ca = np.cos(np.radians(ang)); NL = N.tolist(); PL = P.tolist()
    inc = [set() for _ in P]
    for i, t in enumerate(T):
        for v in t: inc[v].add(i)
    mid = [PL[v][1] < 1e-6 for v in range(len(P))]; R = reg.tolist()
    used = [0.0] * len(P); gone = {}; key = lambda a, b: (a, b) if a < b else (b, a)            # border edge -> the points it has swallowed
    dot = lambda a, b: a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; sub = lambda a, b: (a[0] - b[0], a[1] - b[1], a[2] - b[2])
    cross = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    for k in range(passes):
        done = 0; lock = set()
        for v in range(len(P)):
            if mid[v] or v in lock or not inc[v]: continue
            ring = {w for i in inc[v] for w in T[i]} - {v}; nv = NL[v]; to = ring; kinds = {R[i] for i in inc[v]}
            if len(kinds) > 2: continue
            if len(kinds) == 2:
                side = [{w for i in inc[v] if R[i] == q for w in T[i]} - {v} for q in kinds]; to = side[0] & side[1]
                if len(to) != 2: continue
                ua, ub = to; a, b = PL[ua], PL[ub]; d = sub(b, a); pts = gone.get(key(v, ua), []) + gone.get(key(v, ub), []) + [PL[v]]
                if max(dot(c, c) for c in (cross(d, sub(q, a)) for q in pts)) > tol ** 2 * dot(d, d): continue
            if min(dot(nv, NL[w]) for w in ring) < ca: continue
            best = None
            for u in to:
                if len(ring & {w for i in inc[u] for w in T[i]}) != 2 + (u in ring): continue
                q = 1e9; turn = 180.0
                for i in inc[v]:
                    t = T[i]
                    if u in t: continue
                    a, b, c = [PL[u] if w == v else PL[w] for w in t]; e0, e1, e2 = sub(b, a), sub(c, b), sub(a, c); n = cross(e0, sub(c, a)); l = max(dot(e0, e0), dot(e1, e1), dot(e2, e2)); ar = dot(n, n) ** 0.5
                    if l > (far if len(kinds) == 1 else 2 * far) ** 2 or dot(n, nv) < 0.9 * ar: q = -1; break
                    q = min(q, ar / l)
                    if turn > 90.0 and ar > 1e-12:                 # does this new triangle cover the removed point?
                        pv = PL[v]; g = dot(n, n); w2 = dot(cross(e0, sub(pv, a)), n) / g; w0 = dot(cross(e1, sub(pv, b)), n) / g; w1 = 1.0 - w0 - w2
                        if min(w0, w1, w2) > -0.02:
                            na, nb, nc = [NL[u] if w == v else NL[w] for w in t]; m = [w0 * na[j] + w1 * nb[j] + w2 * nc[j] for j in range(3)]; turn = math.degrees(math.acos(min(1.0, dot(m, nv) / dot(m, m) ** 0.5)))
                if len(kinds) == 1 and used[v] + turn > bend: continue
                if q > (q0 if len(kinds) == 1 else 0.008) and (best is None or q > best[0]): best = (q, u, turn if turn < 90.0 else 0.0)
            if best is None: continue
            u = best[1]
            if len(kinds) == 2: gone[key(ua, ub)] = pts
            for i in list(inc[v]):
                if u in T[i]:
                    for w in T[i]: inc[w].discard(i)
                    T[i] = None
                else: T[i] = [u if w == v else w for w in T[i]]; inc[u].add(i)
            for w in ring: used[w] = max(used[w], used[v] + best[2])
            inc[v] = set(); lock |= ring; done += 1
        if done < 50: break
    keep = [i for i, t in enumerate(T) if t]; s.T = np.array([T[i] for i in keep]); print("thin", n0, "->", len(keep)); return reg[keep]


def skin(s, reg, regs):
    """Faces by region -> panels. A region: off (depth), mat, kill, groove, layers [(mat, off, attributes)], other keys are vertex attributes"""
    m = Mesh(); N = unit(grad(s.F, s.P)); N[s.P[:, 1] == 0, 1] = 0; N = unit(N)
    at = lambda r: {k: v for k, v in r.items() if k not in ("off", "mat", "kill", "groove", "layers", "wall")}
    off = np.array([r.get("off", 0.0) for r in regs]); gr = np.array([r.get("groove", False) for r in regs])
    c = s.P[s.T].mean(1); g = gr[reg]; tilt = np.zeros_like(s.P); cnt = np.zeros(len(s.P))
    for i in range(3): np.add.at(tilt, s.T[g, i], c[g]); np.add.at(cnt, s.T[g, i], 1)
    e = cnt > 0; tilt[e] = unit(tilt[e] / cnt[e][:, None] - s.P[e]); N2 = N.copy(); N2[e] = unit(N[e] + 0.3 * tilt[e])
    for i, r in enumerate(regs):
        T = s.T[reg == i]
        if len(T) == 0: continue
        if not r.get("kill"): m.raw(r.get("mat", "paint"), s.P - N * off[i], N if gr[i] else N2, T, **at(r))
        for mat, o, k in r.get("layers", []): m.raw(mat, s.P - N * o, N, T, **k)
    E, te = edges(s.T); two = np.full((len(E), 2), -1); fi = np.repeat(np.arange(len(s.T)), 3); ei = te.ravel()
    o = np.argsort(ei, kind="stable"); ei, fi = ei[o], fi[o]; first = np.r_[True, ei[1:] != ei[:-1]]
    two[ei[first], 0] = fi[first]; two[ei[~first], 1] = fi[~first]
    k = two[:, 1] >= 0; E, two = E[k], two[k]; ra, rb = reg[two[:, 0]], reg[two[:, 1]]
    sw = off[ra] > off[rb]; r1 = np.where(sw, rb, ra); r2 = np.where(sw, ra, rb); fb = np.where(sw, two[:, 0], two[:, 1])
    k = off[r2] - off[r1] > 1e-6; E, r1, r2, fb = E[k], r1[k], r2[k], fb[k]
    mid = s.P[E].mean(1); n = c[fb] - mid; d = unit(s.P[E[:, 1]] - s.P[E[:, 0]]); nn = N[E].mean(1)
    n = n - d * (n * d).sum(1)[:, None]; n = unit(n - nn * (n * nn).sum(1)[:, None])
    own = np.array([bool(r.get("wall")) for r in regs]); side = np.where(own[r2], r2, r1)      # an opening brings its own lining
    for i, r in enumerate(regs):
        j = side == i
        if not j.any(): continue
        a, b = E[j, 0], E[j, 1]; oa, ob = off[r1[j]][:, None], off[r2[j]][:, None]
        q = np.stack([s.P[a] - N[a] * oa, s.P[b] - N[b] * oa, s.P[b] - N[b] * ob, s.P[a] - N[a] * ob], 1).reshape(-1, 3); w = np.arange(j.sum()) * 4
        k = at(r)
        if k.get("rough", 1) < 0.2 and not k.get("metal"): k["rough"] = 0.75            # a millimetre step: a dull seal, not a row of bright dots
        m.raw(r.get("mat", "paint"), q, np.repeat(n[j], 4, 0), np.concatenate([np.stack([w, w + 1, w + 2], 1), np.stack([w, w + 2, w + 3], 1)]), **k)
    return fix(m)
