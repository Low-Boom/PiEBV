# Connecting

This page tells you how to connect a computer to the board and control it. This page is part of the
PiEBV documentation. The overview and the list of all pages are in the [README](../README.md).

| Way | You need | Use it for |
|---|---|---|
| [Control page, USB cable](#over-the-usb-cable) | A browser | **Start here.** All settings, arming, Wi-Fi set-up |
| [Control page, Wi-Fi](#over-wi-fi) | A browser, and the Wi-Fi set-up done once | The same, without a cable |
| [Serial terminal](#usb-serial) | A terminal program | Commands by hand |
| [Python script](#scripting-python) | Python and pyserial | Automatic measurements |
| [TCP port 4242](#tcp-port-4242) | The Wi-Fi set-up done once | Scripts and terminals over the network |
| [Python GUI](#python-gui-optional) | Python and pyserial | Optional: the simulator, or a plain Pico 2 |

All ways use the same [commands](COMMANDS.md), and they work at the same time. Only one program at a
time can open the serial port.

> **Before you arm, read the [safety rules](SAFETY.md).** For all ways:
>
> - **There is no password.** Every computer that can reach the board can arm the lasers.
> - **A closed page, a closed program or a lost link does not disarm.** Send `DISARM`.
> - **If you cannot send `DISARM`,** stop the lasers in hardware: take the J11 shunt off 1-2, or
>   unplug J17.

## Control page of the board

The board serves its own control page (firmware image `pico2w`, on a Pico 2 W). The computer needs
only a browser.

### Over the USB cable

1. Connect the **Pico's micro-USB port** to the computer with a data cable. (J17 carries power only.)
2. Open `http://192.168.242.1/` in a browser. Type `http://` also.
3. Look at the top of the page: it shows the name of the board and **DISARMED**.

This works with Wi-Fi on or off, and the computer keeps its internet connection. The board appears as
a network adapter (`PiEBV network`) beside the serial port, and the computer gets the address
192.168.242.2. Windows 11 needs no driver; Linux and macOS were not tested. Connect one board at a
time: all boards have the same USB address.

### Over Wi-Fi

1. Do the [Wi-Fi set-up](#network-wi-fi) one time, over the USB cable.
2. Open `http://<address>/`, for example `http://192.168.1.37/`. The address is in the *Network
   (Wi-Fi)* card of the page, or send `:SYST:COMM:WLAN:IPAD?`. Where mDNS works, you can also use
   `http://piebv.local/`.

### Use the page

- **Change a value:** type it, for example `10us` or `15`, and press Enter. A plain number in a
  time field is in ns. **Apply** sends all
  changed values of a card. The line below the field shows the value that the hardware makes. If the
  board does not accept a value, the reason is below the field, and the old value stays in use.
- **Arm:** click **ARM**, then click it again within 3 s.
- **Disarm:** click **DISARM**, or press Esc anywhere on the page. If the page shows that the
  DISARM failed or was not confirmed, stop the lasers in hardware.
- **Commands:** type any [command](COMMANDS.md) in the console at the bottom of the page.

The [description of the page](../tools/piebv_gui/README.md#the-page) lists all its parts.

### Limits of the control page

- **No password.** Every computer that can reach the board can open the page and arm the lasers.
  On the USB cable, every program on the computer can. Closing the page does not disarm.
- **Address.** Use the address or `piebv.local`. The board refuses commands from a page that was
  opened with another name.
- **Three requests at a time.** The board refuses a further one: the page then shows a lost poll. Two
  or three open pages work.
- **Wi-Fi set-up.** The page can change it only on the USB cable.
- The page shows a change from another link at its next poll (1 s).

## Network (Wi-Fi)

A Pico 2 W can join an existing Wi-Fi network. The board then serves the control page there and
listens on [TCP port 4242](#tcp-port-4242). The commands and the replies are the same as on USB,
`:OUTP ON` (arming) included. The radio is off until you set it up. Bluetooth is not used.

**What the network must be:**

- An open network, or WPA2 with one passphrase for all users (WPA2-Personal). The board cannot join a
  network that asks each user for a name and a password (WPA2-Enterprise, e.g. eduroam).
- A 2.4 GHz band. The Pico 2 W radio does not use 5 GHz.
- An address from DHCP.
- **Only the laboratory's computers can reach it,** because the board has no password.

### Set-up

Do the set-up over the **Pico's USB cable**, with the lasers **DISARMED** and the clock jumper J20
open.

**On the control page** (`http://192.168.242.1/`), in the *Network (Wi-Fi)* card:

1. Type the network name and the passphrase. For a network without a passphrase, tick *Open network*.
2. Click **Join and Store**.
3. Wait until *State* shows `CONNECTED`. *Address* then shows the address of the board.

**Or with commands,** in a [serial terminal](#usb-serial):

```
:SYST:COMM:WLAN:SSID "Lab Network"
:SYST:COMM:WLAN:PASS "correct horse"
:SYST:COMM:WLAN ON
:SYST:ERR?                                 ->  0,"No error"
:SYST:COMM:WLAN:LINK?;IPAD?                ->  CONNECTED,"";"192.168.1.37"
```

- Put the name and the passphrase in quotes.
- Send `WLAN:SSID` first, then `WLAN:PASS`: a new name discards a passphrase given before it.
  For a network without a passphrase, send no `WLAN:PASS`.
- The join takes some seconds. Send `:SYST:COMM:WLAN:LINK?` until it gives `CONNECTED`.
- The settings give no reply. Send `:SYST:ERR?` after `WLAN ON`. If `WLAN ON` was refused, the error
  text tells why, and the name and the passphrase that you sent are discarded. Send them again.

**After the set-up**

- The board joins the network at every power-up.
- **Switch the radio off:** `:SYST:COMM:WLAN OFF`, or **Switch Off** on the page. It stays off at
  power-up. `:SYST:COMM:WLAN ON` alone joins the same network again.
- **Erase the name and the passphrase:** `:SYST:COMM:WLAN:CLE`, or **Erase Set-Up** on the page. They
  are stored in the Pico's flash as plain text, and anyone who holds the board can read them. Erase
  them before you give the board away.
- If the network accepts only known devices, give its administrator the address from
  `:SYST:COMM:WLAN:MAC?`. It is known after the first `WLAN ON`.

All Wi-Fi commands, their text rules and their errors are in the
[command reference](COMMANDS.md#wi-fi-set-up).

### Limits

**Safety**

- **No password and no encryption.** Every computer that can reach the board on the network can
  arm the lasers (`:OUTP ON`). Use a network that only the laboratory's computers can reach. The J11
  interlock and the 12 V supply gate are not affected by the network.
- **A lost link does not disarm,** as with USB. If the network fails while ARMED, send `DISARM` over
  USB, or stop the lasers in hardware (take the J11 shunt off 1-2, or unplug J17).
- **The network link can delay a `DISARM`.** The firmware acts on `DISARM` when it reads the
  letters. A slow host or a radio fault can delay the reading:

  | Cause | A `DISARM` acts later by |
  |---|---|
  | Its own host reads the replies slowly, or not at all | 0.54 s |
  | The hosts of USB and of port 4242 are both slow | 1.24 s |
  | The radio chip stops answering | 1 s to 2 s, at most two times. Then the board switches the radio off (state `FAULT`). |
  | The radio link is bad | About 1 s for one wait of the radio's driver |

  **None of these times was measured on a board.** The first two are from tests on a computer, before
  the control page was added. If a wait is longer than 3 s, the watchdog restarts the board,
  DISARMED. The J11 interlock does not depend on the firmware.
- **Input that has arrived is run.** When a network host sends a command and then closes or
  resets the connection, the command still runs, `DISARM` included. Its reply is lost if the
  connection was reset.

**Set-up**

- The Wi-Fi set-up changes only over the Pico's USB cable. From the network, the Wi-Fi settings give
  error -203. A network host can read the set-up, but not the passphrase.
- The Wi-Fi settings `WLAN ON`, `OFF` and `CLEar` are refused while ARMED (error -200). While the
  board does them it reads no command, `DISARM` included. This time was not measured.
- With the clock jumper fitted (300 MHz) the set-up is not stored: error 101 (`Set-up not stored`)
  goes into the error queue. The set-up holds until power-off. A set-up that was stored at 150 MHz is
  used at 300 MHz also.
- A name or a passphrase cannot contain the letters `disarm` in sequence (in any case): the board
  reads them as the `DISARM` command.

**Operation**

- After a watchdog restart the radio stays off (`:SYST:COMM:WLAN:LINK?` gives
  `OFF,"held off after a watchdog reset: …"`) until `:SYST:COMM:WLAN ON` or a power cycle. After a
  `FAULT`, also send `:SYST:COMM:WLAN ON` over USB, or power-cycle.
- The pulse timing does not depend on the network. Network traffic can only delay the reply to a
  command.
- The range of the radio was not measured. `:SYST:COMM:WLAN:RSSI?` gives the signal level in dBm.
- Two boards on one network have the same name (`piebv.local`): use the addresses.
- The `pico2` firmware image (plain Pico 2) has no control page and no network link:
  `:SYST:COMM:WLAN:LINK?` gives `UNAVAILABLE`, and the Wi-Fi settings give error -241.

## USB serial

Use the **Pico's micro-USB port**; J17 carries power only. The Pico appears as a standard USB serial
port and needs no driver on Windows 10/11, macOS or Linux.

| OS | Where to find the port |
|---|---|
| Windows | Device Manager → Ports (COM & LPT) → `USB Serial Device (COMn)` |
| macOS | `/dev/cu.usbmodem*` |
| Linux | `/dev/ttyACM*` (your user may need to be in the `dialout` group) |
| Any | `pio device list` |

The port's USB ID is `2E8A:F00F` with the `pico2w` firmware and `2E8A:000F` with the `pico2`
firmware.

**Terminal settings**

| Setting | Value |
|---|---|
| Baud rate | Anything **except 1200**, which restarts the Pico into its bootloader. 115200 is usual. |
| Line ending | CR, LF or CR+LF: all work |
| Flow control | None |
| Local echo | **On**: the firmware does not echo what you type |
| DTR | On (the default in PuTTY, Tera Term, screen, minicom, `pio device monitor` and pyserial). With DTR off, commands still run but every reply is thrown away. |

Examples:

```
pio device monitor --echo                 # PlatformIO; add -p COM7 if needed
screen /dev/ttyACM0 115200                # Linux (macOS: /dev/cu.usbmodem*)
```

PuTTY: connection type Serial, your COM port, speed 115200; under Connection → Serial set Flow
control to None; under Terminal set Local echo to Force on.

**First commands**

1. Send `*IDN?`. The board replies with its name. (It sends no greeting of its own.)
2. Send `:SYST:ECHO ON`. Then each setting replies `OK …` and each error replies `ERR …`
   ([echo](COMMANDS.md#echo-for-terminals)). Without it, a setting gives no reply, and an error goes
   into an error queue.
3. Continue with the [examples](COMMANDS.md#examples) of the command reference.

After a restart, the firmware can take 1.5 s before it replies, and longer when it starts the Wi-Fi
radio.

## Scripting (Python)

[`tools/piebv_example.py`](../tools/piebv_example.py) is a complete example using pyserial
(`python -m pip install pyserial`). It finds the port, checks the board, sets the timing, arms,
and always disarms at the end, however the script stops:

```
python tools/piebv_example.py --freq 15 --width 100 --delay 10000 --seconds 5
```

The core of a host script looks like this:

```python
import serial

ser = serial.Serial("COM7", 115200, timeout=1)       # DTR is on by default

def send(line):                                      # settings give no reply
    ser.write((line + "\n").encode())

def query(line):                                     # one reply line for each line of queries
    send(line)
    reply = ser.readline().decode().strip()
    if not reply:
        raise TimeoutError("no reply to " + line + " (wrong port, or DTR off?)")
    return reply

def errors():                                        # empties the error queue of this link
    found = []
    while True:
        e = query(":SYST:ERR?")
        if e.startswith("0,"):
            return found
        found.append(e)

try:
    send(":SYST:ECHO OFF")                           # a terminal can have left it on
    print(query("*IDN?"))                            # e.g. "PiEBV,Pico 2 W,...,5dfedd5"
    if query(":DIAG:RES:CAUS?") == "WATCHDOG":
        raise RuntimeError("the board restarted itself: ask the operator")
    if query(":DIAG:HARD?") != '"OK"':
        raise RuntimeError(query(":DIAG:HARD?"))
    errors()                                         # discard old entries
    send(":PULS:WIDT 100 NS;DOUB:DEL 10 US;:FREQ 15")
    found = errors()
    if found:
        raise RuntimeError(found[0])                 # e.g. '-221,"Settings conflict;DELAY must leave ..."'
    print(query(":FREQ?;:PULS:WIDT?;DOUB:DEL?"))     # the realized values, in Hz and s
    send(":OUTP ON")                                 # pulses start after <= 1 s hold-off
    ...                                              # acquire
finally:
    send("DISARM")
    print(query(":OUTP?"))                           # -> "0"
```

Rules for host scripts:
- **Send `:OUTP ON` after every restart.** The board always comes back DISARMED. Send
  `:DIAG:RES:CAUS?` first: if it gives `WATCHDOG`, the firmware stopped and the watchdog restarted
  it, so stop and ask the operator before you arm again. `*ESR?` gives bit 7 (128) once after
  each start of the board, on the USB link.
- **Read the error queue.** A setting gives no reply. After a group of settings, send
  `:SYST:ERR?` until it gives `0,"No error"`. A rejected setting changes nothing.
- **Send times with a suffix.** A number without a suffix is in seconds: `:PULS:WIDT 100` asks
  for 100 s and is rejected. Write `:PULS:WIDT 100 NS`.
- **Read one reply line for each line that holds queries.** The replies to all queries of one
  line come back on one line, separated by `;`.
- **Closing the port does not disarm.** Always send `DISARM` yourself.
- Every reply line ends in CR+LF. All commands are in the [command reference](COMMANDS.md).

**Without pyserial: HTTP.** The address of the control page also takes commands. Send
`POST /scpi` with the header `X-PiEBV: 1` and the commands, one or more lines, as the body. The
response holds the reply lines:

```
curl -H "X-PiEBV: 1" --data-binary ":FREQ?;:OUTP?" http://192.168.242.1/scpi
```

- Each request starts with an empty error queue, so read `:SYST:ERR?` in the same request.
- The request, with its headers, holds 3072 bytes at most, and the reply 4096.
- A request that the board refuses gives an HTTP error status and the reason as text. If the text is
  `the commands were run, but their replies are too long`, the commands did run.

## TCP port 4242

When the [Wi-Fi link](#network-wi-fi) is set up, the board takes the commands on TCP port 4242, as on
the serial port. Use the address from `:SYST:COMM:WLAN:IPAD?`, or `piebv.local` where the computer and
the network support mDNS.

| From | How |
|---|---|
| A script | Open `socket://192.168.1.37:4242` with `serial.serial_for_url()` of pyserial. `tools/piebv_example.py --port` takes this URL also. With the client of the GUI (`tools/piebv_gui/piebv_device.py`): `PiEBV("socket://192.168.1.37:4242")`. |
| A terminal | `nc 192.168.1.37 4242`, or PuTTY with connection type *Raw* and port 4242 |

- **One host at a time.** A second connection gets `ERR busy: another host is connected` (not an
  SCPI reply) and is closed. A host that disappears without closing frees the link after about 11 s if
  the connection was idle, and later if a reply was on its way (not measured). This also applies to
  your own computer after its old connection was cut.
- USB keeps working at the same time. A reply goes only to the link that sent the command.
  Each link has its own error queue, status registers and echo switch.
- Each new host starts with an empty error queue and with the echo off. There is no greeting: send
  `*IDN?` to check the link.
- A reply can arrive 40 ms to 200 ms late if it is long, or if you send the next command before you
  read the reply.
- A reply that the host does not take in time is dropped, as on USB (`:DIAG:TXDR?` counts the bytes).
- A browser cannot use this port: the board resets a connection that starts as an HTTP request.
- The [limits of the network](#limits) apply: no password, and a lost link does not disarm.

## Python GUI (optional)

[`tools/piebv_gui`](../tools/piebv_gui/README.md) is a program that shows the same page from a small web
server on your computer. You need it only for the simulator, for a board with the `pico2` image, or to
use the page through the serial port or port 4242:

```
python -m pip install pyserial
python tools/piebv_gui/piebv_gui.py --connect auto        # then open http://127.0.0.1:8765
```

- It opens the Pico's serial port itself, so close any other terminal first.
- `--connect sim` runs it against [`tools/piebv_sim`](../tools/piebv_sim) instead: the firmware's real
  command code, built for your computer, with no board needed.
- Closing the page or stopping the program does not disarm.
