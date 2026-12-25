#pragma once
// Web side of the network link (net_link.h): an HTTP server that gives a browser the
// control page and runs its commands. Only net_link.cpp uses it. Like tcp_link.h it is on
// lwIP's callback interface, so nothing waits for a host, and tools/net_check can test it.
//
//   GET /       the control page (tools/piebv_gui/static, packed by tools/web_page.py)
//   POST /scpi  the body is SCPI program messages, one per line; the reply body is their
//               response lines. Needs the header "X-PiEBV", which a page of another site
//               cannot send (the browser asks the board first, and the board refuses).
//
// Each POST is a host of its own: it starts with an empty error queue, clear status
// registers and the echo off. So browsers do not see each other's errors, and a request
// reads its own errors with :SYST:ERR? lines at its end. A complete request that has
// arrived is run, also when its host has gone (DISARM). One connection = one request.

#include <Arduino.h>
#include "protocol.h"

namespace weblink {

// As in tcp_link.h.
bool start(uint16_t port);
void stop(bool keepInput);
void service();

// The next byte of the request that is being run, or -1.
int read();
bool inputPending();
ProtocolLink &link();

}  // namespace weblink
