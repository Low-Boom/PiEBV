# PiEBV design: control page and Python GUI

This page tells how the control page and the Python GUI server (`tools/piebv_gui`) work, and why. The board
serves the same page itself: `static/board.js` does in the browser what `piebv_device.py` does on a computer
([web server](NETWORK.md#web-server)). To *use* the page, see [Connecting](../CONNECTING.md) and the
[GUI README](../../tools/piebv_gui/README.md).
Back to: [hardware reference](../../Hardware.md) · [design notes index](../DESIGN_NOTES.md)

**Contents:** [Principles](#principles) · [DISARM and ARM](#disarm-and-arm) ·
[Timing settings](#timing-settings) · [Board restarts](#board-restarts) · [Console](#console) ·
[Wi-Fi set-up](#wi-fi-set-up) · [Server](#server)

---

## Principles

- **Everything shown comes from the board.** The chart, the edge table and every "realized …" line
  come from the board's replies to its SCPI queries (`:FREQ?`, `:PULS:WIDT?`, …). These replies
  give the realized values (whole PIO cycles), so the page shows what the hardware produces after
  rounding, not the values you typed.
- **It uses the ordinary firmware.** The page sends the same SCPI commands that you can type
  (`:FREQ 15HZ`, `:PULS:DOUB:DEL 10000NS`, …), so no firmware change is necessary. The command
  list is in [docs/COMMANDS.md](../COMMANDS.md).
- **One server, many tabs.** The server owns the serial port, and any number of browser tabs can
  share it.
- The GUI needs the commands of the present firmware: it reads `:OUTP:TRIG:SOUR?`, `:OUTP:EXTS:OFFS?` and
  `:OUTP:EXTS:STOR?` with each status poll.

## DISARM and ARM

- **DISARM is never queued.** It is written to the board at once, even while another command is
  waiting for its reply. The firmware acts on the six letters `DISARM` as soon as they arrive,
  anywhere in the input. It gives no reply: the page reads `:OUTP?` after it.
- **An ARM that waited does not go out after a DISARM.** An ARM can wait for the link behind a
  slow command (for example a Wi-Fi start). If a DISARM is sent during that wait, the page does
  not send the ARM. The console shows *ARM not sent: a DISARM came after it*. The same rule
  applies to a console line that has `OUTP` in it.
- **ARM needs two clicks within 3 s**, and the button reads *Click Again to ARM* between them.
  The page then sends `:OUTP ON;:SYST:ERR?;:OUTP?;:OUTP:PEND?` and shows the result.
- **DISARM is one click, or Esc anywhere on the page**, even while typing in a field. The page
  sends `DISARM` and then reads `:OUTP?` to make sure that the outputs are disarmed.

## Timing settings

- The GUI reads the settings, also `:OUTP:EXTS:STOR?`, with each status poll. The calibration button
  sends `:OUTP:EXTS:CAL?`.
- The page rounds the value to whole ns or Hz and sends it with a unit suffix, for example
  `:PULS:WIDT 27NS` or `:FREQ 400HZ`. The Sync Out offset is the exception: the page does not round it
  (`-56.6` is sent as `:OUTP:EXTS:OFFS -56.6NS`; at most 6 decimals of a ns are sent).
- **Rejected settings.** The page sends each setting with `:SYST:ERR?` in the same message, for
  example `:PULS:WIDT 27NS;:SYST:ERR?`. If the board rejects the value, the error text appears
  under the field, for example *Settings conflict: DELAY + WIDTH must fit in the period … (error
  -221)*. The old value stays in force.
- **Applying several changes at once.** When a card holds changes that depend on each other (for
  example a longer Δt and a lower pair rate together), Apply retries in another order, so a
  valid combination is accepted whichever order it was typed in.

## Board restarts

A board that restarts (power loss, watchdog, reset button, firmware upload) is DISARMED and
has the default settings again. The GUI finds such a restart, also when the link was lost
and connected again:

- With each status poll, the GUI reads `:DIAG:UPT?`, the time since the board started.
- It compares the value with the last value from the same board (the same `*IDN?` reply) plus
  the time between the two reads. A value more than 2 s too small is a restart.
- The GUI then writes a line that starts with `!` in the console, and the system line shows
  **⚠ board restarted (seen at &lt;time&gt;, reset cause &lt;cause&gt;)** until the GUI disconnects from
  that board.

Limits:
- The GUI keeps the last values in memory only. After a restart of the GUI itself, it cannot
  see a board restart that occurred before.
- A firmware upload with a different version changes the `*IDN?` reply, so the GUI sees a
  different board, and does not report the restart.
- Because of the 2 s slack, a second restart is not seen if it occurs less than 2 s after
  the board started.

## Console

- After each line, the page reads the board's error queue (`:SYST:ERR?`) until it is empty, and
  shows each entry under the line. It does not show these `:SYST:ERR?` reads.
- The page waits for the replies with a sync message (`*OPC?`). A setting thus gives no time-out.
  For a line with `WLAN`, the page waits up to 12 s, because the radio start can take some
  seconds.
- The page keeps `:SYST:ECHO` off on its link. It sends `:SYST:ECHO OFF` when it connects and
  after each console line that has `ECHO` in it.
- A line can have up to 255 bytes. The page refuses a longer line, and a line with control
  characters.
- A line that sets a passphrase (a header word `PASS` or `PASSWORD`, any case and any form) is
  shown with `********` from that word to the end of the line. This applies to the console, to
  the log at `/api/log`, to the board's error texts for that line, and to a line that the GUI
  server refuses.

## Wi-Fi set-up

**Join and Store** sends `:SYST:COMM:WLAN:SSID "<name>"`,
`:SYST:COMM:WLAN:PASS "<passphrase>"` (`""` for an open network) and `:SYST:COMM:WLAN ON`.
The page reads the error queue after each step and stops at the first error. When *State* shows
`CONNECTED`, *Address* shows the URL to connect to.

- For the network that the board has in use, an empty passphrase field keeps its passphrase
  (the placeholder shows *unchanged*). The page then sends only `:SYST:COMM:WLAN ON`. For any
  other name, type the passphrase or tick *Open network*: a passphrase is never carried over to
  another network. The same applies when the board holds a name or passphrase that was sent but
  not joined (`:SYST:COMM:WLAN:PEND?` gives 1, for example after a command in the console).
- After the join, the page reads `:SYST:COMM:WLAN:SSID?;SEC?`. The name and the security
  (`WPA2` or `NONE`) must be what you asked for.
- If the board refuses the join, the fields keep what you typed. Click **Join and Store** again.
- **Switch Off** sends `:SYST:COMM:WLAN OFF`. **Erase Set-Up** sends `:SYST:COMM:WLAN:CLE`.
- The result is shown under the buttons. Error 101 *Set-up not stored* is a warning: the set-up
  is in use but not stored (see [the limits](../CONNECTING.md#limits)). The page then
  shows *In use, but not stored* and the reason.
- The passphrase is shown as `********` in the console, also when you type a
  `:SYST:COMM:WLAN:PASS` command there. The page clears the field after a join and when the link
  closes. The board does not send it back.
- The buttons and the Enter key do nothing while ARMED, and while the page is connected over the
  network (a `socket://` address): the board changes its Wi-Fi set-up only over USB (over the
  network it gives error -203 *Command protected*) and only while DISARMED.
- While the board starts its radio (some seconds), the page shows no new state. **DISARM** is
  still written to the board at once.
- The `socket://` handler of pyserial was tested with the simulator through a TCP bridge. The network link
  itself was tested on one board ([Verification](NETWORK.md#verification)).

## Server

**Only one program can have the serial port open at a time.** Close PuTTY, `pio device monitor`
and similar tools before connecting. The GUI opens the port at 115200 baud and asserts DTR. It
never uses 1200 baud, which would reboot the Pico into its bootloader.

The GUI server (`tools/piebv_gui`) owns the link to the board, over USB or over the network.

- The set-up sequence (`:SYST:COMM:WLAN:SSID`, `WLAN:PASS`, `:SYST:COMM:WLAN ON`) holds the command
  lock from its first command to its last, and the server checks that the board joined what was
  asked for.
- `DISARM` is written to the board at once, without the command lock, and its request is handled
  before the request body is read.
- An arming request (`:OUTP ON`) that waited for the lock is not sent if a `DISARM` was sent in
  the meantime.
- All POST routes other than `DISARM` need a JSON object body and refuse a request that carries
  the Origin of another site.
- The passphrase is masked in the console log, in error messages and in the page.
