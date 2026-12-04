#include "cal_store.h"

#include <EEPROM.h>
#include "clock_mode.h"
#include "hardware/clocks.h"

namespace cal {
namespace {

// True if the record's place in flash is erased (never written).
bool erased(const uint8_t *rec) {
    for (size_t i = 0; i < kCalRecordSize; ++i) {
        if (rec[i] != 0xFF) {
            return false;
        }
    }
    return true;
}

}  // namespace

Stored load(int32_t *extSyncOffsetNs) {
    EEPROM.begin(kFlashStoreSize);  // (re)reads the sector
    const uint8_t *rec = EEPROM.getConstDataPtr() + kCalRecordOffset;
    if (calRecordDecode(rec, extSyncOffsetNs)) {
        return Stored::Valid;
    }
    return erased(rec) ? Stored::None : Stored::Damaged;
}

const char *store(int32_t extSyncOffsetNs) {
    uint8_t rec[kCalRecordSize];
    calRecordEncode(extSyncOffsetNs, rec);
    EEPROM.begin(kFlashStoreSize);  // (re)reads the sector, the Wi-Fi record included
    const uint8_t *now = EEPROM.getConstDataPtr() + kCalRecordOffset;
    // Nothing to write if the flash holds this record already, or if it is erased and
    // the offset is 0 (which is what load() gives for erased flash).
    if (memcmp(now, rec, sizeof(rec)) == 0 || (erased(now) && extSyncOffsetNs == 0)) {
        return nullptr;
    }
    if (clock_get_hz(clk_sys) != kStandardClockHz) {
        return "not stored: flash is written only at the 150 MHz clock; remove the clock jumper to store it";
    }
    memcpy(EEPROM.getDataPtr() + kCalRecordOffset, rec, sizeof(rec));  // marks the buffer as changed
    if (!EEPROM.commit()) {
        return "not stored: the flash write failed";
    }
    EEPROM.begin(kFlashStoreSize);  // read back
    return memcmp(EEPROM.getConstDataPtr() + kCalRecordOffset, rec, sizeof(rec)) == 0
               ? nullptr
               : "not stored: the flash write failed";
}

}  // namespace cal
