// Host check of the calibration store's record logic (the real ../../src/cal_store.h):
// record encode and decode, the scan of a sector, the write plan and the page image.
// The flash is a 4096-byte array with the two operations of NOR flash: an erase sets a
// sector to 0xFF, a program can only clear bits. writeValue() below is the sequence of
// cal::store() in src/cal_store.cpp, without the hardware calls.
//
//    g++ -std=c++17 -O2 -Wall -Wextra -o cal_check cal_check.cpp && ./cal_check
//
// Exit code 0 and "cal_check: all checks passed" = good.
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "../../src/cal_store.h"

static int failures = 0;
#define CHECK(cond)                                                    \
    do {                                                               \
        if (!(cond)) {                                                 \
            ++failures;                                                \
            printf("FAIL line %d: %s\n", __LINE__, #cond);             \
        }                                                              \
    } while (0)

struct Flash {
    uint8_t b[kCalSectorSize];
    int erases = 0, programs = 0;
    Flash() { memset(b, 0xFF, sizeof b); }
    void erase() { memset(b, 0xFF, sizeof b); ++erases; }
    // Programs the first `bytes` bytes of a page image (a power loss cuts the rest).
    void program(size_t off, const uint8_t page[kCalPageSize], size_t bytes = kCalPageSize) {
        CHECK(off % kCalPageSize == 0 && off + kCalPageSize <= kCalSectorSize);
        for (size_t i = 0; i < bytes; ++i) b[off + i] &= page[i];
        ++programs;
    }
};

enum class Cut { None, AfterErase, InProgram };

// cal::store() without the clock check. Returns true if the read-back is good.
// `cut` stops the sequence as a power loss does; `cutBytes` = record bytes programmed.
static bool writeValue(Flash &f, int64_t fs, Cut cut = Cut::None, size_t cutBytes = 0) {
    uint8_t rec[kCalRecordSize];
    if (!calRecordEncode(fs, rec)) return false;
    const CalScan s = calScan(f.b);
    const CalWrite plan = calWritePlan(s, fs);
    if (plan == CalWrite::Nothing) return true;
    const size_t slot = plan == CalWrite::Erase ? 0 : s.used;
    uint8_t page[kCalPageSize];
    const size_t off = calPageImage(slot, rec, page);
    // The image changes only the record's 16 bytes.
    for (size_t i = 0; i < kCalPageSize; ++i) {
        const size_t at = off + i;
        const bool inRec = at >= slot * kCalRecordSize && at < (slot + 1) * kCalRecordSize;
        CHECK(inRec ? page[i] == rec[at - slot * kCalRecordSize] : page[i] == 0xFF);
    }
    if (plan == CalWrite::Erase) f.erase();
    if (cut == Cut::AfterErase) return false;
    if (cut == Cut::InProgram) {
        f.program(off, page, slot * kCalRecordSize - off + cutBytes);
        return false;
    }
    f.program(off, page);
    const CalScan now = calScan(f.b);
    return now.valid == (int)slot && now.used == slot + 1 && !now.damagedAfter && now.offsetFs == fs;
}

static bool contains(const uint8_t *hay, size_t n, const char *needle) {
    const size_t m = strlen(needle);
    for (size_t i = 0; i + m <= n; ++i) {
        if (memcmp(hay + i, needle, m) == 0) return true;
    }
    return false;
}

int main() {
    // --- record encode / decode
    {
        const int64_t values[] = {0, 1, -1, 10000000, -13333333, 56666666, -56666667, kCalMaxOffsetFs, -kCalMaxOffsetFs};
        for (int64_t v : values) {
            uint8_t rec[kCalRecordSize];
            int64_t got = 12345;
            CHECK(calRecordEncode(v, rec));
            CHECK(calRecordDecode(rec, &got) && got == v);
            CHECK(memcmp(rec, "PCL2", 4) == 0);
            // Every single-bit error is seen (CRC-32), and the output is left as it was.
            for (size_t bit = 0; bit < kCalRecordSize * 8; ++bit) {
                uint8_t bad[kCalRecordSize];
                memcpy(bad, rec, sizeof bad);
                bad[bit / 8] ^= (uint8_t)(1u << (bit % 8));
                got = 777;
                CHECK(!calRecordDecode(bad, &got) && got == 777);
            }
        }
        uint8_t rec[kCalRecordSize];
        memset(rec, 0x5A, sizeof rec);
        CHECK(!calRecordEncode(kCalMaxOffsetFs + 1, rec) && !calRecordEncode(-kCalMaxOffsetFs - 1, rec));
        CHECK(rec[0] == 0x5A);  // nothing written
        int64_t got = 5;
        uint8_t blank[kCalRecordSize], zero[kCalRecordSize] = {0};
        memset(blank, 0xFF, sizeof blank);
        CHECK(!calRecordDecode(blank, &got) && !calRecordDecode(zero, &got) && got == 5);
        // A record with a good CRC and a value outside the range is not valid.
        CHECK(calRecordEncode(1, rec));
        const uint64_t big = (uint64_t)(kCalMaxOffsetFs + 1);
        for (int i = 0; i < 8; ++i) rec[4 + i] = (uint8_t)(big >> (8 * i));
        const uint32_t crc = wifiCrc32(rec, 12);
        for (int i = 0; i < 4; ++i) rec[12 + i] = (uint8_t)(crc >> (8 * i));
        CHECK(!calRecordDecode(rec, &got) && got == 5);
        // The old record ("PCL1", offset in ns, CRC of bytes 0..11) is not read.
        memset(rec, 0, sizeof rec);
        memcpy(rec, "PCL1", 4);
        rec[4] = 10;
        const uint32_t crc1 = wifiCrc32(rec, 12);
        for (int i = 0; i < 4; ++i) rec[12 + i] = (uint8_t)(crc1 >> (8 * i));
        CHECK(!calRecordDecode(rec, &got) && got == 5);
    }

    // --- blank sector
    {
        Flash f;
        const CalScan s = calScan(f.b);
        CHECK(s.valid == -1 && s.used == 0 && !s.damagedAfter && s.offsetFs == 0);
        CHECK(calWritePlan(s, 0) == CalWrite::Nothing && calWritePlan(s, 5) == CalWrite::Append);
        CHECK(writeValue(f, 0) && f.programs == 0 && f.erases == 0);  // 0 on erased flash: no write
    }

    // --- one record, and the same value again
    {
        Flash f;
        CHECK(writeValue(f, -13333333));
        CalScan s = calScan(f.b);
        CHECK(s.valid == 0 && s.used == 1 && !s.damagedAfter && s.offsetFs == -13333333);
        CHECK(f.programs == 1 && f.erases == 0);
        CHECK(writeValue(f, -13333333) && f.programs == 1);  // equal: no write
        CHECK(writeValue(f, 0) && f.programs == 2);          // 0 over a record: written
        s = calScan(f.b);
        CHECK(s.valid == 1 && s.offsetFs == 0 && s.used == 2);
    }

    // --- many records: the last one is the value; a full sector is erased once
    {
        Flash f;
        for (int i = 1; i <= (int)kCalSlots; ++i) {
            CHECK(writeValue(f, i * 1000));
            const CalScan s = calScan(f.b);
            CHECK(s.valid == i - 1 && s.used == (size_t)i && s.offsetFs == i * 1000 && !s.damagedAfter);
        }
        CHECK(f.erases == 0 && f.programs == (int)kCalSlots);
        CalScan s = calScan(f.b);
        CHECK(s.used == kCalSlots && calWritePlan(s, 256000) == CalWrite::Nothing);
        CHECK(calWritePlan(s, 7) == CalWrite::Erase);
        // The log holds nothing that the core's update stub could read as a file
        // system or as an update command (see docs/design/FIRMWARE_HW.md).
        CHECK(!contains(f.b, sizeof f.b, "littlefs") && !contains(f.b, sizeof f.b, "Pico OTA"));
        CHECK(writeValue(f, 7) && f.erases == 1);
        s = calScan(f.b);
        CHECK(s.valid == 0 && s.used == 1 && s.offsetFs == 7 && !s.damagedAfter);
        for (size_t i = kCalRecordSize; i < kCalSectorSize; ++i) CHECK(f.b[i] == 0xFF);
        // 1000 more writes: one erase for each 256.
        for (int i = 0; i < 1000; ++i) CHECK(writeValue(f, 100 + i));
        CHECK(f.erases == 1 + (1 + 1000) / 256 && calScan(f.b).offsetFs == 1099);
    }

    // --- power loss in the program of a record: the value before it stays
    for (size_t before : {(size_t)1, (size_t)15, (size_t)16, (size_t)255}) {  // slots used before the cut write
        for (size_t cutBytes = 0; cutBytes <= kCalRecordSize; ++cutBytes) {
            Flash f;
            for (size_t i = 0; i < before; ++i) CHECK(writeValue(f, 1000 + (int64_t)i));
            const int64_t old = 1000 + (int64_t)before - 1;
            writeValue(f, -42000000, Cut::InProgram, cutBytes);
            CalScan s = calScan(f.b);
            if (cutBytes == kCalRecordSize) {  // the program finished
                CHECK(s.valid == (int)before && s.offsetFs == -42000000 && !s.damagedAfter);
            } else if (cutBytes == 0) {        // nothing programmed
                CHECK(s.valid == (int)before - 1 && s.offsetFs == old && !s.damagedAfter && s.used == before);
            } else {                           // a torn record: reported, the old value is used
                CHECK(s.valid == (int)before - 1 && s.offsetFs == old && s.damagedAfter && s.used == before + 1);
                // The same old value sent again is written (the sector then reads clean).
                CHECK(calWritePlan(s, old) != CalWrite::Nothing);
            }
            // The next write goes after the torn slot and reads back good.
            CHECK(writeValue(f, 5555));
            s = calScan(f.b);
            CHECK(s.offsetFs == 5555 && !s.damagedAfter);
        }
    }
    // A program cut inside a byte: some of the record's 0 bits are programmed, in any order.
    {
        srand(4);
        for (int n = 0; n < 2000; ++n) {
            Flash f;
            CHECK(writeValue(f, 20000000));
            uint8_t rec[kCalRecordSize];
            calRecordEncode(-26666667, rec);
            bool all = true;
            for (size_t i = 0; i < kCalRecordSize; ++i) {
                const uint8_t keep = (uint8_t)(rand() & 0xFF);  // bits that were not yet programmed
                f.b[kCalRecordSize + i] &= (uint8_t)(rec[i] | keep);
                all = all && f.b[kCalRecordSize + i] == rec[i];
            }
            const CalScan s = calScan(f.b);
            if (all) {
                CHECK(s.offsetFs == -26666667);
            } else {
                CHECK(s.valid == 0 && s.offsetFs == 20000000);
                CHECK(s.damagedAfter == !calSlotErased(f.b + kCalRecordSize));
            }
        }
    }

    // --- power loss between the erase of a full sector and the program: no record
    {
        Flash f;
        for (size_t i = 0; i < kCalSlots; ++i) CHECK(writeValue(f, 1 + (int64_t)i));
        writeValue(f, 9, Cut::AfterErase);
        const CalScan s = calScan(f.b);
        CHECK(s.valid == -1 && s.used == 0 && !s.damagedAfter);  // reads as "no record": offset 0
    }

    // --- bit flips
    {
        Flash base;
        CHECK(writeValue(base, 1111) && writeValue(base, 2222) && writeValue(base, 3333));
        // In the last record: the record before it is the value, and it is reported.
        for (size_t bit = 0; bit < kCalRecordSize * 8; ++bit) {
            Flash f = base;
            f.b[2 * kCalRecordSize + bit / 8] ^= (uint8_t)(1u << (bit % 8));
            const CalScan s = calScan(f.b);
            CHECK(s.valid == 1 && s.offsetFs == 2222 && s.damagedAfter && s.used == 3);
            CHECK(writeValue(f, 3333));  // sent again: appended
            const CalScan t = calScan(f.b);
            CHECK(t.valid == 3 && t.offsetFs == 3333 && !t.damagedAfter);
        }
        // In an older record: no effect.
        for (size_t bit = 0; bit < 2 * kCalRecordSize * 8; ++bit) {
            Flash f = base;
            f.b[bit / 8] ^= (uint8_t)(1u << (bit % 8));
            const CalScan s = calScan(f.b);
            CHECK(s.valid == 2 && s.offsetFs == 3333 && !s.damagedAfter && s.used == 3);
        }
        // In the erased part (every bit of the sector after the records): reported, the
        // value is unchanged, and the next write goes after the bad slot.
        for (size_t bit = 3 * kCalRecordSize * 8; bit < kCalSectorSize * 8; ++bit) {
            Flash f = base;
            f.b[bit / 8] ^= (uint8_t)(1u << (bit % 8));
            const CalScan s = calScan(f.b);
            const size_t slot = bit / 8 / kCalRecordSize;
            CHECK(s.valid == 2 && s.offsetFs == 3333 && s.damagedAfter && s.used == slot + 1);
            CHECK(calWritePlan(s, 3333) == (slot + 1 < kCalSlots ? CalWrite::Append : CalWrite::Erase));
            CHECK(writeValue(f, 4444) && calScan(f.b).offsetFs == 4444 && !calScan(f.b).damagedAfter);
        }
        // The only record damaged: no valid record.
        Flash f;
        CHECK(writeValue(f, 1234));
        f.b[5] ^= 0x10;
        const CalScan s = calScan(f.b);
        CHECK(s.valid == -1 && s.used == 1 && s.damagedAfter && s.offsetFs == 0);
        CHECK(calWritePlan(s, 0) == CalWrite::Append);  // also 0 is written over damage
        CHECK(writeValue(f, 0) && calScan(f.b).valid == 1 && !calScan(f.b).damagedAfter);
    }

    // --- a sector of other data (not erased, no record) is "damaged", and a write repairs it
    {
        Flash f;
        for (size_t i = 0; i < kCalSectorSize; ++i) f.b[i] = (uint8_t)(i * 7 + 3);
        CalScan s = calScan(f.b);
        CHECK(s.valid == -1 && s.used == kCalSlots && s.damagedAfter);
        CHECK(calWritePlan(s, 0) == CalWrite::Erase);
        CHECK(writeValue(f, -5000000) && f.erases == 1);
        s = calScan(f.b);
        CHECK(s.valid == 0 && s.used == 1 && s.offsetFs == -5000000 && !s.damagedAfter);
    }

    // --- layout constants
    CHECK(kCalSectorOffset == 0x3FE000 && kCalEepromSectorOffset == 0x3FF000 && kCalSlots == 256);

    if (failures) {
        printf("cal_check: %d check(s) FAILED\n", failures);
        return 1;
    }
    printf("cal_check: all checks passed\n");
    return 0;
}
