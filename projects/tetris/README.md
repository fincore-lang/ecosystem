[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/tetris)

[Инвентар на външните зависимости към 17.12.2026](../../reviews/tetris-inventory-2026-12-17.txt)

# FinCore Universal GPU Tetris

A GPU-accelerated Tetris written in **100% FinCore** — **one codebase everywhere** (Linux Wayland/X11 + Windows PE32+ + Browser WebGPU), with **zero SDL3, zero GCC, zero MinGW/MSVC, zero `glslc`, zero Emscripten, zero GC**, and **live CPU + GPU shader hot-reload**.

| Target | Build Command | Output | Toolchain Needed |
|--------|---------------|--------|------------------|
| **Linux (Wayland + X11/XCB)** | `make build` (`PATH=""`) | `205 KB` ELF64 + Vulkan 1.3 + `/dev/input/js0` | **ZERO** (`finc` only!) |
| **Windows (Win32 + XInput)** | `make build-win` | `164 KB` PE32+ `.exe` + Vulkan 1.3 + XInput | **ZERO** (`finc` only!) |
| **Browser (WebGPU + WASM)** | `make build-web` | `48 KB` single-file `finc-tetris.html` (WebGPU WGSL + Keyboard + Gamepad + F2 live WGSL) | **ZERO** (`finc` only!) |
| **Live CPU + GPU Hot-Reload** | `make live` | Zero-restart live patching of CPU logic + Vulkan SPIR-V shaders (`~2 ms`) | **ZERO** (`finc` only!) |

External FinCore dependencies fetched directly from GitHub via `finc get`:
- [`github.com/fincore-lang/vulkan`](https://github.com/fincore-lang/vulkan) (`v0.5.0`)
- [`github.com/fincore-lang/window`](https://github.com/fincore-lang/window) (`v0.4.0`)

## Architecture
- **Shared Pure-FinCore Core (`game/`, `render.fc`, `shaders.fc`):**
  - `game/`: Layer-2 total (`!Div`) 10x20 SRS Tetris engine (wall kicks, 7-Bag, Next-3, Hold, Ghost, Combos, Level 1–15).
  - `shaders.fc`: `shader(vertex) func QuadVert` & `shader(fragment) func QuadFrag` compiled natively by `finc` to **SPIR-V 1.3** (Linux & Windows Vulkan) AND **WebGPU 1.0 WGSL** (Browser) from the exact same source.
  - `render.fc`: Shared GPU board + bitmap HUD renderer and DAS (Delayed Auto Shift) input engine.
- **Target Adapters:**
  - `app_native.fc` (`package main on linux || windows`): Shared Linux & Windows desktop entrypoint using `finc-window` + `vk/` + `std/hot` live CPU & Vulkan shader hot-reload.
  - `app_web.fc` (`package main on web`): Zero-dependency Browser WebGPU + WASM + HTML5 Gamepad + `localStorage` entrypoint.
  - `avr_bot/`: 8-bit ATmega32U4 hardware Tetris AI + Composite USB HID Keyboard/WebHID bot using [`github.com/fincore-lang/avr`](https://github.com/fincore-lang/avr) (`v0.1.0`) — receives visual board snapshots over WebHID and physically types moves into the browser game!

## Controls

| Action | Keyboard | Gamepad (Linux / Windows / Browser) |
|--------|----------|-------------------------------------|
| Move Left / Right | `←` / `→` or `A` / `D` | D-Pad / Left Stick Left / Right |
| Rotate Clockwise | `↑` / `W` / `X` | `A` (Cross) |
| Rotate Counter-Clockwise | `Z` | `B` (Circle) |
| Soft Drop | `↓` / `S` | D-Pad / Left Stick Down |
| Hard Drop | `Space` | D-Pad / Left Stick Up or `Y` (Triangle) |
| Hold Piece | `C` | `X` (Square) / `LB` / `RB` |
| Pause / Resume | `P` | `Start` |
| Restart | `R` (or `Enter` on Game Over) | `Back` (or `Start` on Game Over) |
| Live WGSL Editor (Web) | `F2` | — |
| Quit (Desktop) | `Esc` / `Q` | Close window |

## Quick Start
```sh
make test      # Linux zero-gcc build + headless self-test
make run       # Launch native Wayland (or auto-fallback X11) Vulkan Tetris
make live      # Launch with live CPU + GPU SPIR-V shader hot-reload!
make build-win # Cross-compile native Windows finc-tetris.exe (zero SDL3.dll)
make build-web     # Compile 48 KB single-file WebGPU finc-tetris.html
make build-avr-bot # Compile 8-bit ATmega32U4 USB HID hardware AI bot (avr_bot.hex)
```
