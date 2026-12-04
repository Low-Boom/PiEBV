#pragma once
// Board calibration kept in flash: the External Sync Out offset (OUTPut:EXTSync:OFFSet).
//
// The core's EEPROM sector (one 4096-byte flash sector) holds two records, each with
// its own magic and CRC, so each is valid or absent on its own:
//   bytes   0..107  the Wi-Fi set-up (wifi_config.h, written by net_link.cpp)
//   bytes 128..143  the calibration record (this file)
// Both writers open the sector with EEPROM.begin(kFlashStoreSize) and change only their
// own bytes, so a write of one record carries the other one over unchanged. A board
// that was programmed before this record existed has erased flash (0xFF) at 128..143:
// that reads as "no record", offset 0.
//
// The record functions have no hardware dependency (they compile on a host). The two
// flash functions are in cal_store.cpp.

#include <cstddef>
#include <cstdint>
#include <cstring>
#include "wifi_config.h"

constexpr size_t kFlashStoreSize = 256;      // EEPROM.begin() size: a multiple of the 256-byte flash page
constexpr size_t kCalRecordOffset = 128;
// Fixed layout, little-endian:
//   0   4  magic "PCL1"
//   4   4  External Sync Out offset in ns, signed (as sent, before rounding to cycles)
//   8   4  0
//  12   4  CRC-32 (IEEE 802.3) of bytes 0..11
constexpr size_t kCalRecordSize = 16;
constexpr uint8_t kCalRecordMagic[4] = {'P', 'C', 'L', '1'};

static_assert(kWifiRecordSize <= kCalRecordOffset, "the two flash records overlap");
static_assert(kCalRecordOffset + kCalRecordSize <= kFlashStoreSize && kFlashStoreSize % 256 == 0, "flash store size");

inline void calRecordEncode(int32_t extSyncOffsetNs, uint8_t out[kCalRecordSize]) {
    memset(out, 0, kCalRecordSize);
    memcpy(out, kCalRecordMagic, 4);
    const uint32_t v = (uint32_t)extSyncOffsetNs;
    for (int i = 0; i < 4; ++i) {
        out[4 + i] = (uint8_t)(v >> (8 * i));
    }
    const uint32_t crc = wifiCrc32(out, kCalRecordSize - 4);
    for (int i = 0; i < 4; ++i) {
        out[kCalRecordSize - 4 + i] = (uint8_t)(crc >> (8 * i));
    }
}

// False if the bytes are not a valid record (erased flash, another version, damage):
// *extSyncOffsetNs is then left as it was.
inline bool calRecordDecode(const uint8_t in[kCalRecordSize], int32_t *extSyncOffsetNs) {
    if (memcmp(in, kCalRecordMagic, 4) != 0) {
        return false;
    }
    uint32_t crc = 0, v = 0;
    for (int i = 0; i < 4; ++i) {
        crc |= (uint32_t)in[kCalRecordSize - 4 + i] << (8 * i);
        v |= (uint32_t)in[4 + i] << (8 * i);
    }
    if (crc != wifiCrc32(in, kCalRecordSize - 4) || in[8] || in[9] || in[10] || in[11]) {
        return false;
    }
    *extSyncOffsetNs = (int32_t)v;
    return true;
}

namespace cal {

// What the flash holds for the calibration record.
enum class Stored : uint8_t {
    None,     // erased: never written (offset 0)
    Valid,
    Damaged,  // not erased and not a valid record (offset 0)
};

// Reads the record. *extSyncOffsetNs is set only for Stored::Valid. A flash read; no write.
Stored load(int32_t *extSyncOffsetNs);

// Writes the record if the flash holds something else (one sector erase: the command
// loop stops for that time, so the caller must not be ARMED). nullptr, or why the value
// is not in flash ("not stored: ..."). Written only at the 150 MHz clock, as the Wi-Fi
// set-up (net_link.h).
const char *store(int32_t extSyncOffsetNs);

}  // namespace cal
