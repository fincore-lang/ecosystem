[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/avr)

# avr

Zero-cost, compile-time verified linear GPIO typestates, hardware registers, and bare-metal USB CDC-ACM drivers for 8-bit AVR ATmega32U4 boards (Arduino Micro, RobotDyn Micro, Leonardo) written in 100% [FinCore](https://github.com/fincore-lang/fincore).

## Install

```bash
finc get github.com/fincore-lang/avr@v0.1.0
```

## Usage

```go
import "github.com/fincore-lang/avr"
```

Compile firmware directly to Intel `.hex` (zero `avr-gcc`):
```bash
finc build --target=atmega32u4 -o firmware.hex ./examples/linear_leds
```

Flash over USB using [`github.com/fincore-lang/flash`](https://github.com/fincore-lang/flash):
```bash
sudo flash --target=avr --port=/dev/ttyACM0 firmware.hex
```
