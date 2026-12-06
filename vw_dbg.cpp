// 瀹樻柟瓒崇悆闄粌锛歜aseline锛圔OT_NAME=plan16锛?
// 鏉ユ簮锛歮eow-ai-arena/soccer/sparring/锛圡IT License锛?
// 鐢?build_soccer_seed.py 鍚堝苟 bots.hpp + bot_main.cpp 涓哄崟鏂囦欢浠ヤ究鍦ㄧ嚎娌欑缂栬瘧銆?

#define BOT_NAME "ace16_l2w1_k600_a850_A11_b1_S9000_d0_W3"
// bots.hpp 鈥斺€?鍩哄噯 / 闄粌 bot锛堝師鍨?bots.py 鐨?C++ 绉绘锛屽喅绛栫敤娴偣锛岀墿鐞嗛娴嬬敤 soccer.hpp锛夈€?
//
//   Roles    鍒嗗伐锛氱鐞冭繎鐨勫啿鐞冨ぇ鑴氬皠闂紝鍙︿竴浜哄畧闂ㄥ墠锛堝師鍨?roles锛?
//   Planner  瑙勫垝锛氬寰楃潃鐞冩椂鏋氫妇 ndir 涓柟鍚?脳 鑻ュ共鍔涘害锛屽墠鍚戞ā鎷熺悆锛屾寜"璋佸厛鎴埌銆佸湪鍝埅鍒般€佽兘鍚︾洿鎺ヨ繘"鎵撳垎锛?
//            depth2 > 0 鏃跺鍓?depth2 涓?鑷繁浜哄厛鎷垮埌"鐨勮涪娉曞啀妯℃嫙涓€鑴氬皠闂紙鍘熷瀷 planN / pro / ace锛夈€?
//            娌＄悆鏃讹細涓や汉鐢ㄥ悓涓€涓‘瀹氭€у嚱鏁板喅瀹氳皝鍘绘姠锛堟埅鐞冩椂闂村皬鑰咃紝骞虫墜闃熷唴 0 鍙凤級锛屽彟涓€浜哄畧闂?/ 鎺ュ簲銆?
// 鍏ㄩ儴纭畾鎬э細鍚屾牱鐨勮緭鍏ュ緱鍒板悓鏍风殑杈撳嚭锛屼笉鐪嬫椂闂淬€?

#include "soccer.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace sbot {

using soccer::i64;
constexpr double PI = 3.14159265358979323846;

inline long long iround(double v) { return (long long)std::nearbyint(v); }  // 涓?Python round 涓€鏍凤細鍥涜垗鍏叆浜旀垚鍙?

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
    // 鐞冨憳 p 鏈€鏃╃鍑犳鑳借涪鍒版部 traj 璧扮殑鐞冿紙traj[0] 鏄綋鍓嶄綅缃級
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

// 鐞冭建杩癸細traj[0] = 褰撳墠浣嶇疆锛宼raj[k] = k 姝ュ悗銆俫oal = +1 / -1 / 0锛実step = 杩涚悆閭ｄ竴姝ワ紙traj 鐨勬渶鍚庝竴椤癸級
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
    double sc = 1.5;
    bool safe = false, goalside = false, push = true;
    double push_cap = 1.0;   // 前压目标 x 上限（占场宽比例），1=不限
    int home_half = 0;       // >0=球在我半场且不是我们先到时，门将立即回位（值=门将 x 上限千分比）
    int owt = 0;             // 1=球要进门时门将去门线交点挡（而不是追球）
    int mirror_x = 0;        // >0=对方控球且球在我半场时门将贴身门线横移（值为门将 x 坐标）
    bool fixed_roles = false;  // 鍥哄畾鍒嗗伐锛氶槦鍐?0 鍙蜂富鏀伙紝1 鍙峰畧闂?
    double keep = 900;
    double keep_far = -1;   // 球在中前场时用的守门半径（-1=不启用自适应）
    double keep_far_x = 0.45;  // keep_far 生效的球 x 阈值（占场宽比例）
    int guard_first = 0;    // 1=追不上高速来球时改为拦截球-门连线
    int horizon = 24;   // 24 步；90 已实测更差（h20/h28/h32 均掉分）
    int lane_cover = 2;  // 0=鍏?1=鍙湁瀹堥棬浜哄皝绾?2=杩界悆浜轰篃閫€瀹堝皝绾?
    int wall_shot = 1;   // 0=关 1=开（撞墙反弹射门）
    int aim = 11;         // 直瞄门口的候选点数（0=关），沿门口均匀取点
    int kpost = 0;       // 守门人偏近柱的权重%（0=只站门-球连线，100=全占近柱线）
    int chase_bs = 0;    // 杩界悆浜轰粠鐞冮棬渚ц创韬細0=鍏?1=寮€
    int keeper_lead = 0; // 守门人按球的未来轨迹站位（步数）
    int guard = 1;       // 1=球飞向门时站到球穿过门线的交点
    double guard_x = 320; // 门线拦截用的 x
    int retreat = 1;     // 1=追不上高速球时退回球-门连线，不朝球猛冲
    double tb = 1.0;     // 进球评估里对「对手能封堵」的可信度（1=全信，0=无视）
    double press = 0;    // 前压上抢半径（0=关）
    double threat = 0;   // 瀵规墜寰楃悆鍚庣殑灏勯棬濞佽儊鏉冮噸锛?=鍏筹級
    int og = -1;         // own-goal filter margin in y (>=0 on): reject kicks aimed at our own mouth
    double space = 0;    // lure/open-side bonus weight: reward taking the ball away from opponent cluster
    int win = 0;         // 抢球路线：0=旧(追球) 1=拦截点优先 2=拦截点+封线
    int win_slack = 0;   // 允许对手比我晚多少步到该点才算我先到
    double blk_d = 700;  // 封线时离球的站位距离
    double blk_ang = 0;  // 封线侧移角度（度，>0 朝 y 小的一侧）
};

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
        std::fprintf(stderr, "DBG win=%d ws=%d bd=%.0f ba=%.0f\n", opt.win, opt.win_slack, opt.blk_d, opt.blk_ang);
        bf_f_ = double(c.bf_n) / double(c.bf_d > 0 ? c.bf_d : 1);
        bf_v0_ = std::max(1.0, double(c.kick_max));
        for (int i = 0; i < opt.ndir; ++i) {
            const double ang = 2 * PI * i / opt.ndir;
            for (int pw : opt.powers) cands.push_back({iround(pw * std::cos(ang)), iround(pw * std::sin(ang))});
        }
    }

    Act act(const soccer::Obs& o) override {
        const PV me = pv(o.pl[0]);
        const double bx = double(o.bx), by = double(o.by);
        ball_traj(cfg, o.bx, o.by, o.bvx, o.bvy, opt.horizon, traj, goal_, gstep_);
        own_threat = goal_ == -1 ? gstep_ : -1;
        int taus[4];
        for (int i = 0; i < 4; ++i) taus[i] = ph.tau(pv(o.pl[i]), traj, opt.horizon);
        const bool go = chaser(o, taus);
        Act r;
        const i64 ddx = o.bx - o.pl[0].x, ddy = o.by - o.pl[0].y;
        if (o.pl[0].cd == 0 && ddx * ddx + ddy * ddy <= cfg.kick_reach * cfg.kick_reach) choose_kick(o, r.kx, r.ky);
        const int L = int(traj.size());
        if (go && opt.goalside && opt.win == 0 && std::min(taus[2], taus[3]) + 3 < taus[0]) {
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
        if (go && opt.press > 0 && opp_ctrl && bx > ph.W * 0.45
            && std::hypot(double(o.bx) - me.x, double(o.by) - me.y) < opt.press) {
            const int t = std::max(1, std::min(taus[0], L - 1));
            const V2 q = traj[size_t(t)];
            a = ph.steer_to(me, q.x, q.y, t);
            r.ax = iround(a.x);
            r.ay = iround(a.y);
            return r;
        }
        if (opt.win > 0 && go && opp_ctrl) {
            // 对手先到球：别追在球后面，去找球必经的那个点
            const int near_opp = ph.tau(pv(o.pl[2]), traj, opt.horizon) <= ph.tau(pv(o.pl[3]), traj, opt.horizon) ? 2 : 3;
            const PV op = pv(o.pl[near_opp]);
            int bt = -1;
            V2 bq{0, 0};
            if (opt.win >= 3) {
                // 先猜他这一脚往哪踢（射门/传球/带球），在落点上截
                const int k0 = std::min(std::max(1, t_opp0), L - 1);
                const V2 b0 = traj[size_t(k0)];
                const double K = double(cfg.kick_max);
                const double Ho = ph.H;
                double tx[4], ty[4], pw[4];
                tx[0] = 0; ty[0] = Ho / 2;                 pw[0] = 0.95;  // 射中路
                tx[1] = 0; ty[1] = (by < Ho / 2) ? ph.gy0 : ph.gy1; pw[1] = 0.85;  // 射近柱
                const int oidx = near_opp == 2 ? 3 : 2;
                tx[2] = double(o.pl[oidx].x) + double(o.pl[oidx].vx) * 8;
                ty[2] = double(o.pl[oidx].y) + double(o.pl[oidx].vy) * 8;
                pw[2] = 0.8;                                // 传给队友
                double ax_ = -b0.x, ay_ = ph.H / 2 - b0.y;  // 带球：往我方门推
                const double ad = std::max(1.0, std::hypot(ax_, ay_));
                tx[3] = b0.x + ax_ / ad * 1000; ty[3] = b0.y + ay_ / ad * 1000; pw[3] = 0.45;
                for (int h = 0; h < 4; ++h) {
                    if (h < 2 && bx > ph.W * 0.75) continue;  // 离门太远，不猜射门
                    double dx = tx[h] - b0.x, dy = ty[h] - b0.y;
                    const double dd = std::max(1.0, std::hypot(dx, dy));
                    const long long kx = iround(dx * K * pw[h] / dd), ky = iround(dy * K * pw[h] / dd);
                    static thread_local std::vector<V2> tr2;
                    int g2 = 0, gs2 = -1;
                    ball_traj(cfg, iround(b0.x), iround(b0.y), kx, ky, opt.horizon, tr2, g2, gs2);
                    V2 q2;
                    const int t2 = intercept_on(me, op, tr2, k0, opt.horizon, q2);
                    if (t2 > 0 && (bt < 0 || t2 < bt)) { bt = t2; bq = q2; }
                }
            }
            if (bt < 0) {
                const int cp = cut_point(me, op, opt.horizon);
                if (cp > 0) { bt = cp; bq = traj[size_t(cp)]; }
            }
            if (bt > 0) {
                a = ph.steer_to(me, bq.x, bq.y, bt);
                r.ax = iround(a.x);
                r.ay = iround(a.y);
                return r;
            }
            if (opt.win >= 2) {
                // 抢不到点：堵住球到我们球门的这条线，站到球门侧
                double ux = -bx, uy = ph.H / 2 - by;
                const double du = std::max(1.0, std::hypot(ux, uy));
                ux /= du; uy /= du;
                const double ang = opt.blk_ang * 3.14159265358979 / 180.0;
                const double s = (opt.blk_ang >= 0 ? 1.0 : -1.0);
                const double cx = std::cos(ang * s), sx = std::sin(ang * s);
                const double vx2 = ux * cx - uy * sx, vy2 = ux * sx + uy * cx;
                const double dd = std::min(opt.blk_d, std::hypot(bx - me.x, by - me.y));
                a = ph.arrive(me, bx + vx2 * dd, by + vy2 * dd, 0.45);
                r.ax = iround(a.x);
                r.ay = iround(a.y);
                return r;
            }
        }
        if (opt.lane_cover >= 2 && spread && go && opp_ctrl && taus[0] > t_opp0 + 8 && bx < ph.W * 0.62) {
            // 鎶笉鍒扮悆锛氫笉绌鸿拷锛屾敼鍘诲牭瀵规墜鐨勪紶鐞冪嚎锛堢洿浼?/ 澧欏弽灏勶級
            V2 pts[3];
            const int n = pass_lane_points(o, pts, 3);
            if (n > 0) {
                a = ph.arrive(me, pts[0].x, pts[0].y, 0.3);
                r.ax = iround(a.x);
                r.ay = iround(a.y);
                return r;
            }
        }
        // 娉細opp_ctrl 宸蹭繚璇?t_opp0 < taus[0]锛屾棫鏉′欢鍐欐垚 taus[0] <= t_opp0 鎭掑亣锛屽垎鏀繘涓嶅幓
        if (go && opt.chase_bs > 0 && opp_ctrl && taus[0] > t_opp0 && bx < ph.W * 0.55) {
            // 浠庣悆闂ㄤ晶璐磋韩锛氬厛缁曞埌鐞冮潬鎴戞柟鐞冮棬鐨勪竴渚э紝杩戜簡鍐嶆墤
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
                double cy = 0;
                const int ct = (opt.guard > 0 || opt.retreat > 0) ? cross_of(opt.guard_x, cy) : 0;
                if (opt.retreat > 0 && ct > 0) {
                    // 追不上就别朝球当前位死跑：退到球穿过门线的交点
                    cy = std::max(ph.gy0 - 200.0, std::min(ph.gy1 + 200.0, cy));
                    a = ph.arrive(me, opt.guard_x, cy, 0.35);
                } else if (opt.retreat > 0) {
                    // 球不再朝我方门走：回到球-门连线上
                    const V2 q = traj[size_t(L - 1)];
                    const double dx = q.x, dy = q.y - ph.H / 2;
                    const double d = std::max(1.0, std::hypot(dx, dy));
                    const double rr = std::min(opt.keep, d * 0.5);
                    a = ph.arrive(me, dx * rr / d, ph.H / 2 + dy * rr / d, 0.3);
                } else {
                    a = lim(bx - me.x, by - me.y, ph.A);
                    a = lim(a.x * 1000, a.y * 1000, ph.A);
                }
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
    Options opt;
    std::vector<std::pair<long long, long long>> cands;
    std::vector<V2> traj;
    int goal_ = 0, gstep_ = -1, own_threat = -1;
    bool has_last = false;
    int last_us = 0, last_opp = 0;
    double bf_f_ = 0.9, bf_v0_ = 1000.0;

    // 球轨迹是否会穿过 x=cx（我方门线附近）：返回那一步（0=不会），cy 给交点 y
    int cross_of(double cx, double& cy) const {
        const int L = int(traj.size());
        for (int t = 1; t < L; ++t) {
            const double x0 = traj[size_t(t - 1)].x, x1 = traj[size_t(t)].x;
            if (x1 <= cx && x0 > cx) {
                const double u = (x0 - cx) / std::max(1e-9, x0 - x1);
                cy = traj[size_t(t - 1)].y + (traj[size_t(t)].y - traj[size_t(t - 1)].y) * u;
                return t;
            }
        }
        return 0;
    }

    // 从 p 出发，最快第几步能站到 q（含半径 reach 容差）；赶不到返回 maxT
    int fastest(const PV& p, const V2& q, int maxT) const {
        for (int t = std::max(0, p.cd); t < maxT; ++t) {
            const int k = std::min(t, int(ph.S1.size()) - 1);
            const double dx = q.x - p.x - ph.S1[size_t(k)] * p.vx;
            const double dy = q.y - p.y - ph.S1[size_t(k)] * p.vy;
            if (std::hypot(dx, dy) - ph.reach <= ph.A * ph.S2[size_t(k)]) return t;
        }
        return maxT;
    }

    // 抢点：沿球轨迹找最早一个「我赶得上、对手赶不上」的点；找不到返回 -1
    int cut_point(const PV& me, const PV& opp, int maxT) const {
        const int L = int(traj.size());
        for (int t = 1; t < maxT; ++t) {
            const V2& q = traj[size_t(std::min(t, L - 1))];
            if (fastest(me, q, maxT) > t) continue;
            if (fastest(opp, q, maxT) > t + opt.win_slack) return t;
        }
        return -1;
    }

    // 在一条「假设球路」P 上找拦截点：k0=这条球路相对现在的起始步数
    // 返回绝对步数（>=1），拦截点写进 out；抢不到返回 -1
    int intercept_on(const PV& me, const PV& op, const std::vector<V2>& P, int k0, int maxT, V2& out) const {
        const int Pn = int(P.size());
        for (int t = 1; t < maxT; ++t) {
            const int abs_t = k0 + t;
            if (abs_t >= maxT) break;
            const V2& q = P[size_t(std::min(t, Pn - 1))];
            if (fastest(me, q, maxT) > abs_t) continue;
            if (fastest(op, q, maxT) > abs_t + opt.win_slack) { out = q; return abs_t; }
        }
        return -1;
    }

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
        if (own_threat >= 0 && taus[0] <= own_threat) {
            double cy = 0;
            if (opt.owt > 0 && opt.guard > 0 && cross_of(opt.guard_x, cy) > 0) {
                // 球要进门了：别追球，站在球线与门线的交点上挡
                cy = std::max(ph.gy0 - 100.0, std::min(ph.gy1 + 100.0, cy));
                return ph.arrive(me, opt.guard_x, cy, 0.6);
            }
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
            // 瀵规墜鍦ㄤ腑鍦哄€掕剼锛氬畧闂ㄧ殑浜哄線鍓嶉《锛岀珯浣忕浜屾潯浼犵悆绾匡紙鍙嶅皠绾垮厹搴曪級
            V2 pts[3];
            const int n = pass_lane_points(o, pts, 3);
            if (n > 1 && std::hypot(me.x - pts[0].x, me.y - pts[0].y) > 800) {
                const double dg = std::hypot(pts[1].x, pts[1].y - H / 2);
                if (dg < 3200) return ph.arrive(me, pts[1].x, pts[1].y, 0.3);
            }
        }
        if (opt.mirror_x > 0 && !ours && bx < W * 0.55) {
            // 门将只在自己门前横移，y 跟着球（不预测），保证一直在门框内
            const double ty = std::max(ph.gy0 + 150.0, std::min(ph.gy1 - 150.0, by));
            return ph.arrive(me, std::min(double(opt.mirror_x), W * 0.5), ty, 0.4);
        }
        if (opt.home_half > 0 && !ours && bx < W * 0.5) {
            // 球在我半场又不是我们先到：门将立刻回位，别在中场守传球线
            double cy = 0;
            const int ct = cross_of(opt.guard_x, cy);
            const double lim = W * opt.home_half / 1000.0;
            if (ct > 0) {
                cy = std::max(ph.gy0 - 200.0, std::min(ph.gy1 + 200.0, cy));
                return ph.arrive(me, std::min(opt.guard_x, lim), cy, 0.35);
            }
            const V2 q = traj[size_t(std::min(std::max(1, taus[0]), L - 1))];
            const double ddx = q.x, ddy = q.y - H / 2;
            const double dd = std::max(1.0, std::hypot(ddx, ddy));
            const double rr = std::min(opt.keep, dd * 0.5);
            return ph.arrive(me, std::min(ddx * rr / dd, lim), H / 2 + ddy * rr / dd, 0.3);
        }
        if (ours && !opt.fixed_roles && bx > W * 0.55 && opt.push) {
            const double tx = std::min(std::min(bx + 1500, W - 1500), W * opt.push_cap);
            const double ty = H / 2 + (by < H / 2 ? 1800 : -1800);
            return ph.arrive(me, tx, ty);
        }
        if (opt.guard > 0) {
            double cy = 0;
            const int ct = cross_of(opt.guard_x, cy);
            if (ct > 0) {
                // 球正穿过我方门线：站到那个点上，别站在门-球连线的固定半径
                cy = std::max(ph.gy0 - 200.0, std::min(ph.gy1 + 200.0, cy));
                return ph.arrive(me, opt.guard_x, cy, 0.35);
            }
        }
        const int k = std::min(std::min(taus[2], taus[3]) + opt.keeper_lead, L - 1);
        const V2 q = traj[size_t(std::max(0, std::min(k, L - 1)))];
        const double gx = 0, gy = H / 2;
        const double dx = q.x - gx, dy = q.y - gy;
        double d = std::hypot(dx, dy);
        if (d == 0) d = 1;
        const double keepv = (opt.keep_far > 0 && bx > ph.W * opt.keep_far_x) ? opt.keep_far : opt.keep;
        const double r = std::min(keepv, d * 0.5);
        double tx = gx + dx * r / d, ty = gy + dy * r / d;
        if (opt.kpost > 0) {
            // 近柱线：球→离球更近那根门柱，按 x=keep 处取 y；射门多半打近柱
            const double w = std::min(1.0, opt.kpost / 100.0);
            const double post_y = (by < H / 2) ? ph.gy0 : ph.gy1;
            const double u = std::min(0.85, std::max(0.05, keepv / std::max(1.0, std::fabs(bx))));
            const double ny = post_y + (by - post_y) * u;
            ty = (1.0 - w) * ty + w * ny;
        }
        return ph.arrive(me, tx, ty, 0.25);
    }

    // 瀵规墜浼犵悆绾跨殑鎷︽埅鐐癸細鐩寸嚎浼犵悆涓偣 + 鍥涢潰澧欏弽灏勪紶鐞冪殑绗竴娈典腑鐐癸紝鎸?绂荤悆杩戯紙鎴緱鏃╋級"鎺掑簭
    int pass_lane_points(const soccer::Obs& o, V2* out, int maxn) const {
        const double W = ph.W, H = ph.H;
        const double bx = double(o.bx), by = double(o.by);
        const V2 p2{double(o.pl[2].x), double(o.pl[2].y)};
        const V2 p3{double(o.pl[3].x), double(o.pl[3].y)};
        const double d2 = std::hypot(bx - p2.x, by - p2.y), d3 = std::hypot(bx - p3.x, by - p3.y);
        const V2 A = d2 <= d3 ? p2 : p3;  // 鏇村彲鑳芥寔鐞冪殑閭ｄ釜瀵规墜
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
            if (std::hypot(cand[i].x, cand[i].y - H / 2) < 500) continue;  // 澶潬闂ㄥ墠锛屼氦缁欏畧闂?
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

    double ball_time(double s) const {
        // 鐞冮杩?s 璺濈闇€瑕佸嚑姝ワ紙鍒濋€熸寜 kick_max 浼帮級
        if (s <= 0) return 0.0;
        const double x = 1.0 - s * (1.0 - bf_f_) / bf_v0_;
        if (x <= 0.02) return 200.0;
        return std::log(x) / std::log(bf_f_);
    }

    // 瀵规墜鍦?q 寰楃悆鍚庝竴鑴氬皠闂ㄦ墦杩涙垜鏂圭悆闂ㄧ殑姒傜巼锛堟寜瀹堥棬浜哄綋鍓嶇珯浣嶄及绠楋級
    double shot_threat(const soccer::Obs& o, const V2& q) const {
        if (opt.threat <= 0) return 0.0;
        const V2 kp{double(o.pl[1].x), double(o.pl[1].y)};
        const double sp = std::max(1.0, ph.vmax * 0.85);
        double best = 0.0;
        for (int i = 0; i < 5; ++i) {
            const double gy = ph.gy0 + (ph.gy1 - ph.gy0) * (double(i) / 4.0);
            const double dx = -q.x, dy = gy - q.y;
            const double d = std::hypot(dx, dy);
            if (d < 250) continue;
            const double ux = dx / d, uy = dy / d;
            bool blocked = false;
            for (int j = 1; j <= 5 && !blocked; ++j) {
                const double s = d * (0.15 + 0.8 * double(j) / 5.0);
                const double px = q.x + ux * s, py = q.y + uy * s;
                if (std::hypot(kp.x - px, kp.y - py) / sp <= ball_time(s) + 2.0) blocked = true;
            }
            if (blocked) continue;
            const double p = 1.0 / (1.0 + std::exp((d - 2600.0) / 900.0));
            best = std::max(best, p);
        }
        return best;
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
            const double p = 1 / (1 + std::exp(-(opt.tb * (t_opp - gstep) + opt.bias) / opt.sc));
            const V2 q = tr[size_t(std::min(t_opp, L - 1))];
            return p * (100000.0 - gstep * 10) + (1 - p) * (-20000 + q.x);
        }
        if (goal == -1 && t_us >= gstep) return -100000;
        has_last = true;
        last_us = t_us;
        last_opp = t_opp;
        if (t_us < t_opp) {
            const V2 q = tr[size_t(std::min(t_us, L - 1))];
            double bonus = 0;
            if (opt.space > 0) {
                const V2 p2{double(o.pl[2].x), double(o.pl[2].y)};
                const V2 p3{double(o.pl[3].x), double(o.pl[3].y)};
                const double dmin = std::min(std::hypot(q.x - p2.x, q.y - p2.y), std::hypot(q.x - p3.x, q.y - p3.y));
                const double open = std::max(0.0, std::min(1.0, (dmin - 400.0) / 2000.0));
                const double cy = 0.5 * (p2.y + p3.y);
                const double far = std::max(0.0, std::min(1.0, std::fabs(q.y - cy) / (0.5 * ph.H)));
                bonus = opt.space * (0.6 * open + 0.4 * far);
            }
            return 20000 + q.x + std::min(t_opp - t_us, 25) * 120.0 - t_us * 5.0 + bonus;
        }
        const V2 q = tr[size_t(std::min(t_opp, L - 1))];
        return -20000 + q.x - std::min(t_us - t_opp, 25) * 60.0 - shot_threat(o, q) * 20000.0 * opt.threat;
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
                const double pg = t_opp >= gt ? 1.0 : 1 / (1 + std::exp(-(t_opp - gt + opt.bias) / opt.sc));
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
        // own-goal filter: a kick whose straight line crosses our goal line inside the mouth
        // (+/- opt.og in y) is treated as worthless, so we would rather not kick at all.
        auto og_risk = [&](long long kx, long long ky) -> bool {
            if (opt.og < 0 || kx >= 0) return false;
            const double t = -double(o.bx) / double(kx);
            const double yc = double(o.by) + t * double(ky);
            return yc >= ph.gy0 - double(opt.og) && yc <= ph.gy1 + double(opt.og);
        };
        auto ev = [&](long long kx, long long ky) -> double {
            const double v = evaluate(o, tr, goal, g, int(cfg.kick_cooldown));
            return og_risk(kx, ky) ? v - 400000.0 : v;
        };
        for (auto& c : cands) {
            ball_traj(cfg, o.bx, o.by, c.first, c.second, opt.horizon, tr, goal, g);
            const double v = ev(c.first, c.second);
            if (opt.depth2 && has_last && last_us < last_opp) pool.push_back({v, c.first, c.second, tr, last_us});
            if (!have || v > bv) bv = v, bkx = c.first, bky = c.second, have = true;
        }
        // 涓ら樁娈电粏鎼滐細绮楁悳鏈€浼樿В闄勮繎鍋氳搴?鍔涘害寰皟
        if (opt.aim > 0) {
            // 直接瞄门口：沿球门均匀取点，力度三档。远距离重炮靠这个才瞄得准
            const double K = double(cfg.kick_max);
            const int na = opt.aim;
            for (int i = 0; i < na; ++i) {
                const double frac = na == 1 ? 0.5 : 0.15 + 0.70 * double(i) / double(na - 1);
                const double ty = ph.gy0 + (ph.gy1 - ph.gy0) * frac;
                const double dx = double(ph.W) + 120.0 - double(o.bx), dy = ty - double(o.by);
                const double d = std::max(1.0, std::hypot(dx, dy));
                for (double sc : {1.0, 0.92, 0.84}) {
                    const long long kx = iround(dx * K * sc / d), ky = iround(dy * K * sc / d);
                    ball_traj(cfg, o.bx, o.by, kx, ky, opt.horizon, tr, goal, g);
                    const double v = ev(kx, ky);
                    if (opt.depth2 && has_last && last_us < last_opp) pool.push_back({v, kx, ky, tr, last_us});
                    if (!have || v > bv) bv = v, bkx = kx, bky = ky, have = true;
                }
            }
        }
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
                        const double v = ev(kx, ky);
                        if (opt.depth2 && has_last && last_us < last_opp) pool.push_back({v, kx, ky, tr, last_us});
                        if (v > bv) bv = v, bkx = kx, bky = ky, have = true;
                    }
                }
            }
        }
        // 鎾炲鍙嶅皠灏勯棬 / 缁曚汉锛氱瀯鍑嗛暅鍍忕悆闂ㄧ偣锛堜笂澧?y=H / 涓嬪 y=0锛夛紝浜ょ粰鍚屼竴濂楀墠鍚戞ā鎷熸墦鍒?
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
                        const double v = ev(kx, ky);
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
                if (second_touch(o, pool[i].tr, pool[i].t_us, v2) && v2 > bv && !og_risk(pool[i].kx, pool[i].ky)) bv = v2, bkx = pool[i].kx, bky = pool[i].ky;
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

// ------------------------------------------------------------------ 宸ュ巶

// 鍚嶅瓧锛歳oles銆乸lan8銆乸lan16銆乸lan32銆乸ro锛坧lan32 + 绗簩鑴氾紝depth2=6锛夈€乤ce锛坧ro + 绋冲Ε绔欎綅 + 鍥為槻锛夛紱
// 鍚庣紑 _bX 灏勯棬鑳嗛噺锛宊fx 鍥哄畾鍒嗗伐锛宊kN 瀹堥棬璺濈锛宊hN 棰勬祴姝ユ暟锛宊dN 绗簩鑴氬€欓€夋暟锛宊nN 鏂瑰悜鏁?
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
        if (p.size() > 1 && p[0] == 'W' && p[1] >= '0' && p[1] <= '9') op.win = std::atoi(p.c_str() + 1);
        else if (p.size() > 2 && p[0] == 'W' && p[1] == 'S') op.win_slack = std::atoi(p.c_str() + 2);
        else if (p.size() > 2 && p[0] == 'B' && p[1] == 'D') op.blk_d = std::atof(p.c_str() + 2);
        else if (p.size() > 2 && p[0] == 'B' && p[1] == 'A') op.blk_ang = std::atof(p.c_str() + 2);
        else if (p == "fx") op.fixed_roles = true;
        else if (p == "safe") op.safe = true;
        else if (p == "gs") op.goalside = true;
        else if (p == "q1") op.guard_first = 1;
        else if (p == "nopush") op.push = false;
        else if (p.size() > 2 && p[0] == 'p' && p[1] == 'm') op.push_cap = std::atof(p.c_str() + 2) / 1000.0;
        else if (p.size() > 2 && p[0] == 'h' && p[1] == 'h') op.home_half = std::atoi(p.c_str() + 2);
        else if (p.size() > 3 && p[0] == 'm' && p[1] == 'i' && p[2] == 'r') op.mirror_x = std::atoi(p.c_str() + 3);
        else if (p == "owt") op.owt = 1;
        else if (p == "nog") op.guard = 0;
        else if (p == "noaim") op.aim = 0;
        else if (p.size() > 1 && p[0] == 'A') op.aim = std::atoi(p.c_str() + 1);
        else if (p == "nokp") op.kpost = 0;
        else if (p.size() > 2 && p[0] == 'K' && p[1] == 'P') op.kpost = std::atoi(p.c_str() + 2);
        else if (p.size() > 2 && p[0] == 'T' && p[1] == 'B') op.tb = std::atoi(p.c_str() + 2) / 100.0;
        else if (p == "nort") op.retreat = 0;
        else if (p.size() > 1 && p[0] == 'G') op.guard_x = std::atof(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'b') op.bias = std::atof(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'v') op.sc = std::atof(p.c_str() + 1) / 100.0;
        else if (p.size() > 1 && p[0] == 'k') op.keep = std::atof(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'a') op.keep_far = std::atof(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'F') op.keep_far_x = std::atof(p.c_str() + 1) / 1000.0;
        else if (p.size() > 1 && p[0] == 'h') op.horizon = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'd') op.depth2 = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'n') op.ndir = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'l') op.lane_cover = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'w') op.wall_shot = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'c') op.chase_bs = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'e') op.keeper_lead = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 't') op.threat = std::atof(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'X') op.press = std::atof(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'S') op.space = std::atof(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'O') op.og = std::atoi(p.c_str() + 1);
        else if (p.size() > 1 && p[0] == 'p') {  // 鍔涘害妗ｏ細p3 = 3 妗ｅ潎鍖€
            const int n = std::atoi(p.c_str() + 1);
            op.powers.clear();
            for (int k = 1; k <= n; ++k) op.powers.push_back(P(double(k) / n));
        }
    }
    return new PlannerBot(cfg, op);
}

}  // namespace sbot

// bot_main.cpp 鈥斺€?鎶?bots.hpp 閲岀殑涓€涓?bot 鍖呮垚鎸夊崗璁鍐欑殑鐙珛绋嬪簭銆傜紪璇戞椂鐢?-DBOT_NAME="\"pro_b0\"" 鎸囧畾銆?

#include <cstdio>
#include <iostream>
#include <memory>
#include <string>

#ifndef BOT_NAME
#define BOT_NAME "ace16_l2w1_k600_a850_A11_b1_S9000_d0_W3"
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
