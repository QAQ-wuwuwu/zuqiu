
import json
d=json.load(open("pool_bad6.json",encoding="utf-8"))
t=d["table"]
print([k for k in d.keys()])
bad=[r for r in t if r["l"]>0]
print(len(t),"opps; losing to",len(bad))
for r in bad: print(r["opp"][:46], r["w"], r["d"], r["l"], r.get("avg"))
