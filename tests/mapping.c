// SPDX-License-Identifier: GPL-3.0-or-later
#include "mapping.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
    // All ADC values, including the otherwise easy to miss 4095 endpoint.
    const unsigned adc[] = {1, 0, 3, 2, 6, 8, 14, 15};
    for (unsigned slot = 0; slot < AXES; ++slot) {
        assert(channels[slot] == adc[slot]);
        for (unsigned n = 0; n < 4096; ++n) {
            unsigned output = orient(slot, n);
            if (slot == 0 || slot == 2) assert(output + n == 4095);
            else assert(output == n);
        }
    }

    // Independent pin table in report order. Each byte holds port:pin.
    const uint8_t expected[28] = {
        0x3e,0x4e,0x15,0x40,0x41,0x42,0x4f,0x05,0x47,0x4d,0x13,0x14,0x49,0x48,
        0x44,0x43,0x46,0x45,0x21,0x2d,0x23,0x22,0x37,0x33,0x32,0x4a,0x4b,0x4c
    };
    uint32_t levels[] = {65535,65535,65535,65535,65535};
    assert(pressed(levels) == 0);
    for (unsigned i = 0; i < BUTTONS; i++) {
        unsigned port = expected[i] >> 4;
        unsigned pin = expected[i] & 15;
        uint32_t bit = 1u << i;
        levels[port] &= ~(1u << pin);
        assert(pressed(levels) == bit);
        levels[port] |= 1u << pin;
        assert(pressed(levels) == 0);
        assert(debounce(bit,0,0,0) == 0);
        assert(debounce(bit,bit,0,0) == 0);
        assert(debounce(bit,bit,bit,0) == bit);
        assert(debounce(0,0,bit,bit) == bit);
        assert(debounce(0,0,0,bit) == 0);
    }
    levels[3] &= ~(1u<<14);
    levels[4] &= ~(1u<<12);
    assert(pressed(levels) == (1u | (1u<<27)));
    puts("PASS: 8 axes, 32768 values, 28 contacts, simultaneous inputs and debounce");
}
