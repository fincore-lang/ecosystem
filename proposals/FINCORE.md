# FinCore · идеи A–M

В [първоначалната матрица](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L443) пише 55. Самостоятелните заглавия са 56. За всяко пазим връзка до пълния контекст, примери и ограничения. Заглавията отразяват намерението на автора по онова време. Не определят текуща готовност или приоритет.


## A · Дистрибуция и seed

Проверете независима инсталация на чиста машина и връзката с M9.

- [FC-A1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L17-L25) · Embed на `runtime/{linux,windows}_amd64/*.s` в `bin/finc`
- [FC-A2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L26-L35) · Embed на стандартната библиотека `std/*` в `bin/finc`
- [FC-A3](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L36-L40) · Унифициране на `FINCROOT` и `FINCORE_ROOT` (ако останат като dev-override)
- [FC-A4](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L41-L52) · Pre-built release артефакти (`finc-linux-amd64`, `finc-windows-amd64.exe`) + `finc version --full`

## B · Диагностика, стек и грешки

Сверете съобщенията на CLI и JSON за еднакъв вход.

- [FC-B1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L53-L61) · Богати компилаторни диагностики (сорс ред, `^~~~`, имена на символи, типове, `did you mean`)
- [FC-B2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L62-L67) · Runtime `panic` с файл, ред, функция и граници (`index 5 out of range [0..4]`)
- [FC-B3](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L68-L74) · Предупреждения (`Warning` ниво в `pool.Diag`) vs фатални грешки
- [FC-B4](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L75-L81) · Compile-time Stack-Frame Guard на Host (x86-64 / Win64)
- [FC-B5](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L82-L91) · По-информативни грешки за `E4002` (Layer-2 Totality)

## C · Език и типове

Проверете тестовете за версии, преди да предлагате нов синтаксис.

- [FC-C1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L92-L96) · C-style / Discriminated `enum` с експлицитни стойности (`type WasmOp enum u8 { ... = 0x20 }`)
- [FC-C2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L97-L101) · Миграция на MIR / вътрешните тагове на компилатора към `enum`
- [FC-C3](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L102-L106) · Raw Multi-Line Strings (`` `...` ``)
- [FC-C4](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L107-L111) · `for i, v := range xs` / `for i := range n` (Layer-2 Total by construction!)
- [FC-C5](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L112-L117) · По-малко шум при целочислени индекси и малки типове
- [FC-C6](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L118-L122) · `const` методи (`func (s const *State) Foo()`) и read-only проекции
- [FC-C7](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L123-L127) · `if-let` pattern matching (`if Opt.Some(v) := expr { ... } else { ... }`)
- [FC-C8](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L128-L136) · Константни изрази с `comptime` функции в размери на масиви и `const` декларации

## D · Модули и кеш

Съпоставете с M3 и проверете локални замени.

- [FC-D1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L137-L144) · `finc.local` (`discover`/`override`), CLI `--override` и декларативни `target` записи в `finc.mod`
- [FC-D2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L145-L151) · `finc mod verify` / `finc mod tidy` / `finc get --offline` и подробни кеш-грешки
- [FC-D3](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L152-L155) · Инкрементално компилиране и кеш на обектни единици (`~/.cache/finc`)
- [FC-D4](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L156-L164) · Стандартизирани шаблони през `finc init --template=lib|cli|avr|rp2040|web`

## E · Тестове и възпроизводимост

Използвайте един и същ seed при повторение на дефект.

- [FC-E1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L165-L171) · `finc test ./...`, `finc check ./...`, `--run`, `--pure-only` и `--json` (NDJSON)
- [FC-E2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L172-L176) · По-богат `pure` `std/testing` (hex-diff асърти, `Skip`, `Log`, `Gen`, `B`)
- [FC-E3](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L177-L181) · Вградени Zero-GC бенчмаркове (`Bench*(b *testing.B)` + `finc test --bench`)
- [FC-E4](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L182-L191) · Детерминиран Property / Fuzz двигател (`Prop*(t *testing.T, g *testing.Gen)`)

## F · Редактор и агенти

Свържете с EDITOR и каталога F1 от PRD.

- [FC-F1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L192-L197) · `finc doc [--json] <pkg> [Symbol]`
- [FC-F2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L198-L203) · `finc check --json` с пълни структурирани диагностики, fixes и зависими файлове
- [FC-F3](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L204-L211) · Подобрения в `finc lsp` (hover с ефекти/WCSE/totality, go-to-def, rename, quick-fixes)
- [FC-F4](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L212-L220) · `finc explain <E-code>` (вградена документация на кодовете за грешки)

## G · Паралелна компилация

Изисквайте еднакъв резултат при различен ред на обработка.

- [FC-G1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L221-L234) · Премахване на `Globals` в `compiler/sema` и `compiler/codegen`
- [FC-G2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L235-L242) · Паралелен MIR Pipeline (`NewParScope` за `LowerFuncRaw` → `OptimizeFunc` → `VerifyFunc`)
- [FC-G3](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L243-L250) · По-бързо `PoolInit`/`TypesInit`/`ResolveInit` и намаляване на `.bss` дубликациите
- [FC-G4](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L251-L259) · Премахване на зависимостта от `store.P/S/T` в горните `cmd/*` пакети

## H · Единен MIR

Сравнете двата пътя за генерация върху едни и същи входове.

- [FC-H1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L260-L268) · Разширяване на MIR покритието (`float`/`slice`/`string`, генерици, `AutoDrop`)
- [FC-H2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L269-L276) · Допълнителни MIR оптимизации (copy prop, DSE, алгебра, leaf inlining, `bounds_proven` elision)
- [FC-H3](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L277-L283) · MIR Dump & Inspect CLI (`finc build --emit-mir` + Living Studio MIR Lens)
- [FC-H4](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L284-L294) · Cross-Target диференциални тестове (`compiler/mir/mir_test.fc` + Thumb-16 Emulator + Wasm32 + x86-64)

## I · Стандартна библиотека

Измервайте разхода на буферите и предвидете запълване.

- [FC-I1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L295-L303) · Unit тестове за всички останали `std/*` пакети (от 22/44 към 44/44 — 100% покритие)
- [FC-I2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L304-L310) · Липсващи zero-GC структури: `RingBuf[N, T]`, `BitSet[W]`, `StrBuf[N]`
- [FC-I3](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L311-L315) · Консистентно `const []byte` API в `std/bytes`, `std/maps`, `std/path`, `std/strconv`
- [FC-I4](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L316-L324) · Ергономичен `BufWriter` (`scoped type` върху `[]byte`)

## J · Идентичност и ефекти

Разграничете днешните SHA-256 ключове от предложените идентичности на High-MIR.

- [FC-J1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L325-L331) · Content-Addressed MIR/AST SHA-256 хеширане + `finc test --cached`
- [FC-J2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L332-L338) · `finc query` & `finc diff --semantic` (AI-Agent Семантична база данни върху Git)
- [FC-J3](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L339-L349) · Zero-Cost Tier-1 Алгебрични ефекти (`effect`/`handle`/`resume`) в Единния MIR

## K · Алгебра и диференциране

Вече има код в compiler/mir/ad.fc и std/ad. Проверете конкретните поддържани операции.

- [FC-K1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L350-L355) · `comptime for` (compile-time unrolling) + `compileError(msg)`
- [FC-K2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L356-L361) · Нулево-разходни мономорфизирани алгебрични `trait`-ове + `std/algebra`
- [FC-K3](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L362-L369) · Първокласно MIR Автоматично диференциране (`jvp` и `grad`)
- [FC-K4](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L370-L376) · Comptime Datalog (`std/datalog/compile.fc`) + Semiring / Диференцируем Datalog (`std/datalog/semiring.fc`) + `streams/topology/fraud.dl`
- [FC-K5](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L377-L385) · `std/ad` — Диференцируема физика, Zero-GC оптимизатори и SDF шейдър примитиви

## L · Datalog и приложения

Проверете streams, tetris и protobuf като отделни потребители.

- [FC-L1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L386-L399) · Първокласен `datalog` блок в езика (AST, Sema, Стратификация, Unified MIR & `grad` през Datalog)
- [FC-L2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L400-L410) · Екосистемна миграция (`streams`, `tetris`, `protobuf`)

## M · Числени методи и одит

Съществуват std/dsp, std/physics и compiler/cmd/audit. Наличието им не удостоверява всички цели.

- [FC-M1](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L411-L417) · Векторен `grad([N]f64)` / `jvp([N]f64, [N]f64)`, точни 2-ри производни (`jvp(grad(f))` = HVP) и `@compute` GPU AD
- [FC-M2](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L418-L423) · Първокласен DBSP Z-Set (`datalog[i64]`) & Tropical Semiring (`datalog[algebra.MinPlus]`) Datalog
- [FC-M3](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L424-L429) · `std/physics` (Диференцируема физика, 3-звенна роботика IK, траектории, 3D SDF) & `std/dsp` (Диференцируем IIR/FM аудио синтез)
- [FC-M4](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L430-L435) · `finc audit` (Междупроцедурен Security & Capability Taint анализатор) & D3 `finc check --cached`
- [FC-M5](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/HANDOFF.md#L436-L442) · Differentiable 3D SDF Studio Showcase (`examples/diff_3d_sdf`)
