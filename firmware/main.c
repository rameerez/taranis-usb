// SPDX-License-Identifier: GPL-3.0-or-later
// Private builds only. 1209:0001 is shared and not universally unique.
// Do not use this test identifier outside private tests or on distributed devices.
// Do not touch the power latch, RF modules, charger, external storage or flash.
#include "calibration.h"
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <libopencm3/usb/usbd.h>
#include <libopencm3/usb/hid.h>
#define REG(x) (*(volatile uint32_t *)(x))
#define BIT(n) (1u << (n))
#define CLK(off) REG(0x40023800u + (off))
#define ADC(off) REG(0x40012000u + (off))
#define PORT(n, off) REG(0x40020000u + ((n) * 0x400u) + (off))
#define A PORT_A
#define B PORT_B
#define C PORT_C
#define IDR(n) PORT((n), 0x10)

void *memcpy(void *dst, const void *src, size_t n) {
    uint8_t *d = dst;
    const uint8_t *s = src;
    while (n--)
        *d++ = *s++;
    return dst;
}
void *memset(void *dst, int c, size_t n) {
    uint8_t *d = dst;
    while (n--)
        *d++ = (uint8_t)c;
    return dst;
}
int memcmp(const void *p, const void *q, size_t n) {
    const uint8_t *s = p, *t = q;
    while (n--) {
        if (*s != *t)
            return (int)*s - *t;
        s++;
        t++;
    }
    return 0;
}
size_t strlen(const char *s) {
    size_t n = 0;
    while (s[n])
        n++;
    return n;
}
void __aeabi_memcpy(void *d, const void *s, size_t n) { memcpy(d, s, n); }
void __aeabi_memcpy4(void *d, const void *s, size_t n) { memcpy(d, s, n); }
void __aeabi_memclr4(void *d, size_t n) { memset(d, 0, n); }
static void delay_loops(unsigned cycles) {
    while (cycles--)
        __asm volatile("nop");
}
static void halt(void) {
    while (1)
        __asm volatile("wfi");
}
extern unsigned __zero_start[], __zero_end[];
void start(void);
__attribute__((section(".vectors"), used))
const uintptr_t vectors[16] = {0x20010000, (uintptr_t)start, [2 ... 15] = (uintptr_t)halt};

// clang-format off
static const uint8_t report_desc[] = {
    0x05,1, 0x09,4, 0xa1,1, // Generic Desktop joystick
    0x09,0x30, 0x09,0x31, 0x09,0x32, 0x09,0x33,
    0x09,0x34, 0x09,0x35, 0x09,0x36, 0x09,0x37,
    0x15,0, 0x26,0xfe,0x0f, 0x75,16, 0x95,AXES, 0x81,2,
    0x05,9, 0x19,1, 0x29,BUTTONS, 0x15,0, 0x25,1,
    0x75,1, 0x95,BUTTONS, 0x81,2, 0x75,1, 0x95,4, 0x81,3,
    // Vendor feature for reading raw inputs and applying calibration in RAM.
    0x06,0x00,0xff, 0x09,1, 0x15,0, 0x26,0xff,0x00,
    0x75,8, 0x95,sizeof(Profile), 0xb1,2, 0xc0
};
// clang-format on
static const uint8_t hid_desc[] = {9, 0x21, 0x11, 1, 0, 1, 0x22, sizeof(report_desc), 0};
static const struct usb_device_descriptor dev_desc = {.bLength = 18,
                                                      .bDescriptorType = 1,
                                                      .bcdUSB = 0x0200,
                                                      .bMaxPacketSize0 = 64,
                                                      .idVendor = 0x1209,
                                                      .idProduct = 0x0001,
                                                      .bcdDevice = 0x0300,
                                                      .iManufacturer = 1,
                                                      .iProduct = 2,
                                                      .bNumConfigurations = 1};
static const char *const text[] = {"Taranis USB", "Taranis USB X9D Plus"};
static const struct usb_endpoint_descriptor ep = {.bLength = 7,
                                                  .bDescriptorType = 5,
                                                  .bEndpointAddress = 0x81,
                                                  .bmAttributes = 3,
                                                  .wMaxPacketSize = 32,
                                                  .bInterval = 4};
static const struct usb_interface_descriptor hid_iface = {.bLength = 9,
                                                          .bDescriptorType = 4,
                                                          .bNumEndpoints = 1,
                                                          .bInterfaceClass = 3,
                                                          .endpoint = &ep,
                                                          .extra = hid_desc,
                                                          .extralen = sizeof(hid_desc)};
static const struct usb_interface iface = {.num_altsetting = 1, .altsetting = &hid_iface};
static const struct usb_config_descriptor cfg = {.bLength = 9,
                                                 .bDescriptorType = 2,
                                                 .bNumInterfaces = 1,
                                                 .bConfigurationValue = 1,
                                                 .bmAttributes = 0x80,
                                                 .bMaxPower = 50,
                                                 .interface = &iface};
static uint8_t usb_buf[256] __attribute__((aligned(4)));
static Report report;
static Snapshot snapshot = {.tag = {'T', 'U', 'R', '1'}};
static Profile profile = {.range = {[0 ... 7] = {0, 2048, 4095}}, .jitter = 5};
static uint16_t held[8] = {[0 ... 7] = 65535};
static uint8_t idle_rate, active;
static void reset(void) { active = 0; }
static enum usbd_request_return_codes control(usbd_device *dev, struct usb_setup_data *r,
                                              uint8_t **buf, uint16_t *n,
                                              usbd_control_complete_callback *cb) {
    (void)dev;
    (void)cb;
    const void *ptr = 0;
    unsigned size = 0;
    if (r->wIndex)
        return USBD_REQ_NEXT_CALLBACK;
    if (r->bmRequestType == 0x21 && r->bRequest == 9 && r->wValue == 0x0300) {
        if (*n != sizeof(Profile) || r->wLength != sizeof(Profile))
            return USBD_REQ_NOTSUPP;
        Profile next;
        memcpy(&next, *buf, sizeof(next));
        if (!valid(&next))
            return USBD_REQ_NOTSUPP;
        profile = next;
        for (unsigned j = 0; j < AXES; j++)
            held[j] = 65535;
        return USBD_REQ_HANDLED;
    }
    if (r->bmRequestType == 0xa1 && r->bRequest == 1 && r->wValue == 0x0300) {
        ptr = &snapshot;
        size = sizeof(snapshot);
    } else if (r->bmRequestType == 0x81 && r->bRequest == 6) {
        if (r->wValue == 0x2200) {
            ptr = report_desc;
            size = sizeof(report_desc);
        }
        if (r->wValue == 0x2100) {
            ptr = hid_desc;
            size = sizeof(hid_desc);
        }
    } else if (r->bmRequestType == 0x21 && r->bRequest == 10) {
        idle_rate = r->wValue >> 8;
        return USBD_REQ_HANDLED;
    } else if (r->bmRequestType == 0xa1 && r->bRequest == 1) {
        ptr = &report;
        size = sizeof(report);
    } else if (r->bmRequestType == 0xa1 && r->bRequest == 2) {
        ptr = &idle_rate;
        size = 1;
    }
    if (!ptr)
        return USBD_REQ_NEXT_CALLBACK;
    if (*n > size)
        *n = size;
    *buf = (uint8_t *)ptr;
    return USBD_REQ_HANDLED;
}
static void configure(usbd_device *dev, uint16_t value) {
    active = 0;
    if (value != 1)
        return;
    usbd_ep_setup(dev, 0x81, USB_ENDPOINT_ATTR_INTERRUPT, 32, NULL);
    usbd_register_control_callback(dev, 1, 0x1f, control);
    active = 1;
}
static void clocks(void) {
    // Let the host fully detach ST's bootloader. Return to the internal clock while changing
    // PLL.
    CLK(0x34) |= BIT(7);
    (void)CLK(0x34);
    REG(0x50000804u) |= BIT(1);
    CLK(0x14) |= BIT(7);
    CLK(0) |= 1;
    while (!(CLK(0) & BIT(1))) {
    }
    CLK(8) &= ~3u;
    while (CLK(8) & 12u) {
    }
    CLK(0) &= ~(BIT(19) | BIT(24));
    while (CLK(0) & BIT(25)) {
    }
    CLK(8) = 0;
    delay_loops(1800000);
    CLK(0) |= BIT(16);
    while (!(CLK(0) & BIT(17))) {
    }
    // 12MHz HSE / 12 * 192, / 8 system clock = 24MHz, / 4 USB = 48MHz.
    CLK(4) = 12u | (192u << 6) | (3u << 16) | BIT(22) | (4u << 24);
    CLK(0) |= BIT(24);
    while (!(CLK(0) & BIT(25))) {
    }
    CLK(8) = 2;
    while ((CLK(8) & 12) != 8) {
    }
    CLK(0x14) &= ~BIT(7);
    CLK(0x30) |= BIT(A) | BIT(B) | BIT(C) | BIT(PORT_D) | BIT(PORT_E);
    CLK(0x44) |= BIT(8);
    (void)CLK(0x44);
}
static void switch_input(unsigned port, unsigned pin) {
    PORT(port, 0) &= ~(3u << (2 * pin));
    PORT(port, 12) = (PORT(port, 12) & ~(3u << (2 * pin))) | BIT(2 * pin);
}
static void ports(void) {
    // PA0..3 analog. PA11/12 USB AF10. PA9 VBUS sensing.
    PORT(A, 0) = (PORT(A, 0) & ~(0xfu << 22 | 3u << 18)) | 0xffu | (0xau << 22);
    PORT(A, 8) |= 0xfu << 22;
    PORT(A, 12) &= ~(0xffu | 0xfu << 22 | 3u << 18);
    PORT(A, 0x24) = (PORT(A, 0x24) & ~(0xffu << 12)) | (0xaau << 12);
    // The only non-USB pins configured are high-impedance ADC inputs and
    // active-low switch inputs. ADC 6 = PA6, 8 = PB0, 14/15 = PC4/PC5.
    PORT(A, 0) |= 3u << 12;
    PORT(A, 12) &= ~(3u << 12);
    PORT(B, 0) |= 3u;
    PORT(B, 12) &= ~3u;
    PORT(C, 0) |= 15u << 8;
    PORT(C, 12) &= ~(15u << 8);
    for (unsigned i = 0; i < BUTTONS; i++)
        switch_input(contacts[i].port, contacts[i].bit);
    ADC(0x304) = 0;
    ADC(4) = 0;
    ADC(8) = 0;
    // ADC1 sample time code 6 (144 cycles). SMPR1 holds channels 10..18.
    ADC(0x10) = 0xdb6u | (6u << 18) | (6u << 24);
    ADC(0x0c) = (6u << 12) | (6u << 15);
    ADC(0x2c) = 0;
    ADC(8) = 1;
    delay_loops(1000);
}
static unsigned read_analog(unsigned ch) {
    ADC(0x34) = ch;
    ADC(8) |= BIT(30);
    while (!(ADC(0) & 2)) {
    }
    return ADC(0x4c) & 4095u;
}
static void acquire(void) {
    static uint32_t previous, older;
    for (unsigned j = 0; j < AXES; j++) {
        unsigned n = 0;
        for (unsigned k = 0; k < 4; k++)
            n += read_analog(channels[j]);
        snapshot.raw[j] = orient(j, (n + 2) >> 2);
        report.axis[j] = filtered(&profile, j, snapshot.raw[j], &held[j]);
        snapshot.output[j] = report.axis[j];
    }
    uint32_t levels[PORT_COUNT];
    for (unsigned port = 0; port < PORT_COUNT; port++)
        levels[port] = IDR(port);
    uint32_t now = pressed(levels);
    report.buttons = debounce(now, previous, older, report.buttons);
    snapshot.buttons = report.buttons;
    snapshot.token = profile.token;
    older = previous;
    previous = now;
}
void start(void) {
    __asm volatile("cpsid i");
    REG(0xe000e010) = 0;
    REG(0xe000ed08) = 0x20008000;
    for (unsigned *p = __zero_start; p < __zero_end; p++)
        *p = 0;
    clocks();
    ports();
    acquire();
    usbd_device *dev =
        usbd_init(&stm32f107_usb_driver, &dev_desc, &cfg, text, 2, usb_buf, sizeof(usb_buf));
    usbd_register_reset_callback(dev, reset);
    usbd_register_set_config_callback(dev, configure);
    usbd_register_control_callback(dev, 1, 0x1f, control);
    for (;;) {
        usbd_poll(dev);
        if (active) {
            acquire();
            usbd_ep_write_packet(dev, 0x81, &report, sizeof(report));
        }
    }
}
