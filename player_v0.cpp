// 2v2 足球 · 规则 bot v0（汐写的）
// 分工：IDX=0 前锋 = 绕后朝门踢；IDX=1 后卫 = 守门 + 球过半场才上抢
// 交流：MSG=1 表示"我在追球，你别抢"；MSG=2 表示"我守门，放心上"
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <string>
#include <vector>
#include "soccer.hpp"

using soccer::BallPt;
using soccer::Config;
using soccer::predict_ball;

namespace {

struct PV { long long x, y, vx, vy, cd; };

Config cf;
long long W = 12000, H = 8000;
long long ACC = 40, KMAX = 800, KREACH = 500, KCD = 5;
long long STEPS = 1200, STALL = 300;
long long IDX = 0;

long long T = 0, MY = 0, OPP = 0, MATE_MSG = 0;
long long bx = 0, by = 0, bvx = 0, bvy = 0;
PV me, mate, e0, e1;

inline double len(double x, double y) { return std::sqrt(x * x + y * y); }
inline double clampd(double v, double lo, double hi) { return v < lo ? lo : (v > hi ? hi : v); }

// 不考虑人的球轨迹：取 n 步后的位置；返回是否进我方门(-1)/对方门(+1)
void ballAhead(int n, double& px, double& py, int* goal) {
    std::vector<BallPt> v;
    int g = predict_ball(cf, bx, by, bvx, bvy, n, v);
    if (goal) *goal = g;
    if (v.empty()) { px = (double)bx; py = (double)by; }
    else { px = (double)v.back().x; py = (double)v.back().y; }
}

// 拦截点：最早能赶到的球位置（追球的关键）
void intercept(double& ix, double& iy, int* goal) {
    std::vector<BallPt> v;
    int g = predict_ball(cf, bx, by, bvx, bvy, 100, v);
    if (goal) *goal = g;
    if (v.empty()) { ix = (double)bx; iy = (double)by; return; }
    const double sp = 360.0;  // 我方速度估计（略保守）
    for (size_t k = 0; k < v.size(); ++k) {
        double px = (double)v[k].x, py = (double)v[k].y;
        double d = len(px - (double)me.x, py - (double)me.y);
        if (d <= sp * (double)(k + 1)) { ix = px; iy = py; return; }
    }
    ix = (double)v.back().x;
    iy = (double)v.back().y;
}

// 走到 (tx,ty)：目标速度 + 加速度限量，接近时减速
void steer(double tx, double ty, long long& ax, long long& ay) {
    double dx = tx - (double)me.x, dy = ty - (double)me.y;
    double d = len(dx, dy);
    double tvx = 0, tvy = 0;
    if (d > 1.0) {
        double sp = std::min(392.0, d * 0.8);
        tvx = dx / d * sp;
        tvy = dy / d * sp;
    }
    double dvx = tvx - (double)me.vx, dvy = tvy - (double)me.vy;
    double dl = len(dvx, dvy);
    if (dl > (double)ACC) {
        dvx = dvx / dl * (double)ACC;
        dvy = dvy / dl * (double)ACC;
    }
    ax = std::llround(dvx);
    ay = std::llround(dvy);
}

// 给一个方向打分：越不容易被对手截住越好
double dirScore(double ux, double uy, double L) {
    double sc = -L * 0.05;
    for (int i = 0; i < 2; ++i) {
        const PV& p = (i == 0 ? e0 : e1);
        double rx = (double)p.x - (double)bx, ry = (double)p.y - (double)by;
        double proj = rx * ux + ry * uy;
        double perp = std::fabs(rx * uy - ry * ux);
        if (proj > -120.0 && proj < L + 400.0 && perp < 470.0) sc -= 2500.0;  // 线路上有人
        double dd = len(rx, ry);
        if (dd < 1400.0) sc -= (1400.0 - dd) * 0.7;  // 对手贴得近，容易被抢
    }
    return sc;
}

// 朝一组候选点里最好的那个踢
bool kickToward(const double* txs, const double* tys, int n, long long& kx, long long& ky, double power) {
    double best = -1e18, bux = 0, buy = 0;
    for (int i = 0; i < n; ++i) {
        double dx = txs[i] - (double)bx, dy = tys[i] - (double)by;
        double L = len(dx, dy);
        if (L < 1.0) continue;
        double ux = dx / L, uy = dy / L;
        double sc = dirScore(ux, uy, L);
        if (sc > best) { best = sc; bux = ux; buy = uy; }
    }
    if (best < -1e17) return false;
    kx = std::llround(bux * power);
    ky = std::llround(buy * power);
    return true;
}

// 射对方球门：扫球门宽度，挑最空的点
bool shootGoal(long long& kx, long long& ky) {
    const double gy0 = (double)cf.gy0(), gy1 = (double)cf.gy1();
    double txs[16], tys[16];
    int n = 0;
    for (double y = gy0 + 220.0; y <= gy1 - 220.0 + 0.1 && n < 16; y += 240.0) {
        txs[n] = (double)W; tys[n] = y; ++n;
    }
    return kickToward(txs, tys, n, kx, ky, (double)KMAX);
}

// 带球推进：踢向对方半场，力度压小让自己追得上
bool advanceBall(long long& kx, long long& ky) {
    double txs[5], tys[5];
    txs[0] = W * 0.75; tys[0] = (double)H * 0.5;
    txs[1] = W * 0.62; tys[1] = (double)H * 0.5;
    txs[2] = W * 0.88; tys[2] = 1300.0;
    txs[3] = W * 0.88; tys[3] = (double)H - 1300.0;
    return kickToward(txs, tys, 4, kx, ky, (double)KMAX * 0.55);
}

// 后卫清球：往对方半场的两个边路挑一个
bool clearBall(long long& kx, long long& ky) {
    double txs[4], tys[4];
    txs[0] = W * 0.55; tys[0] = 900.0;
    txs[1] = W * 0.55; tys[1] = (double)H - 900.0;
    txs[2] = W * 0.70; tys[2] = (double)H * 0.5;
    return kickToward(txs, tys, 3, kx, ky, (double)KMAX);
}

// 站到球的"我方一侧"，踢向 target 才不会打横
void behindBall(double px, double py, double goalx, double goaly, double back, double& tx, double& ty) {
    double dx = goalx - px, dy = goaly - py;
    double d = len(dx, dy);
    if (d < 1.0) { tx = px; ty = py; return; }
    tx = px - dx / d * back;
    ty = py - dy / d * back;
    // 别站进墙里
    tx = clampd(tx, 420.0, (double)W - 420.0);
    ty = clampd(ty, 420.0, (double)H - 420.0);
}

bool canKick() {
    double dx = (double)bx - (double)me.x, dy = (double)by - (double)me.y;
    return me.cd == 0 && len(dx, dy) <= (double)KREACH - 8.0;
}

}  // namespace

int main() {
    std::ios::sync_with_stdio(false);
    std::string magic;
    long long ver = 0;
    long long GOAL, CHAMFER, RP, RB;
    long long PF_N, PF_D, BF_N, BF_D;
    long long EW_N, EW_D, EB_N, EB_D, EP_N, EP_D;
    long long MSG_MAX, STEP_MS, FIRST_MS;
    if (!(std::cin >> magic >> ver)) return 0;
    std::cin >> W >> H >> GOAL >> CHAMFER >> RP >> RB;
    std::cin >> ACC >> PF_N >> PF_D >> BF_N >> BF_D;
    std::cin >> KMAX >> KREACH >> KCD;
    std::cin >> EW_N >> EW_D >> EB_N >> EB_D >> EP_N >> EP_D;
    std::cin >> STEPS >> STALL >> MSG_MAX;
    std::cin >> IDX >> STEP_MS >> FIRST_MS;
    (void)PF_D; (void)BF_D; (void)MSG_MAX; (void)STEP_MS; (void)FIRST_MS;

    cf.w = W; cf.h = H; cf.goal = GOAL; cf.chamfer = CHAMFER; cf.rp = RP; cf.rb = RB;
    cf.acc_max = ACC; cf.kick_max = KMAX; cf.kick_reach = KREACH; cf.kick_cooldown = KCD;
    cf.e_wall_n = EW_N; cf.e_wall_d = EW_D; cf.e_ball_n = EB_N; cf.e_ball_d = EB_D;
    cf.e_pp_n = EP_N; cf.e_pp_d = EP_D; cf.steps = STEPS; cf.stall = STALL;
    cf.bf_n = BF_N; cf.pf_n = PF_N;

    const double Wc = (double)W, Hc = (double)H;
    long long left_flag = 0;

    // 每步：T LEFT MY OPP MATE_MSG  /  BX BY BVX BVY  /  4 行球员
    while (std::cin >> T >> left_flag >> MY >> OPP >> MATE_MSG) {
        std::cin >> bx >> by >> bvx >> bvy;
        PV a[4];
        for (int i = 0; i < 4; ++i) std::cin >> a[i].x >> a[i].y >> a[i].vx >> a[i].vy >> a[i].cd;
        me = a[0]; mate = a[1]; e0 = a[2]; e1 = a[3];

        long long ax = 0, ay = 0, kx = 0, ky = 0;
        long long msg = (IDX == 0) ? 1 : 2;

        double px = (double)bx, py = (double)by;
        int goal_dir = 0;
        ballAhead(5, px, py, &goal_dir);

        double tx, ty;
        double my_ball = len((double)bx - (double)me.x, (double)by - (double)me.y);
        double mate_ball = len((double)bx - (double)mate.x, (double)by - (double)mate.y);

        double ix = (double)bx, iy = (double)by;
        int gd = 0;
        intercept(ix, iy, &gd);

        if (IDX == 0) {
            // 前锋：冲向拦截点；若自己已经在球的前方，先绕到球后面再踢
            const bool behind = ((double)me.x <= (double)bx + 150.0);
            double tx, ty;
            if (behind || my_ball > 2600.0) { tx = ix; ty = iy; }
            else behindBall(ix, iy, Wc, Hc * 0.5, 430.0, tx, ty);
            steer(tx, ty, ax, ay);
            if (canKick()) {
                double dg = len(Wc - (double)bx, Hc * 0.5 - (double)by);
                if (dg < 4600.0) { if (!shootGoal(kx, ky)) advanceBall(kx, ky); }
                else advanceBall(kx, ky);
            }
        } else {
            // 后卫 = 门将。只做两件事：守住门线；球真到面前了才出击
            const bool comingIn = (bvx < -60.0) || gd == -1;
            const bool threat = comingIn && (bx < Wc * 0.55);
            const bool shortRange = (bx < Wc * 0.28) && (gd == -1 || bvx < 0);

            double tx, ty;
            if (threat) {
                // 出击：扑向拦截点，但不许越过自己球门太远
                tx = clampd(ix, 350.0, Wc * 0.42);
                ty = iy;
                if (shortRange && my_ball > 900.0) { tx = ix; ty = iy; }
            } else {
                // 门线站位：x 固定靠后，y 跟球按比例收缩
                tx = 900.0;
                double tgy = Hc * 0.5 + ((double)by - Hc * 0.5) * 0.5;
                ty = clampd(tgy, Hc * 0.5 - 1300.0, Hc * 0.5 + 1300.0);
                if (bx < Wc * 0.3) { tx = 800.0; }
            }
            steer(tx, ty, ax, ay);
            if (canKick()) clearBall(kx, ky);
        }

        std::cout << ax << ' ' << ay << ' ' << kx << ' ' << ky << ' ' << msg << '\n' << std::flush;
    }
    return 0;
}
