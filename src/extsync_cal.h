#pragma once
// Self-calibration of the External Sync Out offset (OUTPut:EXTSync:CALibrate, board Rev 3).
// No hardware access and no Arduino dependency: the firmware (main.cpp), the simulator
// (tools/piebv_sim) and the host check (tools/extsync_cal_check) compile this same file.
//
// The phase detector. One XOR gate (74LVC1G86, supply +VCAM) compares camera trigger
// line 6 at the output of its buffer with the output of the J12 driver (through a
// divider). A 10 k / 0.1 uF filter (1 ms) gives its average to GP26 (ADC0, net CAL_ADC):
//   V = V0 + VCAM x (XOR high time per period) / period
// The trigger and the J12 pulse have the same width. With J12 later than the trigger by
// x (any sign), the XOR output is high for |x| at the rising edges and for |x| at the
// falling edges. x = D + n x T: D is the analog path difference at offset 0, n the
// offset in cycles (-8 .. +8), T one clock cycle. So V(n) is a V shape: two straight
// arms with the slopes -S and +S, and the vertex at n0 = -D / T. One step of n is
// exactly T, so the n axis is the time scale: VCAM, the ADC gain and V0 drop out.
//
// The measurement set (extSyncCalRealize()): trigger source MARKer, period 64 cycles,
// marker 24 cycles wide. So the XOR pulses of the two edges stay apart for |x| < 24
// cycles, the duty of J12 is 37.5 %, and the slope is VCAM x 2 / 64 per cycle (103 mV at
// 3.3 V, 56 mV at 1.8 V). The laser channels get a valid load (3 cycles wide, 16 cycles
// apart) but the calibration does not start them.
//
// The fit (extSyncCalFit()) uses only points that are at least 2 cycles away from the
// vertex. Near the vertex the response is rounded: the gate cannot make pulses shorter
// than 2 to 3 ns, and the rising and the falling edges can have different offsets. Away
// from it the sum of the two XOR pulses is 2 x |x| + a constant, where x is the MEAN of
// the offsets of the rising and the falling edges. That mean is what D is.
//
// Measuring range: the fit needs at least one point on each side of the vertex, 2 cycles
// away from it, so |n0| <= 6 cycles: |D| <= 40 ns at 150 MHz, <= 20 ns at 300 MHz.
//
// The thresholds below are design values. They are not yet compared with a board.

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include "pulse_timing.h"

// ---------------------------------------------------------------- measurement set
constexpr int kExtSyncCalPoints = 2 * (int)kExtSyncLeadCycles + 1;  // n = -8 .. +8
constexpr uint32_t kExtSyncCalPeriodCycles = 64;
constexpr uint32_t kExtSyncCalWidthCycles = 24;       // camera trigger and J12
constexpr uint32_t kExtSyncCalLaserWidthCycles = kPulseMinWidthCycles;  // loaded, not started
constexpr uint32_t kExtSyncCalLaserDelayCycles = 16;
// Wait after each new offset before the ADC is read: 10 filter time constants (1 ms),
// so that 0.005 % of the step is left. The first point waits longer: its step is from
// the user's pulse train, and can be the full range.
constexpr uint32_t kExtSyncCalSettleUs = 10000;
constexpr uint32_t kExtSyncCalFirstSettleUs = 15000;
constexpr uint32_t kExtSyncCalSamples = 512;   // 12-bit ADC samples averaged for each point
constexpr double kExtSyncCalAdcMax = 4095.0;

// Whole cycles as the nearest whole ns (PulseParams holds ns).
inline uint32_t extSyncCalCyclesToNs(uint32_t cycles, uint32_t clk) {
    return (uint32_t)(((uint64_t)cycles * 1000000000ULL + clk / 2) / clk);
}

// Whole cycles as fs, signed, to the nearest fs.
inline int64_t extSyncCalCyclesToFs(int32_t cycles, uint32_t clk) {
    const int64_t a = (int64_t)(cycles < 0 ? -cycles : cycles) * 1000000000000000LL;
    const int64_t fs = (a + clk / 2) / clk;
    return cycles < 0 ? -fs : fs;
}

// The realized timing of the measurement set with the offset n cycles (-8 .. +8) at
// this clock. nullptr, or why this clock cannot realize it (not expected at 150 MHz and
// 300 MHz: tools/extsync_cal_check checks every n at both).
inline const char *extSyncCalRealize(uint32_t clk, int32_t n, RealizedTiming *rt) {
    if (clk == 0 || clk % kExtSyncCalPeriodCycles != 0) {
        return "the calibration period is not a whole frequency at this clock";
    }
    PulseParams p;
    p.freqHz = clk / kExtSyncCalPeriodCycles;
    p.widthNs = extSyncCalCyclesToNs(kExtSyncCalLaserWidthCycles, clk);
    p.delayNs = extSyncCalCyclesToNs(kExtSyncCalLaserDelayCycles, clk);
    p.markerWidthNs = extSyncCalCyclesToNs(kExtSyncCalWidthCycles, clk);
    p.combine = 0;
    p.pixGate = 0;  // the gate state machine stays stopped: the pixels are free
    p.trigSource = 0;
    p.extSyncOffsetFs = extSyncCalCyclesToFs(n, clk);
    if (const char *why = realizeTiming(p, clk, rt)) {
        return why;
    }
    if (rt->periodCycles != kExtSyncCalPeriodCycles || rt->trigWidthCycles != kExtSyncCalWidthCycles ||
        rt->trigSource != 0 || rt->extSyncOffsetCycles != n || rt->widthCycles != kExtSyncCalLaserWidthCycles ||
        rt->delayCycles != kExtSyncCalLaserDelayCycles || rt->pixGate != 0) {
        return "the calibration pulse set does not realize as designed at this clock";
    }
    return nullptr;
}

// Runs the sweep: for n = -8 .. +8, loads the measurement set and reads the phase
// detector. `bench` has
//   const char *load(const RealizedTiming &rt)   starts the trigger and J12 with rt; nullptr, or why not
//   double measure(bool first)                   waits for the filter, returns the mean ADC value (counts)
// nullptr and v[] filled, or the reason of the first failure.
template <class Bench>
const char *extSyncCalSweep(uint32_t clk, Bench &bench, double v[kExtSyncCalPoints]) {
    for (int i = 0; i < kExtSyncCalPoints; ++i) {
        RealizedTiming rt;
        if (const char *why = extSyncCalRealize(clk, i - (int)kExtSyncLeadCycles, &rt)) {
            return why;
        }
        if (const char *why = bench.load(rt)) {
            return why;
        }
        v[i] = bench.measure(i == 0);
    }
    return nullptr;
}

// ---------------------------------------------------------------- fit
// All levels are in ADC counts (12 bit, 0 .. 4095).
constexpr double kExtSyncCalGuardCycles = 2.0;   // fit points are at least this far from the vertex
constexpr double kExtSyncCalRangeCycles = (double)kExtSyncLeadCycles - kExtSyncCalGuardCycles;  // 6: |n0| that can be measured
constexpr double kExtSyncCalClipHigh = kExtSyncCalAdcMax - 16.0;  // a point at or above it: the ADC is at its limit
constexpr double kExtSyncCalFlatSpan = 24.0;     // max - min below it: no response (19 mV; one cycle gives >= 56 mV by design)
constexpr double kExtSyncCalNoSignalMean = 100.0;  // flat and below it: no detector signal at all (the trigger alone gives >= 0.67 V)
constexpr double kExtSyncCalMinSlope = 24.0;     // counts per cycle; the design gives 70 (VCAM 1.8 V) or 128 (3.3 V)
constexpr double kExtSyncCalSlopeTol = 0.10;     // the two arms: slopes equal in size within 10 %
constexpr double kExtSyncCalTwoPointTol = 0.25;  // an arm of two points: its slope within 25 % of the other arm's
constexpr double kExtSyncCalResidSlope = 0.10;   // largest residual of a fit point: 0.10 cycle of slope ...
constexpr double kExtSyncCalResidCounts = 2.0;   // ... + 2 counts

enum class ExtSyncCalStatus : uint8_t {
    Ok,
    Saturated,  // a point is at the top of the ADC range
    NoSignal,   // flat near 0 V: no phase detector (board Rev 2), or +VCAM is off
    NoPulse,    // flat: the trigger pulses are there, J12 does not pulse (no 12 V)
    TooLate,    // one arm only, rising with n: J12 is later than the range (n0 < -6)
    TooEarly,   // one arm only, falling with n: J12 is earlier than the range (n0 > +6)
    BadShape,   // not two straight arms with opposite, equal slopes
};

struct ExtSyncCalFit {
    ExtSyncCalStatus status = ExtSyncCalStatus::BadShape;
    double vertexCycles = 0;  // n0: the offset in cycles at which J12 and the trigger coincide (Ok only)
    double slope = 0;         // counts per cycle, the size of the arm slope (the longer arm)
    double residual = 0;      // largest |residual| of the fit points, counts
    int leftPoints = 0;       // fit points with n < n0
    int rightPoints = 0;      // fit points with n > n0
};

namespace extsync_cal_detail {

struct Line {
    double a = 0, b = 0;  // v = a + b * n
    double resid = 0;     // largest |residual|
};

inline double nOf(int idx) { return (double)(idx - (int)kExtSyncLeadCycles); }

inline double maxResid(const double *v, int lo, int hi, double a, double b) {
    double r = 0;
    for (int i = lo; i <= hi; ++i) {
        r = std::max(r, std::fabs(v[i] - a - b * nOf(i)));
    }
    return r;
}

// Least squares over the points lo .. hi (at least 2).
inline Line fitLine(const double *v, int lo, int hi) {
    const int m = hi - lo + 1;
    double sn = 0, sv = 0;
    for (int i = lo; i <= hi; ++i) {
        sn += nOf(i);
        sv += v[i];
    }
    const double mn = sn / m, mv = sv / m;
    double snn = 0, snv = 0;
    for (int i = lo; i <= hi; ++i) {
        snn += (nOf(i) - mn) * (nOf(i) - mn);
        snv += (nOf(i) - mn) * (v[i] - mv);
    }
    Line l;
    l.b = snv / snn;
    l.a = mv - l.b * mn;
    l.resid = maxResid(v, lo, hi, l.a, l.b);
    return l;
}

// The line of slope b through the mean of the points lo .. hi (at least 1).
inline Line fitLevel(const double *v, int lo, int hi, double b) {
    double s = 0;
    for (int i = lo; i <= hi; ++i) {
        s += v[i] - b * nOf(i);
    }
    Line l;
    l.b = b;
    l.a = s / (hi - lo + 1);
    l.resid = maxResid(v, lo, hi, l.a, l.b);
    return l;
}

inline bool residOk(const Line &l, double slope) {
    return l.resid <= kExtSyncCalResidSlope * slope + kExtSyncCalResidCounts;
}

// The vertex from the left arm (points 0 .. lEnd) and the right arm (rStart .. 16); each
// arm has at least 1 point. The longer arm (at least 7 points) is fitted freely. The
// shorter arm is fitted freely with 3 points or more; with 1 or 2 points it takes the
// mirrored slope of the longer arm, and only its level is fitted. False if the data are
// not two arms as the detector gives them.
inline bool vertex(const double *v, int lEnd, int rStart, double vMin, ExtSyncCalFit *f) {
    const int nl = lEnd + 1, nr = kExtSyncCalPoints - rStart;
    const bool leftLong = nl >= nr;
    const int longLo = leftLong ? 0 : rStart, longHi = leftLong ? lEnd : kExtSyncCalPoints - 1;
    const int shortLo = leftLong ? rStart : 0, shortHi = leftLong ? kExtSyncCalPoints - 1 : lEnd;
    const int ns = shortHi - shortLo + 1;
    const Line lg = fitLine(v, longLo, longHi);
    const double slope = std::fabs(lg.b);
    f->slope = slope;
    f->leftPoints = nl;
    f->rightPoints = nr;
    // The left arm falls with n, the right arm rises.
    if (!((leftLong ? -lg.b : lg.b) >= kExtSyncCalMinSlope)) {
        return false;
    }
    Line sh;
    if (ns >= 3) {
        sh = fitLine(v, shortLo, shortHi);
        if (!(sh.b * lg.b < 0) || std::fabs(std::fabs(sh.b) - slope) > kExtSyncCalSlopeTol * 0.5 * (std::fabs(sh.b) + slope)) {
            return false;
        }
    } else {
        if (ns == 2) {
            const double two = v[shortHi] - v[shortLo];  // 1 cycle apart
            if (std::fabs(two + lg.b) > kExtSyncCalTwoPointTol * slope) {
                return false;
            }
        }
        // The point of the short arm that is nearest to the vertex is on the other arm
        // only if it is clearly above the lowest point (by design 1 slope or more).
        if (!(v[leftLong ? shortLo : shortHi] - vMin >= 0.5 * slope)) {
            return false;
        }
        sh = fitLevel(v, shortLo, shortHi, -lg.b);
    }
    f->residual = std::max(lg.resid, sh.resid);
    if (!residOk(lg, slope) || !residOk(sh, slope)) {
        return false;
    }
    const double n0 = (sh.a - lg.a) / (lg.b - sh.b);
    if (!std::isfinite(n0)) {
        return false;
    }
    f->vertexCycles = n0;
    return true;
}

}  // namespace extsync_cal_detail

// The vertex of V(n). v[i] is the mean ADC value at the offset n = i - 8 cycles.
inline ExtSyncCalFit extSyncCalFit(const double v[kExtSyncCalPoints]) {
    using namespace extsync_cal_detail;
    ExtSyncCalFit f;
    int imin = 0;
    double lo = v[0], hi = v[0], sum = 0;
    for (int i = 0; i < kExtSyncCalPoints; ++i) {
        if (!std::isfinite(v[i])) {
            return f;  // BadShape
        }
        if (v[i] < lo) {
            lo = v[i];
            imin = i;
        }
        hi = std::max(hi, v[i]);
        sum += v[i];
    }
    if (hi >= kExtSyncCalClipHigh) {
        f.status = ExtSyncCalStatus::Saturated;
        return f;
    }
    if (hi - lo < kExtSyncCalFlatSpan) {
        f.status = sum / kExtSyncCalPoints < kExtSyncCalNoSignalMean ? ExtSyncCalStatus::NoSignal : ExtSyncCalStatus::NoPulse;
        return f;
    }
    // Pass 1: the arms are the points 2 or more away from the lowest point.
    int lEnd = imin - 2, rStart = imin + 2;
    if (lEnd < 0 || rStart >= kExtSyncCalPoints) {
        // The lowest point is at an end: one arm only. A straight arm with the right
        // slope means that the vertex is outside the range; anything else is not the
        // detector's response.
        const bool leftMissing = lEnd < 0;
        const Line l = leftMissing ? fitLine(v, rStart, kExtSyncCalPoints - 1) : fitLine(v, 0, lEnd);
        const double slope = leftMissing ? l.b : -l.b;
        f.slope = std::fabs(l.b);
        f.residual = l.resid;
        if (slope >= kExtSyncCalMinSlope && residOk(l, slope)) {
            f.status = leftMissing ? ExtSyncCalStatus::TooLate : ExtSyncCalStatus::TooEarly;
        }
        return f;
    }
    if (!vertex(v, lEnd, rStart, lo, &f)) {
        return f;
    }
    // Pass 2: the arms are the points 2 cycles or more away from that vertex.
    lEnd = (int)std::floor(f.vertexCycles - kExtSyncCalGuardCycles) + (int)kExtSyncLeadCycles;
    rStart = (int)std::ceil(f.vertexCycles + kExtSyncCalGuardCycles) + (int)kExtSyncLeadCycles;
    if (lEnd < 0) {
        f.status = ExtSyncCalStatus::TooLate;
        return f;
    }
    if (rStart >= kExtSyncCalPoints) {
        f.status = ExtSyncCalStatus::TooEarly;
        return f;
    }
    if (vertex(v, lEnd, rStart, lo, &f)) {
        f.status = ExtSyncCalStatus::Ok;
    }
    return f;
}

// D in fs: J12 minus the camera trigger at offset 0, as the detector sees it. The vertex
// is at n0 = -D / T.
inline int64_t extSyncCalDelayFs(double vertexCycles, uint32_t clk) {
    return (int64_t)std::llround(-vertexCycles * 1e15 / (double)clk);
}

// ---------------------------------------------------------------- result
// What OUTPut:EXTSync:CALibrate did.
struct ExtSyncCalReport {
    int code = 0;              // 0 = the offset is set; else the SCPI error number, with `why`
    char why[176] = "";
    bool measured = false;     // delayFs is valid (also when the offset could not be set)
    int64_t delayFs = 0;       // D: J12 minus the camera trigger at offset 0, with the board constant added
    const char *notSaved = nullptr;  // code 0 only: why the offset holds for this power cycle only, or nullptr
};

// The SCPI error number and the text for a fit that is not Ok (0 and "" for Ok).
// -241 "Hardware missing": the detector gives no response. -340 "Calibration failed":
// it gives one that cannot be used.
inline int extSyncCalFitError(const ExtSyncCalFit &f, uint32_t clk, char *why, size_t len) {
    char range[32];
    pulseFormatNs((uint64_t)kExtSyncCalRangeCycles, clk, range, sizeof(range));
    switch (f.status) {
        case ExtSyncCalStatus::Ok:
            if (len) why[0] = '\0';
            return 0;
        case ExtSyncCalStatus::Saturated:
            snprintf(why, len, "the phase detector voltage is at the top of the ADC range (GP26)");
            return -340;
        case ExtSyncCalStatus::NoSignal:
            snprintf(why, len, "no phase detector signal on GP26: a Rev 3 board with camera power (+VCAM) is needed");
            return -241;
        case ExtSyncCalStatus::NoPulse:
            snprintf(why, len, "no Sync Out pulse: 15 V supply missing?");
            return -241;
        case ExtSyncCalStatus::TooLate:
        case ExtSyncCalStatus::TooEarly:
            snprintf(why, len, "out of range: Sync Out is more than %d cycles (%s ns) %s than the camera trigger",
                     (int)kExtSyncCalRangeCycles, range, f.status == ExtSyncCalStatus::TooLate ? "later" : "earlier");
            return -340;
        case ExtSyncCalStatus::BadShape:
            break;
    }
    snprintf(why, len, "the phase detector response is not a V shape (two straight arms): check the Sync Out driver and GP26");
    return -340;
}

// From the sweep data to the report: fit, error text, D with the board constant
// `biasFs` (board.h, kExtSyncCalBiasFs). True if D was measured; the caller then sets
// the offset to -rep->delayFs.
inline bool extSyncCalEvaluate(const double v[kExtSyncCalPoints], uint32_t clk, int64_t biasFs, ExtSyncCalReport *rep) {
    const ExtSyncCalFit f = extSyncCalFit(v);
    rep->code = extSyncCalFitError(f, clk, rep->why, sizeof(rep->why));
    rep->measured = f.status == ExtSyncCalStatus::Ok;
    rep->delayFs = rep->measured ? extSyncCalDelayFs(f.vertexCycles, clk) + biasFs : 0;
    return rep->measured;
}
