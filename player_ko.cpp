// 官方足球陪练：baseline（BOT_NAME=plan16）
// 来源：meow-ai-arena/soccer/sparring/（MIT License）
// 由 build_soccer_seed.py 合并 bots.hpp + bot_main.cpp 为单文件以便在线沙箱编译。

#define BOT_NAME "ace16_l2w1_c1_s1_m1"
// bots.hpp —— 基准 / 陪练 bot（原型 bots.py 的 C++ 移植，决策用浮点，物理预测用 soccer.hpp）。
//
//   Roles    分工：离球近的冲球大脚射门，另一人守门前（原型 roles）
//   Planner  规划：够得着球时枚举 ndir 个方向 × 若干力度，前向模拟球，按"谁先截到、在哪截到、能否直接进"打分；
//            depth2 > 0 时对前 depth2 个"自己人先拿到"的踢法再模拟一脚射门（原型 planN / pro / ace）。
//            没球时：两人用同一个确定性函数决定谁去抢（截球时间小者，平手队内 0 号），另一人守门 / 接应。
// 全部确定性：同样的输入得到同样的输出，不看时间。

#include "soccer.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace sbot {

using soccer::i64;
constexpr double PI = 3.14159265358979323846;

inline long long iround(double v) { return (long long)std::nearbyint(v); }  // 与 Python round 一样：四舍六入五成双

struct V2 { double x, y; };

inline V2 lim(double x, double y, double m) {
    const double d = std::hypot(x, y);
    if (d > m && d > 0) return {x * m / d, y * m / d};
    return {x, y};
}

struct PV { double x, y, vx, vy; int cd; };

struct Phys {
    soccer::Config cfg;
    double W, H, A, f, reach, gy0, gy1, vmax;
    std::vector<double> S1, S2;
    explicit Phys(const soccer::Config& c) : cfg(c) {
        W = double(c.w);
        H = double(c.h);
        A = double(c.acc_max);
        f = double(c.pf_n) / double(c.pf_d);
        const int N = 260;
        S1.assign(N, 0);
        S2.assign(N, 0);
        double s1 = 0, s2 = 0;
        for (int t = 1; t < N; ++t) {
            s1 += std::pow(f, t - 1);
            s2 += (1 - std::pow(f, t)) / (1 - f);
            S1[size_t(t)] = s1;
            S2[size_t(t)] = s2;
        }
        reach = double(c.kick_reach - 30);
        gy0 = (H - double(c.goal)) / 2;
        gy1 = gy0 + double(c.goal);
        vmax = A * f / (1 - f) + A;
    }
    // 球员 p 最早第几步能踢到沿 traj 走的球（traj[0] 是当前位置）
    int tau(const PV& p, const std::vector<V2>& traj, int maxT, int cd) const {
        const int L = int(traj.size());
        for (int t = cd; t < maxT; ++t) {
            const V2& q = t < L ? traj[size_t(t)] : traj[size_t(L - 1)];
            const double dx = q.x - p.x - S1[size_t(t)] * p.vx;
            const double dy = q.y - p.y - S1[size_t(t)] * p.vy;
            if (std::hypot(dx, dy) - reach <= A * S2[size_t(t)]) return t;
        }
        return maxT;
    }
    int tau(const PV& p, const std::vector<V2>& traj, int maxT) const { return tau(p, traj, maxT, p.cd); }
    V2 steer_to(const PV& p, double qx, double qy, int t) const {
        t = std::max(1, std::min(t, int(S1.size()) - 1));
        const double ax = (qx - p.x - S1[size_t(t)] * p.vx) / S2[size_t(t)];
        const double ay = (qy - p.y - S1[size_t(t)] * p.vy) / S2[size_t(t)];
        return lim(ax, ay, A);
    }
    V2 arrive(const PV& p, double qx, double qy, double gain = 0.12) const {
        V2 v = lim((qx - p.x) * gain, (qy - p.y) * gain, vmax);
        return lim(v.x - p.vx, v.y - p.vy, A);
    }
};

// 球轨迹：traj[0] = 当前位置，traj[k] = k 步后。goal = +1 / -1 / 0，gstep = 进球那一步（traj 的最后一项）
inline void ball_traj(const soccer::Config& cfg, i64 bx, i64 by, i64 bvx, i64 bvy, int n, std::vector<V2>& traj, int& goal,
                      int& gstep) {
    static thread_local std::vector<soccer::BallPt> out;
    goal = soccer::predict_ball(cfg, bx, by, bvx, bvy, n, out);
    traj.clear();
    traj.push_back({double(bx), double(by)});
    for (auto& o : out) traj.push_back({double(o.x), double(o.y)});
    gstep = goal ? int(out.size()) : -1;
}

struct Act { long long ax = 0, ay = 0, kx = 0, ky = 0, msg = 0; };

struct Options {
    int ndir = 16;
    std::vector<int> powers = {400, 800};
    int depth2 = 0;
    double bias = 2.0;
    bool safe = false, goalside = false, push = true;
    bool fixed_roles = false;  // 固定分工：队内 0 号主攻，1 号守门
    double keep = 900;
    int horizon = 90;
    int lane_cover = 2;  // 0=关 1=只有守门人封线 2=追球人也退守封线
    int wall_shot = 1;   // 0=关 1=开（撞墙反射射门）
    int chase_bs = 0;    // 追球人从球门侧贴身：0=关 1=开
    int keeper_lead = 0; // 守门人按球的未来轨迹站位（步数）
    int ko = 1;          // 开球套路：我方开球时后卫压到第二线接应
    int msg_on = 1;      // 用队友消息通道广播"这脚球会落到哪"
};

// 8 位消息 = 场地 16×15 网格的格子编号（1..240，0 = 无）
inline int zone_code(double x, double y, double W, double H) {
    const int ix = int(std::max(0.0, std::min(15.0, x / W * 16.0)));
    const int iy = int(std::max(0.0, std::min(14.0, y / H * 15.0)));
    return 1 + iy * 16 + ix;
}
inline V2 zone_point(int m, double W, double H) {
    const int v = m - 1;
    return {(double(v % 16) + 0.5) * W / 16.0, (double(v / 16) + 0.5) * H / 15.0};
}

class Bot {
public:
    virtual ~Bot() = default;
    virtual Act act(const soccer::Obs& o) = 0;
};

inline PV pv(const soccer::PlayerView& p) { return {double(p.x), double(p.y), double(p.vx), double(p.vy), int(p.cd)}; }

// ------------------------------------------------------------------ roles

class RolesBot : public Bot {
public:
    explicit RolesBot(const soccer::Config& c) : ph(c) {}
    Act act(const soccer::Obs& o) override {
        const PV me = pv(o.pl[0]), mate = pv(o.pl[1]);
        const double bx = double(o.bx), by = double(o.by);
        const double dm = std::hypot(bx - me.x, by - me.y), dt = std::hypot(bx - mate.x, by - mate.y);
        const bool attacker = dm < dt || (dm == dt && o.idx == 0);
        V2 a;
        if (attacker) a = lim((bx - me.x) * 1000, (by - me.y) * 1000, ph.A);
        else {
            const double gx = 0, gy = ph.H / 2;
            const double dx = bx - gx, dy = by - gy;
            double d = std::hypot(dx, dy);
            if (d == 0) d = 1;
            const double k = std::min(1500.0, d * 0.5) / d;
            a = ph.arrive(me, gx + dx * k, gy + dy * k);
        }
        Act r;
        r.ax = iround(a.x);
        r.ay = iround(a.y);
        const i64 ddx = o.bx - o.pl[0].x, ddy = o.by - o.pl[0].y;
        if (o.pl[0].cd == 0 && ddx * ddx + ddy * ddy <= ph.cfg.kick_reach * ph.cfg.kick_reach) {
            const double dx = ph.W - bx, dy = ph.H / 2 - by;
            double d = std::hypot(dx, dy);
            if (d == 0) d = 1;
            r.kx = iround(dx * double(ph.cfg.kick_max) / d);
            r.ky = iround(dy * double(ph.cfg.kick_max) / d);
        }
        return r;
    }

private:
    Phys ph;
};

// ------------------------------------------------------------------ planner

class PlannerBot : public Bot {
public:
    PlannerBot(const soccer::Config& c, const Options& op) : ph(c), cfg(c), opt(op) {
        for (int i = 0; i < opt.ndir; ++i) {
            const double ang = 2 * PI * i / opt.ndir;
            for (int pw : opt.powers) cands.push_back({iround(pw * std::cos(ang)), iround(pw * std::sin(ang))});
        }
    }

    Act act(const soccer::Obs& o) override {
        Act ko;
        if (opt.ko && kickoff_play(o, ko)) return ko;
        const PV me = pv(o.pl[0]);
        const double bx = double(o.bx), by = double(o.by);
        if (opt.msg_on && cfg.msg_max > 0 && o.mate_msg > 0 && o.mate_msg <= cfg.msg_max &&
            std::hypot(double(o.bvx), double(o.bvy)) > 100.0) {
            hint_zone_ = int(o.mate_msg);
            hint_t_ = o.t;
        }
        ball_traj(cfg, o.bx, o.by, o.bvx, o.bvy, opt.horizon, traj, goal_, gstep_);
        own_threat = goal_ == -1 ? gstep_ : -1;
        int taus[4];
        for (int i = 0; i < 4; ++i) taus[i] = ph.tau(pv(o.pl[i]), traj, opt.horizon);
        const bool go = chaser(o, taus);
        Act r;
        const i64 ddx = o.bx - o.pl[0].x, ddy = o.by - o.pl[0].y;
        if (o.pl[0].cd == 0 && ddx * ddx + ddy * ddy <= cfg.kick_reach * cfg.kick_reach) {
            choose_kick(o, r.kx, r.ky);
            if (opt.msg_on && cfg.msg_max > 0 && (r.kx != 0 || r.ky != 0)) r.msg = kick_zone_msg(o, r.kx, r.ky);
        }
        const int L = int(traj.size());
        if (go && opt.goalside && std::min(taus[2], taus[3]) + 3 < taus[0]) {
            const int k = std::min(taus[2], taus[3]);
            const V2 q = traj[size_t(std::min(k, L - 1))];
            const double gx = 0, gy = ph.H / 2;
            const double dx = q.x - gx, dy = q.y - gy;
            double d = std::hypot(dx, dy);
            if (d == 0) d = 1;
            if (std::hypot(me.x - gx, me.y - gy) > d - 300) {
                const double rr = std::max(600.0, d - 1200);
                const V2 a = ph.arrive(me, gx + dx * rr / d, gy + dy * rr / d, 0.3);
                r.ax = iround(a.x);
                r.ay = iround(a.y);
                return r;
            }
        }
        V2 a;
        const int t_opp0 = std::min(taus[2], taus[3]);
        const bool opp_ctrl = t_opp0 < std::min(taus[0], taus[1]);
        const bool spread = std::hypot(double(o.pl[2].x) - double(o.pl[3].x), double(o.pl[2].y) - double(o.pl[3].y)) > (opt.lane_cover >= 3 ? 0.0 : 850.0);
        if (opt.lane_cover >= 2 && spread && go && opp_ctrl && taus[0] > t_opp0 + 8 && bx < ph.W * 0.62) {
            // 抢不到球：不空追，改去堵对手的传球线（直传 / 墙反射）
            V2 pts[3];
            const int n = pass_lane_points(o, pts, 3);
            if (n > 0) {
                a = ph.arrive(me, pts[0].x, pts[0].y, 0.3);
                r.ax = iround(a.x);
                r.ay = iround(a.y);
                return r;
            }
        }
        // 注：opp_ctrl 已保证 t_opp0 < taus[0]，旧条件写成 taus[0] <= t_opp0 恒假，分支进不去
        if (go && opt.chase_bs > 0 && opp_ctrl && taus[0] > t_opp0 && bx < ph.W * 0.55) {
            // 从球门侧贴身：先绕到球靠我方球门的一侧，近了再扑
            const int t = std::max(1, std::min(taus[0], L - 1));
            const V2 q = traj[size_t(t)];
            double ux = -q.x, uy = ph.H / 2 - q.y;
            const double du = std::hypot(ux, uy);
            if (du > 1) { ux /= du; uy /= du; }
            if (std::hypot(me.x - q.x, me.y - q.y) < ph.reach * 2.5)
                a = ph.steer_to(me, q.x, q.y, t);
            else
                a = ph.arrive(me, q.x + ux * ph.reach, q.y + uy * ph.reach, 0.5);
            r.ax = iround(a.x);
            r.ay = iround(a.y);
            return r;
        }
        if (go) {
            const int t = taus[0];
            if (t >= opt.horizon) {
                a = lim(bx - me.x, by - me.y, ph.A);
                a = lim(a.x * 1000, a.y * 1000, ph.A);
            } else if (t <= 1) {
                const V2 q = traj[size_t(std::min(1, L - 1))];
                a = ph.steer_to(me, q.x, q.y, 1);
            } else {
                const V2 q = traj[size_t(std::min(t, L - 1))];
                a = ph.steer_to(me, q.x, q.y, t);
            }
        } else {
            const bool ours = std::min(taus[0], taus[1]) < std::min(taus[2], taus[3]);
            a = support(o, taus, ours);
        }
        r.ax = iround(a.x);
        r.ay = iround(a.y);
        return r;
    }

private:
    Phys ph;
    soccer::Config cfg;
    int hint_zone_ = 0;
    long long hint_t_ = -1;
    Options opt;
    std::vector<std::pair<long long, long long>> cands;
    std::vector<V2> traj;
    int goal_ = 0, gstep_ = -1, own_threat = -1;
    bool has_last = false;
    int last_us = 0, last_opp = 0;

    bool chaser(const soccer::Obs& o, const int* taus) const {
        const int idx = o.idx;
        if (opt.fixed_roles) {
            if (idx == 0) return true;
            const V2 q = traj[size_t(std::min(taus[0], int(traj.size()) - 1))];
            return q.x < ph.W / 3 && taus[0] + 3 < taus[1];
        }
        return taus[0] < taus[1] || (taus[0] == taus[1] && idx < 1 - idx);
    }

    V2 support(const soccer::Obs& o, const int* taus, bool ours) const {
        const PV me = pv(o.pl[0]);
        const double bx = double(o.bx), by = double(o.by);
        const double W = ph.W, H = ph.H;
        const int L = int(traj.size());
        // 队友报过来的落点：只在"球还在跑、我方先到、落点在进攻半场"时采纳
        if (opt.msg_on && ours && hint_zone_ > 0 && hint_t_ >= 0 && o.t - hint_t_ <= 40) {
            const V2 zp = zone_point(hint_zone_, W, H);
            if (zp.x > W * 0.5) {
                double tx = zp.x, ty = zp.y;
                const double d = std::hypot(tx - me.x, ty - me.y);
                if (d > 1600.0) {  // 远就沿路线跟进到 1200 以内，别贴着球
                    tx -= (tx - me.x) / d * 1200.0;
                    ty -= (ty - me.y) / d * 1200.0;
                }
                tx = std::max(600.0, std::min(W - 600.0, tx));
                ty = std::max(600.0, std::min(H - 600.0, ty));
                if (std::hypot(tx - me.x, ty - me.y) > 700.0) return ph.arrive(me, tx, ty, 0.35);
            }
        }
        if (own_threat >= 0 && taus[0] <= own_threat) {
            const int t = std::max(1, taus[0]);
            const V2 q = traj[size_t(std::min(t, L - 1))];
            return ph.steer_to(me, q.x, q.y, t);
        }
        if (opt.safe) {
            const int lead = std::min(taus[2], taus[3]) - std::min(taus[0], taus[1]);
            if (!(lead >= 8 && bx > W * 0.6)) ours = false;
        }
        const bool spread_s = std::hypot(double(o.pl[2].x) - double(o.pl[3].x), double(o.pl[2].y) - double(o.pl[3].y)) > (opt.lane_cover >= 3 ? 0.0 : 850.0);
        if (opt.lane_cover >= 1 && spread_s && !ours && bx > ph.W * 0.35 && bx < ph.W * 0.62) {
            // 对手在中场倒脚：守门的人往前顶，站住第二条传球线（反射线兜底）
            V2 pts[3];
            const int n = pass_lane_points(o, pts, 3);
            if (n > 1 && std::hypot(me.x - pts[0].x, me.y - pts[0].y) > 800) {
                const double dg = std::hypot(pts[1].x, pts[1].y - H / 2);
                if (dg < 3200) return ph.arrive(me, pts[1].x, pts[1].y, 0.3);
            }
        }
        if (ours && !opt.fixed_roles && bx > W * 0.55 && opt.push) {
            const double tx = std::min(bx + 1500, W - 1500);
            const double ty = H / 2 + (by < H / 2 ? 1800 : -1800);
            return ph.arrive(me, tx, ty);
        }
        const int k = std::min(std::min(taus[2], taus[3]) + opt.keeper_lead, L - 1);
        const V2 q = traj[size_t(std::max(0, std::min(k, L - 1)))];
        const double gx = 0, gy = H / 2;
        const double dx = q.x - gx, dy = q.y - gy;
        double d = std::hypot(dx, dy);
        if (d == 0) d = 1;
        const double r = std::min(opt.keep, d * 0.5);
        return ph.arrive(me, gx + dx * r / d, gy + dy * r / d, 0.25);
    }

    // 对手传球线的拦截点：直线传球中点 + 四面墙反射传球的第一段中点，按"离球近（截得早）"排序
    int pass_lane_points(const soccer::Obs& o, V2* out, int maxn) const {
        const double W = ph.W, H = ph.H;
        const double bx = double(o.bx), by = double(o.by);
        const V2 p2{double(o.pl[2].x), double(o.pl[2].y)};
        const V2 p3{double(o.pl[3].x), double(o.pl[3].y)};
        const double d2 = std::hypot(bx - p2.x, by - p2.y), d3 = std::hypot(bx - p3.x, by - p3.y);
        const V2 A = d2 <= d3 ? p2 : p3;  // 更可能持球的那个对手
        const V2 B = d2 <= d3 ? p3 : p2;
        V2 cand[8];
        int n = 0;
        cand[n++] = V2{A.x + (B.x - A.x) * 0.5, A.y + (B.y - A.y) * 0.5};
        const double mir[4][2] = {{B.x, -B.y}, {B.x, 2 * H - B.y}, {-B.x, B.y}, {2 * W - B.x, B.y}};
        const double wall[4] = {0.0, H, 0.0, W};
        for (int i = 0; i < 4 && n < 8; ++i) {
            const double dx = mir[i][0] - A.x, dy = mir[i][1] - A.y;
            double s = -1;
            if (i < 2) {
                if (std::fabs(dy) > 1e-9) s = (wall[i] - A.y) / dy;
            } else {
                if (std::fabs(dx) > 1e-9) s = (wall[i] - A.x) / dx;
            }
            if (s <= 0 || s > 3) continue;
            const V2 hit{A.x + dx * s, A.y + dy * s};
            if (hit.x < -50 || hit.x > W + 50 || hit.y < -50 || hit.y > H + 50) continue;
            const V2 mid{A.x + dx * s * 0.5, A.y + dy * s * 0.5};
            if (mid.x < 0 || mid.x > W || mid.y < 0 || mid.y > H) continue;
            cand[n++] = mid;
        }
        int m = 0;
        for (int i = 0; i < n && m < maxn; ++i) {
            if (std::hypot(cand[i].x, cand[i].y - H / 2) < 500) continue;  // 太靠门前，交给守门
            if (cand[i].x < 250) continue;
            out[m++] = cand[i];
        }
        for (int i = 0; i < m; ++i) {
            for (int j = i + 1; j < m; ++j) {
                const double di = std::hypot(out[i].x - bx, out[i].y - by);
                const double dj = std::hypot(out[j].x - bx, out[j].y - by);
                if (dj < di) {
                    const V2 tmp = out[i];
                    out[i] = out[j];
                    out[j] = tmp;
                }
            }
        }
        return m;
    }

    // 这脚踢完，球最早被谁拿到、落在哪 —— 编成 8 位消息发给队友
    int kick_zone_msg(const soccer::Obs& o, long long kx, long long ky) {
        static thread_local std::vector<V2> t2;
        int gl = 0, gs = -1;
        ball_traj(cfg, o.bx, o.by, kx, ky, 60, t2, gl, gs);
        const int lim2 = gl ? gs + 1 : 60;
        const int t1 = ph.tau(pv(o.pl[0]), t2, lim2, int(cfg.kick_cooldown));
        const int t2m = ph.tau(pv(o.pl[1]), t2, lim2);
        const int tt = std::min(t1, t2m);
        if (tt >= lim2) return 0;
        const V2 q = t2[size_t(std::min(tt, int(t2.size()) - 1))];
        return zone_code(q.x, q.y, ph.W, ph.H);
    }

    // 开球：球冻在中心。我方开球时，后卫别在自家门前蹲着，压到第二线接应
    bool kickoff_play(const soccer::Obs& o, Act& r) {
        const double W = ph.W, H = ph.H;
        if (o.bvx != 0 || o.bvy != 0) return false;
        if (std::fabs(double(o.bx) - W * 0.5) > 30.0) return false;
        if (std::fabs(double(o.by) - H * 0.5) > double(cfg.jitter) + 80.0) return false;
        const PV self = pv(o.pl[0]), mate = pv(o.pl[1]);
        const double ds = std::hypot(double(o.bx) - self.x, double(o.by) - self.y);
        const double dm = std::hypot(double(o.bx) - mate.x, double(o.by) - mate.y);
        const bool we_kick = (o.idx == 0 ? ds : dm) <= double(cfg.kick_reach) + 150.0;
        if (!we_kick || o.idx == 0) return false;  // 对手开球 / 自己是开球人（交给 planner）
        const double oppy = (double(o.pl[2].y) + double(o.pl[3].y)) * 0.5;
        const double side = oppy < H * 0.5 ? 1.0 : -1.0;
        double tx = W * 0.60, off = 1200.0;
        if (opt.ko == 2) tx = W * 0.54, off = 800.0;
        else if (opt.ko == 3) tx = W * 0.68, off = 1400.0;
        const V2 a = ph.arrive(self, tx, H * 0.5 + side * off, 0.35);
        r.ax = iround(a.x);
        r.ay = iround(a.y);
        return true;
    }

    double evaluate(const soccer::Obs& o, const std::vector<V2>& tr, int goal, int gstep, int kicker_cd) {
        const int T = opt.horizon;
        const int lim_t = goal ? gstep + 1 : T;
        const int t_me = ph.tau(pv(o.pl[0]), tr, lim_t, std::max(1, kicker_cd));
        const int t_mate = ph.tau(pv(o.pl[1]), tr, lim_t);
        const int t_opp = std::min(ph.tau(pv(o.pl[2]), tr, lim_t), ph.tau(pv(o.pl[3]), tr, lim_t));
        const int t_us = std::min(t_me, t_mate);
        const int L = int(tr.size());
        has_last = false;
        if (goal == 1) {
            if (t_opp >= gstep) return 100000.0 - gstep * 10;
            const double p = 1 / (1 + std::exp(-(t_opp - gstep + opt.bias) / 1.5));
            const V2 q = tr[size_t(std::min(t_opp, L - 1))];
            return p * (100000.0 - gstep * 10) + (1 - p) * (-20000 + q.x);
        }
        if (goal == -1 && t_us >= gstep) return -100000;
        has_last = true;
        last_us = t_us;
        last_opp = t_opp;
        if (t_us < t_opp) {
            const V2 q = tr[size_t(std::min(t_us, L - 1))];
            return 20000 + q.x + std::min(t_opp - t_us, 25) * 120.0 - t_us * 5.0;
        }
        const V2 q = tr[size_t(std::min(t_opp, L - 1))];
        return -20000 + q.x - std::min(t_us - t_opp, 25) * 60.0;
    }

    bool second_touch(const soccer::Obs& o, const std::vector<V2>& tr, int t_us, double& best) {
        const double W = ph.W, H = ph.H;
        const V2 q = tr[size_t(std::min(t_us, int(tr.size()) - 1))];
        const double K = double(cfg.kick_max);
        bool any = false;
        static thread_local std::vector<soccer::BallPt> out;
        static thread_local std::vector<V2> full;
        const double fr[5] = {0.15, 0.35, 0.5, 0.65, 0.85};
        for (double frac : fr) {
            const double ty = ph.gy0 + (ph.gy1 - ph.gy0) * frac;
            const double aims[3] = {ty, -ty, 2 * H - ty};
            for (double aim_y : aims) {
                const double dx = W + 200 - q.x, dy = aim_y - q.y;
                double d = std::hypot(dx, dy);
                if (d == 0) d = 1;
                const long long kx = iround(dx * K / d), ky = iround(dy * K / d);
                const int goal = soccer::predict_ball(cfg, iround(q.x), iround(q.y), kx, ky, 60, out);
                if (goal != 1) continue;
                full.assign(tr.begin(), tr.begin() + std::min(size_t(t_us + 1), tr.size()));
                for (auto& x : out) full.push_back({double(x.x), double(x.y)});
                const int gt = int(full.size()) - 1;
                const int t_opp = std::min(ph.tau(pv(o.pl[2]), full, gt + 1), ph.tau(pv(o.pl[3]), full, gt + 1));
                const double pg = t_opp >= gt ? 1.0 : 1 / (1 + std::exp(-(t_opp - gt + opt.bias) / 1.5));
                const V2 qq = full[size_t(std::min(t_opp, gt))];
                const double v = pg * (100000.0 - gt * 10 - 3000) + (1 - pg) * (-20000 + qq.x);
                if (!any || v > best) best = v;
                any = true;
            }
        }
        return any;
    }

    void choose_kick(const soccer::Obs& o, long long& okx, long long& oky) {
        struct Cand { double v; long long kx, ky; std::vector<V2> tr; int t_us; };
        std::vector<Cand> pool;
        double bv = 0;
        long long bkx = 0, bky = 0;
        bool have = false;
        std::vector<V2> tr;
        int goal = 0, g = -1;
        for (auto& c : cands) {
            ball_traj(cfg, o.bx, o.by, c.first, c.second, opt.horizon, tr, goal, g);
            const double v = evaluate(o, tr, goal, g, int(cfg.kick_cooldown));
            if (opt.depth2 && has_last && last_us < last_opp) pool.push_back({v, c.first, c.second, tr, last_us});
            if (!have || v > bv) bv = v, bkx = c.first, bky = c.second, have = true;
        }
        // 两阶段细搜：粗搜最优解附近做角度/力度微调
        if (have) {
            const double a0 = std::atan2((double)bky, (double)bkx);
            const double m0 = std::max(1.0, std::hypot((double)bkx, (double)bky));
            static const double DA[8] = {-0.140, -0.070, -0.035, -0.012, 0.012, 0.035, 0.070, 0.140};
            static const double DM[5] = {-0.12, -0.05, 0.0, 0.05, 0.12};
            for (int pass = 0; pass < 2; ++pass) {
                const double sc = pass == 0 ? 1.0 : 0.3;
                for (double da : DA) {
                    for (double dm : DM) {
                        const double ang = a0 + da * sc;
                        const double mg = std::min(double(cfg.kick_max), std::max(1.0, m0 * (1.0 + dm * sc)));
                        const long long kx = iround(std::cos(ang) * mg);
                        const long long ky = iround(std::sin(ang) * mg);
                        ball_traj(cfg, o.bx, o.by, kx, ky, opt.horizon, tr, goal, g);
                        const double v = evaluate(o, tr, goal, g, int(cfg.kick_cooldown));
                        if (opt.depth2 && has_last && last_us < last_opp) pool.push_back({v, kx, ky, tr, last_us});
                        if (v > bv) bv = v, bkx = kx, bky = ky, have = true;
                    }
                }
            }
        }
        // 撞墙反射射门 / 绕人：瞄准镜像球门点（上墙 y=H / 下墙 y=0），交给同一套前向模拟打分
        if (opt.wall_shot) {
            static const double FR[3] = {0.2, 0.5, 0.8};
            const double W = ph.W, H = ph.H;
            const double K = double(cfg.kick_max);
            for (int w = 0; w < 2; ++w) {
                for (double frac : FR) {
                    const double ty = ph.gy0 + (ph.gy1 - ph.gy0) * frac;
                    const double ay = w == 0 ? -ty : 2 * H - ty;
                    for (double sc : {1.0, 0.85, 0.7}) {
                        const double dx = W + 200 - double(o.bx), dy = ay - double(o.by);
                        double d = std::hypot(dx, dy);
                        if (d == 0) d = 1;
                        const double m = K * sc;
                        const long long kx = iround(dx * m / d), ky = iround(dy * m / d);
                        ball_traj(cfg, o.bx, o.by, kx, ky, opt.horizon, tr, goal, g);
                        const double v = evaluate(o, tr, goal, g, int(cfg.kick_cooldown));
                        if (opt.depth2 && has_last && last_us < last_opp) pool.push_back({v, kx, ky, tr, last_us});
                        if (v > bv) bv = v, bkx = kx, bky = ky, have = true;
                    }
                }
            }
        }
        if (opt.depth2 && bv < 95000) {
            std::stable_sort(pool.begin(), pool.end(), [](const Cand& a, const Cand& b) { return a.v > b.v; });
            for (size_t i = 0; i < pool.size() && int(i) < opt.depth2; ++i) {
                double v2 = 0;
                if (second_touch(o, pool[i].tr, pool[i].t_us, v2) && v2 > bv) bv = v2, bkx = pool[i].kx, bky = pool[i].ky;
            }
        }
        bool opp_reach = false;
        for (int k = 2; k < 4; ++k) {
            const i64 dx = o.bx - o.pl[k].x, dy = o.by - o.pl[k].y;
            if (dx * dx + dy * dy <= cfg.kick_reach * cfg.kick_reach) opp_reach = true;
        }
        if (!opp_reach) {
            ball_traj(cfg, o.bx, o.by, o.bvx, o.bvy, opt.horizon, tr, goal, g);
            const double v = evaluate(o, tr, goal, g, 0) - 50;
            if (v > bv) {
                okx = oky = 0;
                return;
            }
        }
        okx = bkx;
        oky = bky;
    }
};

// ------------------------------------------------------------------ 工厂

// 名字：roles、plan8、plan16、plan32、pro（plan32 + 第二脚，depth2=6）、ace（pro + 稳妥站位 + 回防）；
// 后缀 _bX 射门胆量，_fx 固定分工，_kN 守门距离，_hN 预测步数，_dN 第二脚候选数，_nN 方向数
inline Bot* make_bot(const std::string& name, const soccer::Config& cfg) {
    std::vector<std::string> parts;
    size_t s = 0;
    for (;;) {
        const size_t e = name.find('_', s);
        parts.push_back(name.substr(s, e == std::string::npos ? std::string::npos : e - s));
        if (e == std::string::npos) break;
        s = e + 1;
    }
    const std::string base = parts[0];
    if (base == "roles") return new RolesBot(cfg);
    Options op;
    auto P = [&](double f) { return int(iround(double(cfg.kick_max) * f)); };
    if (base.rfind("pro", 0) == 0 || base.rfind("ace", 0) == 0) {
        op.ndir = 32;
        op.powers = {P(0.375), P(0.7), P(1)};
        op.depth2 = base.size() > 3 ? std::atoi(base.c_str() + 3) : 6;
        if (base.rfind("ace", 0) == 0) op.safe = op.goalside = true;
    } else if (base.rfind("plan", 0) == 0) {
        op.ndir = std::atoi(base.c_str() + 4);
        if (op.ndir == 4) op.powers = {P(1)};
        else if (op.ndir == 8) op.powers = {P(0.6), P(1)};
        else if (op.ndir == 16) op.powers = {P(0.5), P(1)};
        else if (op.ndir == 32) op.powers = {P(0.375), P(0.7), P(1)};
        else op.powers = {P(0.3), P(0.5), P(0.7), P(0.85), P(1)};
    } else {
        return nullptr;
    }
    for (size_t i = 1; i < parts.size(); ++i) {
        const std::string& p = parts[i];
        if (p == "fx") op.fixed_roles = true;
        else if (p == "safe") op.safe = true;
        else if (p == "gs") op.goalside = true;
        else if (p == "nopush") op.push = false;
        else if (p.size() > 1 && p[0] == 'b') op.bias = std::atof(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'k') op.keep = std::atof(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'h') op.horizon = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'd') op.depth2 = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'n') op.ndir = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'l') op.lane_cover = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'w') op.wall_shot = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'c') op.chase_bs = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'e') op.keeper_lead = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 's') op.ko = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'm') op.msg_on = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'p') {  // 力度档：p3 = 3 档均匀
            const int n = std::atoi(p.c_str() + 1);
            op.powers.clear();
            for (int k = 1; k <= n; ++k) op.powers.push_back(P(double(k) / n));
        }
    }
    return new PlannerBot(cfg, op);
}

}  // namespace sbot

// bot_main.cpp —— 把 bots.hpp 里的一个 bot 包成按协议读写的独立程序。编译时用 -DBOT_NAME="\"pro_b0\"" 指定。

#include <cstdio>
#include <iostream>
#include <memory>
#include <string>

#ifndef BOT_NAME
#define BOT_NAME "ace16_l2w1_c1_s1_m1"
#endif

int main() {
    std::ios::sync_with_stdio(false);
    std::string magic;
    long long ver;
    if (!(std::cin >> magic >> ver)) return 0;
    soccer::Config c;
    long long msg_max, idx, step_ms, first_ms;
    std::cin >> c.w >> c.h >> c.goal >> c.chamfer >> c.rp >> c.rb >> c.acc_max >> c.pf_n >> c.pf_d >> c.bf_n >> c.bf_d >>
        c.kick_max >> c.kick_reach >> c.kick_cooldown >> c.e_wall_n >> c.e_wall_d >> c.e_ball_n >> c.e_ball_d >> c.e_pp_n >>
        c.e_pp_d >> c.steps >> c.stall >> msg_max >> idx >> step_ms >> first_ms;
    c.msg_max = msg_max;
    std::unique_ptr<sbot::Bot> bot(sbot::make_bot(BOT_NAME, c));
    if (!bot) return 1;
    soccer::Obs o;
    o.idx = int(idx);
    char buf[64];
    while (std::cin >> o.t >> o.left >> o.my_score >> o.opp_score >> o.mate_msg >> o.bx >> o.by >> o.bvx >> o.bvy) {
        for (auto& p : o.pl) std::cin >> p.x >> p.y >> p.vx >> p.vy >> p.cd;
        const sbot::Act a = bot->act(o);
        std::snprintf(buf, sizeof buf, "%lld %lld %lld %lld %lld\n", a.ax, a.ay, a.kx, a.ky, a.msg);
        std::fputs(buf, stdout);
        std::fflush(stdout);
    }
    return 0;
}
