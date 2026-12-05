#pragma once
// PIO-based precision pulse generation for the PiEBV delay generator.
//
// One PIO program shape covers every timed output:
//  - PulseChannel: free-running "delay, then pulse-high, then idle-low" loop.
//    Used for the two laser outputs (CH1/CH2), the camera trigger (the marker, or
//    a copy of the CH1 pulse), the pixel-reset gate (all on pio0) and the External
//    Sync Out channel (on pio1: pio0 has only four state machines). Channels
//    started together stay phase-locked forever, because their periods are exact
//    integer cycle counts on a common clock (all of them run at the laser period,
//    so the trigger rises with every CH1). The group may span one PIO block and
//    its two neighbours: the RP2350 starts and stops state machines of
//    neighbouring blocks with one CTRL write (pio_enable_sm_multi_mask_in_sync()).
//    That the two blocks act on the same clock cycle is taken from the RP2350
//    datasheet (PIO CTRL, NEXTPREV_SM_ENABLE); it is not measured on a board. A
//    fixed difference would show as a constant in the J12 offset calibration.
// The continuous camera SYNC clock is not here: the RP2350 clock generator makes it
// (sync_clock.h).
//
// The program bodies are hand-encoded with pico-sdk's pio_encode_*()
// functions. (The pinned PlatformIO fork can assemble .pio files too; the
// hand encoding is kept because the cycle model in pulse_timing.h is written
// against these exact instructions.)
//
// Timing math (cycle counts, feasibility, realized values) lives in
// pulse_timing.h, which has no hardware dependency. This file only loads
// those numbers into the state machines.
//
// Pin ownership: the laser pins (CH1/CH2) are routed to PIO only by
// laser_gate's gateOpen(), so PulseChannel::begin() leaves them alone; the
// trigger pin and the External Sync Out pin are routed to their PIO block at begin().

#include <cstddef>
#include <cstdint>
#include "hardware/pio.h"
#include "pulse_timing.h"

class PulseChannel {
public:
    // Records pio/sm/gpio and loads the shared pulse program (loaded into a
    // block's instruction memory only once; later channels on the same block
    // reuse the offset). Routes the pin to PIO only if connectPin is true.
    // The caller must already have claimed `sm`.
    // Returns false if the program cannot be loaded (instruction memory full).
    bool begin(PIO pio, uint sm, uint gpio, bool connectPin);

    // Loads one channel's cycle counts: pin direction output, pio_sm_init()
    // (disabled, FIFOs cleared, PC at the program start), then the three
    // timing words into the TX FIFO. Leaves the state machine disabled -- start
    // it with startPulseChannelsInSync().
    // PRECONDITION: the state machine is stopped and its output latch is LOW,
    // i.e. stopPulseChannelsLow() has run.
    // Returns false (and touches no hardware) if the timing does not fit.
    bool configure(const PulseCycles &t);

    // Switches which pin(s) the channel drives: count 1 = `gpio` only (the normal
    // program), count 2 = `gpio` and `gpio + 1` together (the dual-pin program, same
    // cycle timing). Used for COMBINE mode on the two laser pins. PRECONDITION: the
    // state machine is stopped; call configure() afterwards. Returns false if the
    // program cannot be loaded.
    bool setOutputs(uint gpio, uint count);

    PIO pio() const { return pio_; }
    uint sm() const { return sm_; }

private:
    void loadConfig();

    PIO pio_ = nullptr;
    uint sm_ = 0;
    uint gpio_ = 0;
    uint pinCount_ = 1;
    uint offset_ = 0;
    pio_sm_config config_{};
};

// Loads the dual-pin pulse program into `pio` now, so COMBINE mode can never fail
// later for lack of instruction memory. Returns false if it does not fit.
bool pulseReserveDualProgram(PIO pio);

// Most channels one group can hold (stopPulseChannelsLow() copies the list to its stack).
constexpr size_t kPulseGroupMax = 8;

// Halts every listed channel's state machine with a single CTRL write, then
// forces each pin's PIO output latch LOW through its own state machine. Runs from
// RAM with interrupts masked, so a pulse in flight is stretched by at most the
// few instructions between the halt and its SET (a few tens of ns) -- which is
// why callers gate the laser pads closed (laser_gate) BEFORE calling this; only
// the trigger output, External Sync Out and the pixel-reset gate see that tiny
// stretch. The channels must be on the PIO block of the first one or on one of its
// two neighbours (pio0 and pio1 here), and at most kPulseGroupMax of them.
void stopPulseChannelsLow(PulseChannel *const *channels, size_t count);

// Enables every listed channel's state machine on the same clock cycle, so
// their configured delays stay in exact relative phase. Same rule for the PIO
// blocks as stopPulseChannelsLow().
void startPulseChannelsInSync(PulseChannel *const *channels, size_t count);
