# Проверено състояние · 16 декември 2026 г.

Локална проверка на Linux x86-64. Командите са изпълнени от директорията на съответния проект със съществуващите двоични файлове. Локалният finc.local насочва fmir, fverify и fcodegen към съседните клонинги. Няма чисто преизграждане на инструментите. Резултатите важат за тази конфигурация.

## Наблюдавани резултати

| Проект и ревизия | Команда | Резултат |
|---|---|---|
| [FinCore](https://github.com/fincore-lang/fincore/tree/59c2f40e801d34a51a8a752094d49c77cafebe33) | `bin/finc version` и `bin/finc check examples/calc.fc` | 0.70.0, примерът преминава проверката |
| [ZeroGo](https://github.com/fincore-lang/zerogo/tree/df18c61d7dbd48d78d2d33bbe1268f179e29bac2) | `bin/zerogo version` и `bin/zerogo lint examples/hello.go` | 0.33.0, цел Go 1.27.5, 0 грешки и предупреждения |
| ZeroGo | `bin/zerogo build --no-heap -o <изход> examples/hello.go`, после изпълнение | Успех. Изходът включва `hex=0xbeef dec=-42 ok=true`. Това не проверява echo. |
| [fMIR](https://github.com/fincore-lang/fmir/tree/e7b2d499bccfafb17394376d9bf6af56d5ca1117) | `bin/fmir version` и `bin/fmir run` | CLI съобщава 0.3.7. Вградената програма дава 55 и live_heap=0. |
| [fCodegen](https://github.com/fincore-lang/fcodegen/tree/d603b467a88c8a228bc0f30487e36742e1e9a0bf) | `../fincore/bin/finc test -v ./backend/riscv64` | 7/7, включително TestFiberPingPong, TestStep12Ops и TestAtomicsAndMultiResult |
| fCodegen | `../fincore/bin/finc test -v ./backend/x64` | 25/25, включително TestDualDecoderFailClosedOnCorruptedREX и TestDualDecoderCompiledModuleStream |

Други проверени ревизии на изходния код — [fVerify](https://github.com/fincore-lang/fverify/tree/4c7b38c21da33a7f217238fb65d57359ea71cb45) и [fSolve](https://github.com/fincore-lang/fsolve/tree/29710633957bb61d49665b1dd4673c0a9e66e205). Няма отделен тест на всички техни алгоритми.

## Разлики между публикувана версия, код и отчет

- [Самохостване от main](selfhost/README.md) · ZeroGo 4c7dfd4 използва fmir 0.3.29, fsolve 0.2.6, fverify 0.3.30 и fcodegen 0.7.47. Следващите данни са от предходната проверка.

- [finc.mod на ZeroGo](https://github.com/fincore-lang/zerogo/blob/7c3e535/finc.mod) и [манифестът на finc](https://github.com/fincore-lang/fincore/blob/c3e06f7/compiler/finc.mod) искат fmir 0.3.28, fsolve 0.2.6, fverify 0.3.29 и fcodegen 0.7.46. В [main.fc](https://github.com/fincore-lang/fmir/blob/0deaa10/main.fc) низът за версията на CLI е константа. За повторение на резултат записвайте и ревизията.
- В [ir/module.fc](https://github.com/fincore-lang/fmir/blob/e7b2d499bccfafb17394376d9bf6af56d5ca1117/ir/module.fc) MaxAllocs е 1024. Стойността 512 в по-ранните измервания описва предишен вход. По-високият таван не решава пълнотата на анализа.
- В [mir/hash.fc](https://github.com/fincore-lang/fincore/blob/59c2f40e801d34a51a8a752094d49c77cafebe33/compiler/mir/hash.fc) MaxHashFuncs също е 1024. Това е отделен лимит за функции. Нужен е отрицателен тест за промяна извън събрания граф.
- Linux RISC-V се разпознава от CLI на ZeroGo. Поддръжката на всички системни операции, пътят Go → baremetal → RV64VM и изпълнението на ESP32 са отделни проверки. Нито една от тях не е удостоверена от горните резултати.

За останалите библиотеки и платки [каталогът](archive/README.md) показва наличните справки. Тук не удостоверяваме пълните им функционални или производителностни твърдения. Преди следващ преглед преместете стария отчет в reviews/ с дата и запишете новите команди, входове и граници.
