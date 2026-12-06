
import glob,sys,statistics
sys.path.insert(0,".")
from analyze import parse
rows=[]
for f in sorted(glob.glob("rp_ws5_*.txt"))+sorted(glob.glob("rp_vww3_*.txt")):
    cfg,players,events,states=parse(f)
    kicks=[(e[0],e[2]) for e in events if e[1]=="kick"]
    goals=[(e[0],e[2]) for e in events if e[1]=="goal"]
    for st,rest in goals:
        if rest[0]!=1: continue
        prev=[k for k in kicks if k[0]<=st and k[1][0] in (2,3)]
        if not prev: continue
        tk,k=prev[-1]
        s=states.get(tk)
        if not s: continue
        bx,by,bvx,bvy=s["b"]
        my0=s["pl"][0]; my1=s["pl"][1]
        rows.append((f,tk,st,round(bx),round(by),round(bvx),round(bvy),round(my0[0]),round(my1[0]),round(my1[1])))
print("origin_x  ball_y  vel      ourF_x  ourD_x  ourD_y   dt")
for r in rows:
    print("%-14s t=%4d->%4d  x=%5d y=%4d vel=(%5d,%5d)  Fx=%5d  Dx=%5d Dy=%5d  dt=%d"%(r[0],r[1],r[2],r[3],r[4],r[5],r[6],r[7],r[8],r[9],r[2]-r[1]))
print()
print("n conceded:",len(rows))
print("median shot origin x:",statistics.median([r[3] for r in rows]))
print("median our defender x at shot:",statistics.median([r[8] for r in rows]))
print("shots taken from x>4000:",sum(1 for r in rows if r[3]>4000),"/",len(rows))
