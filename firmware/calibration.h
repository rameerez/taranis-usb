// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "mapping.h"
#include <stdbool.h>

// One unnumbered 60-byte HID feature. Calibration lives only in SRAM.
typedef struct {
    uint16_t low, mid, high;
} Range;
typedef struct {
    uint8_t tag[4];
    Range range[8];
    uint8_t centered, invert, dead, margin, jitter, reserved;
    uint16_t token;
} Profile;
typedef struct {
    uint8_t tag[4];
    uint16_t raw[8], output[8];
    uint32_t buttons;
    uint16_t token;
    uint8_t reserved[18];
} Snapshot;
_Static_assert(sizeof(Profile) == 60 && sizeof(Snapshot) == 60,
               "Unexpected HID feature layout");

static inline bool valid(const Profile *p) {
    if (p->tag[0] != 'T' || p->tag[1] != 'U' || p->tag[2] != 'C' || p->tag[3] != '1')
        return false;
    if (p->dead > 100 || p->margin > 50 || p->jitter > 24 || p->reserved || !p->token)
        return false;
    for (unsigned j = 0; j < 8; j++) {
        Range r = p->range[j];
        if (r.high > 4095 || r.high < r.low + 1600 || r.mid < r.low + 500 ||
            r.high < r.mid + 500)
            return false;
    }
    return true;
}

static inline unsigned scale(unsigned v, unsigned l, unsigned h, unsigned span) {
    if (v <= l)
        return 0;
    if (v >= h)
        return span;
    return ((v - l) * span + (h - l) / 2) / (h - l);
}

// Endpoints have 16-bit containers and a symmetric 0..4094 HID range.
// 2047 is exactly zero in a normalized browser gamepad axis.
static inline uint16_t mapped(const Profile *p, unsigned i, unsigned v) {
    Range r = p->range[i];
    unsigned reserve = ((r.high - r.low) * p->margin + 500) / 1000;
    unsigned lo = r.low + reserve, hi = r.high - reserve;
    unsigned value;
    if (p->centered & (1u << i)) {
        unsigned lower = r.mid - ((r.mid - lo) * p->dead + 500) / 1000;
        unsigned upper = r.mid + ((hi - r.mid) * p->dead + 500) / 1000;
        value = v < r.mid ? scale(v, lo, lower, 2047) : 2047 + scale(v, upper, hi, 2047);
    } else {
        // Non-spring throttle, knobs and sliders have no center detent.
        value = scale(v, lo, hi, 4094);
    }
    return (p->invert & (1u << i)) ? 4094 - value : value;
}

// Suppress a few ADC counts of noise. Large movements pass on the same scan.
// Never hold an old value just outside a center or stop.
static inline uint16_t filtered(const Profile *p, unsigned i, uint16_t sample, uint16_t *held) {
    unsigned delta = sample > *held ? sample - *held : *held - sample;
    unsigned y = mapped(p, i, sample);
    if (*held > 4095 || delta > p->jitter || y == 0 || y == 4094 ||
        (y == 2047 && (p->centered & (1u << i))))
        *held = sample;
    return mapped(p, i, *held);
}
