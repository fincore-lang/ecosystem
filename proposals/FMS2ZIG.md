# `fms2zig` — независим Zig 0.17.1 bootstrap seed и оракул за `.fms`

**Статус:** Приет за изпълнение (17.12.2026)  
**Място:** `fmir/tools/fms2zig/` (написан на Zig 0.17.1; изпълнява се с `zig` 0.17.1 / `mise x zig@0.17.1 -- zig`)  
**Цел:** Сваляне на зависимостта от `finc` / `.fc` / `zerogo` *преди* K1 чрез малък, директен транспилатор `.fms -> .zig`, който компилира всички `.fms` пакети до нативни бинарници през `zig build-exe` и служи като независим `ReleaseSafe` диференциален оракул.

---

## 1. Архитектура на `fms2zig`

```text
  *.fms  ──►  fms2zig (Zig 0.17.1)  ──►  out.zig  ──►  zig build-exe  ──►  native binary
```

Единствен външен инструмент за целия bootstrap: **Zig 0.17.1** (без `finc`, без `zerogo`, без C компилатор).

### Компоненти в `fmir/tools/fms2zig/`
1. **`lexer.zig` + `sexpr.zig`** — минимален EDN S-expression четец за `.fms` (`()`, `[]`, `{}`, `"..."`, `;` коментари, `@sym`, `:key`, `.Field`, числа, идентификатори).
2. **`emit.zig`** — директен превод на `.fms` форми към валиден Zig 0.17.1 код:
   - Топ-ниво: `(type ...)`, `(const ...)`, `(global ...)`, `(extern ...)`, `(func @name {:params ... :ret ... :effects ...} ...)`
   - Имена: `@pkg.Name` → `pkg__Name` (безопасен Zig идентификатор); локални имена с уникален суфикс при нужда + `_ = x;` за нулеви unused-variable грешки.
   - Типове: `u8..u64`, `i8..i64`, `usize`, `isize`, `f32`, `f64`, `bool`, `(ptr T)` → `*T` / `?*T`, `(slice T)` → `[]T`, `str` → `[]const u8`, `bytes` → `[]u8`, `(array T N)` → `[N]T`, `(struct [f T] ...)` → `struct { ... }`.
   - Аритметика: `*.wrap` → `+%` / `-%` / `*%`; `*.trap` → `+` / `-` / `*`; побитови, сравнения, `convert.*`, float операции.
   - Памет и агрегати: `alloc`, `new`, `new_slice`, `slice`, `copy`, `concat`, `text`, `str_of`, `bytes_of`, `load`, `store`, `read`, `write`, `field`, `with`, `make`, `addr` пътища (`.Field`, `[i]`), `unsafe_*`.
   - Структуриран контролен поток:
     - `if` израз с `do` + `yield` → Zig labeled block `if (c) b1: { ... break :b1 v; } else b2: { ... break :b2 w; }`
     - `loop` с `break` и `next` → Zig labeled `while (true)` с `var` акумулатори, паралелно пресмятане на аргументите на `next` преди присвояването и `break :lbl val;`
     - `region` → labeled block
3. **`runtime.zig`** — ~100-редов минимален runtime, вграждан в генерирания `.zig` файл (алокатор за `new`/`new_slice`/`concat`, `sliceCopy`, `sliceConcat`, `field` върху slice/str `{ptr, len}` и test runner).
4. **`main.zig`** — CLI:
   - `fms2zig emit <in.fms> -o <out.zig>` — генерира `.zig`
   - `fms2zig test <in.fms> -o <out.zig>` — генерира `.zig` с `pub fn main()`, който извиква всички `(func @test.* {:ret u8} ...)` функции и печата `--- PASS: test.*` / `--- FAIL: test.*` (връща код 0 само ако всички тестове върнат 0).

---

## 2. План за реализация и приемане

### Стъпка 1 — Скелет и базова компилация (`blake3` + `softfloat`)
- Създава се `fmir/tools/fms2zig/` (с `build.zig` или директно `zig build-exe src/main.zig` на Zig 0.17.1).
- Покриват се типове, константи, функции, скаларни/float операции, `if`, `loop`, `addr`, `load`, `store`, `array`, `struct`, `slice`, `test` режим.
- **Проверка:** `blake3.fms` (31/31) и `softfloat.fms` (24/24) се компилират и минават през `fms2zig` + `zig build-exe`.

### Стъпка 2 — Пълно покритие на всички 9 self-host пакета (130/130 теста)
- Покриват се всички останали операции, използвани в `solver`, `ir`, `frame`, `eval`, `opt`, `x64`, `highmir0` (вкл. `new_slice`, `copy`, `str`, `text`, `field` върху `slice`/`str`, `unsafe_*`, `func_ref`/`call_indirect` ако се ползват, `with`/`make`).
- **Проверка:** Всички 9 пакета / **130/130 теста** минават през `fms2zig` + `zig build-exe` (вкл. с `-OReleaseSafe`!).

### Стъпка 3 — Превключване на `ecosystem/selfhost/check.py` към `fms2zig`
- `ecosystem/selfhost/check.py` ползва `fms2zig` + `zig 0.17.1` по подразбиране (без `finc` и без `zerogo`).
- Вече **целият self-hosting на `fmir` върви чисто на `.fms` + `fms2zig`**, без никаква зависимост от стария `.fc` компилатор.

### Стъпка 4 — Продължаване към K1
- Написват се `parse.fms`, `text.fms`, `validate.fms`, `lower.fms`, `fverify`, `fcodegen` директно на `.fms` и се тестват мигновено през `fms2zig`.
- При достигане на K1 (`stage1 = stage0(fmir.fms)`, `stage2 = stage1(fmir.fms)`, `sha256(stage1) == sha256(stage2)`), `fms2zig` остава като постоянен независим `ReleaseSafe` диференциален оракул.
