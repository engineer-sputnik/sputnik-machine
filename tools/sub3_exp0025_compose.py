#!/usr/bin/env python3
"""EXP-0025: composition inside ONE P/T configuration.
Path (reviewer's tables) is built first; the moment the source is included in
the path (state 3) it births a marker (5) which then walks A -> B along the
path cells that point at it, converting passed cells to 7. No phases/timers.
Usage: model            -> verify on random layouts, write p3/t3 data
       physical <case>  -> freeze at model-chosen generations, compare all 64 cells
"""
import json, random, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub3_model import N, tables as path_tables, step, bfs, make_init, path_dir
OUT = Path("artifacts/substrate")
M, PASSED = 5, 7
R = [0x2000, 0x1000, 0x8000, 0x4000]


def compose_tables():
    P, T = path_tables()
    T[3] = [M] * 16                         # source included in path -> marker
    P[5] = list(R); T[5] = [M] + [PASSED] * 15   # marker passes on, else stays
    for s, d in ((0xC, 0), (0xD, 1), (0xE, 2), (0xF, 3)):
        P[s] = [0] * 4; P[s][d] = 1 << M    # path cell sees marker where it points
        T[s] = [s] * 16; T[s][1 << d] = M
    return P, T


def write_tables(P, T, cells):
    (OUT / "p3.mem").write_text("\n".join(f"{m:04x}" for row in P for m in row) + "\n")
    (OUT / "t3.mem").write_text("\n".join(f"{v:x}" for row in T for v in row) + "\n")
    (OUT / "init3.mem").write_text("\n".join(f"{v:x}" for v in cells) + "\n")


def follow(h, start):
    """follow parent pointers from start; stop at a non-path cell"""
    chain, cur, steps = [start], start, 0
    while h[cur] >= 0xC and steps <= 64:
        r, c = divmod(cur, N)
        cur = [(r-1)*N+c if r > 0 else -1, (r+1)*N+c if r < N-1 else -1,
               r*N+c-1 if c > 0 else -1, r*N+c+1 if c < N-1 else -1][path_dir(h[cur])]
        if cur < 0 or cur in chain:
            return chain, False
        chain.append(cur); steps += 1
    return chain, True


def run(P, T, cells, maxg=400):
    hist = [list(cells)]
    for _ in range(maxg):
        cells = step(P, T, cells); hist.append(list(cells))
        if cells == hist[-2]:
            break
    for _ in range(20):
        cells = step(P, T, cells); hist.append(list(cells))
    return hist


def verify(a, b, obs, P, T):
    dist = bfs(obs, a)
    hist = run(P, T, make_init(a, b, obs))
    reasons = []
    trace = [[i for i, v in enumerate(h) if v == M] for h in hist]
    if any(len(m) > 1 for m in trace):
        reasons.append("marker duplicated")
    gens = [g for g, m in enumerate(trace) if m]
    if b not in dist:
        if gens:
            reasons.append("marker without path")
        if hist[-1][b] != 4:
            reasons.append("target changed")
        return reasons, hist, None
    if not gens:
        return ["no marker"], hist, None
    birth = gens[0]
    chain, ok = follow(hist[birth], b)
    if not ok or len(chain) != dist[b] + 1 or chain[-1] != a:
        reasons.append(f"path not complete at marker birth {len(chain)} vs {dist[b]}")
    pos = [m[0] for m in trace if m]
    pos = [q for k, q in enumerate(pos) if k == 0 or q != pos[k - 1]]   # dedupe stays
    if pos[0] != a or pos[-1] != b or len(pos) != dist[b] + 1:
        reasons.append(f"trace a={pos[0]} b={pos[-1]} len={len(pos)}")
    for p, q in zip(pos, pos[1:]):
        if abs(p // N - q // N) + abs(p % N - q % N) != 1:
            reasons.append("marker jump"); break
    if gens != list(range(birth, len(hist))) or trace[gens[-1]][0] != b:
        reasons.append("marker vanished/paused")
    fin = hist[-1]
    if {i for i, v in enumerate(fin) if v == PASSED} != set(pos[:-1]) or fin[b] != M:
        reasons.append("final structure")
    if any(h != fin for h in hist[-20:]):
        reasons.append("unstable")
    return reasons, hist, (birth, pos)


def model():
    P, T = compose_tables()
    rng = random.Random(25)
    cases = [("open", 0, 63, set()),
             ("wall_gap", 0, 63, {r*N+3 for r in range(N)} - {2*N+3}),
             ("no_path", 0, 63, {r*N+4 for r in range(N)}),
             ("adjacent", 0, 1, set()), ("far_maze", 0, 63,
              {i for i in range(N) if i != 1} | {N*7+i for i in range(N) if i != 6}
              - {0, 63})]
    for k in range(80):
        obs = {i for i in range(64) if rng.random() < 0.25}
        a, b = rng.sample(range(64), 2); obs -= {a, b}
        cases.append((f"rand{k}", a, b, obs))
    bad = 0
    for name, a, b, obs in cases:
        reasons, hist, info = verify(a, b, obs, P, T)
        bad += bool(reasons)
        if reasons:
            print(f"FAIL {name} {reasons[:3]}")
    print(f"{len(cases)} layouts, {len(cases)-bad} pass")
    # evidence data for the wall_gap physical case
    a, b, obs = 0, 63, {r*N+3 for r in range(N)} - {2*N+3}
    reasons, hist, info = verify(a, b, obs, P, T)
    (OUT / "case3.json").write_text(json.dumps({"a": a, "b": b, "obstacles": sorted(obs),
                                                 "speed": 5400000}))
    (OUT / "compose_hist_wall.json").write_text(json.dumps(hist))
    birth, pos = info
    print(f"wall_gap: marker born gen {birth}, reaches B gen {birth+len(pos)-1}")
    print("PASS: path then marker A->B with one P/T" if not bad else "FAIL")
    return 0 if not bad else 1


def physical():
    from sub3_freeze_check import freeze_and_read
    P, T = compose_tables()
    a, b = 0, 63
    obs = {r*N+3 for r in range(N)} - {2*N+3}          # wall_gap, as in model()
    subprocess.run(["python3", "tools/sub3_prepare.py", str(OUT / "case3.json")],
                   check=True, capture_output=True)
    write_tables(P, T, make_init(a, b, obs))
    hist = json.loads((OUT / "compose_hist_wall.json").read_text())
    birth = next(g for g, h in enumerate(hist) if M in h)
    dist = bfs(obs, a)[b]
    stops = [birth, birth + dist // 2, birth + dist, birth + dist + 12]
    ok = True
    for s in stops:
        g, hw = freeze_and_read(s)
        mk = [i for i, v in enumerate(hw or []) if v == M]
        same = hw == hist[s]
        ok &= same and g == s
        print(f"wall_gap stop={s:3d} gen={g} marker_at={mk} state==model:{same}")
    # no-path case: marker must never appear
    obs2 = {r*N+4 for r in range(N)}
    h2 = run(P, T, make_init(a, b, obs2))
    h2 += [h2[-1]] * (birth + dist + 13 - len(h2))      # frozen state, padded
    (OUT / "case3.json").write_text(json.dumps({"a": a, "b": b, "obstacles": sorted(obs2),
                                                 "speed": 5400000}))
    subprocess.run(["python3", "tools/sub3_prepare.py", str(OUT / "case3.json")],
                   check=True, capture_output=True)
    write_tables(P, T, make_init(a, b, obs2))
    for s in (birth, birth + dist + 12):
        g, hw = freeze_and_read(s)
        same = hw == h2[s]
        ok &= same and g == s and M not in hw
        print(f"no_path  stop={s:3d} gen={g} marker_cells={[i for i,v in enumerate(hw) if v==M]} state==model:{same}")
    print("PASS: physical composition with one P/T" if ok else "FAIL")
    # leave the reviewed path configuration on disk (sub3_sim_check depends on it)
    subprocess.run(["python3", "tools/sub3_exp0023.py"], check=True, capture_output=True)
    subprocess.run(["python3", "tools/sub3_prepare.py", str(OUT / "case3_wall.json")],
                   check=True, capture_output=True)
    return 0 if ok else 1


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "model"
    sys.exit(model() if mode == "model" else physical())
