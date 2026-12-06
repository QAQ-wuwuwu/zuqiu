# -*- coding: utf-8 -*-
"""从 best_vs_mid_G600.cpp 生成带「拦截值 blk」的变体。"""
import io, sys
from pathlib import Path

HERE = Path(__file__).parent
SRC = HERE / "best_vs_mid_G600.cpp"
BASE_NAME = 'ace16_l2w1_k600_a850_A11_b1_owt_G600'

lines = SRC.read_text(encoding="utf-8").splitlines(keepends=True)

TAU_TO = '''    // tau_to: 最早第几步能站到定点 (qx,qy)（到不了返回 maxT）
    int tau_to(const PV& p, double qx, double qy, int maxT) const {
        for (int t = std::max(1, p.cd); t < maxT; ++t) {
            const double dx = qx - p.x - S1[size_t(t)] * p.vx;
            const double dy = qy - p.y - S1[size_t(t)] * p.vy;
            if (std::hypot(dx, dy) - reach <= A * S2[size_t(t)]) return t;
        }
        return maxT;
    }
'''

OPT = '''    double blk = 0;         // 拦截值：球朝我方门高速飞来时，追球的人改站到球线上挡（0=关）
    double blk_speed = 400; // 算作射门的最低球速
    int blk_g = 0;          // 1=只在「确定抢不到球」时才去挡
'''

BLOCK = '''        // 拦截值：球朝我方门飞、又来不及抢先踢到时，站到球线上当墙
        if (go && opt.blk > 0 && goal_ == -1 && gstep_ > 0 &&
            (!opt.blk_g || taus[0] >= gstep_) &&
            std::hypot(double(o.bvx), double(o.bvy)) >= opt.blk_speed) {
            int bt = 0;
            V2 bq{0, 0};
            for (int t = 1; t < L; ++t) {
                const V2& q = traj[size_t(t)];
                if (q.x > opt.blk) continue;                        // 还没进拦截区
                if (ph.tau_to(me, q.x, q.y, L) > t - 1) continue;    // 到不了就往后找
                bt = t;
                bq = q;
                break;
            }
            if (bt > 0) {
                const double dd = std::hypot(bq.x - me.x, bq.y - me.y);
                const V2 ab = dd > 900 ? ph.steer_to(me, bq.x, bq.y, bt) : ph.arrive(me, bq.x, bq.y, 0.2);
                r.ax = iround(ab.x);
                r.ay = iround(ab.y);
                return r;
            }
        }
'''

PARSE = '''        else if (p.size() > 3 && p[0] == 'b' && p[1] == 'l' && p[2] == 'k') op.blk = std::atof(p.c_str() + 3);
        else if (p.size() > 2 && p[0] == 'b' && p[1] == 's') op.blk_speed = std::atof(p.c_str() + 2);
        else if (p.size() > 1 && p[0] == 'b' && p[1] == 'g') op.blk_g = std::atoi(p.c_str() + 2);
'''


def build(name, suffix):
    out = []
    inserted = {"tau_to": False, "opt": False, "block": False, "parse": False}
    for ln in lines:
        s = ln.strip()
        if not inserted["tau_to"] and s == 'int tau(const PV& p, const std::vector<V2>& traj, int maxT) const { return tau(p, traj, maxT, p.cd); }':
            out.append(ln)
            out.append(TAU_TO)
            inserted["tau_to"] = True
            continue
        if not inserted["opt"] and ln.startswith('    int mirror_x = 0;'):
            out.append(OPT)
            inserted["opt"] = True
            out.append(ln)
            continue
        if not inserted["block"] and 'if (opt.lane_cover >= 2 && spread && go && opp_ctrl' in ln:
            out.append(BLOCK)
            inserted["block"] = True
            out.append(ln)
            continue
        if not inserted["parse"] and s.startswith("else if (p.size() > 1 && p[0] == 'b')"):
            out.append(PARSE)
            inserted["parse"] = True
            out.append(ln)
            continue
        out.append(ln)
    miss = [k for k, v in inserted.items() if not v]
    if miss:
        raise SystemExit(f"插入点没找到: {miss}")
    txt = "".join(out)
    newname = BASE_NAME + suffix
    txt = txt.replace(f'#define BOT_NAME "{BASE_NAME}"', f'#define BOT_NAME "{newname}"')
    (HERE / f"{name}.cpp").write_text(txt, encoding="utf-8")
    print(f"{name}.cpp  BOT_NAME={newname}")


if __name__ == "__main__":
    for name, suffix in [("k_bk8", "_blk4000_bs800"), ("k_bk85", "_blk4000_bs850"),
                         ("k_bk9", "_blk4000_bs900")]:
        build(name, suffix)
