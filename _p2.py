
import os,glob
for pat in ["*ws5*","*vw_w3*","*ba15*","*bd1000*"]:
    print(pat, [os.path.basename(p) for p in glob.glob("build/"+pat)][:6])
