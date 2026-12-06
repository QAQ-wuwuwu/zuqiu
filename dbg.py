import json, sys
from build import load_config
import play

cfg = load_config()
arena = play.require_arena()
cand = play.resolve_bot(sys.argv[1] if len(sys.argv) > 1 else 'player.cpp', cfg)
opp = play.resolve_bot('baseline', cfg)
res = play.run_match(arena, cand, opp, seed=1, steps=200, step_ms=10)
s = res['seats'][0]
print('score', res['score'])
for k in ('status', 'retired', 'retire_reason', 'invalid', 'timeouts', 'dead_step', 'kicks', 'goals'):
    print(k, '=', s.get(k))
print('faults', json.dumps(s.get('faults') or [], ensure_ascii=False)[:1500])
print('stderr', (s.get('stderr') or '')[:1000])
