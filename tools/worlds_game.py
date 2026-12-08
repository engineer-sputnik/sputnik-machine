#!/usr/bin/env python3
"""EXP-0058 "Between the worlds" — interactive terminal game on the physical S4 bench.

S4 computes: observation (open/closed in the real world), exclusion of incompatible worlds,
guaranteed and possible passability. The interface only displays, picks the real world at
level start, takes the player's action, checks adjacency, moves the position and counts actions.
The computational kernel is NOT duplicated here (the software reference exists only in
--verify-kernel for checking the machine).

    python3 tools/worlds_game.py                 # play (physical FPGA)
    python3 tools/worlds_game.py --verify-kernel # physically check all 96 (V,P,H) combinations
"""
import sys, random, time, json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, export_config

# ---- reviewer's kernel: P/T verbatim, 15-element C/S table --------------------
P_ROW = [0xAAAA, 0xAAAA, 0xAAAA, 0xFEFE]
P = [list(P_ROW) for _ in range(16)]
T_TXT = ["0000000000000004", "0000000000000004", "1111111111111115", "1111111111111115",
         "2222222222222226", "2222222222222226", "3333333333333337", "3333333333333337",
         "ccccccccccccccc8", "ccccccccccccccc8", "ddddddddddddddd9", "ddddddddddddddd9",
         "eeeeeeeeeeeeeeea", "eeeeeeeeeeeeeeea", "fffffffffffffffb", "fffffffffffffffb"]
T = [[int(c, 16) for c in r] for r in T_TXT]
N = None
TABLE = [  # (initial state, ports) — V/P/H substituted at 0/1/2
    ("V", [0, N, N, N]), ("P", [1, N, N, N]), ("H", [2, N, N, N]),
    (0, [1, 2, N, N]), (0, [N, N, N, 3]),
    (8, [1, N, N, N]), (8, [4, N, N, N]), (8, [1, 4, N, N]), (8, [5, 6, N, N]), (8, [7, 8, N, N]),
    (0, [0, 9, N, N]), (0, [0, 5, N, N]), (8, [N, N, N, 11]), (0, [0, 1, N, N]), (0, [N, N, N, 13]),
]
GENS = 24   # exactly 24 generations per action (multiple of 3: masks read directly)

def kernel_config(V, Pm, H):
    C = [[None] * 4 for _ in range(64)]; S = [0] * 64
    for i, (st, ports) in enumerate(TABLE):
        S[i] = {"V": V, "P": Pm, "H": H}.get(st, st)
        C[i] = list(ports)
    return C, S

def kernel_call(s4, V, Pm, H, cfg_dir):
    """One machine call: load, exactly 24 generations, read outputs (low 3 bits of 4/10/12/14)."""
    C, S = kernel_config(V, Pm, H)
    export_config(P, T, C, S, cfg_dir)
    reps = s4.load(cfg_dir)
    assert all(r["status"] == 0 for _, r, _ in reps), reps
    s4.step(GENS)
    r, _ = s4.read()
    st = r["data"]
    return dict(obs=st[4] & 7, newV=st[10] & 7, guaranteed=st[12] & 7, possible=st[14] & 7), st

# ---- software reference: ONLY for --verify-kernel ------------------------------
def reference(V, Pm, H):
    obs = 7 if (Pm & H) else 0
    newV = (V & Pm) if obs else (V & ~Pm & 7)
    return dict(obs=obs, newV=newV, guaranteed=7 if (V & Pm) == V else 0, possible=7 if (V & Pm) else 0)

def verify_kernel(port):
    out = ROOT / "artifacts" / "s4" / "exp0058"; out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path, js_path = out / f"kernel96_{ts}.log", out / f"kernel96_{ts}.jsonl"
    LOG = []
    def log(s=""): print(s, flush=True); LOG.append(s)
    s4 = S4(port, settle=1.0); cfg = out / "kernel_cfg"
    log(f"EXP-0058 kernel verification — all 96 (V,P,H) combinations on the physical S4  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {hashlib.sha256((ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()}")
    controls = {(7,1,1):(7,1,0,7),(7,1,2):(0,6,0,7),(6,6,2):(7,6,7,7),(7,7,4):(7,7,7,7),(7,0,4):(0,7,0,0)}
    bad = 0; n = 0; t0 = time.time()
    for V in range(1, 8):
        for Pm in range(0, 8):
            for H in (1, 2, 4):
                if not (V & H): continue
                got, st = kernel_call(s4, V, Pm, H, cfg)
                exp = reference(V, Pm, H)
                ok = got == exp; n += 1; bad += (not ok)
                js_path.open("a").write(json.dumps(dict(V=V, P=Pm, H=H, got=got, expected=exp, ok=ok, states=st)) + "\n")
                tag = ""
                if (V, Pm, H) in controls:
                    ce = controls[(V, Pm, H)]
                    cg = (got["obs"], got["newV"], got["guaranteed"], got["possible"])
                    tag = f"  control {'MATCH' if cg == ce else 'DIFFERENT exp ' + str(ce)}"
                if not ok or tag:
                    log(f"(V={V},P={Pm},H={H}) -> obs={got['obs']} newV={got['newV']} guar={got['guaranteed']} poss={got['possible']}"
                        + ("" if ok else f"  MISMATCH exp {exp}") + tag)
    log(f"RESULT: {n - bad}/{n} combinations match the independent reference; {bad} mismatches; {time.time()-t0:.0f} s")
    log_path.write_text("\n".join(LOG) + "\n"); print("log:", log_path, "\njsonl:", js_path)
    return bad == 0

# ---- levels -------------------------------------------------------------------
LEVELS = {
    1: dict(name="развилка", start=0, exit=7, budget=4, vertices=list(range(8)),
            edges=[(0,1,7),(1,2,7),(2,3,7),(3,4,7),(4,7,7),(0,5,7),(5,7,1),(5,6,6),(6,7,6)]),
    2: dict(name="три двери", start=0, exit=5, budget=5, vertices=list(range(6)),
            edges=[(0,1,7),(1,2,1),(1,3,2),(1,4,4),(2,5,7),(3,5,7),(4,5,7)]),
}
WN = {1: "A", 2: "B", 4: "C"}
def worlds_str(V): return "".join(WN[b] for b in (1, 2, 4) if V & b) or "—"

def neighbors(lv, pos):
    out = []
    for (u, v, m) in lv["edges"]:
        if u == pos: out.append((v, m))
        elif v == pos: out.append((u, m))
    return out

def show(lv, pos, left, V, last):
    print()
    print(f"Уровень «{lv['name']}»   позиция: {pos}   выход: {lv['exit']}   действий осталось: {left}")
    print(f"Ещё возможные миры: {worlds_str(V)} (маска {V})")
    print("Проходы уровня:", "  ".join(f"{u}—{v}[{worlds_str(m)}]" for u, v, m in lv["edges"]))
    nb = neighbors(lv, pos)
    print("Соседние проходы:")
    for i, (v, m) in enumerate(nb):
        print(f"  {i+1}) {pos}—{v}  маска {m} ({worlds_str(m)})")
    if last: print("Последнее наблюдение:", last)

def play(port):
    s4 = S4(port, settle=1.0)
    cfg = ROOT / "artifacts" / "s4" / "exp0058" / "game_cfg"; cfg.parent.mkdir(parents=True, exist_ok=True)
    print("«Между мирами» — вычислительное ядро на физической S4 (Tang Nano 9K).")
    print("Миры A/B/C; действительный мир выбран случайно и скрыт. Команды: e N — исследовать проход N,")
    print("m N — пройти через проход N, r — перезапуск уровня, l — выбор уровня, q — выход.")
    while True:
        try: sel = input("Выберите уровень: введите 1 или 2 (q — выход): ").strip()
        except EOFError: return
        if sel == "q": return
        if sel and sel[0] in "em":
            print("Сначала выберите уровень (1 или 2). Команды e N / m N действуют внутри уровня.")
            continue
        if sel not in ("1", "2"):
            print("Введите 1 (развилка) или 2 (три двери), q — выход.")
            continue
        lv = LEVELS[int(sel)]
        while True:                      # restart loop
            H = random.choice([1, 2, 4]); V = 7; pos = lv["start"]; left = lv["budget"]; last = None
            print(f"\n=== Уровень {sel}: {lv['name']}. Действительный мир выбран случайно (скрыт). Запас действий: {left}. ===")
            print("Как играть: e N — исследовать проход N (узнать, открыт ли он; остаться на месте; 1 действие);")
            print("            m N — пройти через проход N (открыт — переместиться; закрыт — поражение; 1 действие).")
            print("Наблюдение сужает список возможных миров. Цель — достичь выхода до исчерпания действий.")
            over = None
            while over is None:
                show(lv, pos, left, V, last)
                nb = neighbors(lv, pos)
                try: cmd = input("Действие: ").strip().split()
                except EOFError: return
                if not cmd: continue
                if cmd[0] == "q": return
                if cmd[0] == "l": break
                if cmd[0] == "r":
                    break
                if cmd[0] not in ("e", "m") or len(cmd) != 2 or not cmd[1].isdigit() or not (1 <= int(cmd[1]) <= len(nb)):
                    print("Не понял. e N / m N / r / l / q"); continue
                v, m = nb[int(cmd[1]) - 1]
                got, _ = kernel_call(s4, V, m, H, cfg)     # S4 computes everything
                left -= 1
                if cmd[0] == "e":
                    V = got["newV"]
                    last = (f"проход {pos}—{v}: {'ОТКРЫТ' if got['obs'] else 'ЗАКРЫТ'} в действительном мире; "
                            f"возможные миры теперь {worlds_str(V)}; гарантированно проходим: {'да' if got['guaranteed'] else 'нет'}, "
                            f"возможно проходим: {'да' if got['possible'] else 'нет'}")
                else:
                    if got["obs"]:
                        last = f"проход {pos}—{v}: открыт, перемещение выполнено"
                        pos = v; V = got["newV"]
                        if pos == lv["exit"]: over = "win"
                    else:
                        over = "lose_closed"
                if over is None and left <= 0: over = "lose_budget"
            print()
            if over == "win": print(f"*** ПОБЕДА: выход {lv['exit']} достигнут, действий осталось {left}. Действительный мир: {WN[H]}. ***")
            elif over == "lose_closed": print(f"*** ПОРАЖЕНИЕ: проход закрыт в действительном мире ({WN[H]}). ***")
            else: print(f"*** ПОРАЖЕНИЕ: запас действий исчерпан. Действительный мир: {WN[H]}. ***")
            try: again = input("r — перезапуск, l — выбор уровня, q — выход: ").strip()
            except EOFError: return
            if again == "q": return
            if again == "l": break
            # else restart

if __name__ == "__main__":
    port = "/dev/ttyUSB1"
    if "--port" in sys.argv: port = sys.argv[sys.argv.index("--port") + 1]
    if "--verify-kernel" in sys.argv:
        sys.exit(0 if verify_kernel(port) else 1)
    play(port)
