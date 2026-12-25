# PiEBV design notes

This is the index of the design pages: the reasons, the analysis, the verification data and the history.
To use the board, start with the [README](../README.md). The pins, the limits and the ratings are in the
[hardware reference](../Hardware.md).

| Group | Page | What it holds |
|---|---|---|
| **You have a Rev 2 board** | [Rev 2 board with this firmware](design/HISTORY.md#rev-2-board-with-this-firmware) | Jumper J10, what does not work, what a small charger gives |
| **Electronics** | [design/POWER.md](design/POWER.md) | Why 15 V and what a smaller charger does; +5 V, +12 V and the power-good gate, fan supply, camera level +VCAM (1.8 V or 3.3 V), board output rating |
| | [design/SIGNALS.md](design/SIGNALS.md) | Camera signal chains, why the sync clock is 1 MHz, trigger source, pixel reset, laser amplitude budget, output mode, J12 delay and its detector, why the series resistors are 47 Ω, IDS and EVK4 inputs, laser interlock, status LEDs |
| | [design/PARTS.md](design/PARTS.md) | Why these parts; land patterns, placement data, stock and cost with their dates |
| **Board** | [design/REROUTE.md](design/REROUTE.md) | The copper of Rev 3: VBUS gate, line lengths, power islands, simulation, fabrication check, how the board was made |
| | [design/LAYOUT.md](design/LAYOUT.md) | Images of all layers, stackup, finish and footprints, assembly data, enclosure mechanics, KiCad checks and what not to update in KiCad |
| **Firmware** | [design/FIRMWARE_HW.md](design/FIRMWARE_HW.md) | Pin choice, where the timing limits come from, combined mode, J12 offset, its flash sector and its self-calibration, pixel-reset gate, boot and arming, 300 MHz clock |
| | [design/NETWORK.md](design/NETWORK.md) | Wi-Fi, TCP link, web server and USB network: decisions, `DISARM` delays, radio faults, what was verified and what was not |
| | [design/GUI.md](design/GUI.md) | How the control page and the Python GUI work: order of DISARM and ARM, restart detection, Wi-Fi set-up |
| **History** | [design/HISTORY.md](design/HISTORY.md) | Changes from Rev 1 to Rev 2 to Rev 3, old command names and `STATUS` keys, earlier firmware behaviour, earlier fabrication checks |
| | [design/REV2_LAYOUT.md](design/REV2_LAYOUT.md) | Routing, power islands and positions of the Rev 2 board |
| **Words** | [design/WORDS.md](design/WORDS.md) | Reference designators, net names, VIH, open-drain and the other words of these pages |
