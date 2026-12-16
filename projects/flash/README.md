[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/flash)

# flash

Standalone, zero-dependency microcontroller firmware flasher written in 100% [FinCore](https://github.com/fincore-lang/fincore) (zero `avrdude`, zero `picotool`, zero `libc`, zero GC).

## Supported Targets

| Target | Flag | Protocol | Hardware |
|--------|------|----------|----------|
| **AVR / ATmega32U4** | `--target=avr` (default for `.hex`) | AVR109 / Caterina USB serial (`1200-bps` touch reset + 128B page write + read-back verify) | Arduino Micro, RobotDyn Micro, Leonardo |
| **RP2040** | `--target=rp2040` (default for `.uf2`) | UF2 validation + `RPI-RP2` BOOTSEL drive upload | Raspberry Pi Pico / RP2040 boards |

## Build

```bash
finc build -o flash .
```

## Usage

Flash an AVR board directly from FinCore source or prebuilt `.hex`:
```bash
sudo ./flash --target=avr --port=/dev/ttyACM0 ./my_avr_app
sudo ./flash --port=/dev/ttyACM0 firmware.hex
```

Flash an RP2040 board in BOOTSEL mode from FinCore source or prebuilt `.uf2`:
```bash
./flash --target=rp2040 ./my_pico_app
./flash --mount=/media/$USER/RPI-RP2 blink.uf2
```
