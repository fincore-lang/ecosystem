# Ортогонална таргетна архитектура: `ARCH × FORMAT × OS`

**Статус:** Приет архитектурен идеал и пътна карта (17.12.2026)  
**Принцип:** Машинната архитектура (ISA), форматът на изпълнимия файл (контейнерът) и операционната система (ефект-хендлърите) са **три напълно независими оси**, които се комбинират свободно без дублиране на код.

---

## 1. Трите ортогонални оси

### Ос 1 — Машинна архитектура (ISA) → `fcodegen/<arch>/`
- Бекенди: `x64`, `aarch64`, `riscv64`, `wasm32`, `spirv`, `avr`.
- **Какво знае:** регистри, машинни инструкции, стек, гол машинен примитив (`syscall` / `svc` / `ecall` / `mmio`), calling convention (`SysV`, `Win64`, `AAPCS64`, `RV64`).
- **Какво НЕ знае:** какво е Linux, Windows, ELF, PE, `stdout`, файлове или прозорци.
- **Изход:** абстрактен обект със секции `.text`, `.rodata`, `.bss`, символи, релокации и списък от `extern` импорти.

### Ос 2 — Бинарен контейнер (Format) → `fcodegen/fmt/`
- Контейнери: `elf64` (статичен и динамичен), `pe64` (Windows `.exe` / `.dll`), `macho`, `wasm`, `uf2` / `ihex`.
- **Какво знае:** само как да опакова `.text` + `.rodata` + `.bss` + таблицата с импорти в съответния формат.
- Един и същ `elf64` опакова `x64` (`e_machine=62`), `aarch64` (`e_machine=183`) и `riscv64` (`e_machine=243`).
- Един и същ `pe64` опакова `x64` (`0x8664`) и `aarch64` (`0xAA64`).

### Ос 3 — Операционна система (OS Effect Handlers) → `std/<os>/`
- **100% обикновен `.fms` код**, без специални случаи в компилатора:
  - `std/linux/` — затваря стандартните ефекти (`@console.Out`, `@fs.*`, `@clock.Mono`, `@net.*`, `@win.Host`) чрез `(syscall ...)` (само 10-редовата таблица с syscall номера е по ISA: `sys_x64.fms`, `sys_arm64.fms`, `sys_rv64.fms`).
  - `std/windows/` — затваря **същите ефекти** чрез `(extern ... {:lib "kernel32.dll" | "user32.dll" | "ws2_32.dll"})`.
  - `std/web/` — затваря **същите ефекти** чрез Wasm/JS импорти и WebGPU.
  - `std/baremetal/` — RP2040 / AVR чрез `mmio` регистри.
  - `std/test/` — in-memory mock хендлъри (100% чисти, детерминирани тестове на всяка ОС).

---

## 2. Целева матрица (свободна комбинация)

| Таргет | ISA (`fcodegen/<arch>`) | ABI | Контейнер (`fcodegen/fmt`) | ОС хендлъри (`std/<os>`) | Статус |
|---|---|---|---|---|---|
| **Linux x64** | `x64` | `SysV` | `elf64` (static + dyn) | `std/linux` (`sys_x64`) | В работа (K1 готов, dyn ELF в T1) |
| **Windows x64** | `x64` | `Win64` | `pe64` | `std/windows` | Планиран (T2 / T4) |
| **GPU Shaders** | `spirv` | — | SPIR-V 1.3 binary | — | Планиран (T2) |
| **Linux ARM64** | `aarch64` | `AAPCS64` | `elf64` | `std/linux` (`sys_arm64`) | Бъдещ етап (M2) |
| **Linux RV64** | `riscv64` | `RV64` | `elf64` | `std/linux` (`sys_rv64`) | Бъдещ етап (M3) |
| **Windows ARM64** | `aarch64` | `Win64` | `pe64` | `std/windows` | Бъдещ етап (M4 — безплатна комбинация от `aarch64` + `pe64`!) |
| **Browser (WebGPU)** | `wasm32` + `wgsl` | Wasm | `wasm` | `std/web` | Бъдещ етап (M5) |
| **Bare-metal** | `avr` / `arm-m0+` | bare | `ihex` / `uf2` | `std/baremetal` | Бъдещ етап (M6) |

---

## 3. Разбивка по етапи

### Етап M0 — Разделяне на `x64` + `elf64` + `std/linux` (текущо: T1)
- Гол `(syscall nr a1..a6)` примитив в `K1b` (махане на хардкоднати ОС syscalls от компилатора).
- `fmir/std/linux/syscall.fms` с Linux x64 номера и ефект-хендлъри.
- Динамичен `elf64` (`DT_NEEDED`, `.got.plt`, `BIND_NOW`) + SysV C ABI `extern` + `cstr` + `func_addr`.
- **Приемане:** динамичен ELF64 от `K1b` вика `libc.so.6` (`strlen`, `qsort` с callback) и `libm.so.6` (`sqrt`), `K1b == K1c` непокътнато.

### Етап M1 — `pe64` + `Win64` ABI + `spirv` + Универсален Tetris (текущо: T2–T4)
- Отделяне на бинарните контейнери в `fcodegen/fmt/` (`elf64.fms`, `pe64.fms`) и параметризиране на `fcodegen/x64/` по `ABI = SysV | Win64`.
- `fcodegen/spirv/` (SPIR-V 1.3 емитер за шейдъри без `glslc`).
- Един `.fms` Tetris, компилиран от `K1b` до **`tetris-linux` (ELF64)** и **`tetris-windows.exe` (PE32+)**.
- **Приемане:** и двата бинарника се строят от един и същи `.fms` изходен код без `#ifdef`, минават headless тестове и имат валидни динамични импорти (`libvulkan.so.1` / `vulkan-1.dll`, `user32.dll`, `kernel32.dll`).

### Етап M2 — Linux ARM64 (`aarch64` + същия `elf64` + `std/linux/sys_arm64.fms`)
- Нов ISA бекенд `fcodegen/aarch64/` (`AAPCS64` + `svc #0`), който **преизползва 100% от `fcodegen/fmt/elf64.fms`** (с `e_machine=183`) и общото `std/linux/`.
- **Приемане:** `K1b --target=linux-arm64` генерира валидни ARM64 ELF64 бинарници (`hello.fms`, `blake3.fms` 31/31 PASS под `qemu-aarch64` или Raspberry Pi) + крос-компилация на самия `K1` за ARM64.

### Етап M3 — Linux RISC-V 64 (`riscv64` + същия `elf64` + `std/linux/sys_rv64.fms`)
- Нов ISA бекенд `fcodegen/riscv64/` (`RV64GC` + `ecall`), преизползващ `fcodegen/fmt/elf64.fms` (`e_machine=243`) и `std/linux/`.
- **Приемане:** `hello.fms`, `blake3.fms` (31/31) и `softfloat.fms` минават под `qemu-riscv64`.

### Етап M4 — Windows ARM64 (`aarch64` + `pe64` + `std/windows`)
- Доказателство за истинската ортогоналност: комбинираме вече готовите `fcodegen/aarch64/` (с `Win64` ABI вариант) + `fcodegen/fmt/pe64.fms` (`Machine=0xAA64`) + същото `std/windows/`!
- **Приемане:** `K1b --target=windows-arm64` компилира `hello.fms` и `tetris` до валиден ARM64 PE32+ `.exe`.

### Етап M5 — Browser WebGPU (`wasm32` + `wgsl` + `std/web`)
- `fcodegen/wasm32/` + `fcodegen/fmt/wasm.fms` + `fcodegen/wgsl/` (от същия `shaders.fms` граф като SPIR-V!) + `std/web/` хендлъри.
- **Приемане:** същият `.fms` Tetris се компилира до самостоятелен HTML+Wasm+WebGPU файл.

### Етап M6 — Bare-metal (`avr` / `rp2040` + `ihex`/`uf2` + `std/baremetal`)
- Микроконтролерни бекенди без ОС (само `mmio` ефект-хендлъри и статичен RAM сертификат от Стълб #4 `verify`).
