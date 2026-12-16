[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/zerogo) · [Архив на предишното описание](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/zerogo/README.md)

# ZeroGo

Целта е запазване на наблюдаемото поведение на съществуващи Go програми. За всяка комбинация от пакет, цел и режим проверяваме отделно приемането на входа, генерирания код и резултата при изпълнение.

## Първи пример

От корена на zerogo на Linux x86-64 с наличен компилатор изпълнете

```sh
bin/zerogo version
bin/zerogo lint examples/hello.go
bin/zerogo build --no-heap -o bin/hello-doc examples/hello.go
bin/hello-doc
```

[Провереният резултат](../../STATUS.md) е за hello. При по-сложен пакет започнете с обикновена компилация и сравнение с Go. После използвайте `zerogo audit --json <pkg>` за произхода на заделянията. Запишете дали проверката обхваща само локалния код или зависимостите. [Смисълът на --no-heap](../../architecture/guarantees.md) допуска отделно отчитане на граница на паметта и заявки към ОС.

## Задачи и измервания

- [Общ план](../../ROADMAP.md) · [Изисквания](docs/PRD.md) · [Реализация](docs/IMPLEMENTATION.md)
- [Фибри](docs/FIBERS.md) · [ESP32](docs/ESP32.md) · [Сесии в редактора](docs/EDITOR.md)
- [Известни дефекти на досегашния път](docs/OLD_PATH_DEFECTS.md)
- [Измервания от 14 декември](docs/compiler-review-2026-12-14.md) · [Контрапримери и първоначална визия](VISION.md) · [Ранен дизайн](DESIGN.md)

Самото разпознаване на параметър за цел не удостоверява покритието на библиотеките, конкурентността и системните операции. Изисквайте конкретен пример за съответния бекенд.
