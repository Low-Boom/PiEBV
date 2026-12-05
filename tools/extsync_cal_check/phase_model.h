#pragma once
// A synthetic phase detector for the J12 self-calibration (src/extsync_cal.h): what the
// ADC on GP26 reads for an offset of n cycles. Used by the host check in this directory
// and by the simulator (tools/piebv_sim). It is a model made from the design of the
// board, not from a measurement.
//
// The trigger and the J12 pulse are `widthCycles` wide in a period of `periodCycles`.
// J12 is later than the trigger by xr at the rising edges and by xf at the falling
// edges: x = dNs + n x T, xr = x + riseFallNs / 2, xf = x - riseFallNs / 2. So dNs is
// the mean of the two edge offsets, the value that the calibration reports. The XOR
// gate gives one pulse for each edge pair:
//   |w| >= deadNs   high for |w| + stretchNs
//   |w| <  deadNs   hardDead: no pulse.  Else a rounded bottom: (|w| + stretchNs) x (|w| / deadNs)^2
// V = v0 + vcam x (high time) / period, read by a 12-bit ADC with a 3.3 V reference, an
// offset, a bow-shaped nonlinearity, noise on each sample, and clipping at 0 and 4095.
#include <algorithm>
#include <cmath>
#include <cstdint>

struct PhaseModel {
    double dNs = 10.7;        // J12 minus the camera trigger at offset 0 (mean of the two edges)
    bool j12 = true;          // false: no 12 V, the J12 driver output stays low
    bool detector = true;     // false: no detector (board Rev 2): the input reads near 0
    double vcam = 3.3;        // XOR supply: 1.8 V or 3.3 V
    double gain = 1.0;        // any other gain error (ADC reference, divider of the filter)
    double v0 = 0.02;         // XOR low level through the filter, V
    double adcOffset = 0;     // counts
    double inlCounts = 0;     // bow nonlinearity, counts at mid-scale
    double noiseCounts = 1.0; // rms on each sample
    double deadNs = 3.0;
    bool hardDead = false;
    double riseFallNs = 0;    // xr - xf
    double stretchNs = 0;     // added to each XOR pulse
    int periodCycles = 64;
    int widthCycles = 24;
    uint32_t seed = 1;

    // A fixed pseudo-random sequence (xorshift32), so that every run gives the same data.
    double uniform() {
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        return (seed + 0.5) / 4294967296.0;
    }
    double gauss() { return std::sqrt(-2.0 * std::log(uniform())) * std::cos(6.283185307179586 * uniform()); }

    double pulseNs(double w) const {
        w = std::fabs(w);
        if (w >= deadNs) return w + stretchNs;
        return hardDead ? 0.0 : (w + stretchNs) * (w / deadNs) * (w / deadNs);
    }

    // The ideal ADC reading in counts, before noise, rounding and clipping.
    double level(int n, double cycleNs) const {
        if (!detector) return 3.0 + adcOffset;
        const double periodNs = periodCycles * cycleNs;
        double high;
        if (!j12) {
            high = widthCycles * cycleNs;  // the XOR output is the trigger pulse
        } else {
            const double x = dNs + n * cycleNs;
            high = pulseNs(x + riseFallNs / 2) + pulseNs(x - riseFallNs / 2);
        }
        const double volts = (v0 + vcam * high / periodNs) * gain;
        const double c = volts / 3.3 * 4095.0;
        const double u = c / 4095.0;
        return c + adcOffset + inlCounts * 4.0 * u * (1.0 - u);
    }

    // The mean of `samples` conversions.
    double read(int n, double cycleNs, int samples) {
        const double c = level(n, cycleNs);
        double sum = 0;
        for (int i = 0; i < samples; ++i) {
            const double s = std::floor(c + noiseCounts * gauss() + 0.5);
            sum += std::min(4095.0, std::max(0.0, s));
        }
        return sum / samples;
    }
};
