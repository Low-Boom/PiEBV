#pragma once
// Board calibration kept in flash: the External Sync Out offset (OUTPut:EXTSync:OFFSet).
//
// The calibration has a flash sector of its own (4096 bytes, the smallest unit that the
// flash can erase). The Wi-Fi set-up (wifi_config.h, net_link.cpp) is in a different
// sector, the core's EEPROM sector. A write of one cannot erase the other.
//
// Where the sector is (4 MB flash of the Pico 2 and the Pico 2 W, XIP base 0x10000000):
//   0x10000000 .. 0x103FDFFF  the firmware image (the linker's FLASH region ends here)
//   0x103FE000 .. 0x103FEFFF  the calibration sector (this file)
//   0x103FF000 .. 0x103FFFFF  the core's EEPROM sector (the Wi-Fi set-up)
// platformio.ini reserves it: `board_build.filesystem_size = 4096` makes the build give
// the core's "filesystem" region (_FS_start .. _FS_end) exactly this one sector and
// shorten the linker's FLASH region by it, so an image that is too large does not link.
// The firmware has no filesystem (it does not use LittleFS), so nothing else writes the
// region. cal_store.cpp checks the layout at boot (cal::layoutProblem()).
//
// The sector is a log of 256 slots of 16 bytes. A new value goes into the first slot
// after the last slot that is not erased; the last valid record is the value. So a write
// programs 16 bytes and erases nothing, and the record before it stays valid until the
// new one is complete: a power loss during the write leaves the old value. The sector is
// erased only when all 256 slots are used (then the old value is gone before the new one
// is there: the one write in 256 that a power loss can turn into "no record").
//
// Everything in this file has no hardware dependency (it compiles on a host:
// tools/cal_check). The flash functions are in cal_store.cpp.

#include <cstddef>
#include <cstdint>
#include <cstring>
#include "wifi_config.h"  // wifiCrc32()

constexpr uint32_t kCalFlashSizeBytes = 4u * 1024 * 1024;  // Pico 2 and Pico 2 W
constexpr size_t kCalSectorSize = 4096;                    // FLASH_SECTOR_SIZE
constexpr size_t kCalPageSize = 256;                       // FLASH_PAGE_SIZE: the unit of a program operation
// Offset of the calibration sector from the start of flash: the sector below the core's
// EEPROM sector, which is the last one.
constexpr uint32_t kCalSectorOffset = kCalFlashSizeBytes - 2 * kCalSectorSize;  // 0x3FE000
constexpr uint32_t kCalEepromSectorOffset = kCalFlashSizeBytes - kCalSectorSize;  // 0x3FF000

// One record. Fixed layout, little-endian:
//   0   4  magic "PCL2"  ("PCL1" was a 16-byte record with the offset in ns, at byte 128 of
//                         the EEPROM sector: it is not read)
//   4   8  External Sync Out offset in fs, signed (as sent, before rounding to cycles)
//  12   4  CRC-32 (IEEE 802.3) of bytes 0..11
constexpr size_t kCalRecordSize = 16;
constexpr size_t kCalSlots = kCalSectorSize / kCalRecordSize;  // 256
constexpr uint8_t kCalRecordMagic[4] = {'P', 'C', 'L', '2'};
// Largest |offset| a record can hold: 1 us, far above +-8 cycles at any clock in use.
// A record with a larger value is not valid.
constexpr int64_t kCalMaxOffsetFs = 1000000000LL;

static_assert(kCalSectorSize % kCalRecordSize == 0 && kCalPageSize % kCalRecordSize == 0, "a record does not cross a page");
static_assert(kCalSectorOffset % kCalSectorSize == 0, "sector alignment");
static_assert(kCalSectorOffset + kCalSectorSize <= kCalEepromSectorOffset, "the calibration sector overlaps the EEPROM sector");
static_assert(kCalEepromSectorOffset + kCalSectorSize == kCalFlashSizeBytes, "the EEPROM sector is the last one");

// False (and nothing written) if the offset is outside +-kCalMaxOffsetFs.
inline bool calRecordEncode(int64_t extSyncOffsetFs, uint8_t out[kCalRecordSize]) {
    if (extSyncOffsetFs < -kCalMaxOffsetFs || extSyncOffsetFs > kCalMaxOffsetFs) {
        return false;
    }
    memcpy(out, kCalRecordMagic, 4);
    const uint64_t v = (uint64_t)extSyncOffsetFs;
    for (int i = 0; i < 8; ++i) {
        out[4 + i] = (uint8_t)(v >> (8 * i));
    }
    const uint32_t crc = wifiCrc32(out, kCalRecordSize - 4);
    for (int i = 0; i < 4; ++i) {
        out[kCalRecordSize - 4 + i] = (uint8_t)(crc >> (8 * i));
    }
    return true;
}

// False if the bytes are not a valid record (erased flash, another version, damage):
// *extSyncOffsetFs is then left as it was.
inline bool calRecordDecode(const uint8_t in[kCalRecordSize], int64_t *extSyncOffsetFs) {
    if (memcmp(in, kCalRecordMagic, 4) != 0) {
        return false;
    }
    uint32_t crc = 0;
    uint64_t v = 0;
    for (int i = 0; i < 4; ++i) {
        crc |= (uint32_t)in[kCalRecordSize - 4 + i] << (8 * i);
    }
    for (int i = 0; i < 8; ++i) {
        v |= (uint64_t)in[4 + i] << (8 * i);
    }
    const int64_t fs = (int64_t)v;
    if (crc != wifiCrc32(in, kCalRecordSize - 4) || fs < -kCalMaxOffsetFs || fs > kCalMaxOffsetFs) {
        return false;
    }
    *extSyncOffsetFs = fs;
    return true;
}

inline bool calSlotErased(const uint8_t *slot) {
    for (size_t i = 0; i < kCalRecordSize; ++i) {
        if (slot[i] != 0xFF) {
            return false;
        }
    }
    return true;
}

// What a sector holds.
struct CalScan {
    int valid = -1;            // slot of the last valid record, or -1: none
    int64_t offsetFs = 0;      // its value (0 if there is none)
    size_t used = 0;           // slots up to the last one that is not erased; the next write goes to slot `used`
    bool damagedAfter = false; // a slot after the last valid record is not erased and not a record:
                               // a write that did not finish, or damage. The value can be an old one.
};

inline CalScan calScan(const uint8_t sector[kCalSectorSize]) {
    CalScan s;
    for (size_t i = 0; i < kCalSlots; ++i) {
        const uint8_t *slot = sector + i * kCalRecordSize;
        if (calSlotErased(slot)) {
            continue;
        }
        s.used = i + 1;
        if (calRecordDecode(slot, &s.offsetFs)) {
            s.valid = (int)i;
            s.damagedAfter = false;
        } else {
            s.damagedAfter = true;
        }
    }
    return s;
}

// What store() must do to make `extSyncOffsetFs` the value that the sector holds.
enum class CalWrite : uint8_t {
    Nothing,  // the sector holds it already (or it is 0 and the sector is erased)
    Append,   // program one record into slot CalScan::used
    Erase,    // all slots are used: erase the sector, then program slot 0
};

inline CalWrite calWritePlan(const CalScan &s, int64_t extSyncOffsetFs) {
    if (s.used == 0) {
        return extSyncOffsetFs == 0 ? CalWrite::Nothing : CalWrite::Append;  // erased flash reads as 0
    }
    // A slot that is not a record after the value is always followed by a new record, so
    // that the sector reads clean again.
    if (s.valid >= 0 && !s.damagedAfter && s.offsetFs == extSyncOffsetFs) {
        return CalWrite::Nothing;
    }
    return s.used < kCalSlots ? CalWrite::Append : CalWrite::Erase;
}

// The 256-byte page image that programs `rec` into slot `slot` and changes no other
// byte: flash programming only clears bits, and every other byte of the image is 0xFF.
// Returns the offset of the page in the sector.
inline size_t calPageImage(size_t slot, const uint8_t rec[kCalRecordSize], uint8_t page[kCalPageSize]) {
    const size_t at = slot * kCalRecordSize;
    memset(page, 0xFF, kCalPageSize);
    memcpy(page + at % kCalPageSize, rec, kCalRecordSize);
    return at - at % kCalPageSize;
}

namespace cal {

// What the flash holds for the calibration.
enum class Stored : uint8_t {
    None,     // erased: never written (offset 0)
    Valid,    // a record, and nothing after it
    Stale,    // a record, but a later write did not finish or is damaged: the value can be an old one
    Damaged,  // not erased and no valid record (offset 0)
};

// nullptr, or why the calibration sector cannot be used (the build's flash layout is not
// the one this file expects). Then load() gives None and store() does not write.
const char *layoutProblem();

// Reads the sector. *extSyncOffsetFs is set only for Valid and Stale. A flash read; no write.
Stored load(int64_t *extSyncOffsetFs);

// Writes a record if the flash holds another value (16 bytes programmed; one sector
// erase before it in one write of 256: the command loop stops for that time, so the
// caller must not be ARMED). nullptr, or why the value is not in flash ("not stored:
// ..."). Written only at the 150 MHz clock, as the Wi-Fi set-up (net_link.h).
const char *store(int64_t extSyncOffsetFs);

}  // namespace cal
