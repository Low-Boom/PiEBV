// PiEBV - PIV delay generator (Raspberry Pi Pico 2 / Pico 2 W, RP2350)
// Built via the community arduino-pico core (see platformio.ini) since
// PlatformIO's official "raspberrypi" platform/Mbed core has no RP2350
// support. On a Pico 2 W the radio can carry the command protocol over Wi-Fi
// (net_link.h); it is off until it is set up with the SYSTem:COMMunicate:WLAN commands over USB.
//
// IDS EVS event-camera synchronizer, implemented with PIO state machines and the
// RP2350 clock generator (no CPU busy-waits). Outputs (the GPIO map is in board.h):
//   - CH1 / CH2 (GP13 / GP12): the two laser trigger pulses. Shared width; CH2's
//     rising edge follows CH1's by exactly DELAY (to the nearest PIO cycle).
//     OUTPut:COMBine ON puts BOTH pulses on BOTH outputs (two light sources fired in sync
//     with the same double pulse): the CH1 and CH2 state machines then each drive
//     GP12 and GP13 together (pio_pulse.cpp, dual-pin program).
//   - TRIGGER (GP11): the camera Trigger line of all six camera ports. Board Rev 3
//     has no trigger jumper; OUTPut:TRIGger:SOURce chooses what the pin carries.
//     MARKer (default): a pulse of MARKERWIDTH with every pulse pair, rising with
//     CH1. CH1: a copy of the CH1 laser pulse (same rise, WIDTH wide, one per pulse
//     pair). Both run only while the laser pads carry pulses: LOW while DISARMED.
//     Each camera timestamps it into its event stream.
//   - EXTSYNC (GP9): External Sync Out, BNC J12 (board Rev 3; not connected on a
//     Rev 2 board, where J12 is a hardware copy of the camera trigger). pio1 SM0
//     runs the pulse program with what the trigger carries (same source, width and
//     gating), OUTPut:EXTSync:OFFSet later (+) or earlier (-). The offset is a board
//     calibration kept in flash (cal_store.h). pio0 has only four state machines;
//     the RP2350 starts and stops pio0 and pio1 with one CTRL write.
//   - CALADC (GP26, ADC0, an input): the phase detector of the J12 self-calibration
//     (board Rev 3; extsync_cal.h). OUTPut:EXTSync:CALibrate measures the offset
//     between J12 and the camera trigger with it and sets OUTPut:EXTSync:OFFSet. It is
//     the one case that puts pulses on TRIGGER and EXTSYNC while DISARMED.
//   - SYNC (GP15): the continuous 1 MHz camera sync clock, clk_gpout1 dividing clk_sys
//     by exactly 150, or 300 with the clock jumper (sync_clock.cpp). No PIO: it is
//     independent of the laser timing, and it runs even if pio0 cannot be claimed.
//   - PIXGATE (GP16): optional camera pixel reset between pulse pairs. pio0 SM3
//     runs the pulse program with the pin's output inverted, so its pulse holds
//     every camera's TDRSTN low from PIXLAG after the last laser pulse until
//     PIXLEAD before the next CH1. It is the only pixel-reset source (U3 has both
//     inputs on GP16); stopped, the gate is high and the pixels run free.
//
// Laser arming. The firmware boots DISARMED: CH1/CH2 are held LOW by
// laser_gate (from a pre-init hook, before anything else runs), TRIGGER and EXTSYNC
// are LOW, and SYNC runs. ARM starts CH1, CH2, TRIGGER and EXTSYNC together after the
// restart hold-off, so the first laser pulse after ARM is full width and correctly
// phased; DISARM gates CH1/CH2 LOW immediately, then stops TRIGGER and EXTSYNC LOW,
// and cancels a pending start. The hardware interlock (J11 / U10) and power-good gate
// (U18) act independently of this.
//
// Watchdog. A hardware watchdog (kWatchdogMs) resets the chip if loop() stops
// running. The chip then comes back up DISARMED, and DIAGnostic:RESet:CAUSe? reports
// WATCHDOG.
//
// Clock. clk_sys is 150 MHz (6.667 ns per PIO cycle), or 300 MHz (3.333 ns) when the
// clock jumper is fitted at boot (clock_mode.h). All timing follows clock_get_hz().
//
// Host links. The command protocol runs on the USB serial port and, with Wi-Fi on,
// on one TCP connection and from the control page that the board serves to browsers
// (web_link.h). All links have the same commands, ARM included; only the Wi-Fi set-up is
// limited to USB. loop() reads them in bounded turns, so that no link can keep a DISARM
// on another one waiting.
//
// See src/pio_pulse.h for the PIO program design, src/pulse_timing.h for the
// cycle math and timing checks, src/protocol.h for the command set, and
// src/net_link.h for the network link.

#include <Arduino.h>
#include <cstdio>
#include <iterator>
#include "board.h"
#include "cal_store.h"
#include "clock_mode.h"
#include "extsync_cal.h"
#include "hardware/adc.h"
#include "hardware/clocks.h"
#include "hardware/gpio.h"
#include "hardware/pio.h"
#include "hardware/structs/powman.h"
#include "hardware/structs/watchdog.h"
#include "hardware/timer.h"
#include "pico/unique_id.h"
#include "laser_gate.h"
#include "net_link.h"
#include "pio_pulse.h"
#include "protocol.h"
#include "pulse_timing.h"
#include "reset_scratch.h"
#include "sync_clock.h"

namespace {

PIO kPio = pio0;
constexpr uint kSmCh1 = 0;
constexpr uint kSmCh2 = 1;
constexpr uint kSmTrigger = 2;
constexpr uint kSmPixGate = 3;
constexpr uint32_t kSmMask = (1u << kSmCh1) | (1u << kSmCh2) | (1u << kSmTrigger) | (1u << kSmPixGate);
// External Sync Out: pio0 is full, so it runs on the next block. startPulseChannelsInSync()
// and stopPulseChannelsLow() reach pio1 through pio0's CTRL register.
PIO kExtPio = pio1;
constexpr uint kSmExtSync = 0;

// SYNC needs a pin with a clk_gpout function (sync_clock.h); catch a wrong board.h at build time.
static_assert(GPIO_TO_GPOUT_CLOCK_HANDLE(kPinSync, CLK_COUNT) != CLK_COUNT, "kPinSync has no clk_gpout function");

// Firmware version for *IDN?: `git describe --always --dirty` of the source tree, passed in
// by tools/firmware_version.py (platformio.ini extra_scripts). It replaces the build
// date and time, so two builds of the same commit are the same image.
#ifndef PIDG_FIRMWARE_VERSION
#define PIDG_FIRMWARE_VERSION "unknown"
#endif

#if defined(ARDUINO_RASPBERRY_PI_PICO_2W)
constexpr const char *kBoardName = "Pico 2 W";
#elif defined(ARDUINO_RASPBERRY_PI_PICO_2)
constexpr const char *kBoardName = "Pico 2";
#else
constexpr const char *kBoardName = "unknown board";
#endif

// Hardware watchdog. Fed only from loop(), never from an IRQ or timer, so a stuck
// main loop is caught. Nothing in one loop() iteration blocks for long: the restart
// hold-off is serviced from loop() rather than waited out, and every reply is
// written within the protocol's 250 ms output budget (protocol.cpp, ReplyOut). 3 s
// leaves a wide margin above that and is well under the RP2350 maximum of 0xFFFFFF
// us = 16.7 s. If it ever fires, the chip reboots DISARMED.
constexpr uint32_t kWatchdogMs = 3000;
// Watchdog period while the radio chip powers up (net::start(), net::set()): the one
// long call in the firmware. Only used while DISARMED, when the laser pads are gated
// LOW, so a longer period delays nothing but the restart after a hang.
constexpr uint32_t kRadioStartWatchdogMs = 8000;
// Characters taken from one host link before the other link gets its turn. The turn
// also ends when it has lasted kLinkTurnUs. A command is slow only when its host is
// slow to take the reply, and the replies of one command wait 250 ms at most
// (protocol.h), so the other link's DISARM waits for one slow command of this link
// in each pass of loop(), not for a whole burst of them, and only until this link's
// reply budget is used up.
constexpr int kLinkBurst = 128;
constexpr uint64_t kLinkTurnUs = 5000;

// SCRATCH4 as the SDK's watchdog_enable() left it (WATCHDOG_NON_REBOOT_MAGIC, private to
// hardware_watchdog/watchdog.c; getResetReason() relies on it). Read back after
// wdt_begin() instead of copied, so an SDK change cannot stop the feeding. A deliberate
// reboot through watchdog_reboot() overwrites SCRATCH4 (0, or 0xb007c0d3 for a reboot to
// an address) and arms a short timeout; feeding after that would keep postponing the
// reboot, so feedWatchdog() only feeds while SCRATCH4 still holds this value. The default
// build never calls watchdog_reboot() (the 1200-baud BOOTSEL request goes through the
// bootrom and does not return); a core built with ENABLE_PICOTOOL_USB does, for
// picotool's reboot request. 0 = not read yet, or unusable because a plain reboot also
// writes 0: then feedWatchdog() always feeds.
uint32_t g_wdtRunMagic = 0;

PulseChannel g_ch1;
PulseChannel g_ch2;
PulseChannel g_trigger;  // camera trigger: the marker, or the CH1 copy
PulseChannel g_pixGate;  // pixel-reset gate: output INVERTED, latch high = pixels in reset
PulseChannel g_extSync;  // External Sync Out (pio1); used only if g_extReady
SyncClock g_sync;  // clk_gpout, not PIO
bool g_extReady = false;  // pio1 SM0 is claimed and loaded

// Every pulse channel with the output it is loaded for (pulseOutputCycles()). The first
// one is on pio0: stopPulseChannelsLow() and startPulseChannelsInSync() write the CTRL
// register of the first channel's block.
struct ChannelEntry {
    PulseChannel *ch;
    PulseOutput out;
};
const ChannelEntry kChannels[] = {{&g_ch1, PulseOutput::Ch1},
                                  {&g_ch2, PulseOutput::Ch2},
                                  {&g_trigger, PulseOutput::Trigger},
                                  {&g_pixGate, PulseOutput::PixGate},
                                  {&g_extSync, PulseOutput::ExtSync}};
static_assert(std::size(kChannels) <= kPulseGroupMax, "the pulse group is too large");

// A set of channels that is started or stopped together.
struct PulseGroup {
    PulseChannel *ch[std::size(kChannels)];
    size_t count = 0;
};

enum class GroupKind : uint8_t {
    All,        // every channel that exists
    Disarmed,   // what runs for a pulse train while the laser pads are gated LOW
    Live,       // what runs while the laser pads carry the train
    ArmedOnly,  // Live without Disarmed: stopped at DISARM
};

// The channels of `kind` for a pulse train of `rt` (pulseOutputRuns() decides). The
// External Sync Out channel is left out of every group while pio1 is unavailable.
PulseGroup pulseGroup(GroupKind kind, const RealizedTiming &rt) {
    PulseGroup g;
    for (const ChannelEntry &e : kChannels) {
        if (e.ch == &g_extSync && !g_extReady) {
            continue;
        }
        const bool live = pulseOutputRuns(rt, e.out, true);
        const bool disarmed = pulseOutputRuns(rt, e.out, false);
        const bool in = kind == GroupKind::All        ? true
                        : kind == GroupKind::Disarmed ? disarmed
                        : kind == GroupKind::Live     ? live
                                                      : (live && !disarmed);
        if (in) {
            g.ch[g.count++] = e.ch;
        }
    }
    return g;
}

PulseParams g_params;
RealizedTiming g_rt;  // what is loaded in the state machines now
Protocol g_protocol;

// The USB serial port as a host link.
class UsbSink final : public ReplySink {
public:
    bool connected() override { return (bool)Serial; }  // DTR: a host has the port open
    int room() override { return Serial.availableForWrite(); }
    size_t write(const uint8_t *buf, size_t n) override { return Serial.write(buf, n); }
};
UsbSink g_usbSink;
ProtocolLink g_usbLink(g_usbSink, true);
bool g_pioReady = false;
bool g_configured = false;  // g_rt is loaded and running; false again after a failed load
bool g_armed = false;  // always false after any reset
char g_hwWhy[112] = "";  // boot-time hardware problem ("" = none); stays for the session
const char *g_extWhy = nullptr;  // why External Sync Out does not run (the rest does); stays for the session
const char *g_calWhy = nullptr;  // a problem of the stored External Sync Out offset (the outputs run); until an offset is set
int g_calWhyCode = 0;            // its SCPI error number
const char *g_loadFailWhy = nullptr;  // why the last pulse load failed; nullptr after a clean load

// Restart hold-off bookkeeping (see restartPulses()).
uint64_t g_quietSinceUs = 0;           // when the laser pads last stopped carrying pulses
uint32_t g_lastLaserPeriodCycles = 0;  // period of the last pulse train on the laser pads
bool g_startPending = false;           // the group is loaded, waiting out the hold-off
uint64_t g_startDueUs = 0;             // the next three are set together with g_startPending
uint32_t g_pendingPeriodCycles = 0;
PulseGroup g_pendingGroup;

struct ResetInfo {
    RP2040::resetReason_t reason = RP2040::UNKNOWN_RESET;
    uint32_t wdReason = 0;   // WATCHDOG_REASON raw (bit0 TIMER, bit1 FORCE)
    uint32_t chipReset = 0;  // POWMAN_CHIP_RESET raw (last chip-level reset)
    uint32_t wdtCount = 0;   // watchdog timeouts since the last POR/BOR/RUN
} g_reset;

uint32_t clkHz() {
    return clock_get_hz(clk_sys);
}

const char *resetReasonName(RP2040::resetReason_t r) {
    switch (r) {
        case RP2040::PWRON_RESET: return "POWER_ON";
        case RP2040::RUN_PIN_RESET: return "RUN_PIN";
        case RP2040::SOFT_RESET: return "SOFT";
        case RP2040::WDT_RESET: return "WATCHDOG";
        case RP2040::DEBUG_RESET: return "DEBUG";
        case RP2040::GLITCH_RESET: return "GLITCH";
        case RP2040::BROWNOUT_RESET: return "BROWNOUT";
        default: return "UNKNOWN";
    }
}

// Must run before rp2040.wdt_begin(): watchdog_enable() rewrites SCRATCH4, and that
// register is how getResetReason() tells a watchdog timeout (SCRATCH4 = enable magic)
// from a deliberate reboot.
void captureResetInfo() {
    g_reset.reason = rp2040.getResetReason();
    g_reset.wdReason = watchdog_hw->reason;
    g_reset.chipReset = powman_hw->chip_reset;
    // The watchdog-timeout counter (reset_scratch.h).
    if (watchdog_hw->scratch[kWdtCountMagicScratch] != kWdtCountMagic) {
        watchdog_hw->scratch[kWdtCountScratch] = 0;
        watchdog_hw->scratch[kWdtCountMagicScratch] = kWdtCountMagic;
    }
    if (g_reset.reason == RP2040::WDT_RESET) {
        watchdog_hw->scratch[kWdtCountScratch] = watchdog_hw->scratch[kWdtCountScratch] + 1;
    }
    g_reset.wdtCount = watchdog_hw->scratch[kWdtCountScratch];
}

void feedWatchdog() {
    if (g_wdtRunMagic == 0 || watchdog_hw->scratch[4] == g_wdtRunMagic) {
        rp2040.wdt_reset();
    }
}

// Claims the pio0 state machines of the pulse group (kSmMask) before anything else
// can. If any is already taken, nothing is claimed and ARM is refused. (On a Pico 2 W
// the radio's driver claims a state machine too, when the radio chip first powers up.
// That is after this call, and the SDK allocates from the highest PIO down, so it
// lands on pio2. claimExtSync() takes pio1 SM0 in the same way, also before the radio.)
bool claimPioStateMachines() {
    for (uint sm = 0; sm < NUM_PIO_STATE_MACHINES; ++sm) {
        if (((kSmMask >> sm) & 1u) && pio_sm_is_claimed(kPio, sm)) {
            return false;
        }
    }
    pio_claim_sm_mask(kPio, kSmMask);
    return true;
}

// Claims pio1 SM0 for External Sync Out. False if it is already taken: then J12 stays
// LOW (R77), everything else works, and DIAGnostic:HARDware? says so.
bool claimExtSync() {
    if (pio_sm_is_claimed(kExtPio, kSmExtSync)) {
        return false;
    }
    pio_sm_claim(kExtPio, kSmExtSync);
    return true;
}

// Routes GP16 to pio0 with its output INVERTED before the pad is driven, so the gate
// pin goes straight from "input, pulled high by R24" to "driven high" (latch LOW ->
// pin HIGH = pixels free) with no reset glitch. pio_gpio_init() rewrites GPIO_CTRL
// (clearing OUTOVER), so the inversion is set after it and before the pin direction.
void initPixGatePin() {
    pio_gpio_init(kPio, kPinPixGate);
    gpio_set_outover(kPinPixGate, GPIO_OVERRIDE_INVERT);
    pio_sm_set_consecutive_pindirs(kPio, kSmPixGate, kPinPixGate, 1, true);
}

// Gates the laser pads LOW; if they were live, the quiet period starts now (the
// timestamp is taken AFTER the pads are LOW, so no pulse can hide behind it).
void closeLaserGate() {
    const bool wasOpen = laser::gateIsOpen();
    laser::gateClose();
    if (wasOpen) {
        g_quietSinceUs = time_us_64();
    }
}

// (Re)loads CH1, CH2, TRIGGER, the pixel-reset gate and EXTSYNC from `rt` and restarts
// them together:
//  1. Gate the laser pads LOW if they are live (a pulse in flight is cut short,
//     never stretched) and start the quiet period.
//  2. Halt all five state machines (pio0 and pio1) with one CTRL write and force their
//     PIO output latches LOW (stopPulseChannelsLow).
//  3. Load the new cycle counts. If any load fails, stop here and start nothing.
//  4. Lasers not live: enable the Disarmed group now, on the same clock cycle (CH1/CH2
//     run behind the closed gate; TRIGGER and EXTSYNC stay LOW; the gate SM runs only
//     under PIXel:GATE ALWays).
//     Lasers live: leave everything stopped and schedule the start for the end of
//     the restart hold-off. servicePendingStart(), called from loop(), then opens
//     the gate (latch LOW -> no edge) and enables the Live group together, so the first
//     CH1 pulse, the first CH2 pulse (DELAY later) and the first TRIGGER pulse are
//     complete and in phase. DISARM before then cancels the start.
// Returns nullptr, or why a load failed. Then every pulse state machine stays halted
// with its latch LOW and the laser pads stay gated LOW; the caller must call
// pulseLoadFailed().
//
// Restart hold-off: every restart fires a CH1 pulse ~16 cycles after the enable,
// however recently the last one fired. Without a hold-off, a host looping ARM/DISARM
// or changing settings fast would set the pulse rate by its command rate, faster than
// the set FREQ. Waiting until one full period -- the longer of the old and
// new laser periods -- has passed since the pads last carried pulses keeps the
// spacing between laser pulses >= the set period under any command sequence. At boot
// the old period is taken as the worst case (1 s, FREQ >= 1 Hz), which also covers a
// reset that happened while armed. TRIGGER and EXTSYNC pause during the hold-off, and
// the pixel-reset gate stays open (latch LOW -> pin HIGH) until the train starts.
const char *restartPulses(const RealizedTiming &rt, bool lasersLive) {
    g_startPending = false;
    closeLaserGate();
    const PulseGroup all = pulseGroup(GroupKind::All, rt);
    stopPulseChannelsLow(all.ch, all.count);  // gate latch LOW = pixels free
    // Pin mapping for this pulse train (all state machines are stopped, latches LOW):
    // split = CH1 -> GP13, CH2 -> GP12; COMBINE = both drive GP12..GP13.
    static_assert(kPinCh1 == kPinCh2 + 1, "COMBINE needs the laser pins consecutive");
    const uint lasers = rt.combine ? 2u : 1u;
    // No step should fail: both programs are loaded at boot, and realizeTiming() ran
    // the same feasibility checks as configure(). If one did fail anyway, its state
    // machine would keep its old program position and registers and replay the OLD
    // timing once enabled, so nothing is started then.
    const bool loaded =
        g_ch1.setOutputs(rt.combine ? kPinCh2 : kPinCh1, lasers) && g_ch2.setOutputs(kPinCh2, lasers) &&
        g_ch1.configure(pulseOutputCycles(rt, PulseOutput::Ch1)) &&
        g_ch2.configure(pulseOutputCycles(rt, PulseOutput::Ch2)) &&
        g_trigger.configure(pulseOutputCycles(rt, PulseOutput::Trigger)) &&
        (!rt.pixGate || g_pixGate.configure(pulseOutputCycles(rt, PulseOutput::PixGate))) &&
        (!g_extReady || g_extSync.configure(pulseOutputCycles(rt, PulseOutput::ExtSync)));
    if (!loaded) {
        return "pulse state machines could not be loaded";
    }
    if (!lasersLive) {
        const PulseGroup run = pulseGroup(GroupKind::Disarmed, rt);
        startPulseChannelsInSync(run.ch, run.count);
        return nullptr;
    }
    g_startDueUs = g_quietSinceUs + restartHoldUs(g_lastLaserPeriodCycles, rt.periodCycles, rt.clkHz);
    g_pendingPeriodCycles = rt.periodCycles;
    g_pendingGroup = pulseGroup(GroupKind::Live, rt);
    g_startPending = true;
    return nullptr;
}

// A load failed (restartPulses()): nothing runs and the laser pads stay gated LOW.
// Disarms, and refuses OUTPut ON until a later setting loads cleanly;
// DIAGnostic:HARDware? shows the reason. Returns `why`.
const char *pulseLoadFailed(const char *why) {
    g_armed = false;
    g_configured = false;
    g_loadFailWhy = why;
    return why;
}

// Called from loop(): starts a scheduled laser pulse train once its hold-off is over.
void servicePendingStart() {
    if (!g_startPending || time_us_64() < g_startDueUs) {
        return;
    }
    g_startPending = false;
    laser::gateOpen(kPio, kSmCh1);  // SMs are still disabled: SIO LOW -> PIO latch LOW, no edge
    g_lastLaserPeriodCycles = g_pendingPeriodCycles;
    startPulseChannelsInSync(g_pendingGroup.ch, g_pendingGroup.count);
}

// Protocol hook: microseconds until a pending laser start, or 0.
uint32_t startPendingUs() {
    if (!g_startPending) {
        return 0;
    }
    const uint64_t now = time_us_64();
    return now >= g_startDueUs ? 0u : (uint32_t)(g_startDueUs - now);
}

// Protocol hook: ARM (true) / DISARM (false).
const char *setArmed(bool arm) {
    if (!arm) {
        closeLaserGate();  // re-asserted even if already closed
        if (g_startPending) {
            // A start was waiting out the hold-off: cancel it, and start the loaded
            // channels of the Disarmed group behind the closed gate. TRIGGER and EXTSYNC
            // were halted LOW for the hold-off and stay so.
            g_startPending = false;
            const PulseGroup run = pulseGroup(GroupKind::Disarmed, g_rt);
            startPulseChannelsInSync(run.ch, run.count);
        } else if (g_armed) {
            // Stop what runs only while ARMED: the gate under PIXel:GATE ARMed (its latch
            // LOW = the pixels free), and TRIGGER and EXTSYNC (LOW). A pulse or reset in
            // progress ends at the halt (at most a few cycles later, the time to its
            // forced SET PINS 0). The laser pads are LOW already.
            const PulseGroup stop = pulseGroup(GroupKind::ArmedOnly, g_rt);
            if (stop.count) {
                stopPulseChannelsLow(stop.ch, stop.count);
            }
        }
        g_armed = false;
        return nullptr;
    }
    if (!g_pioReady || !g_configured) {
        if (g_hwWhy[0]) {
            return g_hwWhy;
        }
        return g_loadFailWhy ? g_loadFailWhy : "refused: pulse outputs not running";
    }
    if (g_armed) {
        return nullptr;  // already armed: no restart, no phase jump
    }
    if (const char *why = restartPulses(g_rt, true)) {
        return pulseLoadFailed(why);
    }
    g_armed = true;
    return nullptr;
}

bool isArmed() {
    return g_armed;
}

// Protocol hook: applies a candidate parameter set. The whole set is realized and
// checked first (realizeTiming), so a rejected change never touches the pulse group.
// SYNC starts at its fixed 1 MHz when the defaults are applied, also when pio0 is
// unavailable (it needs no PIO). Only the pulse group restarts on settings changes,
// and only if a realized cycle count changed (WIDTH 100 -> 101 ns is the same 15
// cycles and does not restart anything). While armed, a pulse change goes through the
// same safe restart as ARM, lasers staying armed.
const char *applyPulseParams(const PulseParams &p, RealizedTiming *realized) {
    RealizedTiming rt;
    if (const char *why = realizeTiming(p, clkHz(), &rt)) {
        return why;
    }
    if (g_armed && g_configured && rt.combine != g_rt.combine) {
        return "DISARM first: OUTPut:COMBine changes what both laser outputs carry";
    }
    g_sync.start(rt.syncDiv);  // does nothing while SYNC already runs at this divider
    if (!g_pioReady) {
        return "pio0 unavailable";
    }
    if (!g_configured || pulseLoadDiffers(g_rt, rt)) {
        if (const char *why = restartPulses(rt, g_armed)) {
            return pulseLoadFailed(why);
        }
        g_loadFailWhy = nullptr;  // a clean load ends an earlier load failure
    }
    g_rt = rt;
    g_configured = true;
    *realized = rt;
    return nullptr;
}

// Protocol hook: sets the External Sync Out offset and stores it in flash. The flash
// write (16 bytes programmed; a sector erase before it in one write of 256) stops the
// command loop, so it is refused while ARMED or while a laser start is pending: nothing
// may delay a DISARM then.
const char *setExtSyncOffset(const PulseParams &p, RealizedTiming *realized, const char **notSaved) {
    *notSaved = nullptr;
    if (g_armed || g_startPending) {
        return "DISARM first: the flash write stops the command loop for a moment";
    }
    if (const char *why = applyPulseParams(p, realized)) {
        return why;
    }
    g_calWhy = cal::layoutProblem();  // else nullptr: the offset in use is now the one that was sent
    *notSaved = cal::store(p.extSyncOffsetFs);
    return nullptr;
}

// The ADC input of the phase detector (extsync_cal.h). Only GP26..GP28 (ADC0..ADC2) are
// free analog pins: on a Pico 2 W, GP29 (ADC3) is a pin of the radio.
static_assert(kPinCalAdc >= 26 && kPinCalAdc <= 28, "kPinCalAdc must be GP26, GP27 or GP28");
constexpr uint kCalAdcInput = kPinCalAdc - 26;

// The measurement bench of the J12 self-calibration (extSyncCalSweep()).
struct CalBench {
    // Loads the camera trigger and External Sync Out from `rt` and starts these two
    // together. Every pulse state machine is halted first with its latch LOW, and CH1,
    // CH2 and the pixel-reset gate stay halted: no laser channel runs during the
    // calibration, and the laser gate stays closed.
    const char *load(const RealizedTiming &rt) {
        closeLaserGate();
        const PulseGroup all = pulseGroup(GroupKind::All, rt);
        stopPulseChannelsLow(all.ch, all.count);
        if (!g_trigger.configure(pulseOutputCycles(rt, PulseOutput::Trigger)) ||
            !g_extSync.configure(pulseOutputCycles(rt, PulseOutput::ExtSync))) {
            return "pulse state machines could not be loaded";
        }
        PulseChannel *const run[] = {&g_trigger, &g_extSync};  // the first one is on pio0
        startPulseChannelsInSync(run, std::size(run));
        return nullptr;
    }
    // Waits for the 1 ms filter, then returns the mean of kExtSyncCalSamples conversions
    // (2 us each) in ADC counts.
    double measure(bool first) {
        const uint64_t until = time_us_64() + (first ? kExtSyncCalFirstSettleUs : kExtSyncCalSettleUs);
        while (time_us_64() < until) {
            feedWatchdog();
        }
        adc_select_input(kCalAdcInput);
        (void)adc_read();  // the first conversion after the input is selected is not used
        uint32_t sum = 0;
        for (uint32_t i = 0; i < kExtSyncCalSamples; ++i) {
            sum += adc_read();
        }
        feedWatchdog();
        return (double)sum / kExtSyncCalSamples;
    }
};

// Protocol hook: the J12 self-calibration (OUTPut:EXTSync:CALibrate). `user` is the
// parameter set in use; it is not changed here, and g_rt (its realized timing) stays the
// record of what must run. Sequence:
//  1. Refuse while ARMED or while a laser start is pending, and without the pulse hardware.
//  2. The sweep: 17 offsets, each with the measurement set on the trigger and on J12 only
//     (CalBench), about 11 ms each. The cameras receive these trigger pulses.
//  3. Always: load the user's pulse train again (restartPulses(g_rt)), which leaves the
//     trigger and J12 LOW (DISARMED).
//  4. Fit. On success, set the offset to -D through setExtSyncOffset(): the same checks
//     and the same flash rules as OUTPut:EXTSync:OFFSet. A failed fit sets nothing.
void calibrateExtSync(const PulseParams &user, PulseParams *result, RealizedTiming *realized, ExtSyncCalReport *rep) {
    auto fail = [rep](int code, const char *why) {
        rep->code = code;
        snprintf(rep->why, sizeof(rep->why), "%s", why);
    };
    if (g_armed || g_startPending) {
        return fail(-221, "DISARM first: the calibration puts its own pulses on the camera trigger and Sync Out");
    }
    if (!g_pioReady || !g_configured) {
        return fail(-240, g_hwWhy[0] ? g_hwWhy : g_loadFailWhy ? g_loadFailWhy : "pulse outputs not running");
    }
    if (!g_extReady) {
        return fail(-240, g_extWhy ? g_extWhy : "Sync Out off");
    }
    adc_init();  // resets the ADC block and waits until it is ready; clk_adc is 48 MHz at both system clocks
    CalBench bench;
    double v[kExtSyncCalPoints];
    const char *sweepWhy = extSyncCalSweep(clkHz(), bench, v);
    // The user's pulse train again, whatever happened in the sweep.
    if (const char *why = restartPulses(g_rt, false)) {
        return fail(-240, pulseLoadFailed(why));
    }
    if (sweepWhy) {
        return fail(-240, sweepWhy);
    }
    if (!extSyncCalEvaluate(v, clkHz(), kExtSyncCalBiasFs, rep)) {
        return;  // rep holds the error; nothing is set and nothing is stored
    }
    PulseParams candidate = user;
    candidate.extSyncOffsetFs = -rep->delayFs;
    RealizedTiming rt;
    const char *notSaved = nullptr;
    if (const char *why = setExtSyncOffset(candidate, &rt, &notSaved)) {
        return fail(-221, why);  // e.g. the offset does not fit with the user's MARKERWIDTH; all is as before
    }
    rep->notSaved = notSaved;
    *result = candidate;
    *realized = rt;
}

// Protocol hook: the flash holds an offset record, and it is the offset in use.
bool extSyncOffsetStored() {
    int64_t fs = 0;
    return cal::load(&fs) == cal::Stored::Valid && fs == g_params.extSyncOffsetFs;
}

// Protocol hook: the read-outs of the DIAGnostic queries.
void systemInfo(SystemInfo *s) {
    if (g_hwWhy[0]) {
        snprintf(s->hw, sizeof(s->hw), "%s", g_hwWhy);
    } else if (g_loadFailWhy) {
        snprintf(s->hw, sizeof(s->hw), "outputs stopped: %s", g_loadFailWhy);
    } else {
        s->hw[0] = '\0';
    }
    // The J12 problem and the stored-offset problem are added, each if present: neither
    // hides the other, and neither means that the pulse outputs do not run.
    for (const char *why : {g_extWhy, g_calWhy}) {
        if (why) {
            const size_t n = strlen(s->hw);
            snprintf(s->hw + n, sizeof(s->hw) - n, "%s%s", n ? "; " : "", why);
        }
    }
    s->startPendingUs = startPendingUs();
    s->clkHz = clkHz();
    BufPrint mode(s->clkMode, sizeof(s->clkMode));
    printClockMode(mode, clockModeInfo());
    // printClockMode() ends with a line end: not part of the value.
    for (size_t n = strlen(s->clkMode); n && (s->clkMode[n - 1] == '\n' || s->clkMode[n - 1] == '\r'); --n) {
        s->clkMode[n - 1] = '\0';
    }
    s->vregMv = clockModeInfo().vregMv;
    s->resetCause = resetReasonName(g_reset.reason);
    s->wdReason = g_reset.wdReason;
    s->chipReset = g_reset.chipReset;
    s->wdtResets = g_reset.wdtCount;
    s->wdtMs = kWatchdogMs;
    s->uptimeUs = time_us_64();
}

// Runs `call` with the longer watchdog period of the radio chip's power-up.
template <class Call>
auto withRadioStartWatchdog(Call call) {
    rp2040.wdt_begin(kRadioStartWatchdogMs);
    auto result = call();
    rp2040.wdt_begin(kWatchdogMs);
    g_wdtRunMagic = watchdog_hw->scratch[4];  // as watchdog_enable() left it (see g_wdtRunMagic)
    return result;
}

// Protocol hooks: the Wi-Fi set-up.
void wifiGet(WifiConfig *cfg) {
    *cfg = net::config();
}

// The radio chip's power-up and the flash write (one sector erase) stop the command
// loop, so both are refused while ARMED or while a laser start is pending: nothing may
// delay a DISARM then.
const char *wifiSet(const WifiConfig &cfg, const char **notSaved) {
    if (g_armed || g_startPending) {
        return "DISARM first: the radio start and the flash write stop the command loop for a moment";
    }
    return withRadioStartWatchdog([&] { return net::set(cfg, notSaved); });
}

// One turn of a host link: up to kLinkBurst characters. One driver call per character;
// `read` returns -1 when nothing is left, also when the data went away after a check
// (e.g. a USB bus reset), so -1 is never fed as a character. `pending` tells if more
// input of the link has arrived.
template <class Read, class Pending>
void serviceLink(ProtocolLink &link, Read read, Pending pending) {
    int c;
    const uint64_t t0 = time_us_64();
    for (int n = 0; n < kLinkBurst && (c = read()) >= 0; ++n) {
        link.setInputPending(pending());  // input behind this character: see ReplyOut
        g_protocol.feed(link, (char)c);
        servicePendingStart();
        gpio_put(kPinArmedLed, g_armed);
        feedWatchdog();  // a long burst of input is still progress
        if (time_us_64() - t0 >= kLinkTurnUs) {
            break;
        }
    }
}

// Protocol hook: the fields of *IDN?.
void identity(Identity *id) {
    static char serial[2 * PICO_UNIQUE_BOARD_ID_SIZE_BYTES + 1] = "";
    if (!serial[0]) {
        pico_get_unique_board_id_string(serial, sizeof(serial));
    }
    id->model = kBoardName;
    id->serial = serial;
    id->firmware = PIDG_FIRMWARE_VERSION;
}

}  // namespace

void setup() {
    // The laser pads were already gated LOW by the pre-init hook (laser_gate.cpp);
    // re-assert it before anything else touches the hardware.
    laser::gateClose();
    // ARMED status LED (Rev 2 board, D3): LOW = off. Until this point the pad is not
    // driven and R38 holds the gate of Q2 low.
    gpio_init(kPinArmedLed);
    gpio_put(kPinArmedLed, false);
    gpio_set_dir(kPinArmedLed, GPIO_OUT);
    captureResetInfo();  // before wdt_begin() (SCRATCH4)
    // The phase-detector input (Rev 3 board; not connected on Rev 2): an analog pin, with
    // no pulls and the digital input buffer off from the start. The pad sits at an analog
    // level all the time, and an enabled input buffer would draw current there (RP2350-E9).
    adc_gpio_init(kPinCalAdc);
    g_lastLaserPeriodCycles = clkHz();  // worst case (1 s at FREQ = 1 Hz): covers a reset while armed

    // SYNC first and on its own: it uses the clock generator, not PIO, so a pio0
    // problem cannot stop it. begin() drives the pin LOW until the defaults start it.
    const bool syncReady = g_sync.begin(kPinSync);
    g_pioReady = claimPioStateMachines() &&
                 g_ch1.begin(kPio, kSmCh1, kPinCh1, false) &&   // laser pins: routed by laser_gate
                 g_ch2.begin(kPio, kSmCh2, kPinCh2, false) &&
                 pulseReserveDualProgram(kPio) &&  // COMBINE mode: never fails later
                 g_trigger.begin(kPio, kSmTrigger, kPinTrigger, true) &&
                 g_pixGate.begin(kPio, kSmPixGate, kPinPixGate, false);  // pin: initPixGatePin()
    if (g_pioReady) {
        initPixGatePin();
        // External Sync Out on pio1. begin() routes GP9 to pio1 and drives it LOW (the
        // PIO output latch is LOW after the boot-time reset). Without it the other
        // outputs run as usual.
        g_extReady = claimExtSync() && g_extSync.begin(kExtPio, kSmExtSync, kPinExtSync, true);
        if (!g_extReady) {
            g_extWhy = "Sync Out off: pio1 unavailable (state machine claimed or instruction memory full)";
        }
    }

    // The stored External Sync Out offset (a flash read of the calibration sector). One
    // that does not fit the range at this clock (stored at 150 MHz, read at 300 MHz) is
    // not used: the defaults must load.
    if ((g_calWhy = cal::layoutProblem()) != nullptr) {
        g_calWhyCode = -314;  // a build without the sector: offset 0, and nothing is stored
    } else {
        int64_t fs = 0;
        const cal::Stored stored = cal::load(&fs);
        if (stored == cal::Stored::Valid || stored == cal::Stored::Stale) {
            if (extSyncOffsetCycles(fs, clkHz(), nullptr)) {
                g_params.extSyncOffsetFs = fs;
                if (stored == cal::Stored::Stale) {
                    g_calWhy = "the stored EXTSYNCOFFSET: the last write is damaged or did not finish, the value before it is "
                               "used; send :OUTP:EXTS:OFFS again";
                    g_calWhyCode = -314;
                }
            } else {
                g_calWhy = "the stored EXTSYNCOFFSET is outside +-8 cycles at this clock: 0 is used";
                g_calWhyCode = -222;
            }
        } else if (stored == cal::Stored::Damaged) {
            g_calWhy = "the stored EXTSYNCOFFSET cannot be read: 0 is used; send :OUTP:EXTS:OFFS again";
            g_calWhyCode = -314;
        }
    }

    // Applies the compiled-in defaults: SYNC starts, the board stays DISARMED.
    // (The hooks are installed even if pio0 is unavailable, so commands still get
    // an answer -- applyPulseParams() then starts SYNC only, refuses every change, and
    // ARM is refused.)
    net::begin();  // the stored Wi-Fi set-up (a flash read); the radio starts at the end of setup()
    const char *why = g_protocol.begin(
        &g_params, ProtocolHooks{applyPulseParams, setArmed, isArmed, startPendingUs, systemInfo, identity, wifiGet,
                                 net::kAvailable ? wifiSet : nullptr, net::netInfo, setExtSyncOffset, calibrateExtSync,
                                 extSyncOffsetStored});
    if (!g_pioReady) {
        why = "pio0 unavailable (state machine already claimed or instruction memory full)";
    } else if (!syncReady) {  // not reachable with the static_assert on kPinSync; reported, not ignored
        why = "SYNC pin has no clock output";
    } else if (g_loadFailWhy) {
        // A failed load is not a boot-time hardware problem: it stays in g_loadFailWhy
        // ("outputs stopped"), which the next clean load clears.
        why = nullptr;
    }
    if (why) {
        snprintf(g_hwWhy, sizeof(g_hwWhy), "outputs not started: %s", why);  // copy: `why` may be a reused buffer
    }

    Serial.begin(115200);
    const unsigned long start = millis();
    while (!Serial && (millis() - start) < 1500) {
        // give the USB CDC connection a moment, but don't hang forever
    }

    // No greeting: an SCPI instrument sends nothing that was not asked for. A boot-time
    // problem goes to the USB link's error queue (SYSTem:ERRor?), and *ESR? shows the
    // power-on bit.
    if (g_hwWhy[0]) {
        g_protocol.reportError(g_usbLink, -240, g_hwWhy);
    } else if (g_loadFailWhy) {
        g_protocol.reportError(g_usbLink, -240, g_loadFailWhy);
    }
    if (g_extWhy) {
        g_protocol.reportError(g_usbLink, -240, g_extWhy);
    }
    if (g_calWhy) {
        g_protocol.reportError(g_usbLink, g_calWhyCode, g_calWhy);
    }

    // Last: every boot-time wait above is finished. The watchdog starts with the long
    // period, joins the Wi-Fi network if the stored set-up asks for it (the lasers are
    // DISARMED), and then runs at kWatchdogMs. After a watchdog reset the radio stays
    // off until WLAN ON, so a radio fault cannot reset the board again and again.
    withRadioStartWatchdog([] {
        net::start(g_reset.reason != RP2040::WDT_RESET);
        return 0;
    });
}

void loop() {
    feedWatchdog();
    servicePendingStart();
    gpio_put(kPinArmedLed, g_armed);  // status only; every path that changes g_armed returns here
    serviceLink(g_usbLink, [] { return Serial.read(); }, [] { return Serial.available() > 0; });
    // A full watchdog period for the one call in here that can be long: the check of a
    // radio chip that has stopped answering (net_link.h).
    feedWatchdog();
    net::service();
    serviceLink(net::link(), [] { return net::read(); }, [] { return net::inputPending(); });
    serviceLink(net::webLink(), [] { return net::webRead(); }, [] { return net::webInputPending(); });
    net::flush();
}
