// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <stdint.h>

// The STM32F205 on the original X9D Plus. See docs in README for pin sources.
// Indices in these tables are the public HID report order. Do not reorder.
enum { PORT_A, PORT_B, PORT_C, PORT_D, PORT_E, PORT_COUNT };
typedef struct { uint8_t port, bit; } Contact;
static const Contact contacts[] = {
    {PORT_D, 14}, {PORT_E, 14}, // SH, SF
    {PORT_B, 5}, {PORT_E, 0},   // SA down, up
    {PORT_E, 1}, {PORT_E, 2},   // SB
    {PORT_E, 15}, {PORT_A, 5},  // SC
    {PORT_E, 7}, {PORT_E, 13},  // SD
    {PORT_B, 3}, {PORT_B, 4},   // SE
    {PORT_E, 9}, {PORT_E, 8},   // SG
    {PORT_E, 4}, {PORT_E, 3},   // Left horizontal trim, left and right
    {PORT_E, 6}, {PORT_E, 5},   // Left vertical trim, down and up
    {PORT_C, 1}, {PORT_C, 13},  // Right horizontal trim, left and right
    {PORT_C, 3}, {PORT_C, 2},   // Right vertical trim, down and up
    {PORT_D, 7}, {PORT_D, 3}, {PORT_D, 2},    // MENU, PAGE, EXIT
    {PORT_E, 10}, {PORT_E, 11}, {PORT_E, 12}, // +, -, ENT
};
// Right X/Y, left Y/X, S1, S2, LS, RS. No floating input for an aftermarket S3.
static const uint8_t channels[] = {1, 0, 3, 2, 6, 8, 14, 15};
enum {
    AXES = sizeof(channels) / sizeof(channels[0]),
    BUTTONS = sizeof(contacts) / sizeof(contacts[0])
};
typedef struct { uint16_t axis[AXES]; uint32_t buttons; } Report;
_Static_assert(AXES == 8 && BUTTONS == 28 && sizeof(Report) == 20,
               "Keep the HID report descriptor in sync");

static inline uint16_t orient(unsigned slot, uint16_t raw) {
    // Invert right horizontal and left vertical only. Preserve all 12 bits.
    return (slot == 0 || slot == 2) ? 4095u - raw : raw;
}
static inline uint32_t pressed(const uint32_t levels[PORT_COUNT]) {
    uint32_t result = 0;
    for (unsigned i = 0; i < BUTTONS; i++) {
        Contact c = contacts[i];
        if ((levels[c.port] & (1u << c.bit)) == 0) result |= (1u << i);
    }
    return result;
}
// Accept a digital edge after three matching samples. Axes remain continuous.
static inline uint32_t debounce(uint32_t current, uint32_t previous, uint32_t older, uint32_t stable) {
    uint32_t changed = (current ^ previous) | (current ^ older);
    return (stable & changed) | (current & ~changed);
}
