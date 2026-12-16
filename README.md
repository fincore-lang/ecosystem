# FinCore · документация на екосистемата

Тук се редактира документацията на 20 проекта. В хранилищата с код остава връзка към съответния раздел. Командите в ръководствата се изпълняват от корена на проекта с код.

| Искам да разбера | Започвам от |
|---|---|
| Какви програми и гаранции целим | [Обща визия](VISION.md) |
| Как се движат данните от фронтенда до машинния код | [Архитектура](ARCHITECTURE.md) · [Обхват на гаранциите](architecture/guarantees.md) · [От High-MIR до файла](architecture/translation.md) |
| Какво е проверено с конкретни команди | [Състояние и ограничения](STATUS.md) |
| На какво пишем компилаторите и как се бутстрапваме върху High-fMIR | [High-fMIR, ZeroGo и bootstrap](IMPLEMENTATION.md#languages) |
| Как изграждаме общата инфраструктура | [Архитектурни етапи A0–A9](IMPLEMENTATION.md) |
| Какво следва и от какво зависи | [Пътна карта](ROADMAP.md) · [PRD](projects/zerogo/docs/PRD.md) · [Работно ръководство](projects/zerogo/docs/IMPLEMENTATION.md) |
| Защо спряхме новия синтаксис на FinCore (архив S0) | [Архив S0](specifications/fincore/DESIGN.md) · [Десет примера](specifications/fincore/EXAMPLES.md) |
| Къде е описано езиковото поведение | [Спецификации и тестови корпуси](specifications/README.md) |
| Какво предлагаме за High-MIR | [Проект на езика](projects/fmir/VISION.md) · [Сравнение с реализацията](projects/fmir/ECOSYSTEM.md) |
| Кои алтернативи остават отворени | [Предложения](proposals/README.md) · [56 идеи за FinCore](proposals/FINCORE.md) |
| Какво е пишело преди консолидацията | [Каталог на оригиналите](archive/README.md) · [Преглед на разминаванията](reviews/2026-12-16.md) |

## Проекти

- **Езици и инструменти** · [FinCore](projects/fincore/README.md) · [ZeroGo](projects/zerogo/README.md) · [edit](projects/edit/README.md) · [pi](projects/pi/README.md)
- **Обща инфраструктура** · [fMIR](projects/fmir/README.md) · [fVerify](projects/fverify/README.md) · [fSolve](projects/fsolve/README.md) · [fCodegen](projects/fcodegen/README.md)
- **Платки и фърмуер** · [AVR](projects/avr/README.md) · [RP2040](projects/rp2040/README.md) · [flash](projects/flash/README.md)
- **Данни и мрежи** · [streams](projects/streams/README.md) · [Kafka](projects/kafka/README.md) · [PostgreSQL](projects/pg/README.md) · [Protobuf](projects/protobuf/README.md) · [TCP echo](projects/tcp-echo/README.md)
- **Графика и звук** · [Vulkan](projects/vulkan/README.md) · [window](projects/window/README.md) · [audio](projects/audio/README.md) · [Tetris](projects/tetris/README.md)

## Правила за поддръжка

1. Една задача има един номер и един подробен план. За M0–M9 това е PRD, за фибрите — [FIBERS §4](projects/zerogo/docs/FIBERS.md#step-13). [ESP32](projects/zerogo/docs/ESP32.md) и [EDITOR](projects/zerogo/docs/EDITOR.md) пазят собствените си отложени планове.
2. При промяна на гаранция запишете обхвата, предпоставките и отрицателен пример. При промяна на реализация добавете наблюдение с ревизия, цел и команда. Предложение или старо измерване не е резултат за нова версия.
3. При замяна оставете стария адрес четим, обозначете периода и свържете наследника. За общи решения запишете алтернативите и основанието за избора. Съхранявайте отхвърлените идеи с контекста им.
4. Преди публикуване изпълнете `python3 scripts/check_docs.py`. При налични клонинги добавете `--workspace /път/до/проектите` за сверка на версиите, зависимостите и README препратките. [Какво проверяваме](scripts/check_docs.py).
