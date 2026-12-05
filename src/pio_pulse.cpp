#include "pio_pulse.h"
#include <iterator>
#include "hardware/pio_instructions.h"
#include "hardware/sync.h"

namespace {

// Instruction addresses within the pulse program: a 5-instruction preamble
// loads three FIFO words into persistent registers (ISR=delay, Y=width,
// OSR=tail), then an 8-instruction loop spends `delay` cycles low, `width`
// cycles high, `tail` cycles low. Cycle model (see pulse_timing.h):
//   SET PINS,1 on cycle 7 + delay_loaded after the in-sync enable
//   high time = width_loaded + 3 cycles
//   period    = delay_loaded + width_loaded + tail_loaded + 8 cycles
// The 7-cycle offset is the same for every channel, so it cancels between
// the channels. The delay words carry a common lead (pulse_timing.h,
// pulseOutputCycles()), which lets the External Sync Out channel rise before the trigger.
constexpr uint kPulseWrapTarget = 5;
constexpr uint kPulseWrap = 12;

// The program, with `SET PINS, <rise>` as its rising edge. rise = 1 drives one pin.
// rise = 3 drives TWO consecutive pins (COMBINE mode); every instruction and every
// cycle is otherwise identical, so the cycle model and FIFO words are shared. In
// COMBINE mode CH1 and CH2 both run it on the two laser pins; the PIO output level of
// a pin is the last value any state machine wrote (RP2350 datasheet 11.5.6), and the
// laser timing check requires DELAY >= WIDTH + 1 cycle so the pulses never touch, so
// each laser pin carries CH1's pulse and then CH2's pulse, exactly DELAY later.
// One definition for both, so the two programs cannot drift apart. (The host model in
// tools/timing_check/pio_model.py carries its own copy: change it there too.)
#define PIDG_PULSE_INSTRUCTIONS(rise)                                                \
    {                                                                                \
        (uint16_t)pio_encode_pull(false, true),     /* 0: delay word -> OSR */       \
        (uint16_t)pio_encode_mov(pio_isr, pio_osr), /* 1: ISR = delay */             \
        (uint16_t)pio_encode_pull(false, true),     /* 2: width word -> OSR */       \
        (uint16_t)pio_encode_mov(pio_y, pio_osr),   /* 3: Y = width */               \
        (uint16_t)pio_encode_pull(false, true),     /* 4: tail word -> OSR (kept) */ \
        (uint16_t)pio_encode_mov(pio_x, pio_isr),   /* 5: <-- wrap_target; X = delay */ \
        (uint16_t)pio_encode_jmp_x_dec(6),          /* 6: delay loop */              \
        (uint16_t)pio_encode_set(pio_pins, (rise)), /* 7: rising edge */             \
        (uint16_t)pio_encode_mov(pio_x, pio_y),     /* 8: X = width */               \
        (uint16_t)pio_encode_jmp_x_dec(9),          /* 9: width loop */              \
        (uint16_t)pio_encode_set(pio_pins, 0),      /* 10: falling edge */           \
        (uint16_t)pio_encode_mov(pio_x, pio_osr),   /* 11: X = tail */               \
        (uint16_t)pio_encode_jmp_x_dec(12),         /* 12: <-- wrap; tail loop */    \
    }

const uint16_t kPulseInstructions[] = PIDG_PULSE_INSTRUCTIONS(1);
const uint16_t kPulseDualInstructions[] = PIDG_PULSE_INSTRUCTIONS(3);
#undef PIDG_PULSE_INSTRUCTIONS
static_assert(std::size(kPulseInstructions) == kPulseWrap + 1, "the tail loop must be the last instruction");

constexpr pio_program_t pulseProgram(const uint16_t *instructions) {
    return {
        instructions,
        (uint8_t)std::size(kPulseInstructions),
        -1,
        0,  // pio_version: runs on any PIO
#if PICO_PIO_VERSION > 0
        0,  // used_gpio_ranges: no constraint (pins are chosen at run time)
#endif
    };
}

const pio_program_t kPulseProgram = pulseProgram(kPulseInstructions);
const pio_program_t kPulseDualProgram = pulseProgram(kPulseDualInstructions);

// The pulse program is shared by every PulseChannel on a given PIO block
// (each state machine gets its own PC/registers, so several SMs can run the
// same physical instruction memory concurrently) -- it must only be loaded
// into that block's instruction memory once, or repeated loads would exceed
// the block's 32-instruction memory. Returns the offset, or a negative
// PICO_ERROR_* if pio_add_program() found no room.
int programOffset(PIO pio, const pio_program_t *prog, bool *loaded, int *loadedOffset) {
    const uint idx = pio_get_index(pio);
    if (!loaded[idx]) {
        const int off = pio_add_program(pio, prog);
        if (off < 0) {
            return off;
        }
        loadedOffset[idx] = off;
        loaded[idx] = true;
    }
    return loadedOffset[idx];
}

int pulseProgramOffset(PIO pio, bool dual) {
    static bool loaded[2][NUM_PIOS] = {};
    static int loadedOffset[2][NUM_PIOS] = {};
    return programOffset(pio, dual ? &kPulseDualProgram : &kPulseProgram, loaded[dual], loadedOffset[dual]);
}

}  // namespace

bool pulseReserveDualProgram(PIO pio) {
    return pulseProgramOffset(pio, true) >= 0;
}

void PulseChannel::loadConfig() {
    config_ = pio_get_default_sm_config();
    sm_config_set_set_pins(&config_, gpio_, pinCount_);
    sm_config_set_wrap(&config_, offset_ + kPulseWrapTarget, offset_ + kPulseWrap);
    sm_config_set_clkdiv_int_frac8(&config_, 1, 0);
    // Load PINCTRL now, so a forced `SET PINS, 0` on this SM (stopPulseChannelsLow)
    // targets this channel's own pin(s) even before the next configure().
    pio_sm_set_config(pio_, sm_, &config_);
}

bool PulseChannel::begin(PIO pio, uint sm, uint gpio, bool connectPin) {
    pio_ = pio;
    sm_ = sm;
    gpio_ = gpio;
    pinCount_ = 1;

    const int off = pulseProgramOffset(pio_, false);
    if (off < 0) {
        return false;
    }
    offset_ = (uint)off;
    loadConfig();

    if (connectPin) {
        pio_gpio_init(pio_, gpio_);  // the PIO output latch is LOW after the boot-time PIO reset
        pio_sm_set_consecutive_pindirs(pio_, sm_, gpio_, 1, true);
    }
    return true;
}

bool PulseChannel::setOutputs(uint gpio, uint count) {
    if (count != 1 && count != 2) {
        return false;
    }
    const int off = pulseProgramOffset(pio_, count == 2);
    if (off < 0) {
        return false;
    }
    offset_ = (uint)off;
    gpio_ = gpio;
    pinCount_ = count;
    loadConfig();
    return true;
}

bool PulseChannel::configure(const PulseCycles &t) {
    PulseWords w;
    if (computePulseCounts(t, &w) != PulseFit::Ok) {
        return false;
    }
    pio_sm_set_consecutive_pindirs(pio_, sm_, gpio_, pinCount_, true);
    pio_sm_init(pio_, sm_, offset_, &config_);  // stays disabled; FIFOs cleared; PC = offset_
    pio_sm_put_blocking(pio_, sm_, w.delay);    // 3 words into a 4-deep TX FIFO: never blocks
    pio_sm_put_blocking(pio_, sm_, w.width);
    pio_sm_put_blocking(pio_, sm_, w.tail);
    return true;
}

namespace {

// A group of channels as CTRL masks: the state machines of the first channel's PIO
// block, and those of the blocks one below and one above it (RP2350 PIO CTRL:
// PREV_PIO_MASK / NEXT_PIO_MASK). One CTRL write of `pio` reaches all three blocks on
// the same clock cycle.
struct GroupMasks {
    PIO pio;
    uint32_t prev, own, next;
};

// A channel on a block that is not `pio` or one of its two neighbours is left out
// (with three PIO blocks there is none).
inline void addToMasks(GroupMasks &m, PIO pio, uint sm) {
    const uint base = pio_get_index(m.pio);
    const uint idx = pio_get_index(pio);
    if (idx == base) {
        m.own |= 1u << sm;
    } else if (idx == (base + 1) % NUM_PIOS) {
        m.next |= 1u << sm;
    } else if (idx == (base + NUM_PIOS - 1) % NUM_PIOS) {
        m.prev |= 1u << sm;
    }
}

}  // namespace

// In RAM, so no flash (XIP) cache miss can sit between the halt and the forced LOWs.
void __not_in_flash_func(stopPulseChannelsLow)(PulseChannel *const *channels, size_t count) {
    if (count == 0) {
        return;
    }
    // Read everything first: the channel list may live in flash, and nothing between
    // the halt and the forced LOWs should touch flash.
    PIO pios[kPulseGroupMax];
    uint sms[kPulseGroupMax];
    const size_t n = count < kPulseGroupMax ? count : kPulseGroupMax;
    GroupMasks m{channels[0]->pio(), 0, 0, 0};
    for (size_t i = 0; i < n; ++i) {
        pios[i] = channels[i]->pio();
        sms[i] = channels[i]->sm();
        addToMasks(m, pios[i], sms[i]);
    }
    const uint32_t halt = PIO_CTRL_NEXTPREV_SM_DISABLE_BITS |
                          ((m.prev << PIO_CTRL_PREV_PIO_MASK_LSB) & PIO_CTRL_PREV_PIO_MASK_BITS) |
                          ((m.next << PIO_CTRL_NEXT_PIO_MASK_LSB) & PIO_CTRL_NEXT_PIO_MASK_BITS);
    const uint32_t keep = PIO_CTRL_SM_ENABLE_BITS & ~(m.own << PIO_CTRL_SM_ENABLE_LSB);
    const uint32_t setLow = pio_encode_set(pio_pins, 0);
    const uint32_t irq = save_and_disable_interrupts();
    // One CTRL write halts them all, on this block and on its neighbours: the write of
    // the SDK's pio_set_sm_multi_mask_enabled(..., false), made here directly so that no
    // call can land in flash. The other state machines of this block keep their enable
    // bit; the other fields of CTRL are strobes that read as 0.
    m.pio->ctrl = (m.pio->ctrl & keep) | halt;
    // The output latch is PIO-block state (RP2350 datasheet 11.5.6): a halted SM
    // leaves it wherever it was. `SET PINS, 0` written to each SM's own SMx_INSTR
    // runs on the disabled SM, drives that SM's own pin (PINCTRL is loaded at
    // begin()) and leaves its PC alone -- one store per channel, no PINCTRL swap.
    for (size_t i = 0; i < n; ++i) {
        pios[i]->sm[sms[i]].instr = setLow;  // = pio_sm_exec()
    }
    restore_interrupts(irq);
}

void startPulseChannelsInSync(PulseChannel *const *channels, size_t count) {
    if (count == 0) {
        return;
    }
    GroupMasks m{channels[0]->pio(), 0, 0, 0};
    for (size_t i = 0; i < count; ++i) {
        addToMasks(m, channels[i]->pio(), channels[i]->sm());
    }
    // One CTRL write: SM_ENABLE and CLKDIV_RESTART for this block, and the same for the
    // neighbour blocks through NEXTPREV_SM_ENABLE / NEXTPREV_CLKDIV_RESTART.
    pio_enable_sm_multi_mask_in_sync(m.pio, m.prev, m.own, m.next);
}
