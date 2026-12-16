# FinCore · карта на документацията

**Единственото хранилище за документация на [fincore-lang](https://github.com/fincore-lang).** Всички спецификации, визии, планове, ръководства и бележки по изданията се редактират тук. В хранилищата с код остава само README с връзка към съответния раздел. Командите в пренесените ръководства се изпълняват от директорията на съответния проект.

[Преглед на разминаванията](reviews/2026-12-16.md) · [Обща посока за High-MIR](projects/fmir/VISION.md) · [Сравнение с реализацията](projects/fmir/ECOSYSTEM.md)

## Откъде да започна

| Въпрос | Основен документ | Обхват |
|---|---|---|
| Какво изграждаме заедно? | [PRD](projects/zerogo/docs/PRD.md) и [работни пакети](projects/zerogo/docs/IMPLEMENTATION.md) | Общ план M0–M9 за ZeroGo, finc и инфраструктурата |
| Какво следва за фибрите? | [FIBERS](projects/zerogo/docs/FIBERS.md) | Текущата стъпка и критериите за всеки бекенд са в §4 |
| Какво е нужно за платките? | [ESP32](projects/zerogo/docs/ESP32.md) | Хардуерни цели, модел на данните, профили |
| Как ще работи редакторът? | [EDITOR](projects/zerogo/docs/EDITOR.md) и [edit](projects/edit/README.md) | План за сесии и днешен редактор |
| Какви са целите на ZeroGo? | [Визия](projects/zerogo/VISION.md), [първоначален дизайн](projects/zerogo/DESIGN.md), [измервания](projects/zerogo/docs/compiler-review-2026-12-14.md) | Продуктови цели и датирани наблюдения |
| Какво означава конструкция във FinCore? | [Решения за семантиката](projects/fincore/docs/semantics_decisions.md), [тестов корпус](projects/fincore/testdata/README.md), [промени по версии](projects/fincore/CHANGELOG.md) | Проверете версията. Има [липсваща спецификация](reviews/2026-12-16.md#spec-01). |
| Как се използва finc? | [Ръководство](projects/fincore/docs/guide.md), [runtime](projects/fincore/docs/runtime_api.md), [стандартна библиотека](projects/fincore/docs/stdlib.md) | Справки за посочените в тях версии |
| Как се развива езикът? | [Визия на FinCore](projects/fincore/VISION.md), [дизайн v2](projects/fincore/DESIGN_V2.md), [comptime и диференциране](projects/fincore/docs/DIFFERENTIABLE_AND_COMPTIME_VISION.md) | Предложения и мотивация |
| Как е разделена инфраструктурата? | [План на четирите проекта](projects/fmir/PLAN.md) · [fMIR](projects/fmir/README.md) · [fVerify](projects/fverify/README.md) · [fSolve](projects/fsolve/README.md) · [fCodegen](projects/fcodegen/README.md) | Архитектурен контекст. Сверете твърденията за реализация с конкретната ревизия. |

## Документи по проекти

Първата връзка води към документацията. Последната колона фиксира изходната ревизия при пренасянето на 16 декември 2026 г. Двете чернови за High-MIR са публикувани за първи път тук.

| Проект | Други документи | Код при пренасянето |
|---|---|---|
| [audio](projects/audio/README.md) | — | [14ba7c9](https://github.com/fincore-lang/audio/tree/14ba7c9fa49d5e77126a761a20258e04ff3b06fd) |
| [avr](projects/avr/README.md) | — | [b7be21d](https://github.com/fincore-lang/avr/tree/b7be21dd24eb547479388090a357124110f4638e) |
| [edit](projects/edit/README.md) | — | [ce0d412](https://github.com/fincore-lang/edit/tree/ce0d412da93802af3b12467da9c9db9fa8491515) |
| [fcodegen](projects/fcodegen/README.md) | — | [11c405c](https://github.com/fincore-lang/fcodegen/tree/11c405cd929345c51206bbbad2c4ce28fa93b037) |
| [fincore](projects/fincore/README.md) | [CHANGELOG.md](projects/fincore/CHANGELOG.md) · [DESIGN_V2.md](projects/fincore/DESIGN_V2.md) · [HANDOFF.md](projects/fincore/HANDOFF.md) · [VISION.md](projects/fincore/VISION.md) · [bootstrap/README.md](projects/fincore/bootstrap/README.md) · [docs/DIFFERENTIABLE_AND_COMPTIME_VISION.md](projects/fincore/docs/DIFFERENTIABLE_AND_COMPTIME_VISION.md) · [docs/guide.md](projects/fincore/docs/guide.md) · [docs/runtime_api.md](projects/fincore/docs/runtime_api.md) · [docs/semantics_decisions.md](projects/fincore/docs/semantics_decisions.md) · [docs/stdlib.md](projects/fincore/docs/stdlib.md) · [examples/headphone_anc/README.md](projects/fincore/examples/headphone_anc/README.md) · [fincore_language_specification_v0_1.md](projects/fincore/fincore_language_specification_v0_1.md) · [testdata/README.md](projects/fincore/testdata/README.md) | [8af7a53](https://github.com/fincore-lang/fincore/tree/8af7a5369a792d7eac474a140f7ea9a4b6e456af) |
| [flash](projects/flash/README.md) | — | [f4f7162](https://github.com/fincore-lang/flash/tree/f4f716242009ed6838d6811db5848d9b2b0b0dcb) |
| [fmir](projects/fmir/README.md) | [ECOSYSTEM.md](projects/fmir/ECOSYSTEM.md) · [PLAN.md](projects/fmir/PLAN.md) · [VISION.md](projects/fmir/VISION.md) | [78ba80d](https://github.com/fincore-lang/fmir/tree/78ba80d350c2669c24274cdf48671e1621d2a45a) |
| [fsolve](projects/fsolve/README.md) | — | [7311208](https://github.com/fincore-lang/fsolve/tree/731120807cacca2c8dfcfb308269a2dd516daf25) |
| [fverify](projects/fverify/README.md) | — | [76de102](https://github.com/fincore-lang/fverify/tree/76de10240dd602edafcdf57469e5e0bdcb273284) |
| [kafka](projects/kafka/README.md) | — | [cf7d976](https://github.com/fincore-lang/kafka/tree/cf7d976f13b2ab8fe8ff0c111e65c3b71fd0e9aa) |
| [pg](projects/pg/README.md) | — | [107e7f2](https://github.com/fincore-lang/pg/tree/107e7f2f73eeec0b92ea992c20eaefe665758e4c) |
| [pi](projects/pi/README.md) | — | [5b73873](https://github.com/fincore-lang/pi/tree/5b73873de91bd4c8825d050c3cfb6a0563aa7494) |
| [protobuf](projects/protobuf/README.md) | — | [aad2c8b](https://github.com/fincore-lang/protobuf/tree/aad2c8b05a02fd23764339fb06525b15393b917b) |
| [rp2040](projects/rp2040/README.md) | — | [082f461](https://github.com/fincore-lang/rp2040/tree/082f461db8be994ed3a0197feb744b2c698a1fa7) |
| [streams](projects/streams/README.md) | — | [b1040c4](https://github.com/fincore-lang/streams/tree/b1040c4c79c6b1fcd4c059c73c1f177cd87d616b) |
| [tcp-echo](projects/tcp-echo/README.md) | — | [df44a33](https://github.com/fincore-lang/tcp-echo/tree/df44a331ad1d7da18bc0c13169981516481d2782) |
| [tetris](projects/tetris/README.md) | — | [fc4af5c](https://github.com/fincore-lang/tetris/tree/fc4af5c36840007503b406d90519e6602aded771) |
| [vulkan](projects/vulkan/README.md) | — | [59f58f2](https://github.com/fincore-lang/vulkan/tree/59f58f2462219d2f03279defc4d28c0438578be8) |
| [window](projects/window/README.md) | — | [e2b8eff](https://github.com/fincore-lang/window/tree/e2b8eff836e411b343ea35c7460c94c2ac871476) |
| [zerogo](projects/zerogo/README.md) | [DESIGN.md](projects/zerogo/DESIGN.md) · [HANDOFF.md](projects/zerogo/HANDOFF.md) · [HANDOFF_NEXT_AGENT.md](projects/zerogo/HANDOFF_NEXT_AGENT.md) · [VISION.md](projects/zerogo/VISION.md) · [docs/EDITOR.md](projects/zerogo/docs/EDITOR.md) · [docs/ESP32.md](projects/zerogo/docs/ESP32.md) · [docs/FIBERS.md](projects/zerogo/docs/FIBERS.md) · [docs/IMPLEMENTATION.md](projects/zerogo/docs/IMPLEMENTATION.md) · [docs/PRD.md](projects/zerogo/docs/PRD.md) · [docs/compiler-review-2026-12-14.md](projects/zerogo/docs/compiler-review-2026-12-14.md) | [16f799f](https://github.com/fincore-lang/zerogo/tree/16f799fbe0cb00cbada38002704f7b0e47c49db7) |

## Как следим промените

1. **Едно място за всеки статус.** Езиковото правило принадлежи на езика, възможността на бекенда се отчита в раздела на бекенда, изпълнението на задача се следи само в нейния план. При застъпване посочете идентификатора на задачата и връзка. Не копирайте списъка с отметки.
2. **Разделяйте намерение, решение и резултат.** Визията предлага. Прието решение посочва обхвата и какво заменя. Резултатът изисква ревизия, цел, режим и проверка. Дата на редакция или бележка за предаване на работа сама по себе си няма предимство.
3. **За общо решение** добавете документ в decisions/ с постоянен номер, статус, засегнати проекти, алтернативи, избран вариант, последици, критерий и връзки към разделите на проектите. Свържете го тук. При замяна оставете двупосочни връзки. Към първия преглед няма приети решения в този регистър.
4. **При противоречие** запишете в reviews/ двете твърдения с фиксирани ревизии, разликата в обхвата, риска и проверката, която ще разреши въпроса. Нов преглед сочи стария. Корекцията влиза в документа, който притежава съответното правило.
5. **При преместване в този каталог** обновете индекса и оставете препратка на стария адрес. При издание сверете засегнатите връзки и версията на доказателствата. При промяна само в кода не се изисква отделна промяна на този индекс.
