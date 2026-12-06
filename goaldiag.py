import sys, math
from pathlib import Path

W, H = 12000.0, 8000.0


def parse(path):
    frames, kicks, goals, players = {}, [], [], {}
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        tok = line.split()
        if not tok:
            continue
        h = tok[0]
        if h == "S" and len(tok) >= 28:
            n = [float(x) for x in tok[1:28]]
            t = int(n[0])
            ps = [(n[7 + k * 5], n[8 + k * 5]) for k in range(4)]
            frames[t] = (n[3], n[4], ps)
        elif h == "EV" and len(tok) > 3:
            t = int(tok[1])
            if tok[2] == "kick":
                kicks.append((t, int(tok[3])))
            elif tok[2] == "goal":
                goals.append(t)
        elif h == "PLAYER":
            players[int(tok[1])] = tok[-1]
    return frames, kicks, goals, players


def analyse(path):
    frames, kicks, goals, players = parse(path)
    ts = sorted(frames)
    if not ts:
        return
    mine = {pid for pid, nm in players.items() if "ace16" in nm or "player" in nm}
    if not mine:
        mine = {0, 1}
    print(f"\n== {path}  players={players}  goals={len(goals)}")
    for g in goals:
        # last kick before goal
        prev = [k for k in kicks if k[0] <= g]
        if not prev:
            continue
        tk, pid = prev[-1]
        scorer_mine = pid in mine
        # ball at kick time
        if tk not in frames:
            cand = [t for t in ts if t <= tk]
            if not cand:
                continue
            tk = cand[-1]
        bx, by, ps = frames[tk]
        # our players at kick time
        mx = 1.0 if max(p[0] for p in ps[:2]) > 0 else 1.0
        # determine our goal x: goal x sign from scorer side; use ball velocity direction at goal
        gx, gy, _ = frames.get(g) or frames[[t for t in ts if t <= g][-1]]
        # own goal is where ball ended
        ownx = 0.0 if gx < W / 2 else W
        # keeper = our player nearest own goal at kick time
        cands = [(i, ps[i]) for i in range(4) if i in mine]
        keeper = min(cands, key=lambda kv: abs(kv[1][0] - ownx))
        kx, ky = keeper[1]
        # shot line: from ball to goal center (ownx, H/2)
        gcy = H / 2 + (0 - 0)  # goal center y
        dx, dy = ownx - bx, gcy - by
        L = math.hypot(dx, dy) or 1.0
        # perpendicular distance of keeper from shot line
        perp = abs((kx - bx) * dy - (ky - by) * dx) / L
        along = ((kx - bx) * dx + (ky - by) * dy) / L   # distance from ball along shot dir
        # is keeper in front of ball (between ball and goal)?
        print(f"  goal t={g} scorer={'ME' if scorer_mine else 'OPP'} pid={pid} "
              f"ball=({bx:.0f},{by:.0f}) keeper=({kx:.0f},{ky:.0f}) "
              f"perp={perp:.0f} along={along:.0f} distBallGoal={L:.0f} "
              f"other={min(abs(p[0]-ownx) for i,p in cands if i!=keeper[0]):.0f}")


for p in sys.argv[1:]:
    analyse(p)
