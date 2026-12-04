// Host harness for the REAL firmware timing header (src/pulse_timing.h).
// Reads "clk freq width delay mwidth [combine [pixgate pixlead pixlag [trigsource extoffset]]]"
// lines (extoffset: signed fs, 1e-6 ns, the unit of PulseParams) and prints the realized cycles, formatted values and FIFO
// words in the format the check_*.py scripts expect. The words are those of
// pulseOutputCycles(), i.e. what main.cpp loads, the common lead included. Fields of an
// OK line (0 = "OK"):
//    1-5   period width delay period markerwidth (cycles; the trigger period is the pulse period)
//    6-9   FREQ, WIDTH, DELAY, MARKERWIDTH formatted
//   10-18  CH1, CH2 and trigger words (delay width tail each)
//   19-20  SYNC divider and frequency
//   21-25  pixResetStart pixReset, gate words (all 0 while PIXGATE is 0)
//   26-28  trigSource trigWidth extOffset (cycles, signed)
//   29-31  External Sync Out words
//   32     extOffset formatted (signed ns)
//   33-34  run masks while DISARMED and while the lasers are live (pulseOutputRuns()):
//          bit 0 CH1, 1 CH2, 2 trigger, 3 pixel gate, 4 External Sync Out
#include <cstdio>
#include <cstdint>
#include "../../src/pulse_timing.h"

int main() {
    char line[256];
    while (fgets(line, sizeof line, stdin)) {
        unsigned long clk, f, w, d, mw, cb = 0, pg = 0, pl = 10000, pa = 100000, ts = 0;
        long long eo = 0;
        int n = sscanf(line, "%lu %lu %lu %lu %lu %lu %lu %lu %lu %lu %lld", &clk, &f, &w, &d, &mw, &cb, &pg, &pl, &pa,
                       &ts, &eo);
        if (n < 5) continue;
        PulseParams p;
        p.freqHz = (uint32_t)f; p.widthNs = (uint32_t)w; p.delayNs = (uint32_t)d;
        p.markerWidthNs = (uint32_t)mw;
        p.combine = (uint32_t)cb;
        p.pixGate = (uint32_t)pg; p.pixLeadNs = (uint32_t)pl; p.pixLagNs = (uint32_t)pa;
        p.trigSource = (uint32_t)ts; p.extSyncOffsetFs = (int64_t)eo;
        RealizedTiming rt;
        const char *why = realizeTiming(p, (uint32_t)clk, &rt);
        if (why) { printf("ERR %s\n", why); continue; }
        char a[32], b[32], c[32], e[32], s[32];
        pulseFormatHz(rt.periodCycles, rt.clkHz, a, sizeof a);
        pulseFormatNs(rt.widthCycles, rt.clkHz, b, sizeof b);
        pulseFormatNs(rt.delayCycles, rt.clkHz, c, sizeof c);
        pulseFormatNs(rt.markerWidthCycles, rt.clkHz, e, sizeof e);
        // Realized SYNC frequency, clk * 65536 / div (the firmware no longer prints it).
        pulseFormatFixed3((uint64_t)rt.clkHz * 65536u, rt.syncDiv, s, sizeof s);
        char o[32];
        pulseFormatSignedNs(rt.extSyncOffsetCycles, rt.clkHz, o, sizeof o);
        // Every load must fit: realizeTiming() accepted it, so configure() must too.
        PulseWords w1{0, 0, 0}, w2{0, 0, 0}, w3{0, 0, 0}, wg{0, 0, 0}, we{0, 0, 0};
        bool fit = computePulseCounts(pulseOutputCycles(rt, PulseOutput::Ch1), &w1) == PulseFit::Ok &&
                   computePulseCounts(pulseOutputCycles(rt, PulseOutput::Ch2), &w2) == PulseFit::Ok &&
                   computePulseCounts(pulseOutputCycles(rt, PulseOutput::Trigger), &w3) == PulseFit::Ok &&
                   computePulseCounts(pulseOutputCycles(rt, PulseOutput::ExtSync), &we) == PulseFit::Ok;
        if (rt.pixGate) {
            fit = fit && computePulseCounts(pulseOutputCycles(rt, PulseOutput::PixGate), &wg) == PulseFit::Ok;
        }
        if (!fit) { printf("BAD accepted, but a channel does not fit the pulse program\n"); continue; }
        unsigned run[2] = {0, 0};
        const PulseOutput outs[] = {PulseOutput::Ch1, PulseOutput::Ch2, PulseOutput::Trigger, PulseOutput::PixGate,
                                    PulseOutput::ExtSync};
        for (int live = 0; live < 2; ++live) {
            for (unsigned i = 0; i < 5; ++i) {
                if (pulseOutputRuns(rt, outs[i], live != 0)) run[live] |= 1u << i;
            }
        }
        printf("OK %u %u %u %u %u %s %s %s %s %u %u %u %u %u %u %u %u %u %u %s %u %u %u %u %u %u %u %d %u %u %u %s %u %u\n",
               rt.periodCycles, rt.widthCycles, rt.delayCycles, rt.periodCycles, rt.markerWidthCycles, a, b, c, e,
               w1.delay, w1.width, w1.tail, w2.delay, w2.width, w2.tail, w3.delay, w3.width, w3.tail, rt.syncDiv, s,
               rt.pixResetStartCycles, rt.pixResetCycles, wg.delay, wg.width, wg.tail, rt.trigSource,
               rt.trigWidthCycles, rt.extSyncOffsetCycles, we.delay, we.width, we.tail, o, run[0], run[1]);
    }
}
