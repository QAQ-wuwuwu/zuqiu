
import glob,sys
sys.path.insert(0,".")
from analyze import parse
for f in sorted(glob.glob("rp_ws5_*.txt"))+sorted(glob.glob("rp_vww3_*.txt")):
    cfg,players,events,states=parse(f)
    goals=[e for e in events if e[1]=="goal"]
    end=[l for l in open(f,encoding="utf-8") if l.startswith("END")][0].split()
    print(f, "END",end[1],end[2], "goals:",[(e[0],e[2]) for e in goals])
