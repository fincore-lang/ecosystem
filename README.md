# FinCore · карта на документацията

Тук се намират общите решения и връзките между проектите на [fincore-lang](https://github.com/fincore-lang). Спецификациите, тестовете и работните планове остават при кода, който описват. Индексът сочи текущите документи. [Прегледът от 16 декември 2026 г.](reviews/2026-12-16.md) сравнява конкретни ревизии и предлага как да съгласуваме плановете.

## Откъде да започна

| Въпрос | Основен документ | Обхват |
|---|---|---|
| Какво изграждаме заедно? | [PRD](https://github.com/fincore-lang/zerogo/blob/main/docs/PRD.md) и [работни пакети](https://github.com/fincore-lang/zerogo/blob/main/docs/IMPLEMENTATION.md) | Общ план M0–M9 за ZeroGo, finc и инфраструктурата |
| Какво следва за фибрите? | [FIBERS](https://github.com/fincore-lang/zerogo/blob/main/docs/FIBERS.md) | Текущата стъпка и критериите за всеки бекенд са в §4 |
| Какво е нужно за платките? | [ESP32](https://github.com/fincore-lang/zerogo/blob/main/docs/ESP32.md) | Хардуерни цели, модел на данните, профили |
| Как ще работи редакторът? | [EDITOR](https://github.com/fincore-lang/zerogo/blob/main/docs/EDITOR.md) и [edit](https://github.com/fincore-lang/edit) | План за сесии и днешен редактор |
| Какви са целите на ZeroGo? | [Визия](https://github.com/fincore-lang/zerogo/blob/main/VISION.md), [първоначален дизайн](https://github.com/fincore-lang/zerogo/blob/main/DESIGN.md), [измервания](https://github.com/fincore-lang/zerogo/blob/main/docs/compiler-review-2026-12-14.md) | Продуктови цели и датирани наблюдения |
| Какво означава конструкция във FinCore? | [Решения за семантиката](https://github.com/fincore-lang/fincore/blob/main/docs/semantics_decisions.md), [тестов корпус](https://github.com/fincore-lang/fincore/blob/main/testdata/README.md), [промени по версии](https://github.com/fincore-lang/fincore/blob/main/CHANGELOG.md) | Проверете версията. Има [липсваща спецификация](reviews/2026-12-16.md#spec-01). |
| Как се използва finc? | [Ръководство](https://github.com/fincore-lang/fincore/blob/main/docs/guide.md), [runtime](https://github.com/fincore-lang/fincore/blob/main/docs/runtime_api.md), [стандартна библиотека](https://github.com/fincore-lang/fincore/blob/main/docs/stdlib.md) | Справки за посочените в тях версии |
| Как се развива езикът? | [Визия на FinCore](https://github.com/fincore-lang/fincore/blob/main/VISION.md), [дизайн v2](https://github.com/fincore-lang/fincore/blob/main/DESIGN_V2.md), [comptime и диференциране](https://github.com/fincore-lang/fincore/blob/main/docs/DIFFERENTIABLE_AND_COMPTIME_VISION.md) | Предложения и мотивация |
| Как е разделена инфраструктурата? | [План на четирите проекта](https://github.com/fincore-lang/fmir/blob/main/PLAN.md) · [fMIR](https://github.com/fincore-lang/fmir) · [fVerify](https://github.com/fincore-lang/fverify) · [fSolve](https://github.com/fincore-lang/fsolve) · [fCodegen](https://github.com/fincore-lang/fcodegen) | Архитектурен контекст. Сверете твърденията за реализация с конкретната ревизия. |

## Останалите проекти

- Платки и инструменти · [avr](https://github.com/fincore-lang/avr), [rp2040](https://github.com/fincore-lang/rp2040), [pi](https://github.com/fincore-lang/pi), [flash](https://github.com/fincore-lang/flash)
- Данни и мрежи · [streams](https://github.com/fincore-lang/streams), [kafka](https://github.com/fincore-lang/kafka), [pg](https://github.com/fincore-lang/pg), [protobuf](https://github.com/fincore-lang/protobuf), [tcp-echo](https://github.com/fincore-lang/tcp-echo)
- Графика, звук и приложения · [vulkan](https://github.com/fincore-lang/vulkan), [window](https://github.com/fincore-lang/window), [audio](https://github.com/fincore-lang/audio), [tetris](https://github.com/fincore-lang/tetris)

## Как следим промените

1. **Едно място за всеки статус.** Езиковото правило принадлежи на езика, възможността на бекенда се отчита при бекенда, изпълнението на задача се следи само в нейния план. При застъпване посочете идентификатора на задачата и връзка. Не копирайте списъка с отметки.
2. **Разделяйте намерение, решение и резултат.** Визията предлага. Прието решение посочва обхвата и какво заменя. Резултатът изисква ревизия, цел, режим и проверка. Дата на редакция или бележка за предаване на работа сама по себе си няма предимство.
3. **За общо решение** добавете документ в decisions/ с постоянен номер, статус, засегнати проекти, алтернативи, избран вариант, последици, критерий и връзки към местните документи. Свържете го тук. При замяна оставете двупосочни връзки. Към първия преглед няма приети решения в този регистър.
4. **При противоречие** запишете в reviews/ двете твърдения с фиксирани ревизии, разликата в обхвата, риска и проверката, която ще разреши въпроса. Нов преглед сочи стария. Корекцията влиза в документа, който притежава съответното правило.
5. **При преместване** обновете индекса и оставете препратка на стария адрес. При издание сверете засегнатите връзки и версията на доказателствата. При промяна само в кода не се изисква отделна промяна на този индекс.
