# PiEBV design: words and symbols

The words that the design pages and the hardware reference use.
Back to: [hardware reference](../../Hardware.md) · [design notes index](../DESIGN_NOTES.md)

**Contents:** [Words and symbols](#words-and-symbols)

## Words and symbols

- **Reference designators** (U13, R6, J7 …) are the part labels on the board and in the schematic. Pin numbers are written `U13.7` (U13, pin 7).
- **Net names** (the names of connections in the schematic) are in `code`, e.g. `CH1_DRIVE`.
- **Rail:** a supply voltage shared across the board (+5V, +12V …).
- **Pull-up / pull-down:** a resistor that holds a line high or low when nothing else drives it.
- **Open-drain:** an output that can only pull low; a pull-up provides the high level.
- **VIH / VIL:** the voltage an input needs to read high / low. **VOH / VOL:** what an output delivers when high / low. "Margin" is how far the level an output delivers is beyond what the input needs (e.g. 3.76 V delivered against a VIH of 2.0 V is 1.76 V of margin).
- **Schmitt trigger:** an input with two thresholds (hysteresis), so a slow or noisy edge switches once instead of chattering.
- **LDO, buck:** two kinds of voltage regulator: a linear one (simple, quiet, burns the excess as heat) and a switching one (efficient).
- **Shunt** means the plastic jumper cap. The resistors to ground in the output-mode circuit are called resistors to ground, not shunts.
