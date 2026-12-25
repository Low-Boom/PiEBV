#pragma once
// USB network link: on the Pico's USB cable the board is a network adapter (USB CDC-NCM)
// beside the serial port. The computer gets an address on it and opens the control page
// (web_link.h) at http://192.168.242.1/, without Wi-Fi and without a program.
// Only net_link.cpp and web_link.cpp use it.
//
// The core's own library for this (lwIP_USB_NCM) is not used: its send function repeats
// without a limit while the computer takes no data, so a computer could hold up DISARM
// until the watchdog restarts the board. Here the callbacks only copy frames, and loop()
// moves them. A frame that cannot be stored is dropped, and TCP sends it again.

namespace usbnet {

// Call once, before the first service().
void begin();

// From loop(): moves the frames that wait, in both directions.
void service();

// In an lwIP callback: the packet that lwIP is working on came over the USB cable.
bool inputIsUsb();

}  // namespace usbnet
