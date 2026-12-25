# PiEBV design: control page

This page tells how the board-served control page works and why. Its source is in
`tools/web_static`; `board.js` gives the page its SCPI-backed API through `POST /scpi`
([web server](NETWORK.md#web-server)). To *use* the page, see [Connecting](../CONNECTING.md).
Back to: [hardware reference](../../Hardware.md) · [design notes index](../DESIGN_NOTES.md)

**Contents:** [Principles](#principles) · [DISARM and ARM](#disarm-and-arm) ·
[Timing settings](#timing-settings) · [Board restarts](#board-restarts) · [Console](#console) ·
[Wi-Fi set-up](#wi-fi-set-up)

---

## Principles

- **Everything shown comes from the board.** The chart, the edge table and every "realized …" line
  come from the board's replies to its SCPI queries (`:FREQ?`, `:PULS:WIDT?`, …). These replies
  give the realized values (whole PIO cycles), so the page shows what the hardware produces after
  rounding, not the values you typed.
- **It uses the ordinary firmware.** The page sends the same SCPI commands that you can type
  (`:FREQ 15HZ`, `:PULS:DOUB:DEL 10000NS`, …), so no firmware change is necessary. The command
  list is in [docs/COMMANDS.md](../COMMANDS.md).
- **One page, many tabs.** Each request uses the board's web server and its own SCPI state.
- The page needs the commands of the present firmware: it reads `:OUTP:TRIG:SOUR?`, `:OUTP:EXTS:OFFS?` and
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
  The page then sends `:OUTP ON` and reads `:OUTP?` and `:OUTP:PEND?` and shows the result.
- **DISARM is one click, or Esc anywhere on the page**, even while typing in a field. The page
  sends `DISARM` and then reads `:OUTP?` to make sure that the outputs are disarmed.

## Timing settings

- The page reads the settings, also `:OUTP:EXTS:STOR?`, with each status poll. The calibration button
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
has the default settings again. The page reads `:DIAG:UPT?` with each status poll and reports a
restart when the uptime goes backwards. The console line starts with `!`, and the system line shows
the restart time and reset cause.

The page keeps the last values in memory only. Reloading the page cannot report a restart that
happened before the reload.

## Console

- After each line, the page reads the board's error queue (`:SYST:ERR?`) until it is empty, and
  shows each entry under the line. It does not show these `:SYST:ERR?` reads.
- The page appends `*OPC?;*OPC?` and uses the `1;1` reply as its sync marker. For a line with
  `WLAN`, the page waits up to 12 s, because the radio start can take some seconds.
- A line can have up to 255 bytes. The page refuses a longer line, and a line with control
  characters.
- A line that sets a passphrase (a header word `PASS` or `PASSWORD`, any case and any form) is
  shown with `********` from that word to the end of the line. This applies to the console, to
  the board's error texts for that line, and to a line that the page refuses.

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
