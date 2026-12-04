// PiEBV simulator: the REAL firmware command protocol on a host computer.
//
// Compiles the unmodified src/protocol.cpp and src/pulse_timing.h against a small
// fake of the arduino-pico core (fake/), and emulates the hooks src/main.cpp installs
// (arming, the restart hold-off, applying a parameter set), with the PIO hardware
// calls removed. It reads the serial byte stream on stdin and writes the replies to
// stdout, so every reply, error message and realized value is exactly what the board
// prints. The PiEBV web GUI (tools/piebv_gui) starts it when you choose "Simulator".
//
// It is a protocol simulator only: nothing is timed, and the reset registers in the
// DIAGnostic queries are placeholders. Keep the hook emulation in step with src/main.cpp.
//
// Wi-Fi: the SYSTem:COMMunicate:WLAN commands run as on the board's USB port, but there
// is no radio. The set-up lives in memory (nothing is stored between runs), and WLAN ON
// shows a joined network with a made-up address at once. Keep netInfo() in step with
// net::netInfo() in src/net_link.cpp.
//
// Board Rev 3: OUTPut:TRIGger:SOURce and OUTPut:EXTSync:OFFSet run as on the board, with
// the same limits (pulse_timing.h). There is no flash: the External Sync Out offset
// starts at 0 on every run, and a new offset is in use but not stored (error 101).
//
// J12 self-calibration (OUTPut:EXTSync:CALibrate): the real sweep, fit and report code
// (src/extsync_cal.h) on a synthetic phase detector (../extsync_cal_check/phase_model.h).
// The simulated board has J12 a fixed time after the camera trigger at offset 0.
//
// Options:
//   --overclock        the clock jumper fitted (clk_sys 300 MHz, clock_mode.h)
//   --j12-delay <ns>   J12 minus the camera trigger at offset 0, at the connectors (default 10.7;
//                      may be negative)
//   --no-12v           no 15 V supply: J12 does not pulse
//
// Build (any C++17 compiler), from this directory:
//   g++ -std=c++17 -O2 -I fake -I ../../src -o piebv_sim piebv_sim.cpp ../../src/protocol.cpp
//   (Windows: -o piebv_sim.exe; MSVC: cl /std:c++17 /EHsc /I fake /I ..\..\src piebv_sim.cpp ..\..\src\protocol.cpp)
#include "Arduino.h"
#include "../extsync_cal_check/phase_model.h"
#include "board.h"
#include "clock_mode.h"
#include "extsync_cal.h"
#include "protocol.h"
#include "pulse_timing.h"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <thread>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

FakeSerial Serial;

namespace {
const auto kStart = std::chrono::steady_clock::now();
uint64_t g_offsetUs = 0;  // fake_advance_us()
}  // namespace

uint64_t time_us_64() {
    return (uint64_t)std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now() - kStart)
               .count() + g_offsetUs;
}
void fake_advance_us(uint64_t us) { g_offsetUs += us; }

namespace {
uint32_t g_clk = kStandardClockHz;  // platformio.ini board_build.f_cpu; kOverclockHz with --overclock
ClockModeInfo g_clockMode{false, false, nullptr, 1100};  // as the board's pre-init hook leaves it (clock_mode.cpp)
constexpr uint32_t kWatchdogMs = 3000;

bool g_gateOpen = false;  // laser::gateIsOpen()
PulseParams g_params;
RealizedTiming g_rt;      // the timing of the parameter set in use
RealizedTiming g_loaded;  // what the pulse state machines hold now (the calibration loads its own set)
bool g_loadedLost = false;  // after a calibration, g_loaded was not g_rt again: a fault of this file
PhaseModel g_phase;       // the phase detector of the simulated board
Protocol g_protocol;

// stdin / stdout as the USB host link.
class StdioSink final : public ReplySink {
public:
    bool connected() override { return (bool)Serial; }
    int room() override { return Serial.availableForWrite(); }
    size_t write(const uint8_t *buf, size_t n) override { return Serial.write(buf, n); }
};
StdioSink g_sink;
ProtocolLink g_link(g_sink, true);

WifiConfig g_wifi;        // in memory only
bool g_wifiSaved = true;  // the set-up in use is the one of the next start: the empty one
bool g_pioReady = true;
bool g_configured = false;
bool g_armed = false;
char g_hwWhy[112] = "";
uint64_t g_quietSinceUs = 0;
uint32_t g_lastLaserPeriodCycles = 0;
bool g_startPending = false;
uint64_t g_startDueUs = 0;
uint32_t g_pendingPeriodCycles = 0;

uint32_t clkHz() { return g_clk; }

void closeLaserGate() {
    const bool wasOpen = g_gateOpen;
    g_gateOpen = false;
    if (wasOpen) g_quietSinceUs = time_us_64();
}

// main.cpp restartPulses(), without the PIO calls (so no load can fail here).
void restartPulses(const RealizedTiming &rt, bool lasersLive) {
    g_startPending = false;
    closeLaserGate();
    g_loaded = rt;
    if (!lasersLive) return;
    g_startDueUs = g_quietSinceUs + restartHoldUs(g_lastLaserPeriodCycles, rt.periodCycles, rt.clkHz);
    g_pendingPeriodCycles = rt.periodCycles;
    g_startPending = true;
}

void servicePendingStart() {
    if (!g_startPending || time_us_64() < g_startDueUs) return;
    g_startPending = false;
    g_gateOpen = true;
    g_lastLaserPeriodCycles = g_pendingPeriodCycles;
}

uint32_t startPendingUs() {
    if (!g_startPending) return 0;
    const uint64_t now = time_us_64();
    return now >= g_startDueUs ? 0u : (uint32_t)(g_startDueUs - now);
}

const char *setArmed(bool arm) {
    if (!arm) {
        closeLaserGate();
        g_startPending = false;
        g_armed = false;
        return nullptr;
    }
    if (!g_pioReady || !g_configured) return g_hwWhy[0] ? g_hwWhy : "refused: pulse outputs not running";
    if (g_armed) return nullptr;
    restartPulses(g_rt, true);
    g_armed = true;
    return nullptr;
}

bool isArmed() { return g_armed; }

// main.cpp applyPulseParams(), without the PIO and SYNC calls.
const char *applyPulseParams(const PulseParams &p, RealizedTiming *realized) {
    RealizedTiming rt;
    if (const char *why = realizeTiming(p, clkHz(), &rt)) return why;
    if (g_armed && g_configured && rt.combine != g_rt.combine) {
        return "DISARM first: OUTPut:COMBine changes what both laser outputs carry";
    }
    if (!g_pioReady) return "pio0 unavailable";
    if (!g_configured || pulseLoadDiffers(g_rt, rt)) restartPulses(rt, g_armed);
    g_rt = rt;
    g_configured = true;
    *realized = rt;
    return nullptr;
}

// main.cpp setExtSyncOffset(), without the flash.
const char *setExtSyncOffset(const PulseParams &p, RealizedTiming *realized, const char **notSaved) {
    *notSaved = nullptr;
    if (g_armed || g_startPending) {
        return "DISARM first: the flash write stops the command loop for a moment";
    }
    if (const char *why = applyPulseParams(p, realized)) return why;
    *notSaved = "simulator: nothing is stored";
    return nullptr;
}

// main.cpp CalBench, with the synthetic phase detector in place of the PIO and the ADC.
struct CalBench {
    const char *load(const RealizedTiming &rt) {
        closeLaserGate();
        g_loaded = rt;
        return nullptr;
    }
    double measure(bool first) {
        fake_advance_us(first ? kExtSyncCalFirstSettleUs : kExtSyncCalSettleUs);  // the time passes at once
        g_phase.periodCycles = (int)g_loaded.periodCycles;
        g_phase.widthCycles = (int)g_loaded.trigWidthCycles;
        return g_phase.read(g_loaded.extSyncOffsetCycles, 1e9 / clkHz(), (int)kExtSyncCalSamples);
    }
};

// main.cpp calibrateExtSync().
void calibrateExtSync(const PulseParams &user, PulseParams *result, RealizedTiming *realized, ExtSyncCalReport *rep) {
    auto fail = [rep](int code, const char *why) {
        rep->code = code;
        snprintf(rep->why, sizeof(rep->why), "%s", why);
    };
    if (g_armed || g_startPending) {
        return fail(-221, "DISARM first: the calibration puts its own pulses on the camera trigger and Sync Out");
    }
    if (!g_pioReady || !g_configured) {
        return fail(-240, g_hwWhy[0] ? g_hwWhy : "pulse outputs not running");
    }
    CalBench bench;
    double v[kExtSyncCalPoints];
    const char *sweepWhy = extSyncCalSweep(clkHz(), bench, v);
    restartPulses(g_rt, false);  // the user's pulse train again, whatever happened in the sweep
    if (sweepWhy) {
        return fail(-240, sweepWhy);
    }
    if (!extSyncCalEvaluate(v, clkHz(), kExtSyncCalBiasFs, rep)) {
        return;
    }
    PulseParams candidate = user;
    candidate.extSyncOffsetFs = -rep->delayFs;
    RealizedTiming rt;
    const char *notSaved = nullptr;
    if (const char *why = setExtSyncOffset(candidate, &rt, &notSaved)) {
        return fail(-221, why);
    }
    rep->notSaved = notSaved;
    *result = candidate;
    *realized = rt;
}

// main.cpp extSyncOffsetStored(): there is no flash.
bool extSyncOffsetStored() { return false; }

// net::netInfo(), with a radio that joins at once.
void netInfo(NetInfo *n) {
    n->state = g_wifi.enabled ? "CONNECTED" : "OFF";
    n->note = "";
    snprintf(n->ssid, sizeof(n->ssid), "%s", g_wifi.ssid);
    n->passSet = g_wifi.pass[0] != '\0';
    n->atPowerUp = g_wifi.enabled;
    n->saved = g_wifiSaved;
    n->macKnown = true;
    const uint8_t mac[6] = {0x02, 0, 0, 0, 0, 0x01};
    memcpy(n->mac, mac, sizeof(mac));
    snprintf(n->ip, sizeof(n->ip), "%s", g_wifi.enabled ? "192.0.2.10" : "");
    n->rssiKnown = g_wifi.enabled;
    n->rssi = -50;
    n->port = kNetPort;
    n->client[0] = '\0';
}

// main.cpp systemInfo(); the reset registers are placeholders.
void systemInfo(SystemInfo *s) {
    // A check of this file: the state machines hold the timing of the parameter set in
    // use (after a calibration: the user's pulse train was loaded again).
    g_loadedLost = g_loadedLost || (g_configured && pulseLoadDiffers(g_loaded, g_rt));
    snprintf(s->hw, sizeof(s->hw), "%s", g_hwWhy[0] ? g_hwWhy : g_loadedLost ? "simulator: the pulse train in use is not loaded" : "");
    s->startPendingUs = startPendingUs();
    s->clkHz = clkHz();
    BufPrint mode(s->clkMode, sizeof(s->clkMode));
    printClockMode(mode, g_clockMode);
    for (size_t n = strlen(s->clkMode); n && (s->clkMode[n - 1] == '\n' || s->clkMode[n - 1] == '\r'); --n) {
        s->clkMode[n - 1] = '\0';
    }
    s->vregMv = g_clockMode.vregMv;
    s->resetCause = "POWER_ON";
    s->wdReason = 0;
    s->chipReset = 0;
    s->wdtResets = 0;
    s->wdtMs = kWatchdogMs;
    s->uptimeUs = time_us_64();
}

void wifiGet(WifiConfig *cfg) { *cfg = g_wifi; }

// main.cpp wifiSet(), without the radio and the flash.
const char *wifiSet(const WifiConfig &cfg, const char **notSaved) {
    if (g_armed || g_startPending) {
        return "DISARM first: the radio start and the flash write stop the command loop for a moment";
    }
    g_wifiSaved = wifiConfigSame(cfg, WifiConfig{});  // net_link.cpp store(), with a flash that is always empty
    g_wifi = cfg;
    *notSaved = g_wifiSaved ? nullptr : "simulator: nothing is stored";
    return nullptr;
}

void identity(Identity *id) {
    id->model = "simulator";
    id->serial = "0";
    id->firmware = "protocol and timing code from ../../src";
}

void setup() {
    g_lastLaserPeriodCycles = clkHz();  // worst case (1 s), as on the board
    const char *why = g_protocol.begin(
        &g_params, ProtocolHooks{applyPulseParams, setArmed, isArmed, startPendingUs, systemInfo, identity, wifiGet,
                                 wifiSet, netInfo, setExtSyncOffset, calibrateExtSync, extSyncOffsetStored});
    if (why) snprintf(g_hwWhy, sizeof(g_hwWhy), "outputs not started: %s", why);
    // No greeting, as on the board: a boot-time problem goes to the error queue.
    if (g_hwWhy[0]) g_protocol.reportError(g_link, -240, g_hwWhy);
}
}  // namespace

int main(int argc, char **argv) {
    for (int i = 1; i < argc; ++i) {
        if (!strcmp(argv[i], "--overclock")) {
            g_clk = kOverclockHz;
            g_clockMode = ClockModeInfo{true, true, nullptr, 1300};
        } else if (!strcmp(argv[i], "--no-12v")) {
            g_phase.j12 = false;
        } else if (!strcmp(argv[i], "--j12-delay") && i + 1 < argc) {
            char *end = nullptr;
            g_phase.dNs = strtod(argv[++i], &end);
            if (end == argv[i] || *end) {
                fprintf(stderr, "piebv_sim: --j12-delay needs a number of ns\n");
                return 2;
            }
        } else {
            fprintf(stderr, "usage: piebv_sim [--overclock] [--j12-delay <ns>] [--no-12v]\n");
            return 2;
        }
    }
    // --j12-delay is the delay at the connectors. The detector of the board sees it less the
    // board constant, and the firmware adds the constant again.
    g_phase.dNs -= (double)kExtSyncCalBiasFs * 1e-6;
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    setup();
    unsigned char buf[256];
    for (;;) {
        const size_t n = fread(buf, 1, 1, stdin);  // one byte at a time: DISARM acts on its last letter
        if (n == 0) break;                          // host closed the pipe
        g_protocol.feed(g_link, (char)buf[0]);
        servicePendingStart();
    }
    return 0;
}
