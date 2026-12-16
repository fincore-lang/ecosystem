# Десет проби за S0

[Решения](DESIGN.md) · [Правила](SYNTAX.md) · [Граматика](GRAMMAR.ebnf)

Всеки блок е самостоятелен вход за синтактичната проверка. Имената от библиотеките са проектни интерфейси. Под всеки пример е условието за бъдещия семантичен тест.

## 1. Остатък и рекурсия

```fincore
module math.gcd
pub fn gcd(a: u32, b: u32) -> u32
    decreases b
{
    if b == 0 { a } else { gcd(b, a % b) }
}
```

В десния клон делителят е положителен и остатъкът е по-малък от него. Замяната на остатъка с b трябва да провали проверката за намаляване.

## 2. Индекс с доказателство

```fincore
module collections.index
type Index[N: usize] = usize where self < N
pub fn get[T: type, N: usize](xs: &Array[T, N], i: Index[N]) -> &T {
    &xs[i]
}
```

Резултатът заема от единствения входен заем. При N = 0 няма валиден индекс. Подаването на N като индекс се отхвърля.

## 3. Проверка на входа

```fincore
module protocol.size
type Size = usize where self <= 1024
enum Checked { Valid(Size), TooLarge }
pub fn check(n: usize) -> Checked {
    if n <= 1024 { Valid(n) } else { TooLarge }
}
```

1024 попада във Valid, 1025 в TooLarge. Премахването на условието оставя недоказан аргумент на Valid.

## 4. Договор и изчерпателно разклонение

```fincore
module protocol.limit
enum Choice { Requested(usize), Default }
fn limit(x: Choice, cap: usize) -> usize
    ensures result <= cap
{
    match x {
        Requested(n) => if n < cap { n } else { cap },
        Default => cap
    }
}
```

Проверяваме обещанието и на двата изхода. Пропуснат Default е грешка.

## 5. Краен обход

```fincore
module bytes.count
fn count_zero(xs: &Slice[u8]) -> usize
    ensures result <= len(xs)
{
    var total: usize = 0;
    for i in 0 .. len(xs) {
        if xs[i] == 0 { set total = total + 1; () } else { () }
    }
    total
}
```

Инвариантът преди итерация е total ≤ i. Тествайте празен вход и блок само от нули. Изводът на този инвариант е отделна задача.

## 6. Устройство с изключителен достъп

```fincore
module board.status
use board.gpio
fn indicate(pin: &mut gpio.Pin, ready: bool) -> unit {
    do gpio.write(pin, ready);
    ()
}
```

Драйверът получава правото за запис като параметър. Втори припокриващ се изменяем заем трябва да бъде отхвърлен.

## 7. Една стъпка на TCP echo

```fincore
module service.echo
use net
fn step(conn: &mut net.Conn, buf: &mut Array[u8, 1024]) -> net.Status {
    match net.read(conn, buf) {
        Data(n) => net.write_all(conn, prefix(buf, n)),
        Closed => net.closed(),
        Failed(e) => net.failed(e)
    }
}
```

Договорът на read гарантира n ≤ 1024 и инициализиран префикс. write_all заема префикса до връщане. Проверете частичен запис и грешка. Завършването зависи от договора за блокиране.

## 8. Живот и локален бюджет

```fincore
module packet.digest
use bytes
fn digest(n: usize) -> u32
    requires n <= 1024
    budget { scratch_bytes <= 1024 }
{
    let buf = bytes.zeros(n);
    bytes.hash(&buf)
}
```

Приемаме, че zeros връща собствен буфер от n байта и hash няма допълнителен временен буфер. Втори едновременно жив буфер от n байта нарушава бюджета за n = 1024. Физическият стек се проверява отделно.

## 9. Анализ на самия компилатор

```fincore
module compiler.alias
type Value = u32
type Object = u32
datalog Andersen {
    input Alloc(Value, Object);
    input Assign(Value, Value);
    input Load(Value, Value);
    input Store(Value, Value);
    derive PointsTo(Value, Object);
    derive Heap(Object, Object);
    PointsTo(v, o) <- Alloc(v, o);
    PointsTo(v, o) <- Assign(v, u), PointsTo(u, o);
    PointsTo(v, o) <- Load(v, p), PointsTo(p, q), Heap(q, o);
    Heap(q, o) <- Store(p, u), PointsTo(p, q), PointsTo(u, o);
}
```

При Alloc(p, a), Alloc(u, b), Store(p, u), Load(v, p) очакваме Heap(a, b) и PointsTo(v, b). След премахване на Store и повторно изчисление и двата извода отпадат.

## 10. DSP с една проба история

```fincore
module audio.smooth
struct State { previous: u16 }
fn tick(s: &mut State, x: u16) -> u16 {
    let y = s.previous / 2 + x / 2;
    set s.previous = x;
    y
}
```

При начална нула входът [2, 4], после [6] дава [1, 3], после [5]. Деленията закръглят поотделно надолу. При [1, 1] вторият резултат е 0. Сборът е най-много 65534. Проверете пренасянето на състоянието през границата на блоковете.
