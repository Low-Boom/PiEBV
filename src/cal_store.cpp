#include "cal_store.h"

#include <Arduino.h>
#include "clock_mode.h"
#include "hardware/clocks.h"
#include "hardware/flash.h"

// The flash layout of this build, from the linker script that the build generates
// (.pio/build/<env>/memmap_default.ld).
extern "C" {
extern uint8_t _FS_start;         // the "filesystem" region: the calibration sector
extern uint8_t _FS_end;
extern uint8_t _EEPROM_start;     // the core's EEPROM sector (the Wi-Fi set-up)
extern char __flash_binary_end;   // end of the firmware image (code, data, the radio firmware)
}

static_assert(PICO_FLASH_SIZE_BYTES == kCalFlashSizeBytes, "cal_store.h is written for a 4 MB flash");
static_assert(FLASH_SECTOR_SIZE == kCalSectorSize && FLASH_PAGE_SIZE == kCalPageSize, "flash geometry");

namespace cal {
namespace {

// An address as a number the compiler knows nothing about, so that it cannot decide a
// comparison of two linker symbols at compile time.
uintptr_t addr(const void *p) {
    uintptr_t v = (uintptr_t)p;
    __asm__ volatile("" : "+r"(v));
    return v;
}

const uint8_t *sector() { return (const uint8_t *)(XIP_BASE + kCalSectorOffset); }

// The flash operations, with the measures of the core's EEPROM.commit(): interrupts off
// and the other core idle (it is not started in this firmware), so nothing runs from
// flash while the flash chip is out of its read mode. The radio driver's work waits for
// that time, as it does for a write of the Wi-Fi set-up.
void flashWrite(bool erase, size_t pageOffset, const uint8_t page[kCalPageSize]) {
    noInterrupts();
    rp2040.idleOtherCore();
    if (erase) {
        flash_range_erase(kCalSectorOffset, kCalSectorSize);
    }
    flash_range_program(kCalSectorOffset + pageOffset, page, kCalPageSize);
    rp2040.resumeOtherCore();
    interrupts();
}

}  // namespace

const char *layoutProblem() {
    const uintptr_t fsStart = addr(&_FS_start), fsEnd = addr(&_FS_end);
    const uintptr_t eeprom = addr(&_EEPROM_start), imageEnd = addr(&__flash_binary_end);
    const uintptr_t want = XIP_BASE + kCalSectorOffset;
    if (fsStart != want || fsEnd != want + kCalSectorSize) {
        return "EXTSYNCOFFSET cannot be stored: the build does not reserve the calibration sector (filesystem_size 4096)";
    }
    if (eeprom != XIP_BASE + kCalEepromSectorOffset) {
        return "EXTSYNCOFFSET cannot be stored: the EEPROM sector is not the last flash sector";
    }
    if (imageEnd > want) {
        return "EXTSYNCOFFSET cannot be stored: the firmware image overlaps the calibration sector";
    }
    return nullptr;
}

Stored load(int64_t *extSyncOffsetFs) {
    if (layoutProblem()) {
        return Stored::None;
    }
    const CalScan s = calScan(sector());
    if (s.valid < 0) {
        return s.used ? Stored::Damaged : Stored::None;
    }
    *extSyncOffsetFs = s.offsetFs;
    return s.damagedAfter ? Stored::Stale : Stored::Valid;
}

const char *store(int64_t extSyncOffsetFs) {
    if (layoutProblem()) {
        return "not stored: this firmware build has no calibration sector (see :DIAG:HARD?)";
    }
    uint8_t rec[kCalRecordSize];
    if (!calRecordEncode(extSyncOffsetFs, rec)) {
        return "not stored: the value is too large for the flash record";
    }
    const CalScan s = calScan(sector());
    const CalWrite plan = calWritePlan(s, extSyncOffsetFs);
    if (plan == CalWrite::Nothing) {
        return nullptr;
    }
    if (clock_get_hz(clk_sys) != kStandardClockHz) {
        return "not stored: flash is written only at the 150 MHz clock; remove the clock jumper to store it";
    }
    const size_t slot = plan == CalWrite::Erase ? 0 : s.used;
    uint8_t page[kCalPageSize];
    const size_t pageOffset = calPageImage(slot, rec, page);
    flashWrite(plan == CalWrite::Erase, pageOffset, page);
    // Read back: the new record must be the last one, with nothing after it.
    const CalScan now = calScan(sector());
    return now.valid == (int)slot && now.used == slot + 1 && !now.damagedAfter && now.offsetFs == extSyncOffsetFs
               ? nullptr
               : "not stored: the flash write failed";
}

}  // namespace cal
