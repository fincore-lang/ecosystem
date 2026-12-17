# Сега: една цел

[Продължаване от main на друга машина](selfhost/README.md) · [Формат `.fms`](proposals/HMIR_SEXPR.md) · [Seed `fms2zig`](proposals/FMS2ZIG.md)

Този файл казва върху какво работим в момента и нищо друго. Четете го първи. Ако нещо не е тук, не се работи по него.

## Целта

**Постигнато (17.12.2026) — всички 5 ортогонални стълба на `.fms` + всички 4 пост-K1 цели работят нативно в self-hosted `K1b` (0 реда Zig след K1, 0 `.fc` файла в `fmir`/`fcodegen`/`fsolve`, 7.3s пълен тест):**
- **K1 неподвижна точка:** `K1a → K1b == K1c` (`861,183 B`, `sha256=5e93685e...`, байт по байт идентични, зелен GitHub CI).
- **100% нативен `K1b` тест-суит:** **18/18 пакета, 174/174 теста PASS нативно през `K1b`** (`fms2zig` остава замразен само за еднократно `K1a`).
- **Стълбове #1–#3:** `type`/`const`/`refine`, `func` (3 машинни ефекта `State`/`Alloc`/`Unsafe`), one-shot алгебрични ефекти (tail-resumptive + abort + **суспендиращи `cont.start`/`cont.yield`/`cont.resume`** с чист x86-64 stack switch и кооперативни фибри).
- **Стълб #4 (`datalog` с Flix решетки) + самоприложен `fverify` (`fmir/hm/verify/`):** `:min`, `:max`, `:or`, Bellman-Ford стратификация, декларативен memory-tier/escape анализ (`Stack ⊑ Region ⊑ Pool ⊑ Heap`), интервален `refine` анализ с branch narrowing (`if (<= 1 fd 2)`, `if (!= d 0)`) и call-graph ефектно разпространение.
- **Стълб #5 (`stream` — DBSP Z-Sets + Lustre):** `:window-ms` с автоматични `-1` изтривания, `push`/`retract`/`step`/`delta` (вкл. реалния `fraud.dl`).
- **`fstore` (`fmir/hm/store/`):** BLAKE3 `spec_id` / alpha-еквивалентен `body_id` / `proof_id`, zero-GC append-only журнал с BLAKE3 checksum, `AffectedCallers` impact analysis и заявки по ефекти.

**Постигнато — Универсален GPU Vulkan Tetris на `.fms` (T1–T4 завършени, 17.12.2026):**
- **T1 / 4:** Общ `(syscall nr a1..a6)` примитив + `fmir/std/linux/syscall.fms` + динамичен ELF64 и SysV C ABI `extern`/`cstr`/`func_addr` в `K1b`.
- **T2 / 4:** Self-hosted SPIR-V 1.3 емитер (`fcodegen/spirv/spirv.fms`, проверен с `spirv-val --target-env vulkan1.1`, 0 GPU ключови думи в `.fms`) + ортогонален Windows PE32+ `.exe` емитер и Win64 ABI (`fcodegen/fmt/pe64.fms`).
- **T3–T4 / 4:** Един универсален `.fms` Tetris (`tetris/fms/{effects,game,font,render,app,vk}.fms`) срещу 4-те ефекта `@win.Host`, `@gfx.Canvas`, `@clock.Mono`, `@fs.Score`, компилиран директно от `K1b` до:
  - **`tetris/bin/tetris-linux`** (135,840 B, динамичен Linux x64 ELF64, `libxcb.so.1` + `libvulkan.so.1`, `ldd` 100% resolved)
  - **`tetris/bin/tetris-windows.exe`** (131,072 B, Windows x64 PE32+ GUI `.exe`, `kernel32.dll` + `user32.dll` + `vulkan-1.dll`)
- **Общо:** **22/22 пакета, 186/186 теста PASS нативно през `K1b` за 9.8s**, **`K1a → K1b == K1c` PASS** (`934,956 B`), 0 `.zig` промени след K1.

## Готово е, когато

1. Целият текст на компилатора е във файлове `.fms` (EDN S-expression High-MIR) под `hm/` в Git.
2. Seed-ът `fms2zig` + Zig 0.17.1 строи този текст и дава програма K1a (без `finc` и без `.fc`).
3. K1a строи същия текст и дава K1b. K1b го строи пак и дава K1c.
4. K1b и K1c съвпадат байт по байт.
5. K1b минава тестовете на всички пренесени пакети и дава същите резултати като `fms2zig` (`-OReleaseSafe` оракул) върху примерите на High-MIR.

## Как стигаме дотам

Редът не се решава на ръка. Той е сметнат от модел на зависимостите и е описан в [предложението за пренаписване](proposals/REWRITE.md#редът-идва-от-модел-а-не-от-вълни): 27 единици работа в десет етапа, около 34 000 реда. Критичният път е `ir`, `highmir`, `highverify`, `memplan`, `chain`, главната програма.

Правилата на работа:

- Всяка единица се пише от един автор, на ръка, в собствено копие на хранилището.
- Единица започва, когато единиците, които вика, имат готови типове и подписи.
- Отчет на автор се приема след независима проверка, а не по негова дума.
- Старият компилатор (`finc`) и `.fc` кодът отпадат от работния цикъл веднага след зелен `fms2zig`. До K1 `.fc` служи само като справочник за още непренесени алгоритми и се чисти пакет по пакет.
- Самохоства се само ядрото (`fmir`, `fverify`, `fsolve`, `fcodegen`) на `.fms`. Старият `zerogo` не се мигрира от `.fc` — остава замразен архив/справочник (заедно с `testdata/` корпуса). Новият `ZeroGo` се пише начисто след K1 като фронтенд `Go → .fms` и няма нужда да се самохоства на Go.

## Какво не правим сега

Всяко от тези неща е записано и чака. Нова идея се добавя тук с един ред и работата по целта продължава.

| Какво | Къде е записано |
|---|---|
| Хранилището `fstore` с журнал | [STORE.md](proposals/STORE.md). Не е нужно за неподвижната точка |
| Tetris на High-MIR и SPIR-V като цел | [ROADMAP.md](ROADMAP.md) |
| Останалите цели: Windows, AArch64, RV64, Wasm, RP2040, AVR | [REWRITE.md](proposals/REWRITE.md), [knowledge/06-targets.md](knowledge/06-targets.md) |
| Новият ZeroGo, вход от Go, корпусът на Go | [ROADMAP.md](ROADMAP.md), [knowledge](knowledge/README.md). Пише се начисто след K1 като фронтенд `Go → .fms` (не се мигрира от `.fc` и не се самохоства на Go); старият `zerogo` остава архив + `testdata/` |
| Памет за програми от Go, анализ с Datalog | [MEMORY.md](proposals/MEMORY.md), [knowledge/01-memory-placement.md](knowledge/01-memory-placement.md) |
| Хранилището като източник вместо текста | [STORE.md](proposals/STORE.md) |
| Компилаторът да ползва собствените си възможности докрай: анализи като „кой сочи към какво“ с правила на Datalog вместо ръчен код, области, ефекти, договори | Този ред. Прави се след неподвижната точка, пакет по пакет, с нова неподвижна точка след всяка смяна |
| Генерични функции, модули, числа с дроб в текста | [SELFHOST.md](proposals/SELFHOST.md) |
| Истински E-Graph оптимизатор (`fcodegen/opt/egraph.fms`) — union-find e-класове, hash-consing, equality saturation и cost-based extraction (без промени в `.fms`) | В процес (след ELF64/DWARF) |
| Оптимизаторска поредица Opt-1..Opt-6 (`fcodegen` / `fmir/verify`, 0 промени в `.fms` синтаксиса и 0 `.zig`): 1) Andersen Escape → Stack Promotion, 2) Linear Scan Register Allocation, 3) Inlining на малки функции, 4) Dead Function Elimination, 5) Flix-lattice Bounds Check Elimination (BCE), 6) x86-64 Peephole / ISLE (`cmp+jcc`, `lea`, redundant `mov`) | Активна опашка (Opt-1 и Opt-2 готови; Opt-3 в процес → 4 → 5 → 6, всяка с `K1b == K1c` и `before/after` метрики) |
| Статично отчитане на паметта (`--mem-report` + `--report-html` единичен HTML репорт без HTTP `studio`: тиър per `AllocSite` с файл+ред от DWARF, ефекти, blame chain, статично доказани фибърни стекове вместо 64 KiB, max static + worst-case stack от call graph `frameSize` + `Fits / Refused / Unknown` по [MEMORY.md](proposals/MEMORY.md#L114-L120) и [06-targets.md](knowledge/06-targets.md#L118-L143)), тествано върху `tetris/avr_bot` и `tetris` | Следваща цел веднага след Opt-6 |
| M:N конкуренция във fMIR върху множество нишки на ОС | Веднага след статичното планиране на паметта. Първо приложение — паралелна компилация на самия K1. |

### M:N конкуренция във fMIR

- High-fMIR описва `spawn`, `join`, `park` и `wake`. При всеки изход от обхвата се изчакват всички дъщерни задачи. Анализът на ефектите и правата за достъп проверява споделянето на данни и миграцията между нишки.
- Low-fMIR предоставя continuations, атомарни операции и синхронизация. fCodegen ги превежда за конкретната архитектура и ОС.
- Планировчикът на `.fms` разпределя готовите задачи между работни нишки с work stealing и асинхронно I/O. Същите тестове се изпълняват с една и с няколко нишки.
- `--mem-report` и `--report-html` отчитат стековете на работните нишки, опашките и доказаната горна граница за паметта на едновременно живите задачи, включително чакащите.
- Проверка с K1 — измерваме времето и пиковата памет, потвърждаваме реално паралелно изпълнение и изискваме байтово еднакъв резултат при една и при няколко нишки, както и `K1b == K1c` във всеки режим.

## Следващата цел

Когато петте условия горе са изпълнени, този файл се пренаписва за следващата цел. Редът е определен отсега, за да не се решава наново:

1. Окончателно изчистване на останалия `.fc` справочен код и `finc`. Остават K1b като самохостнато ядро и `fms2zig` като независим `ReleaseSafe` оракул.
2. Хранилището `fstore`.
3. Останалите цели, по една задна част на цел, всяка приета с истинска програма.
4. Tetris на High-MIR, до SPIR-V като цел.
5. Новият ZeroGo (начисто като фронтенд `Go → .fms`, проверен срещу запазения `testdata/` корпус).

Причините за този ред и за целия проект са във [визията](VISION.md) и във [визията на fMIR](projects/fmir/VISION.md). За работата по текущата цел те не са нужни.
