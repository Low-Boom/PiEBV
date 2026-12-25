#pragma once
// Pure integer timing math for the PiEBV pulse programs and the SYNC clock. No hardware
// access and no Arduino dependency, so it also compiles on a host:
// tools/timing_check/ builds this exact header into a small harness and checks
// it cycle-for-cycle against a Python model of the RP2350 PIO (see its README).
//
// Every user-facing time/frequency is converted ONCE to whole PIO clock cycles
// here, all checks (including the laser safety limits) run on those REALIZED
// cycle counts, and the hardware is loaded from exactly the same numbers. So
// what the queries report is what the pins do, and the user never has to correct a
// setting for quantization or for fixed instruction overheads.
//
// Cycle model of the pulse program (checked cycle-exact against a model of the
// RP2350 PIO, datasheet ch. 11), counting from the cycle the state machines
// are enabled together:
//   SET PINS,1 executes on cycle 7 + delay_loaded   (then once per period)
//   high time          = width_loaded + 3 cycles
//   period             = delay_loaded + width_loaded + tail_loaded + 8 cycles
// Every PulseChannel runs this same program and all of them are enabled on the
// same cycle (pio_enable_sm_multi_mask_in_sync(): pio0 and pio1 in one CTRL write), so
// the constant 7 cancels between channels:
//   CH2 rise - CH1 rise = delay_loaded(CH2) - delay_loaded(CH1)
// (An earlier version subtracted the 2 fixed cycles before the SET from every
// channel; CH1's delay of 0 could not go negative, so CH2 fired 2 cycles = 13.3 ns
// early.)
//
// Common lead. A delay word cannot be negative, and the External Sync Out channel
// (GP9 -> U19 -> J12, board Rev 3) must be able to rise BEFORE the camera trigger. So
// every channel gets the same lead of kExtSyncLeadCycles (K = 8) added to its delay
// word, and the External Sync Out channel gets K + offset, offset = -K .. +K cycles:
//   CH1, camera trigger  delay_loaded = K
//   CH2                  delay_loaded = K + DELAY
//   pixel-reset gate     delay_loaded = K + reset start
//   External Sync Out    delay_loaded = K + offset
// K cancels between CH1, CH2, the trigger and the gate, so their relative timing is as
// without it. It costs K cycles of the period in every fit check (see "limits"), and
// the first pulses after a start come K cycles later. pulseOutputCycles() is the one
// place that adds K.

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstdio>

// ---------------------------------------------------------------- limits
// No laser-driver ratings are imposed: pulse width and duty depend on the attached
// driver, and the unit is used with more than one. The firmware enforces what the
// PIO programs physically need: widths of >= kPulseMinWidthCycles (20 ns at 150 MHz),
// DELAY + WIDTH and MARKERWIDTH fitting in the period less kChannelMinLowCycles (13 =
// the 5 fixed low cycles of the program + the common lead of 8), the SYNC clock-divider range,
// and with OUTPut:COMBine ON (both pulses on both outputs, sharing the pins) DELAY >= WIDTH +
// 1 cycle so the two pulses never touch. It adds TWO rules that the PIO does not need:
// pulse pairs stay apart, DELAY <= 1/FREQ - 2 x WIDTH, so CH2 ends at least one WIDTH
// before the next CH1 rises; and the marker is at most 50 % duty, 2 x MARKERWIDTH <=
// 1/FREQ, to protect R30 of the J12 output (External Sync Out) against a shorted BNC.
//
// Camera trigger source (OUTPut:TRIGger:SOURce, TRIGSOURCE). Board Rev 3 has no trigger
// jumper: GP11 drives the camera trigger buffers, and the firmware chooses what it carries.
//   MARKer (0): a pulse of MARKERWIDTH with every pulse pair, rising with CH1.
//   CH1    (1): a copy of the CH1 laser pulse: same rise, WIDTH wide, one per pulse pair
//               (also with COMBINE on).
//               MARKERWIDTH is then not used and not checked. J12's duty is <= 50 %
//               from the pulse-pair rule (2 x WIDTH <= 1/FREQ - DELAY).
// Both run only while the laser pads carry pulses (ARMED and past the restart hold-off);
// otherwise the pin is LOW. The one exception is the J12 self-calibration (extsync_cal.h):
// it puts its own pulses on the trigger and on J12 while DISARMED.
//
// Pixel-reset gate (PIXel:GATE ARMed / ALWays): a fourth state machine runs the same pulse
// program on GP16, whose output is INVERTED in the GPIO block, so its "pulse" is the
// camera pixel reset (TDRSTN low). Every period it asserts reset PIXLAG after the
// last laser pulse falls (CH1 rise + DELAY + WIDTH + PIXLAG) and releases it PIXLEAD
// before the next CH1 rise; the pixels are free for the whole pulse pair. The
// program needs PIXLEAD >= kPixGateMinLeadCycles (13) and a reset of >=
// kPulseMinWidthCycles (3) per period.
//
// External Sync Out (OUTPut:EXTSync:OFFSet, EXTSYNCOFFSET): a fifth state machine, on
// pio1, runs the pulse program on GP9. It always carries what the camera trigger carries
// (same source, width and gating), offset cycles after (+) or before (-) it. The offset
// must realize within +-kExtSyncLeadCycles, and a positive offset takes that many more
// cycles from the largest trigger width (MARKERWIDTH, or WIDTH with the CH1 source) that
// fits.
constexpr uint32_t kSyncHz = 1000000;

// ---------------------------------------------------------------- parameters
struct PulseParams {
    uint32_t freqHz = 1000;         // pulse-pair repetition frequency
    uint32_t widthNs = 100;         // CH1/CH2 pulse width (inside every attached laser driver's range)
    uint32_t delayNs = 10000;       // CH2-after-CH1 delay (rising edge to rising edge)
    uint32_t markerWidthNs = 2000;  // marker pulse width
    uint32_t combine = 0;           // 0: CH1 -> LASER 1, CH2 -> LASER 2. 1: both pulses on BOTH outputs
    uint32_t pixGate = 0;           // camera pixel reset between pulse pairs: 0 off, 1 while ARMED, 2 always
    uint32_t pixLeadNs = 10000;     // pixels released this long before CH1 rises
    uint32_t pixLagNs = 100000;     // pixels reset again this long after the last laser pulse falls
    uint32_t trigSource = 0;        // camera trigger (GP11) and J12 carry: 0 the marker, 1 a copy of the CH1 pulse
    // External Sync Out (GP9 -> J12) edge minus the camera trigger edge (GP11) at the Pico
    // pins, signed: > 0 = J12 later. In femtoseconds: the value as sent, so that it is
    // rounded only once, to whole cycles (extSyncOffsetCycles()). A per-board calibration:
    // *RST keeps it, and it is stored in flash (cal_store.h).
    int64_t extSyncOffsetFs = 0;
};

// What the hardware actually produces for a PulseParams, in PIO clock cycles.
struct RealizedTiming {
    uint32_t clkHz = 0;               // 0 = nothing realized yet
    uint32_t periodCycles = 0;        // CH1/CH2 period
    uint32_t widthCycles = 0;         // CH1/CH2 high time
    uint32_t delayCycles = 0;         // CH2 rising edge minus CH1 rising edge, exactly
    uint32_t markerWidthCycles = 0;   // MARKERWIDTH, realized (shown even while the trigger source is CH1)
    uint32_t syncDiv = 0;             // SYNC clock-generator divider, 16.16 fixed point (clk_gpout)
    uint32_t combine = 0;             // 1: CH1 and CH2 pulses both drive both laser outputs
    uint32_t pixGate = 0;             // 0 off, 1 while ARMED, 2 always
    uint32_t pixLeadCycles = 0;       // PIXLEAD, realized (shown even while the gate is off)
    uint32_t pixLagCycles = 0;        // PIXLAG, realized
    uint32_t pixResetStartCycles = 0; // reset asserted this long after CH1 rises (gate SM delay); 0 = gate off
    uint32_t pixResetCycles = 0;      // reset length per period (gate SM high time); 0 = gate off
    uint32_t trigSource = 0;          // 0: the trigger is the marker; 1: a copy of the CH1 pulse
    uint32_t trigWidthCycles = 0;     // high time of the trigger and of External Sync Out; they rise with CH1
    int32_t extSyncOffsetCycles = 0;  // External Sync Out rise minus trigger rise, -K .. +K
};

// ---------------------------------------------------------------- pulse program
constexpr uint32_t kPulseMinWidthCycles = 3;       // SET 1; MOV X,Y; JMP X-- (X=0)
constexpr uint32_t kPulseFixedOverheadCycles = 8;  // non-loop instructions per period
// Shortest low time per period: the fixed instructions outside the high time, with
// the delay and tail loops at 0. So every channel needs period >= width + this.
constexpr uint32_t kPulseMinLowCycles = kPulseFixedOverheadCycles - kPulseMinWidthCycles;  // 5
// Common lead K added to every channel's delay word, and the range of the External
// Sync Out offset in cycles (see the cycle model at the top of this file).
constexpr uint32_t kExtSyncLeadCycles = 8;
// Low cycles every channel needs per period besides its own delay and width: the fixed
// low-time instructions and the common lead. So DELAY + WIDTH <= period - this.
constexpr uint32_t kChannelMinLowCycles = kPulseMinLowCycles + kExtSyncLeadCycles;  // 13
// The gate releases the pixels PIXLEAD before the next CH1 rise. From its fall to that
// rise lie its tail loop, the fixed low-time instructions and CH1's lead (its tail word
// is PIXLEAD - this), so PIXLEAD needs the same minimum.
constexpr uint32_t kPixGateMinLeadCycles = kChannelMinLowCycles;

// One channel's timing in state-machine clock cycles.
struct PulseCycles {
    uint32_t period;  // rising edge to rising edge, the same for every period
    uint32_t delay;   // the delay word: the rising edge comes this long after cycle 7 of the common start
    uint32_t width;   // high time, >= kPulseMinWidthCycles
};

// The three TX FIFO words the program pulls in its preamble.
struct PulseWords {
    uint32_t delay;
    uint32_t width;
    uint32_t tail;
};

enum class PulseFit : uint8_t {
    Ok,
    WidthTooShort,  // width < kPulseMinWidthCycles
    DoesNotFit,     // delay word + width + 5 > period
};

// ns -> nearest whole cycle (a tie rounds up). Exact for any 32-bit ns and clk_hz.
inline uint64_t pulseNsToCycles(uint64_t ns, uint32_t clk_hz) {
    return (ns * clk_hz + 500000000ULL) / 1000000000ULL;
}

// Repetition frequency -> nearest whole period in cycles (a tie rounds up).
// Returns 0 for freq_hz == 0.
inline uint64_t pulseHzToCycles(uint32_t freq_hz, uint32_t clk_hz) {
    return freq_hz ? ((uint64_t)clk_hz + freq_hz / 2) / freq_hz : 0;
}

// Feasibility check and FIFO words for one channel. Shared by realizeTiming()
// and PulseChannel::configure(), so both always agree. A tail of 0 is legal:
// the period is still exact.
inline PulseFit computePulseCounts(const PulseCycles &t, PulseWords *out) {
    if (t.width < kPulseMinWidthCycles) {
        return PulseFit::WidthTooShort;
    }
    const uint64_t widthLoaded = (uint64_t)t.width - kPulseMinWidthCycles;
    const uint64_t used = (uint64_t)t.delay + widthLoaded + kPulseFixedOverheadCycles;
    if (used > t.period) {
        return PulseFit::DoesNotFit;
    }
    if (out) {
        out->delay = t.delay;
        out->width = (uint32_t)widthLoaded;
        out->tail = (uint32_t)(t.period - used);
    }
    return PulseFit::Ok;
}

// Largest delay word that still fits with this width and period (cycles), or negative if
// none does.
inline int64_t pulseMaxDelayCycles(uint32_t period, uint32_t width) {
    if (width < kPulseMinWidthCycles) return -1;
    return (int64_t)period - (int64_t)(width - kPulseMinWidthCycles) - (int64_t)kPulseFixedOverheadCycles;
}

// The External Sync Out offset (femtoseconds, signed) in whole cycles: the nearest cycle,
// and a tie (exactly half a cycle) rounds away from 0, as the other fields round a tie up.
// This is the only rounding of the offset. False if it realizes outside
// +-kExtSyncLeadCycles; *cycles (may be nullptr) is then left as it was. Exact for any
// 64-bit value and clk_hz (no overflow).
inline bool extSyncOffsetCycles(int64_t offsetFs, uint32_t clk_hz, int32_t *cycles) {
    const bool neg = offsetFs < 0;
    const uint64_t a = neg ? 0 - (uint64_t)offsetFs : (uint64_t)offsetFs;  // |offset|, also for INT64_MIN
    // a * clk / 1e15 cycles, with a = q * 1e9 + r: q * clk is in units of 1e-6 cycle.
    const uint64_t q = a / 1000000000ULL, r = a % 1000000000ULL;
    const uint64_t micro = q * clk_hz;  // < 2^64: q < 2^34 and clk_hz < 2^32
    if (micro >= (uint64_t)(kExtSyncLeadCycles + 1) * 1000000ULL) {
        return false;  // more than K + 1 cycles
    }
    // < 9e15 + 4.3e18 + 5e14: fits in 64 bits.
    const uint64_t c = (micro * 1000000000ULL + r * clk_hz + 500000000000000ULL) / 1000000000000000ULL;
    if (c > kExtSyncLeadCycles) {
        return false;
    }
    if (cycles) *cycles = neg ? -(int32_t)c : (int32_t)c;
    return true;
}

// ---------------------------------------------------------------- sync clock
// SYNC is not a PIO program: the RP2350 clock generator (clk_gpout, sync_clock.cpp)
// divides clk_sys straight onto the pin. Its divider is 16.16 fixed point:
// div = round(clk * 65536 / f), INT = div >> 16 (1..65535), FRAC = div & 0xFFFF.
// At 150 MHz div = 150 exactly, at 300 MHz 300 (FRAC 0): an exact, jitter-free 1 MHz square wave,
// 50 % duty (DC50 also squares up odd divisors). A nonzero FRAC gives the right
// average frequency with one clk_sys period of edge jitter.
constexpr uint32_t kSyncMinDiv = 1u << 16;                 // INT 1, FRAC 0
constexpr uint32_t kSyncMaxDiv = (65535u << 16) | 0xFFFFu;  // INT 65535, FRAC 65535

inline uint64_t syncDivFor(uint32_t clk_hz) {
    return ((uint64_t)clk_hz * 65536u + kSyncHz / 2) / kSyncHz;
}

// ---------------------------------------------------------------- formatting
// Writes num/den as a decimal with exactly 3 fractional digits, rounding half
// up, e.g. "1000.000". Needs den > 0 and den < 1.8e16. Uses no printf, since
// newlib-nano's printf has no 64-bit conversions. Truncates to fit len.
inline void pulseFormatFixed3(uint64_t num, uint64_t den, char *buf, size_t len) {
    if (den == 0) {
        if (len) buf[0] = '\0';
        return;
    }
    uint64_t whole = num / den;
    uint64_t frac = ((num % den) * 1000ULL + den / 2) / den;
    if (frac >= 1000) {
        ++whole;
        frac -= 1000;
    }
    char tmp[32];
    char *p = tmp + sizeof(tmp);
    *--p = '\0';
    for (int i = 0; i < 3; ++i) {
        *--p = (char)('0' + frac % 10);
        frac /= 10;
    }
    *--p = '.';
    do {
        *--p = (char)('0' + whole % 10);
        whole /= 10;
    } while (whole);
    if (len == 0) return;
    size_t n = 0;
    while (p[n] != '\0' && n + 1 < len) {
        buf[n] = p[n];
        ++n;
    }
    buf[n] = '\0';
}

// Realized duration of `cycles` in ns, 3 decimals ("6.667"). Valid for cycles < 1.8e10.
inline void pulseFormatNs(uint64_t cycles, uint32_t clk_hz, char *buf, size_t len) {
    pulseFormatFixed3(cycles * 1000000000ULL, clk_hz, buf, len);
}

// Realized repetition frequency for a period of `periodCycles`, in Hz, 3 decimals.
inline void pulseFormatHz(uint64_t periodCycles, uint32_t clk_hz, char *buf, size_t len) {
    pulseFormatFixed3(clk_hz, periodCycles, buf, len);
}

// ---------------------------------------------------------------- validation
// Turns a parameter set into exact cycle counts and runs every check on the
// REALIZED values, without touching hardware. The camera trigger marks every pulse
// pair: it runs at exactly periodCycles, starting with CH1, so it rises with every CH1
// pulse for every FREQ.
// Returns nullptr and fills *rt on success, otherwise a short reason (valid
// until the next call).
inline const char *realizeTiming(const PulseParams &p, uint32_t clk, RealizedTiming *rt) {
    static char why[160];
    char a[32];
    if (p.freqHz == 0) {
        return "value must be > 0";
    }
    if (p.combine > 1) {
        return "COMBINE must be 0 (split) or 1 (both pulses on both outputs)";
    }
    if (p.trigSource > 1) {
        return "TRIGSOURCE must be 0 (the marker) or 1 (a copy of the CH1 pulse)";
    }
    const bool markerUsed = p.trigSource == 0;
    const uint64_t period = pulseHzToCycles(p.freqHz, clk);
    if (period == 0 || period > 0xFFFFFFFFULL) {
        return "FREQ out of range";
    }
    // ns < 2^32 always gives < 2^32 cycles at clk < 1 GHz.
    const uint32_t width = (uint32_t)pulseNsToCycles(p.widthNs, clk);
    const uint32_t delay = (uint32_t)pulseNsToCycles(p.delayNs, clk);
    const uint32_t markerWidth = (uint32_t)pulseNsToCycles(p.markerWidthNs, clk);
    int32_t extOffset = 0;
    if (!extSyncOffsetCycles(p.extSyncOffsetFs, clk, &extOffset)) {
        pulseFormatNs(kExtSyncLeadCycles, clk, a, sizeof(a));
        snprintf(why, sizeof(why), "EXTSYNCOFFSET must be within +-%lu cycles (+-%s ns)",
                 (unsigned long)kExtSyncLeadCycles, a);
        return why;
    }

    if (width < kPulseMinWidthCycles || (markerUsed && markerWidth < kPulseMinWidthCycles)) {
        pulseFormatNs(kPulseMinWidthCycles, clk, a, sizeof(a));
        snprintf(why, sizeof(why), "%s realizes below the %lu-cycle minimum (%s ns)",
                 width < kPulseMinWidthCycles ? "WIDTH" : "MARKERWIDTH",
                 (unsigned long)kPulseMinWidthCycles, a);
        return why;
    }
    // COMBINE: both state machines write the same two pins, and a pin keeps the last
    // level written. If CH2 rose before CH1 fell, CH1's fall would cut CH2's pulse
    // off (DELAY == WIDTH merges them into one). So CH2 may rise no earlier than one
    // cycle after CH1 falls: DELAY >= WIDTH + 1 cycle, i.e. any low gap > 0. (The gap
    // from CH2's fall to the next CH1 rise is >= kChannelMinLowCycles by the check below.)
    // Both delay words carry the same lead, so it does not enter this rule.
    if (p.combine && delay < width + 1) {
        pulseFormatNs(width + 1, clk, a, sizeof(a));
        snprintf(why, sizeof(why), "COMBINE needs DELAY > WIDTH so the two pulses stay separate (min DELAY %s ns)", a);
        return why;
    }
    // Two upper limits on DELAY; the reply names the one that applies:
    //  - pulse pairs stay separated: CH2 ends at least one WIDTH before the next pair's
    //    CH1 rises, DELAY <= period - 2 x WIDTH (the firmware's own rule, see "limits");
    //  - the program itself, with the common lead in CH2's delay word:
    //    DELAY <= period - WIDTH - kChannelMinLowCycles, the tighter one only while
    //    WIDTH < kChannelMinLowCycles.
    // Passing them also makes CH1 (DELAY 0) and CH2 fit the pulse program, so neither
    // needs a computePulseCounts() check here.
    {
        const int64_t pairLimit = (int64_t)period - 2 * (int64_t)width;
        const int64_t pioLimit = pulseMaxDelayCycles((uint32_t)period, width) - (int64_t)kExtSyncLeadCycles;
        const bool pioBinds = pioLimit < pairLimit;
        const int64_t maxDelay = pioBinds ? pioLimit : pairLimit;
        if (maxDelay < 0) {
            if (pioBinds) {
                snprintf(why, sizeof(why), "WIDTH does not fit in the period (WIDTH <= 1/FREQ - %lu cycles)",
                         (unsigned long)kChannelMinLowCycles);
                return why;
            }
            return "WIDTH too long for the period: 2 x WIDTH must fit in 1/FREQ";
        }
        if ((int64_t)delay > maxDelay) {
            pulseFormatNs((uint64_t)maxDelay, clk, a, sizeof(a));
            if (pioBinds) {
                snprintf(why, sizeof(why),
                         "DELAY + WIDTH must fit in the period (DELAY <= 1/FREQ - WIDTH - %lu cycles); max DELAY %s ns",
                         (unsigned long)kChannelMinLowCycles, a);
            } else {
                snprintf(why, sizeof(why),
                         "DELAY must leave >= WIDTH before the next pulse pair (DELAY <= 1/FREQ - 2 x WIDTH); max DELAY %s ns",
                         a);
            }
            return why;
        }
    }

    // The camera trigger (delay word K) and External Sync Out (delay word K + offset) carry
    // the same pulse: MARKERWIDTH wide (TRIGSOURCE 0) or WIDTH wide (TRIGSOURCE 1).
    const uint32_t extLate = extOffset > 0 ? (uint32_t)extOffset : 0;
    if (markerUsed) {
        // Two upper limits on MARKERWIDTH; the reply names the one that applies:
        //  - 50 % duty: 2 x MARKERWIDTH <= period (the firmware's own rule). J12 (External
        //    Sync Out) carries the pulse through U19 and R30 68 ohm 2 W; held high into a
        //    shorted BNC, R30 takes up to 2.16 W, so the duty cap keeps its average
        //    <= 1.08 W.
        //  - the program itself: MARKERWIDTH <= period - kChannelMinLowCycles for the
        //    trigger, and <= period - kChannelMinLowCycles - offset for External Sync Out,
        //    the tighter of the two for an offset > 0. Tighter than the duty rule only for
        //    short periods (under 26 cycles at offset 0).
        // Passing them makes both channels fit the pulse program.
        const int64_t dutyLimit = (int64_t)(period / 2);
        const int64_t pioLimit = (int64_t)period - (int64_t)kChannelMinLowCycles - (int64_t)extLate;
        const bool pioBinds = pioLimit < dutyLimit;
        if ((int64_t)markerWidth > (pioBinds ? pioLimit : dutyLimit)) {
            if (pioBinds) {
                pulseFormatNs(pioLimit > 0 ? (uint64_t)pioLimit : 0, clk, a, sizeof(a));
                snprintf(why, sizeof(why),
                         "MARKERWIDTH must fit in the period (MARKERWIDTH <= 1/FREQ - %lu cycles%s); max MARKERWIDTH %s ns",
                         (unsigned long)(kChannelMinLowCycles + extLate), extLate ? " with this EXTSYNCOFFSET" : "", a);
            } else {
                pulseFormatNs((uint64_t)dutyLimit, clk, a, sizeof(a));
                snprintf(why, sizeof(why),
                         "MARKERWIDTH must be <= half the period (2 x MARKERWIDTH <= 1/FREQ); max MARKERWIDTH %s ns", a);
            }
            return why;
        }
    } else {
        // The trigger is CH1's own load, which fits (above). J12's duty is <= 50 % from the
        // pulse-pair rule: 2 x WIDTH <= period - DELAY. Left to check: External Sync Out
        // with an offset > 0 fits the program, WIDTH <= period - kChannelMinLowCycles -
        // offset. (CH2 already needs WIDTH <= period - kChannelMinLowCycles - DELAY, so
        // this can bind only while DELAY < offset.)
        const int64_t pioLimit = (int64_t)period - (int64_t)kChannelMinLowCycles - (int64_t)extLate;
        if ((int64_t)width > pioLimit) {
            pulseFormatNs(pioLimit > 0 ? (uint64_t)pioLimit : 0, clk, a, sizeof(a));
            snprintf(why, sizeof(why),
                     "WIDTH must fit in the period with this EXTSYNCOFFSET (WIDTH <= 1/FREQ - %lu cycles); max WIDTH %s ns",
                     (unsigned long)(kChannelMinLowCycles + extLate), a);
            return why;
        }
    }

    // Pixel-reset gate: reset from DELAY + WIDTH + PIXLAG after CH1 (the last laser pulse
    // falls at DELAY + WIDTH in both COMBINE modes) until PIXLEAD before the next CH1.
    if (p.pixGate > 2) {
        return "PIXGATE must be 0 (off), 1 (pixel reset between pulse pairs while ARMED) or 2 (always)";
    }
    const uint64_t pixLead = pulseNsToCycles(p.pixLeadNs, clk);
    const uint64_t pixLag = pulseNsToCycles(p.pixLagNs, clk);
    uint64_t pixStart = 0, pixReset = 0;
    if (p.pixGate) {
        if (pixLead < kPixGateMinLeadCycles) {
            pulseFormatNs(kPixGateMinLeadCycles, clk, a, sizeof(a));
            snprintf(why, sizeof(why), "PIXLEAD realizes below the %lu-cycle minimum (%s ns)",
                     (unsigned long)kPixGateMinLeadCycles, a);
            return why;
        }
        pixStart = (uint64_t)delay + width + pixLag;
        if (pixStart + kPulseMinWidthCycles + pixLead > period) {
            const int64_t maxLag = (int64_t)period - (int64_t)kPulseMinWidthCycles - (int64_t)pixLead -
                                   (int64_t)delay - (int64_t)width;
            if (maxLag < 0) {
                return "PIXLEAD + DELAY + WIDTH leave no time to reset the pixels in 1/FREQ: "
                       "lower PIXLEAD or FREQ";
            }
            pulseFormatNs((uint64_t)maxLag, clk, a, sizeof(a));
            snprintf(why, sizeof(why),
                     "PIXLEAD + DELAY + WIDTH + PIXLAG must leave >= %lu cycles of pixel reset in 1/FREQ; "
                     "max PIXLAG %s ns", (unsigned long)kPulseMinWidthCycles, a);
            return why;
        }
        // Fits the pulse program: reset >= kPulseMinWidthCycles (checked just above), and
        // with the delay word K + pixStart the tail word is PIXLEAD - kPixGateMinLeadCycles
        // >= 0.
        pixReset = period - pixLead - pixStart;
    }

    const uint64_t syncDiv = syncDivFor(clk);
    if (syncDiv < kSyncMinDiv || syncDiv > kSyncMaxDiv) {
        snprintf(why, sizeof(why), "fixed %lu Hz SYNC is out of range for the system clock", (unsigned long)kSyncHz);
        return why;
    }

    rt->clkHz = clk;
    rt->periodCycles = (uint32_t)period;
    rt->widthCycles = width;
    rt->delayCycles = delay;
    rt->markerWidthCycles = markerWidth;
    rt->syncDiv = (uint32_t)syncDiv;
    rt->combine = p.combine;
    rt->pixGate = p.pixGate;
    rt->pixLeadCycles = (uint32_t)std::min<uint64_t>(pixLead, 0xFFFFFFFFULL);
    rt->pixLagCycles = (uint32_t)std::min<uint64_t>(pixLag, 0xFFFFFFFFULL);
    rt->pixResetStartCycles = (uint32_t)pixStart;
    rt->pixResetCycles = (uint32_t)pixReset;
    rt->trigSource = p.trigSource;
    rt->trigWidthCycles = markerUsed ? markerWidth : width;
    rt->extSyncOffsetCycles = extOffset;
    return nullptr;
}

// ---------------------------------------------------------------- channel loads
// What each pulse state machine is loaded with for a RealizedTiming: the one place that
// adds the common lead. Used by src/main.cpp and by tools/timing_check/harness.cpp, so
// the checked words are the loaded words. PixGate is meaningful only while rt.pixGate
// is not 0. Every result fits the pulse program for an rt that realizeTiming() accepted.
enum class PulseOutput : uint8_t { Ch1, Ch2, Trigger, PixGate, ExtSync };

inline PulseCycles pulseOutputCycles(const RealizedTiming &rt, PulseOutput out) {
    const uint32_t k = kExtSyncLeadCycles;
    switch (out) {
        case PulseOutput::Ch1: return PulseCycles{rt.periodCycles, k, rt.widthCycles};
        case PulseOutput::Ch2: return PulseCycles{rt.periodCycles, k + rt.delayCycles, rt.widthCycles};
        case PulseOutput::Trigger: return PulseCycles{rt.periodCycles, k, rt.trigWidthCycles};  // every pulse pair
        case PulseOutput::PixGate: return PulseCycles{rt.periodCycles, k + rt.pixResetStartCycles, rt.pixResetCycles};
        case PulseOutput::ExtSync:
            return PulseCycles{rt.periodCycles, (uint32_t)((int32_t)k + rt.extSyncOffsetCycles), rt.trigWidthCycles};
    }
    return PulseCycles{0, 0, 0};
}

// True if the state machine of `out` runs in a pulse train of `rt`. lasersLive: the laser
// pads carry the train (ARMED, restart hold-off over). CH1 and CH2 always run (behind
// the closed laser gate while not live). The trigger and External Sync Out run only with
// live lasers, for both trigger sources. The pixel-reset gate runs always under PIXGATE 2
// and only with live lasers under PIXGATE 1. A channel that does not run is halted with
// its output latch LOW.
inline bool pulseOutputRuns(const RealizedTiming &rt, PulseOutput out, bool lasersLive) {
    switch (out) {
        case PulseOutput::Ch1:
        case PulseOutput::Ch2: return true;
        case PulseOutput::Trigger:
        case PulseOutput::ExtSync: return lasersLive;
        case PulseOutput::PixGate: return rt.pixGate == 2 || (rt.pixGate == 1 && lasersLive);
    }
    return false;
}

// A signed cycle count in ns, 3 decimals ("-13.333").
inline void pulseFormatSignedNs(int64_t cycles, uint32_t clk_hz, char *buf, size_t len) {
    if (cycles < 0 && len > 1) {
        *buf++ = '-';
        --len;
    }
    pulseFormatNs((uint64_t)(cycles < 0 ? -cycles : cycles), clk_hz, buf, len);
}

// ---------------------------------------------------------------- restart decisions
// Used by src/main.cpp and by the host simulator (tools/piebv_sim), so the two cannot drift.

// True if `b` loads different cycle counts or a different pin mode into the pulse state
// machines than `a`, i.e. applying `b` over `a` needs a restart. SYNC (syncDiv) is not
// part of it. PIXLEAD/PIXLAG act only through pixResetStart/pixReset, which are 0 while
// the gate is off, so they then restart nothing. MARKERWIDTH acts only through
// trigWidthCycles, so it restarts nothing while the trigger source is CH1.
inline bool pulseLoadDiffers(const RealizedTiming &a, const RealizedTiming &b) {
    return a.combine != b.combine || a.periodCycles != b.periodCycles || a.widthCycles != b.widthCycles ||
           a.delayCycles != b.delayCycles || a.trigSource != b.trigSource || a.trigWidthCycles != b.trigWidthCycles ||
           a.pixGate != b.pixGate ||
           a.pixResetStartCycles != b.pixResetStartCycles || a.pixResetCycles != b.pixResetCycles ||
           a.extSyncOffsetCycles != b.extSyncOffsetCycles;
}

// Restart hold-off in us: the longer of the last and the new laser period, rounded up
// to whole us, + 1 us for the 1 us resolution of the two timestamps it is measured
// between. So the real elapsed time is always >= the full period.
inline uint64_t restartHoldUs(uint32_t lastPeriodCycles, uint32_t newPeriodCycles, uint32_t clk_hz) {
    const uint64_t holdCycles = std::max(lastPeriodCycles, newPeriodCycles);
    return (holdCycles * 1000000ULL + clk_hz - 1) / clk_hz + 1;
}
