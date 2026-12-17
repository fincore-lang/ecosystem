# High-MIR S-Expression (EDN) текстов формат — спецификация и план за преход

**Статус:** Приет за изпълнение (17.12.2026)  
**Файлово разширение:** `.fms` (заменя старото `.hmir` при миграцията в Етап 3)  
**Обхват:** Каноничният и изгледният (`View`) текстов формат на High-MIR (`fmir/highmir`, `fmir/hm`, `fsolve/hm`, `fcodegen/hm`, `ecosystem/selfhost`). `zerogo` (Go фронтендът) е извън обхвата — до K1 се пипа само минималният `.fms`/`.hmir` test runner, ако `check.py` го ползва за стартиране на тестове.  
**Цел:** Замяна на хибридния текстов синтаксис v1 (~80 KB парсер + принтер в `fmir/highmir/parse.fc` и `text.fc`) с минимален, регулярен, верифицируем **структуриран ANF в EDN-подобен S-expression формат (v2)**, преди пренасянето на парсера/принтера в self-hosted High-MIR.

---

## 1. Принципи на формата v2

1. **Единна граматика за всички парадигми:** функции, структурирани блокове (`if`, `loop`, `region`, задачи), Datalog правила, DSP потоци, типове, refinement предикати, договори и ресурсни бюджети са една и съща форма `(tag ...)`.
2. **Три вида скоби с фиксирана роля (EDN дисциплина):**
   - `(...)` — операция, декларация, тип-конструктор или израз
   - `[...]` — декларативни списъци (параметри, ефекти, `loop` биндинги, полета, индекси)
   - `{...}` — атрибути, договори, refinement условия, метаданни (`{:effects [...] :pre ... :post ... :budget ...}`)
3. **Плосък ANF за ефекти, влагане за чисти термове:**
   - В каноничен режим (`View=false`): един възел на ред, номерирани стойности `v0, v1, ...` (без `%`), без вложени изрази, без коментари — 1:1 с `highmir.Graph`.
   - В изгледен режим (`View=true`): именувани стойности `name` (без `%`), именувани полета, константни изрази, коментари (`; ...`), свободно влагане на чисти изрази (аритметика, сравнения, `addr`, `convert`, логика), но **ефектните операции (`load`, `store`, `call`, `alloc`, `new_slice`, `region`, `write`, `ret`, `break`, `next`, `yield`) стоят като плоски редове** за чист `git diff`.
4. **Без запетаи и без `%` шум:** само празно пространство, `()`, `[]`, `{}`, низове `"..."`, локални идентификатори без `%`, глобални символи `@sym`, ключови думи `:key`, полета `.Field` и коментари `; ...` до край на ред.
5. **Краен бюджет на парсера:** фиксирана максимална дълбочина на влагане (`MaxDepth`), нулеви динамични алокации, детерминирани съобщения за грешка с номер на ред.
6. **Инвариант за 1:1 round-trip:** за всеки валиден `g: highmir.Graph`:
   - `Parse(Print(g, View=false)) == g` (по `highmir.Equal`)
   - `Parse(Print(g, View=true)) == g` (по `highmir.Equal`)
   - `Print(Parse(Print(g))) == Print(g)` (идемпотентност)

---

## 2. Граматика (v2)

### 2.1 Лексика
- Коментар: `;` до `\n`
- Идентификатори/атоми (опкодове, типове и локални стойности — без `%`): букви, цифри, `_`, `.`, `-`, `/`, `$`
  - В каноничен режим (`View=false`) локалните стойности са `v0`, `v1`, `v2`, ...
  - Запазени атоми в operand позиция: `true`, `false`, `self` (в refinement предикати)
- Числа: десетични (`0`, `-42`, `1024`) и шестнадесетични (`0xFF`)
- Глобални символи (функции, типове, константи, глобални променливи): `@pkg.Name`
- Полета в `addr` пътища: `.Field`
- Ключове (в `{...}`): `:params`, `:ret`, `:effects`, `:pre`, `:post`, `:budget`, `:derive`, `:out` и т.н.
- Низове: `"..."` със стандартни escape-и (`\"`, `\\`, `\n`, `\t`, `\r`, `\xHH`)

### 2.2 Топ-ниво форми
```lisp
; Типове
(type @ir.StrPool
  (struct
    [StrCount u32]
    [StrOff (array u32 4096)]
    [StrOverflow bool]))

; Константи (числови и съставни)
(const @ir.Fnv32Basis u32 2166136261)
(const @ir.StrHashMask usize (- @ir.StrHashSize 1))

; Глобални променливи (static.fc)
(global @g.counter u64 0)

; Външен договор (extern) — единен map-хедър
(extern @console.put
  {:params  [[a u8] [b u8]]
   :effects [FileWrite]})

; Функция — единен map-хедър (празни :params / void :ret / чисти :effects се пропускат)
(func @ir.fnv1a32
  {:params  [[b (slice u8)]]
   :ret     u32
   :effects [State]}
  (let n usize (field b 1))
  (let start usize (const 0))
  (let basis u32 (const @ir.Fnv32Basis))
  (let h u32
    (loop [[i usize start] [acc u32 basis]]
      (if (ule n i) (do (break acc)))
      (let c u8 (load (addr b [i])))
      (let x u32 (bit_xor acc (convert.wrap c)))
      (next (add.wrap i 1) (mul.wrap x @ir.Fnv32Prime))))
  (ret h))
```

*(Ключовете в `{...}` се печатат в каноничен ред `:params`, `:ret`, `:effects`; занапред `:pre`, `:post`, `:budget` и разделението `(spec ...)` / `(impl ...)` влизат директно в същия map без промяна на граматиката.)*

### 2.3 Типове
- Скалари: `bool`, `bytes`, `str`, `u8`, `u16`, `u32`, `u64`, `usize`, `i8`, `i16`, `i32`, `i64`, `isize`, `f32`, `f64`, `unit`
- Съставни:
  - `(ptr T)`
  - `(slice T)`
  - `(array T N)` (където `N` може да е число или константен израз `@Const`)
  - `(struct [name T] ...)` или анонимен `(struct T1 T2 ...)`
  - `(rel K)` (Datalog релация с арност `K`)
  - `(fn [T1 T2] Ret {:effects [...]})`
  - `(refine T (pred ...))` — напр. `(refine u8 (ne self 0))`
  - Именуван тип: `@ir.Module`

### 2.4 Изрази, памет и структуриран контролен поток
- Свързване на стойност: `(let x T expr)`
- Резултат без име (void ефектна операция): директно `(store (addr p .StrCount) one)`, `(call @f a b)`, `(write arr i v)`
- Пътища в `addr`: `(addr p .Field [i] .Sub)` — чете се отляво надясно, без запетаи и без специален суб-лексер
- Условие:
  - Израз: `(let abs u64 (if neg (do ... (yield m)) (do (yield v))))`
  - Едноклонов statement: `(if (ne n m) (do (ret false)))`
- Цикъл: `(let r T (loop [[i usize start] ...] ... (break val) ... (next i2 ...)))`
- Регион: `(region ...)` / `(let r T (region ... (yield v)))`
- Datalog:
  ```lisp
  (let v2 (rel 2)
    (datalog [v0] {:derive [2] :out 0}
      (rule (d0 v0 v1) (i0 v0 v1))
      (rule (d0 v0 v1) (d0 v0 v2) (i0 v2 v1))))
  ```
- Задачи/фибри (`task.fc`): `(spawn ...)`, `(suspend ...)`, `(resume ...)` и всички съществуващи опкодове от `OpName` със същите точни имена (`add.wrap`, `add.trap`, `convert.wrap`, `new_slice`, `unsafe_cast` и т.н.).

### 2.5 Типизирани сравнения и `(len x)` (решение от 17.12.2026)
Тъй като типовете в `.fms` вече носят знака (`u8` vs `i8`, `usize` vs `isize`, `f32`/`f64`), сравненията използват чистите символи вместо асемблерните `ule`/`sle`/`ult`/`slt`/`eq`/`ne`:
- `=`, `!=`, `<`, `<=`, `>`, `>=` (подписът се определя по типа на операндите; старите имена остават временно приети при прехода).
- Верижни сравнения в Lisp стил: `(<= 1 self 2)` ⇔ `(and (<= 1 self) (<= self 2))` (аналогично за `<`, `>`, `>=`, `=`).
- `(len x)` е четимата форма за дължината на `slice` / `str` (еквивалент на `(field x 1)`).

### 2.6 One-shot алгебрични ефекти (Вариант А — минимално 3-ефектно ядро)
- **Вградени машинни ефекти в ядрото (само 3):** `State`, `Alloc`, `Unsafe`.
  - `State` — мутиране на памет извън локален `region` (определя чистотата).
  - `Alloc` — динамично заделяне на памет извън локален `region` (захранва memory planner-а и бюджета).
  - `Unsafe` — доверена граница (сурови указатели, `unsafe_*`, недоказан FFI).
  - `(region ...)` затваря локалните `State`/`Alloc` (няма отделни `RegionState`/`RegionAlloc`).
- **Няма вградени `IO`, `FileRead`, `FileWrite`, `Net`, `Clock`, `MMIO`, `Yield`, `Exit`** — всички те са обикновени алгебрични ефекти (`@linux.Syscall`, `@console.Out`, `@fiber.Yield`, `@err.Abort`). Всеки ефект извън `State`/`Alloc`/`Unsafe` трябва да е явно деклариран с `(effect @Name ...)`.
  ```lisp
  (effect @linux.Syscall
    (op write {:params [[fd  (refine u8 (<= 1 self 2))]
                        [msg str]]
               :ret    (refine usize (<= self (len msg)))}))

  (effect @console.Out
    (op print {:params [[msg str]] :ret usize}))

  (func @greet
    {:effects [@console.Out]}
    (let msg str (text "Hello, world!\n"))
    (let n usize (perform @console.Out.print msg))
    (ret))

  (func @main
    {:ret     u8
     :effects [@linux.Syscall]}
    (handle
      (call @greet)
      [@console.Out
        (op print [msg] k
          (let stdout u8 (const 1))
          (let n usize (perform @linux.Syscall.write stdout msg))
          (resume k n))])
    (let ok u8 (const 0))
    (ret ok))
  ```
- **One-shot линейност:** продължението `k` се консумира най-много веднъж (`resume k val`).
  - **Tail-resumptive** хендлъри → свалят се до директно извикване (`call`), нула continuation overhead.
  - **Abort** хендлъри (без `resume`) → ранен изход / структуриран return.
  - **Истинско суспендиране** → сваля се до Low-fMIR one-shot delimited continuations (`cont.start` / `cont.yield` / `cont.resume`).
- Самата операционна система е най-външният хендлър на таргетния ефект (`@linux.Syscall`); unit тестовете затварят приложния ефект (`@console.Out`) с чист mock хендлър (нула ефекти).

### 2.7 Петте ортогонални стълба на `.fms` (финална архитектура, 17.12.2026)

| # | Концепция | Форми в `.fms` | Чиста математика | Роля |
|---|---|---|---|---|
| **1** | **Крайни данни и договори** | `type`, `const`, `refine` | Крайни множества + предикати | Типове, `refine` граници, `spec_id`/`proof_id` |
| **2** | **Последователно изчисление** | `func`, `let`, `if`, `loop`, `region` | Структуриран ANF | Алгоритми, памет, 3 машинни ефекта (`State`, `Alloc`, `Unsafe`) |
| **3** | **Ефекти и контролен поток** | `effect`, `perform`, `handle`, `resume` | One-shot алгебрични ефекти → delimited continuations | ОС/I/O, грешки, фибри, кросплатформени хендлъри (0 вградени ОС ефекти) |
| **4** | **Логически анализ до неподвижна точка** | `datalog` (с решетки тип Flix) | Монотонни решетки (`lub`: `:min`, `:max`, `:or`, `:interval`, `:tier`) | `fverify` (интервали за `refine`, memory tiers `Stack ⊑ Region ⊑ Pool ⊑ Heap`, alias/escape), графи |
| **5** | **Поточна конкурентност във времето** | `stream` (DBSP + Lustre) | Z-Sets (`+1`/`-1` делти) + синхронни стъпки (`window`, `delay`) | Конкурентност без корутини, аудио/DSP, телеметрия, сървърна обработка с точен RAM бюджет |

#### Стълб #4 — `(datalog ...)` с монотонни решетки (Flix модел)
Безвремево извеждане до неподвижна точка. Всяка релация може да има ключови колони и опционална решетъчна колона (`:min`, `:max`, `:or`), сливана чрез `lub`:
```lisp
(datalog @graph.shortest
  {:inputs  [(rel edge [u u32 v u32 w u32])]
   :outputs [(rel dist [u u32 v u32] {:lattice :min :type u32})]
   :budget  {:max-tuples 4096}}
  (rule (dist x y w)       (edge x y w))
  (rule (dist x z (+ d w)) (dist x y d) (edge y z w)))
```

#### Стълб #5 — `(stream ...)` (DBSP Z-Sets + Lustre dataflow)
Инкрементална поточна конкурентност във времето с прозорци (`:window-ms`) и автоматични `-1` изтривания:
```lisp
(stream @fraud.detect
  {:inputs  [(rel transfer    [from u64 to u64] {:window-ms 60000})
             (rel sanctioned  [acc u64])
             (rel whitelisted [acc u64])]
   :outputs [(rel alert       [acc u64])]
   :budget  {:max-tuples 65536}}
  (rule (tainted x) (sanctioned x))
  (rule (tainted y) (tainted x) (transfer x y))
  (rule (alert x)   (tainted x) (not (whitelisted x))))
```

---

## 3. План за преход на 5 етапа (без загуба на текущия напредък)

### Етап 0 — Фиксиране на текущата контролна точка
- Изпълнителят завършва текущата проверка на `highmir0` (`ecosystem/selfhost/check.py` — 9 пакета, ~130 теста).
- **Спира преноса на v1 `parse.fc` / `text.fc` в `fmir/hm/highmir/`.** Не се пишат нови `.hmir` файлове в стария синтаксис.
- Всички текущи промени от етапа до `highmir0` са зелени и чисти преди старта на Етап 1.

### Етап 1 — Двоен четец + S-expr принтер в `fmir/highmir` (bootstrap `.fc`)
*Цел: 100% обратна съвместимост по време на разработката и автоматична верификация върху целия съществуващ корпус.*
1. Добавя се `fmir/highmir/sexpr_parse.fc` и `fmir/highmir/sexpr_text.fc` (или `PrintSexpr` / `ParseSexpr`).
2. `highmir.Parse` авто-разпознава формата по първия значим символ (пропускайки празно пространство и коментари):
   - `(` или `;` → `ParseSexpr` (v2)
   - иначе → старият v1 парсер
3. Покриват се **всички** съществуващи конструкции на `highmir.Graph`: типове, константи, глобални променливи, `extern`, `func`, скалари, float, aggregates, `addr` пътища, `if`, `loop`, `region`, `datalog`, `task`, `refinement` предикати, коментари и `View` имена.
4. **Критерий за край на Етап 1:**
   - Автоматичен тест в `fmir/highmir/` минава през **всички** съществуващи проби (`samples/`, `floats/`, `ints/`, `methods/`, `objects/`, `statics/`, `tasks/`, `wholes/`):
     - `Parse_v1(s) -> g`
     - `PrintSexpr(g, View=false) -> t_canon`, `ParseSexpr(t_canon) -> g2`, `Equal(g, g2)`
     - `PrintSexpr(g, View=true) -> t_view`, `ParseSexpr(t_view) -> g3`, `Equal(g, g3)`
     - `PrintSexpr(g2, View=false) == t_canon` (идемпотентност)
   - `make -k test` във `fmir` минава 100%.

### Етап 2 — Конвертор във `fmir` и минимална поддръжка в test runner-а
1. Добавя се малък конвертор директно във `fmir` (или тест/CLI инструмент върху `fmir/highmir`), който чете `.hmir` (v1) или `.fms` (v2) в `highmir.Graph` с `View=true` и записва каноничен v2 S-expr (`.fms`), запазвайки коментари, `%name`, полета и константни изрази.
2. Обновяват се само минималните места за пускане на `.fms` тестовете:
   - `ecosystem/selfhost/check.py` — да чете `.fms`, да брои тестове за `(func @test.` и `notest` да прескача балансирана S-expr форма.
   - Минималната поправка в `zerogo/main.fc` и `zerogo/hmirtest.fc` (`testMain`) да приемат разширение `.fms` (наред с `.hmir` по време на прехода) и да разпознават `(func @test.*` единствено защото `zerogo/bin/zerogo test` е текущият временен bootstrap runner до K1 (без никакви промени по Go фронтенда, `gohigh` или `check_high.py`).

### Етап 3 — Автоматична миграция на всички `.hmir` файлове към `.fms` (v2)
1. Конвертират се автоматично и се преименуват от `.hmir` на `.fms` всички файлове за self-hosting в:
   - `fmir/hm/**`
   - `fsolve/hm/**`
   - `fcodegen/hm/**`
   - `ecosystem/selfhost/notes/ir/blocked_test.hmir` → `blocked_test.fms`
2. Всеки конвертиран файл се проверява семантично (`Equal(Parse_v1(old), Parse_v2(new))`).
3. **Критерий за край на Етап 3:**
   - `python3 ecosystem/selfhost/check.py` минава **всички 9 пакета / 130+ теста** изцяло върху `.fms` (v2 S-expr) файлове!

### Етап 4 — Премахване на v1 парсера/принтера и миграция на `fmir` тестовите фикстури
1. Конвертират се вградените текстови проби в `fmir/highmir/*` (`samples/`, `floats/`, `ints/`, `methods/`, `objects/`, `statics/`, `tasks/`, `wholes/`, `*_test.fc`) към v2.
2. `highmir.Parse` и `highmir.Print` стават изцяло v2 S-expr (докато не мигрираме `zerogo` в бъдеще, няма нужда да пипаме Go фронтенда; ако `fmir` тестовете са зелени и `check.py` е зелен, Етап 4 е завършен).
3. Изтрива се старият v1 парсер/принтер код; измерва се намаляването на TCB (редове код в `parse.fc` + `text.fc`).
4. **Критерий за край на Етап 4:**
   - `make -k test` във `fmir`, `fverify`, `fcodegen`, `fsolve` минава 100%.
   - `python3 ecosystem/selfhost/check.py` минава 100%.

### Етап 5 — Продължаване на самохостването върху здравата основа
1. Преносът на `highmir` в `fmir/hm/highmir/` продължава с новия, малък v2 S-expr парсер и принтер (`parse.fms`, `text.fms`, `view.fms`) — вместо старите ~80 KB.
2. Продължава се по графика към `highverify`, `lower`, `fverify`, `fcodegen` и целта K1 (самокомпилиране за Linux x64).

---

## 4. Какво трябва да подхване изпълнителят веднага

1. Завърши и потвърди резултата на текущия `ecosystem/selfhost/check.py` (9 пакета с `highmir0`), за да има чиста базова линия.
2. **Не започвай** преноса на старите `text.fc`/`parse.fc` в `fmir/hm/highmir/`.
3. Стартирай **Етап 1**: реализирай `sexpr_parse.fc` и `sexpr_text.fc` в `fmir/highmir/` с авто-разпознаване в `highmir.Parse` и пълен round-trip тест върху всички съществуващи проби в `fmir/highmir/`.
4. След зелен Етап 1, мини последователно през **Етап 2 → Етап 3 → Етап 4** (конвертор във `fmir`, миграция на `.hmir` файловете за self-hosting, `check.py` зелен на v2, премахване на v1 без да пипаш Go фронтенда на `zerogo`), и чак тогава продължи **Етап 5** (self-hosting на `highmir`).
