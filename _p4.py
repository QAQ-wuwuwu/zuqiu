
import glob,sys,math
sys.path.insert(0,".")
from analyze import parse

def analyze(f):
    cfg,players,events,states=parse(f)
    W=int(cfg.get("W",12000));H=int(cfg.get("H",8000));G=int(cfg.get("GOAL",2000))
    gy0=(H-G)//2
    kicks=[(e[0],e[2]) for e in events if e[1]=="kick"]      # (step, [player,kx,ky,nvx,nvy,nk])
    goals=[(e[0],e[2]) for e in events if e[1]=="goal"]
    end=[l.split() for l in open(f,encoding="utf-8") if l.startswith("END")][0]
    print("="*70)
    print(f, "final A(my)=%s B(opp)=%s"%(end[1],end[2]))
    nk={i:0 for i in range(4)}
    for _,k in kicks: nk[k[0]]+=1
    print("kicks by player:",nk)
    for st,rest in goals:
        if rest[0]!=1: continue
        # last kicks before goal
        prev=[k for k in kicks if k[0]<=st][-3:]
        s=states.get(max(0,st-1)) or states.get(st)
        print("  GOAL conceded @%d mask=%d"%(st,rest[4]))
        for t,k in prev:
            print("     kick t=%d p%d from(%d,%d) vel(%d,%d) nk=%d"%(t,k[0],k[1],k[2],k[3],k[4],k[5]))
        print("     our pos at goal:", [(round(s["pl"][i][0]),round(s["pl"][i][1])) for i in (0,1)],
              "opp pos:", [(round(s["pl"][i][0]),round(s["pl"][i][1])) for i in (2,3)],
              "ball:", (round(s["b"][0]),round(s["b"][1])))
for f in sorted(glob.glob("rp_ws5_1.txt"))+sorted(glob.glob("rp_vww3_1.txt")):
    analyze(f)
