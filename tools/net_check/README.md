# PiEBV network check

The firmware's TCP link and command protocol, running on your computer. There are two checks of
the unmodified `src/tcp_link.cpp` and `src/protocol.cpp`:

| Check | Runs against | Needs |
|---|---|---|
| `net_check` | A small model of lwIP (`fake/`) that records every call | A C++17 compiler |
| `lwip/lwip_check` | **lwIP itself**: the lwIP sources of the firmware's SDK, with the firmware's TCP and memory options | The PlatformIO package of the firmware (run `pio run` once) |

Each check plays the part of the network: hosts that connect, send, close and reset.

They exist because this part of the firmware cannot be seen in the [simulator](../piebv_sim), and
because its errors are of a kind that a first test on a board does not show. Run both after any
change to `src/tcp_link.*` or `src/protocol.*`, and `net_check` after a change to `src/web_link.*`.

## The check against the model (`net_check`)

Any C++17 compiler works. From this directory:

```
g++ -std=c++17 -O1 -g -Wall -Wextra -fsanitize=address,undefined -DPIEBV_NET_CHECK \
    -I fake -I ../piebv_sim/fake -I ../../src -o net_check \
    net_check.cpp ../../src/tcp_link.cpp ../../src/web_link.cpp ../../src/protocol.cpp
./net_check
```

- The expected output is `net_check: all checks passed`. A failed check prints its case and line,
  and the exit code is 1.
- `-fsanitize=address,undefined` is optional (leave it out with MSVC, MinGW or zig on Windows).
- No C++ compiler? In an activated Python environment, `uv pip install ziglang`, then write
  `python -m ziglang c++` in place of `g++`, and name the output `net_check.exe` on Windows.
- The binary is not tracked in git.

What it checks:

| Case | What must be true |
|---|---|
| Command and reply | A command runs, its reply goes out, and the receive window opens again for what was read |
| `DISARM`, then a reset, before the loop reads | The board disarms. The link stays with that host until its input is read, then it is free. |
| A host that connects and closes, or resets, at once | Nothing is used after it is gone, and the link is free |
| Half-close (the host closes its sending side) | The reply goes out, then an orderly close, not a reset |
| A partial line, then a reset | Nothing of the line reaches the next host |
| A second host | It gets `ERR busy: another host is connected`, then our FIN; the connection is given up when the host closes. What it sends is discarded. The first host is not disturbed. |
| More second hosts than the limit | The extra one is reset at once. A host that does not take the line, or does not close, is reset at its time limit, and the places become free again. |
| lwIP has no memory | The reply waits once (the 250 ms budget) and is dropped. Later replies do not wait. Commands still run. |
| More input than the buffer, in pieces | Every command is read once, in order, with the window never exceeded |
| Radio fault with input waiting | Input that has arrived still runs (`DISARM`). While stopped, a new connection is reset. |
| A browser on the command port | A connection that starts as an HTTP request is reset, none of its lines runs, and the link is free |
| Web server (`src/web_link.cpp`) | The page and the replies are complete. Requests in pieces run. Requests without the header, with the name of another site as `Host`, too long, or incomplete do not. `DISARM` acts also when the host resets. Limits, time-outs, no memory, stop and start. |
| Web server, host on the USB cable | Works with the radio off, may change the Wi-Fi set-up, and stays connected while the radio goes off. A Wi-Fi host may not change it. |
| DHCP server of the USB link (`src/dhcp_reply.h`) | Offer, acknowledge and refuse; no gateway and no DNS server; a message that is cut off gets no answer. |
| Stop with a host connected, then start | The connection is reset, nothing of its input is left, and a new start works |

In every case the model also fails the check when the code:
- calls lwIP without the lwIP lock (outside a callback);
- uses a connection after it closed or aborted it, or after lwIP freed it.

The model has the behaviour that `src/tcp_link.cpp` expects from lwIP (for example, that
`tcp_abort()` calls the error callback). Where lwIP behaves differently, only `lwip_check` shows it.
The model has no connection pool, no closing states and no heap.

## The check against lwIP itself (`lwip/`)

```
cd lwip
sh build.sh          # or: sh build.sh <path to pico-sdk/lib/lwip/src>
./lwip_check         # one case only: ./lwip_check <name>
```

- The expected last line is `lwip_check: all checks passed`. The lines before it are
  measurements (times, counts) for the record.
- `build.sh` compiles lwIP's core and TCP files from
  `~/.platformio/packages/framework-arduinopico/pico-sdk/lib/lwip/src` with `inc/lwipopts.h`. Keep
  that file in step with the core's `include/lwipopts.h` when the core is upgraded.
- An unknown case name prints the list of cases and gives exit code 2.

### Windows: build by hand

`build.sh` fails under git-bash on Windows with a compiler that is a native Windows program (zig, for example): it
makes paths of the form `/c/Users/…`, which such a program cannot open. Use these lines in git-bash in place of
`sh build.sh`. They are those of the script, with a Windows path and without `-fsanitize=address`:

```
cd tools/net_check/lwip
CC="python -m ziglang cc"
CXX="python -m ziglang c++"
L="$(cygpath -m "$HOME")/.platformio/packages/framework-arduinopico/pico-sdk/lib/lwip/src"
S=../../../src
mkdir -p obj
for f in core/{init,def,inet_chksum,ip,mem,memp,netif,pbuf,stats,sys,tcp,tcp_in,tcp_out,timeouts,udp}.c \
         core/ipv4/{ip4,ip4_addr,ip4_frag,icmp}.c; do
    $CC -c -O1 -g -I inc -I "$L/include" -o "obj/$(basename "$f" .c).o" "$L/$f"
done
$CXX -std=c++17 -O1 -g -DPIEBV_NET_CHECK -I inc -I "$L/include" -I ../../piebv_sim/fake -I "$S" \
    -o lwip_check.exe lwip_check.cpp "$S/tcp_link.cpp" "$S/protocol.cpp" obj/*.o
./lwip_check.exe
```

### Cases

| Case (name) | What must be true |
|---|---|
| `reset` | `DISARM` followed by a reset still disarms. Six hosts that connect and go at once (more than lwIP's 5 connection blocks) leave the link free. |
| `halfclose` | Data and FIN in one segment: the reply arrives, then FIN, and no reset |
| `bind` | After a second host and a stop, a new start works at once (lwIP keeps a closed connection on the port for 2 minutes, and the build has no address re-use) |
| `small` | 30 one-line commands whose replies the host acknowledges late: no reply waits for memory, and none is lost |
| `help` | The whole `:SYST:HELP:HEAD?` reply (about 1.4 kB) arrives without a stall |
| `window` | A full receive window is read, and the window opens again. Data beyond the window is not taken. |
| `rejectdata` | A second host that sends data gets the busy line; silent second hosts are gone after their time limit |
| `pool` | Second hosts that read the busy line and keep their sockets open do not use up lwIP's connection blocks |
| `keepalive` | A silent host frees the link after 10 s to 13 s |

## What the checks do not show

- lwIP's work at the moments when the firmware releases the lwIP lock, or from an interrupt
  between two statements. In both checks lwIP runs only when the check calls it.
- Ethernet, ARP, DHCP, mDNS and the radio's driver, which share lwIP's memory on the board.
- Timing on the board, and `src/net_link.cpp` (join, fault handling, flash).
- These need the [network checks](../../docs/FIRST_BOARD_CHECKS.md#network-checks) on a board.
