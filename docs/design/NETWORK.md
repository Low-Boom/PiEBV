# PiEBV design: network link

This page gives the design of the Wi-Fi and TCP link of the firmware: the structure, the rules
that keep `DISARM` and the watchdog safe, the reasons for each choice, and what was verified.
To *use* the link, see [Network (Wi-Fi)](../CONNECTING.md#network-wi-fi) and the
[Wi-Fi commands](../COMMANDS.md#wi-fi-set-up).
Back to: [hardware reference](../../Hardware.md) · [design notes index](../DESIGN_NOTES.md)

**Contents:** [Decisions](#decisions) · [Structure](#structure) ·
[Rules that the link must keep](#rules-that-the-link-must-keep) · [Radio](#radio) · [TCP link](#tcp-link) ·
[Web server](#web-server) · [USB network](#usb-network) · [Radio stop and mDNS](#radio-stop-and-mdns) ·
[Two links and `DISARM`](#two-links-and-disarm) · [Wi-Fi set-up commands](#wi-fi-set-up-commands) ·
[Verification](#verification) · [What a failed network check means](#what-a-failed-network-check-means) ·
[Not done](#not-done)

The control page and the Python GUI have their own page: [GUI.md](GUI.md).

> **Status:** tested on one board (Pico 2 W): join, the stored set-up, radio off and on, the TCP
> link, the web server and the USB network (see [Verification](#verification)). Not measured: the
> `DISARM` delays, the radio's fault handling and its range. Do the
> [network checks](../FIRST_BOARD_CHECKS.md#network-checks) on each new board.

---

## Decisions

These were set by the owner of the project:

| Decision | Result in the firmware |
|---|---|
| The board joins an existing laboratory network | Station mode only. No access point. |
| Arming is permitted over the network | Every computer that can reach the board can arm it. On the USB cable, every program on the computer can. The TCP link has all commands of the USB link (`:OUTP ON` included), except the Wi-Fi settings |
| A lost link does not disarm | As on USB: a closed or lost connection changes no output |
| No password on the network link | No login and no encryption. The link is for a controlled laboratory network. |
| The set-up is done over USB | The Wi-Fi settings (`:SYST:COMM:WLAN:SSID`, `WLAN:PASS`, `:SYST:COMM:WLAN ON`, `OFF` and `WLAN:CLEar`) are refused from a Wi-Fi host with error -203. The USB cable permits them: the serial port, and the page on the USB network. |
| The board serves its own control page | A web server on port 80, over Wi-Fi and over the USB cable. No program on the computer. |

## Structure

```
 USB host ── Serial ──────────────┐
                                  ├─ ProtocolLink (USB) ─┐
                                  │                      ├─ Protocol ── hooks ── pulse hardware
 TCP host ── lwIP ── tcp_link ────┼─ ProtocolLink (TCP) ─┤        (main.cpp)
 browser ─── lwIP ── web_link ────┴─ ProtocolLink (web) ─┘
              │ │
              │ └─ usb_net: network adapter on the USB cable
        radio driver (CYW43) ── net_link: join, fault handling, flash record
```

| File | Contents |
|---|---|
| `src/protocol.*` | The SCPI command protocol. One `ProtocolLink` for each host link: its own line buffer, `DISARM` match, reply path, error queue, status registers and echo switch. The settings and the arm state are shared. A reply goes only to the link that sent the command. |
| `src/tcp_link.*` | The TCP server, on lwIP's callback interface, for one host at a time |
| `src/web_link.*` | The web server: the control page and `POST /scpi`, for Wi-Fi and USB hosts |
| `src/usb_net.*`, `src/dhcp_reply.h` | The network adapter on the USB cable (USB CDC-NCM) and its DHCP server |
| `src/net_link.*` | The radio: power, join, fault handling, the stored set-up, the values for the `:SYST:COMM:WLAN` queries |
| `src/wifi_config.h` | Set-up values, their limits and the flash record. No hardware calls, so the simulator uses the same code. |
| `src/main.cpp` | Reads the links in turns; owns the watchdog and the arm state |

The image for a plain Pico 2 (`pico2`) has no radio: `net_link` is then a set of empty functions,
`:SYST:COMM:WLAN:LINK?` gives `UNAVAILABLE`, and the Wi-Fi settings give error -241.

## Rules that the link must keep

1. **The command loop must not be held up.** `DISARM` is acted on when the firmware reads its
   letters, and the watchdog is fed only from `loop()`.
2. **Input that has arrived is run.** A `DISARM` that reached the board must act, also when the
   host then closes or resets the connection.
3. **A reply goes only to the host that sent the command.**
4. **The pulse outputs do not depend on the link.** They come from PIO and the clock generator.
   Network traffic can only delay the reply to a command.
   The radio's driver takes one PIO state machine outside pio0 (which `main.cpp` claims first) and
   two DMA channels.

## Radio

**Join without waiting.** The core's `WiFi.begin()` and `WiFi.beginNoBlock()` wait inside the
join (with `delay()`, for up to their time-out, and without a limit in one case). The link starts
the join through the same CYW43 driver and then polls every 200 ms. The interface is marked
"link down" until the driver reports the join as complete; lwIP starts DHCP at that moment. A join
that fails or gives no result is requested again after 5 s to 20 s.

**The chip is off whenever the link is off.** `:SYST:COMM:WLAN OFF`, `:SYST:COMM:WLAN:CLE`, a fault and a failed start
all power the radio chip off (`WL_REG_ON` low) and release the driver's bus. Each start is then the
same power-up, and none needs an answer from an old chip state. The power-up loads the chip's
firmware and is the one long call: it runs only while DISARMED, with the watchdog period set to
8 s for that call. Its time was not measured. After a watchdog reset the radio is not started at power-up
(`:SYST:COMM:WLAN:LINK?` gives `OFF,"held off …"`), so a radio fault cannot restart the board again
and again.

**A chip that stops answering.** The radio's driver is a compiled library. With a chip that does
not answer, it waits for its own time-outs (about 1 s each) in every command and every frame, also
in lwIP's background work. The firmware cannot shorten these waits. It limits how often they occur:

- One test command (the signal-level read) goes to the chip every 2 s while joined, before each
  join request, and at once after a frame send that took longer than 300 ms.
- No frame is handed to the driver during a test, nor after a failed one. lwIP sends a dropped
  TCP segment again.
- One failed test can come from a chip that is alive on a bad link, so the second failed test in a
  row is the fault: the chip is powered off and `:SYST:COMM:WLAN:LINK?` gives `FAULT` until
  `:SYST:COMM:WLAN ON`.
- `loop()` feeds the watchdog right before each test. A wait above the 3 s watchdog period restarts
  the board, DISARMED.

**Flash.** The set-up is one record (magic, enabled flag, name, passphrase, CRC-32) in the core's
EEPROM sector. It is written only at the 150 MHz clock: after a flash write the SDK restores the
flash interface timing of its start-up, which does not agree with the timing that
`clock_mode.cpp` sets at 300 MHz. With the clock jumper fitted, a new set-up holds until power-off
(error 101, `Set-up not stored`; `:SYST:COMM:WLAN:SAV?` gives `0`). A set-up that was stored at 150 MHz is used at
300 MHz also. The record is written unless the flash holds the same bytes, or is erased and the
set-up is empty; a record that cannot be read is always written over, because it can hold a
passphrase.

## TCP link

The core's `WiFiServer` and `WiFiClient` are not used. Their write waits inside the core when lwIP
cannot queue the bytes; a connection that the host has reset reads as "closed" while its last
input is still unread; and several of their calls are not protected against lwIP's background
work. The link is a server on lwIP's callback interface (`tcp_link.cpp`):

| Subject | Design | Reason |
|---|---|---|
| Lock | All access to the connection is made with the lwIP lock held | lwIP calls back from its background work |
| Input | Copied at once into a buffer as large as the receive window. The window opens again only as the loop reads. | The buffer cannot overflow, and input survives a close or a reset: the loop reads and runs all of it before the link is free for the next host |
| Replies | Queued with `tcp_write()`, sent once in each loop pass. A reply that lwIP cannot take is dropped and counted. | Nothing waits for the host |
| Reply queue | At most 3 segments' worth (4380 bytes). Nagle's rule stays on. | lwIP gives each segment a full-size buffer from a 16 kB heap that DHCP, ARP and mDNS share. Cost: a reply longer than one packet can arrive 40 ms to 200 ms late. |
| Listening socket | Made once and kept, also while the link is stopped | This lwIP build has no address re-use: a second bind to the port fails for up to 2 minutes after a closed connection |
| Second host | Gets `ERR busy: another host is connected` (not an SCPI reply) and our FIN. At most two at a time, each for at most 2 s. | lwIP has 5 connection blocks in all |
| Closed connection | Reset after 2 s if its host does not finish the close | It would hold its reply buffers for 2 minutes |
| Silent host | TCP keep-alive: 5 s idle, then 3 probes 2 s apart | The link is free again after about 11 s |
| Browser | A connection that starts with `GET`, `POST` or `HEAD` is reset | A page of another site can make a browser on the network send a request to this port, and its lines would run as commands. On a board, such a request changed a setting before this rule. |

## Web server

`web_link.cpp` serves the control page on port 80, on lwIP's callback interface and with the same
rules as the TCP link.

| Subject | Design | Reason |
|---|---|---|
| Page | One gzip file in the firmware image, made by `tools/web_page.py` from `tools/piebv_gui/static`. `board.js` does in the browser what `piebv_device.py` does on a computer. | One page for both uses. A browser needs one connection for it. |
| Commands | `POST /scpi`, run through a `ProtocolLink` of its own, in the same turns as the other links | The same commands, checks and `DISARM` match |
| State | None between requests: each one starts with an empty error queue | Browsers do not get each other's errors |
| Replies | Collected in memory, then sent | No reply waits for a host |
| Other sites | `POST /scpi` needs the header `X-PiEBV` and a `Host` header with an address or the board's name. The page cannot be framed. | A page of another site, open in a browser on the network, must not arm the lasers. A browser does not let such a page send the header. If the page makes its own DNS name point at the board, the browser sends that name as `Host`. |
| Connections | Three, one request each; a further one is reset. A connection that has sent nothing gives way to a new one. Reset after 5 s without progress. | lwIP has 5 connection blocks in all |
| Lost frames | First repeat after at most 0.5 s, not lwIP's 3 s | Measured at -74 dBm: about 1 % of the requests lost a frame and took 2 s to 2.5 s; now 0.5 s at most |
| `DISARM` in the page | Sent at once, and again behind the exchange that is under way | An `:OUTP ON` request that is late on the network must not act last |

## USB network

`usb_net.cpp` makes the board a network adapter (USB CDC-NCM) on the Pico's USB cable, beside the
serial port. The control page is at `http://192.168.242.1/`, with Wi-Fi on or off.

| Subject | Design | Reason |
|---|---|---|
| Driver | TinyUSB's NCM class with our own lwIP interface, not the core's `lwIP_USB_NCM` library | In the pinned core, the library's send function repeats without a limit while the computer takes no data. That would hold up `DISARM` until the watchdog restarts the board. |
| Frames | The callbacks only copy a frame. `loop()` moves the frames: one buffer in, eight out. | No code waits, and none holds the USB lock and the lwIP lock together |
| Divisors | `GET_NTB_PARAMETERS` is answered in `usb_net.cpp`, with 4 and not the driver's 1 (`--wrap` in `platformio.ini`) | Windows 11 since KB5124008 does not start the adapter with 1 (Code 10). TinyUSB #3914 corrects this; remove the function with a core that has it. |
| Address | Fixed: 192.168.242.1. `dhcp_reply.h` gives the computer 192.168.242.2, with no gateway and no DNS server. | The computer must not send its internet traffic to the board |
| Wi-Fi set-up | A request that came over the cable may change it | The same rule as for the serial port. The interface that the connection came in on decides, not its address. |
| Port 4242 | Only while Wi-Fi is on | Not needed on USB, where the serial port has the same commands |

## Radio stop and mDNS

When the radio stops, lwIP removes mDNS from the interface but leaves up to five of its timers
running (for example `mdns_multicast_timeout_reset_ipv4`). Each then writes through a null
pointer, and the watchdog restarts the board. `net_link.cpp` stops these timers. `WLAN OFF` and
`WLAN ON` with network traffic failed in 5 of 22 cycles before, and in 0 of 25 after, at 150 MHz
and at 300 MHz.

## Two links and `DISARM`

`loop()` reads the USB link, the TCP link and the web requests, in turns of at most 128 characters
and 5 ms each.

A reply line waits for a host that is slow to take it only out of a time budget of the link:
250 ms, which comes back at one eighth of the time that passes. When it is used up, replies are
dropped without a wait (`:DIAG:TXDR?` counts the bytes) until the host has drained the link again.

- While more input of the link waits behind the command (a `DISARM` could be in it), each wait is
  charged to the budget in full. A queue of commands before a `DISARM` cannot add up.
- While nothing waits behind the command, a wait is charged only as far as the host reads slower
  than 20 kB/s. A host that sends a command and reads the reply before it sends the next one keeps
  its budget and loses no line, also in a tight loop.

| Case (tests on a computer, long command queues) | `DISARM` acted after at most |
|---|---|
| Its own host slow | 0.54 s |
| The hosts of both links slow | 1.24 s |

**These two values are from before the web server,** which adds one turn. They were not measured again with
it, and not on a board. They agree with the design: 250 ms for the command in progress, then about 0.3 s for
any number of queued commands, and about as much again for the other link. Other pages round them (about
0.55 s or 0.6 s, and about 1.2 s).

The waits of the radio's driver come on top: 1 s to 2 s for a failed test of the radio, at most twice, and
about 1 s inside one send on a bad link, also in the background. A wait above the 3 s watchdog period
restarts the board, DISARMED. The J11 interlock does not depend on the firmware.

## Wi-Fi set-up commands

- **USB only, DISARMED only.** A network host must not be able to move the board to another
  network or lock the USB user out: the Wi-Fi settings from the network link give error -203.
  `:SYST:COMM:WLAN ON`, `OFF` and `WLAN:CLEar` stop the command loop for the radio start and the
  flash write, so they are refused (error -200) while ARMED or while a laser start is pending.
- **A name and passphrase are collected, then used.** `:SYST:COMM:WLAN:SSID` and `WLAN:PASS` hold
  their values in RAM until the next `WLAN ON`, `OFF` or `CLEar`, accepted or refused.
  `:SYST:COMM:WLAN:PEND?` gives `1` while something is collected.
- **A new name never gets another network's passphrase.** `WLAN:SSID` discards a passphrase given
  before it.
- **The passphrase is never printed.** `WLAN:PASS` has no query form. `:SYST:COMM:WLAN:SEC?` gives
  `WPA2` or `NONE`, and the echo line gives `(set; …)` or `(none: open network; …)`.
- **Text rules.** The name and the passphrase are SCPI strings in quotes. The letters `disarm` in a
  name or passphrase would act as the command. A name must be UTF-8 text without control and
  writing-direction characters, because it is printed in replies. A passphrase must be printable
  ASCII (IEEE 802.11).

## Verification

| Check | What it covers |
|---|---|
| `pio run`, `pio run -e pico2` | Both images compile without warnings |
| [`tools/net_check`](../../tools/net_check/README.md) `net_check` | `tcp_link.cpp`, `web_link.cpp`, `dhcp_reply.h` and `protocol.cpp` against a model of lwIP that fails on a call without the lwIP lock and on use of a connection that is gone |
| `tools/net_check/lwip` `lwip_check` | The same code linked with lwIP's own sources and the firmware's lwIP options: reset after `DISARM`, half-close, server restart, heap use, receive window, second hosts, keep-alive |
| One board (Pico 2 W, not armed, 150 and 300 MHz) | Join, and the stored set-up after a power cycle. 60 s with the page and commands over USB, commands over Wi-Fi, the serial port and port 4242 together: no wrong reply. The page in a browser on both connections, with the Wi-Fi set-up over USB. Requests of a foreign site are refused on port 80 and reset on port 4242. `WLAN OFF` and `ON` under load. Arming from the page was tested with the simulator only. |
| [`tools/piebv_sim`](../../tools/piebv_sim/README.md) | The Wi-Fi commands and all replies, with a radio that joins at once; `scpi_check.py` checks the SCPI replies, the Wi-Fi set-up included |
| USB replies against `main` | 1500 random inputs gave the same replies as before the network link (a check of the earlier text commands, before the change to SCPI) |
| GUI against the simulator | The set-up paths, passphrase masking, arming behind a delayed join followed by `DISARM`, malformed requests, the page in a browser. Done with the earlier text commands, and again after the change to SCPI. |
| SCPI parser on a computer | 400 random inputs with the address and undefined-behaviour sanitizers: no failure, and `DISARM` acted in every case. 802 realized values in NR3 form agree with an exact calculation. |

The link went through four rounds of independent adversarial review, each followed by
corrections. Rounds 1 to 3 found high-severity defects in the firmware; round 4 found none. In
round 4 the reviewer also ran lwIP's pending work at each release of the lwIP lock and found no
lost input and no reply to the wrong host.

**Not verified:**

- The fault handling of the radio (a chip that stops answering).
- lwIP's memory at its limit, with DHCP, ARP, mDNS and the radio's driver.
- The `DISARM` delays and the driver's waits on the board.
- The USB network with Linux, macOS, a cable that is pulled, and a computer that sleeps.
- More than one board.
- Radio range (the board has copper under the module's antenna) and interference with the
  camera and laser lines.

## What a failed network check means

The steps are in the [network checks](../FIRST_BOARD_CHECKS.md#network-checks). The numbers are those of
that page.

- **Check 1: Power-up time of the radio.** Send `:SYST:ECHO ON`, then `:SYST:COMM:WLAN:SSID "…"`,
  `:SYST:COMM:WLAN:PASS "…"` and `:SYST:COMM:WLAN ON` over USB. Measure the time to the
  `OK :SYST:COMM:WLAN 1 …` reply. The firmware allows 8 s for it (the watchdog period for this
  call). `:DIAG:RES:CAUS?` giving `WATCHDOG` after `WLAN ON` means that the radio start hung.
- **Check 7: Lost network.** Switch the access point off while connected and ARMED (J11 open), with a host
  that polls queries over the network (the GUI does). `:SYST:COMM:WLAN:LINK?` over USB gives
  `JOINING,"link lost"` and later `JOINING,"network not found"`. Switch it on: the board joins
  again. During all of this, USB commands answer, `DISARM` over USB acts without a delay that
  you can see, and `:DIAG:WATC:RES?` stays 0. This is the check for a reply that the host no
  longer acknowledges.
- **Check 8: Lost host.** Disconnect the host computer from the network without closing the connection.
  Note the time until `:SYST:COMM:WLAN:CLI?` gives `""` (about 11 s for an idle connection).
- **Check 9: Wrong passphrase, unknown network.** `:SYST:COMM:WLAN:LINK?` gives `JOINING` with the reason,
  and USB commands answer. `FAULT` here is a firmware error: the test command to the radio must
  get its answer also from a radio that is not joined. After a `FAULT`, from any cause,
  `:SYST:COMM:WLAN ON` must start the radio again. Read `:SYST:COMM:WLAN:LINK?` for some hours of
  normal use at the place of use: a `FAULT` with a radio that is in order means that the test of
  the radio is too strict.
- **Check 10: 300 MHz.** Fit the clock jumper and power-cycle. The stored set-up joins the network.
  `WLAN ON` with a new name gives error 101 (`Set-up not stored`), and `:SYST:COMM:WLAN:SAV?`
  gives `0`. This combination is outside the RP2350 specification and may not work on every
  Pico.
- **Check 11: Range.** Read `:SYST:COMM:WLAN:RSSI?` at the place of use. The In1 GND plane and the In2 +5V and
  +3V3 islands run under the whole module, including its antenna, and F.Cu and B.Cu carry GND
  fill and some tracks there; this copper shortens the radio's range. The board has no antenna
  keep-out.

## Not done

| Item | Note |
|---|---|
| Ethernet with PoE | Assessed and shelved. It needs a new board revision: no free GPIO is routed on this board. A W5500 on GP2–GP5 (SPI0) would use the same TCP link code. |
| WPA2-Enterprise | Not supported by this join path |
| Login or encryption on the network link | Left out by decision |
| Disarm on a lost link | Left out by decision |
| Bluetooth | Not used |
