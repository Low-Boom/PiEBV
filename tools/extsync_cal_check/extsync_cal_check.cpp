// Host check of the J12 self-calibration (the real ../../src/extsync_cal.h): the
// measurement set at both clocks, and the fit on synthetic phase-detector data
// (phase_model.h). The data have the effects that the board is expected to have: an
// unknown gain and offset, ADC noise and quantisation, a dead zone or a rounded bottom
// of 3 ns, a rise/fall difference of up to 1.5 ns, a constant pulse stretch and an ADC
// nonlinearity. The model is from the design, not from a measurement of a board.
//
//    g++ -std=c++17 -O2 -Wall -Wextra -o extsync_cal_check extsync_cal_check.cpp && ./extsync_cal_check
//
// Exit code 0 and "extsync_cal_check: all checks passed" = good.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include "../../src/board.h"
#include "../../src/extsync_cal.h"
#include "phase_model.h"

static int failures = 0;
#define CHECK(cond)                                                    \
    do {                                                               \
        if (!(cond)) {                                                 \
            ++failures;                                                \
            if (failures < 40) printf("FAIL line %d: %s\n", __LINE__, #cond); \
        }                                                              \
    } while (0)

// The largest |error| of D that the check accepts for a valid case, in ns.
static const double kTolNs = 0.3;

static const uint32_t kClocks[] = {150000000u, 300000000u};

static ExtSyncCalFit fitOf(PhaseModel m, uint32_t clk, double v[kExtSyncCalPoints] = nullptr) {
    double buf[kExtSyncCalPoints];
    if (!v) v = buf;
    for (int i = 0; i < kExtSyncCalPoints; ++i) {
        v[i] = m.read(i - (int)kExtSyncLeadCycles, 1e9 / clk, (int)kExtSyncCalSamples);
    }
    return extSyncCalFit(v);
}

// --- the measurement set realizes as designed for every offset at both clocks, and the
// words it loads fit the pulse program.
static void checkMeasurementSet() {
    for (uint32_t clk : kClocks) {
        for (int n = -(int)kExtSyncLeadCycles; n <= (int)kExtSyncLeadCycles; ++n) {
            RealizedTiming rt;
            const char *why = extSyncCalRealize(clk, n, &rt);
            CHECK(why == nullptr);
            if (why) {
                printf("  clk %u n %d: %s\n", clk, n, why);
                continue;
            }
            CHECK(rt.periodCycles == 64 && rt.trigWidthCycles == 24 && rt.extSyncOffsetCycles == n);
            CHECK(rt.trigSource == 0 && rt.pixGate == 0 && rt.combine == 0);
            CHECK(2 * rt.trigWidthCycles < rt.periodCycles);  // the duty of J12 is under 50 %
            for (PulseOutput out : {PulseOutput::Ch1, PulseOutput::Ch2, PulseOutput::Trigger, PulseOutput::ExtSync}) {
                PulseWords w;
                CHECK(computePulseCounts(pulseOutputCycles(rt, out), &w) == PulseFit::Ok);
            }
            // Nothing of this set runs by the arm rule while DISARMED: the calibration
            // (CalBench in src/main.cpp) starts the trigger and J12 itself.
            CHECK(!pulseOutputRuns(rt, PulseOutput::Trigger, false) && !pulseOutputRuns(rt, PulseOutput::ExtSync, false));
            CHECK(!pulseOutputRuns(rt, PulseOutput::PixGate, false));
            // The XOR pulses of the two edges stay apart: |x| < width for the largest D.
            CHECK(rt.trigWidthCycles > kExtSyncLeadCycles + (uint32_t)(32e-9 * clk) + 1);
        }
        RealizedTiming rt;
        CHECK(extSyncCalRealize(clk, 9, &rt) != nullptr && extSyncCalRealize(clk, -9, &rt) != nullptr);
    }
    RealizedTiming rt;
    CHECK(extSyncCalRealize(125000001u, 0, &rt) != nullptr);  // not a clock of this board: refused, not wrong
    CHECK(extSyncCalCyclesToFs(-8, 150000000u) == -53333333 && extSyncCalCyclesToFs(8, 300000000u) == 26666667);
    CHECK(extSyncCalDelayFs(-1.5, 150000000u) == 10000000 && extSyncCalDelayFs(2.0, 300000000u) == -6666667);
}

// --- exact data: the fit returns the vertex of an ideal V to the rounding of the arithmetic.
static void checkExact() {
    for (double n0 = -6.0; n0 <= 6.0; n0 += 0.01) {
        double v[kExtSyncCalPoints];
        for (int i = 0; i < kExtSyncCalPoints; ++i) v[i] = 300.0 + 90.0 * std::fabs(i - 8 - n0);
        const ExtSyncCalFit f = extSyncCalFit(v);
        CHECK(f.status == ExtSyncCalStatus::Ok && std::fabs(f.vertexCycles - n0) < 1e-9);
        CHECK(std::fabs(f.slope - 90.0) < 1e-9 && f.residual < 1e-9 && f.leftPoints >= 1 && f.rightPoints >= 1);
    }
}

// --- the sweep of realistic cases. For |D| inside the measuring range (6 cycles, less a
// margin of 0.05 cycle) the fit must be Ok and within kTolNs. Outside it the fit must
// say TooLate (D > 0) or TooEarly, or still be Ok and within kTolNs (just outside).
static double g_worst[2] = {0, 0};
static long g_valid = 0, g_outside = 0;

static void checkSweep() {
    uint32_t seed = 12345;
    for (int c = 0; c < 2; ++c) {
        const uint32_t clk = kClocks[c];
        const double T = 1e9 / clk;
        for (double vcam : {1.8, 3.3}) {
            for (double rf : {-1.5, 0.0, 1.5}) {
                for (int dead = 0; dead < 3; ++dead) {          // none, rounded 3 ns, hard 3 ns
                    for (double stretch : {0.0, 2.0}) {
                        for (double noise : {0.5, 3.0}) {
                            for (int k = -120; k <= 320; ++k) {  // D = -12.0 .. +32.0 ns in 0.1 ns steps
                                PhaseModel m;
                                m.dNs = k * 0.1 + 0.037 * ((k * 7) % 3 - 1);  // not on a grid of the cycle
                                m.vcam = vcam;
                                m.riseFallNs = rf;
                                m.deadNs = dead ? 3.0 : 0.0;
                                m.hardDead = dead == 2;
                                m.stretchNs = stretch;
                                m.noiseCounts = noise;
                                m.gain = 0.9 + 0.2 * ((k + 120) % 5) / 4.0;   // +-10 %
                                m.v0 = 0.005 + 0.02 * ((k + 120) % 7);        // 5 .. 125 mV
                                m.adcOffset = -8.0 + 4.0 * ((k + 120) % 6);   // -8 .. +12 counts
                                m.inlCounts = (k % 2) ? 3.0 : -3.0;
                                m.seed = seed = seed * 1664525u + 1013904223u;
                                if (m.seed == 0) m.seed = 1;
                                const ExtSyncCalFit f = fitOf(m, clk);
                                const double rangeNs = kExtSyncCalRangeCycles * T;
                                const bool inside = std::fabs(m.dNs) <= rangeNs - 0.05 * T;
                                if (f.status == ExtSyncCalStatus::Ok) {
                                    const double d = extSyncCalDelayFs(f.vertexCycles, clk) * 1e-6;
                                    const double err = std::fabs(d - m.dNs);
                                    CHECK(err <= kTolNs);
                                    g_worst[c] = std::max(g_worst[c], err);
                                    ++g_valid;
                                    CHECK(std::fabs(m.dNs) <= rangeNs + 0.5 * T);  // never Ok far outside
                                } else {
                                    CHECK(!inside);
                                    CHECK(f.status == (m.dNs > 0 ? ExtSyncCalStatus::TooLate : ExtSyncCalStatus::TooEarly));
                                    ++g_outside;
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

// --- data that must be refused, each with its own status.
static void checkRejects() {
    for (uint32_t clk : kClocks) {
        const double T = 1e9 / clk;
        ExtSyncCalReport rep;
        double v[kExtSyncCalPoints];
        // No 12 V: J12 does not pulse, the XOR output is the trigger pulse. Flat.
        for (double vcam : {1.8, 3.3}) {
            PhaseModel m;
            m.j12 = false;
            m.vcam = vcam;
            CHECK(fitOf(m, clk, v).status == ExtSyncCalStatus::NoPulse);
            CHECK(!extSyncCalEvaluate(v, clk, 0, &rep) && rep.code == -241 && !rep.measured);
            CHECK(strcmp(rep.why, "no Sync Out pulse: 15 V supply missing?") == 0);
            // The same with noise of 3 counts rms on each sample: still flat.
            m.noiseCounts = 3.0;
            CHECK(fitOf(m, clk).status == ExtSyncCalStatus::NoPulse);
        }
        // No detector (board Rev 2) or no +VCAM: near 0 V.
        {
            PhaseModel m;
            m.detector = false;
            CHECK(fitOf(m, clk, v).status == ExtSyncCalStatus::NoSignal);
            CHECK(!extSyncCalEvaluate(v, clk, 0, &rep) && rep.code == -241);
        }
        // Flat with strong noise in the means (a loose input): not flat for the span test,
        // and not a V shape.
        for (uint32_t s = 1; s <= 200; ++s) {
            PhaseModel m;
            m.seed = s;
            for (int i = 0; i < kExtSyncCalPoints; ++i) v[i] = 1500.0 + 60.0 * m.gauss();
            const ExtSyncCalFit f = extSyncCalFit(v);
            CHECK(f.status != ExtSyncCalStatus::Ok);
        }
        // Random data over the whole range.
        for (uint32_t s = 1; s <= 2000; ++s) {
            PhaseModel m;
            m.seed = s * 77u;
            for (int i = 0; i < kExtSyncCalPoints; ++i) v[i] = 100.0 + 3800.0 * m.uniform();
            CHECK(extSyncCalFit(v).status != ExtSyncCalStatus::Ok);
        }
        // One arm only: D far outside +-8 cycles, both signs.
        for (double d : {9.0 * T, 12.0 * T, 15.0 * T}) {
            PhaseModel m;
            m.dNs = d;
            CHECK(fitOf(m, clk, v).status == ExtSyncCalStatus::TooLate);
            CHECK(!extSyncCalEvaluate(v, clk, 0, &rep) && rep.code == -340 && strstr(rep.why, "out of range") && strstr(rep.why, "later"));
            m.dNs = -d;
            CHECK(fitOf(m, clk, v).status == ExtSyncCalStatus::TooEarly);
            CHECK(!extSyncCalEvaluate(v, clk, 0, &rep) && rep.code == -340 && strstr(rep.why, "earlier"));
        }
        // Saturated: every point at full scale; and a V whose arms clip at the top.
        for (int i = 0; i < kExtSyncCalPoints; ++i) v[i] = 4095.0;
        CHECK(extSyncCalFit(v).status == ExtSyncCalStatus::Saturated);
        {
            PhaseModel m;
            m.dNs = 0;
            m.gain = 5.0;  // the top of the arms is above the 3.3 V of the ADC range
            CHECK(fitOf(m, clk, v).status == ExtSyncCalStatus::Saturated);
            CHECK(!extSyncCalEvaluate(v, clk, 0, &rep) && rep.code == -340 && !rep.measured);
        }
        // An inverted V, slopes of unequal size, a bent arm, a slope that is too small, a NaN.
        for (int i = 0; i < kExtSyncCalPoints; ++i) v[i] = 3000.0 - 100.0 * std::fabs(i - 8.3);
        CHECK(extSyncCalFit(v).status == ExtSyncCalStatus::BadShape);
        for (int i = 0; i < kExtSyncCalPoints; ++i) v[i] = 300.0 + (i < 8 ? 100.0 : 130.0) * std::fabs(i - 8.0);
        CHECK(extSyncCalFit(v).status == ExtSyncCalStatus::BadShape);
        for (int i = 0; i < kExtSyncCalPoints; ++i) v[i] = 300.0 + 100.0 * std::fabs(i - 8.0) + (i > 12 ? 40.0 * (i - 12) : 0.0);
        CHECK(extSyncCalFit(v).status == ExtSyncCalStatus::BadShape);
        for (int i = 0; i < kExtSyncCalPoints; ++i) v[i] = 300.0 + 10.0 * std::fabs(i - 8.3);
        CHECK(extSyncCalFit(v).status == ExtSyncCalStatus::BadShape);
        for (int i = 0; i < kExtSyncCalPoints; ++i) v[i] = 300.0 + 100.0 * std::fabs(i - 8.3);
        v[3] = NAN;
        CHECK(extSyncCalFit(v).status == ExtSyncCalStatus::BadShape);
        // A good case through extSyncCalEvaluate(), with the board constant added.
        {
            PhaseModel m;
            m.dNs = 10.7;
            fitOf(m, clk, v);
            CHECK(extSyncCalEvaluate(v, clk, 0, &rep) && rep.code == 0 && rep.measured && rep.why[0] == '\0');
            CHECK(std::fabs(rep.delayFs * 1e-6 - 10.7) <= kTolNs);
            const int64_t d0 = rep.delayFs;
            CHECK(extSyncCalEvaluate(v, clk, 1500000, &rep) && rep.delayFs == d0 + 1500000);
        }
    }
}

int main() {
    checkMeasurementSet();
    checkExact();
    checkSweep();
    checkRejects();
    printf("measurement set: period %u, width %u cycles, offsets -8..+8 realize at 150 and 300 MHz\n",
           (unsigned)kExtSyncCalPeriodCycles, (unsigned)kExtSyncCalWidthCycles);
    printf("sweep: %ld cases Ok, %ld outside the measuring range; tolerance %.3f ns\n", g_valid, g_outside, kTolNs);
    printf("worst |error| of D: %.3f ns at 150 MHz, %.3f ns at 300 MHz\n", g_worst[0], g_worst[1]);
    printf("board constant kExtSyncCalBiasFs = %lld fs\n", (long long)kExtSyncCalBiasFs);
    if (failures) {
        printf("extsync_cal_check: %d check(s) FAILED\n", failures);
        return 1;
    }
    printf("extsync_cal_check: all checks passed\n");
    return 0;
}
