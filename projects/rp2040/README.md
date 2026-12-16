[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/rp2040)

# rp2040

Safe, zero-GC bare-metal hardware drivers (SIO GPIO, Reset controller, PL011 UART0, 1 MHz hardware timer) for the Raspberry Pi RP2040 (dual-core ARM Cortex-M0+) written in 100% [FinCore](https://github.com/fincore-lang/fincore).

## Install

```bash
finc get github.com/fincore-lang/rp2040@v0.1.0
```

## Usage

```go
import "github.com/fincore-lang/rp2040"
```

Compile directly to a bootable `.uf2` image (zero `arm-none-eabi-gcc`, zero Pico SDK):
```bash
finc build --target=rp2040 -o blink.uf2 ./examples/blink
finc mem --target=rp2040 ./examples/blink
```

Flash to a Raspberry Pi Pico in BOOTSEL mode using [`github.com/fincore-lang/flash`](https://github.com/fincore-lang/flash):
```bash
flash --target=rp2040 blink.uf2
```
