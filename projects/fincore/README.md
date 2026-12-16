[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/fincore) · [Архив на предишното описание](https://github.com/fincore-lang/ecosystem/blob/81364c540223e0943305956cc5df97d940b2711f/projects/fincore/README.md)

# FinCore и самокомпилиращият се finc

Езикът съчетава типове суми, явни права за външни операции, ограничени области и проверка на завършването за total функции. За текущата версия и обхвата на тестовете вижте [отчета](../../STATUS.md). [Езиковият справочник](../../specifications/README.md) отделя ранните правила от наблюдаваното поведение.

<a id="models"></a>

## Роля в новата архитектура (замразен bootstrap)

**Текущият `.fc` / `finc` е замразен като bootstrap компилатор** за съществуващите хранилища, докато компилаторните компоненти (`fVerify`, `fSolve`, `ZeroGo`, `fCodegen`) се бутстрапнат директно върху [High-MIR](../fmir/VISION.md).

**Не проектираме нов човешки синтаксис за FinCore.** Експериментът [S0](../../specifications/fincore/DESIGN.md) е спрян и архивиран. Вместо отделен високоуровнев текстов език, трите изчислителни модела от [общата визия](../../VISION.md#models) — функции/операции, Datalog релации за компилаторни заявки и DSP потоци — заедно с уточнените типове `{v: T | P}` и ресурсните бюджети живеят директно като възли в **High-MIR графа** (с SQLite хранилище и 1:1 каноничен текстов изглед).

[Планът A8](../../IMPLEMENTATION.md#a8) описва самобутстрапа върху High-MIR, като запазва работещия `.fc` bootstrap за сверка до възпроизводима самокомпилация.

## Първа проверка

От корена на fincore с наличен компилатор изпълнете

```sh
bin/finc version
bin/finc check examples/calc.fc
```

[Калкулаторът](https://github.com/fincore-lang/fincore/blob/59c2f40e801d34a51a8a752094d49c77cafebe33/examples/calc.fc) използва масив от възли, индекси, ограничена дълбочина и проверявана аритметика. Сравнете успешно пресмятане, невалиден вход и препълване. Проверката на изходния код сама по себе си не изпълнява тези сценарии.

## Сглобяване и съвместимост

[Makefile](https://github.com/fincore-lang/fincore/blob/59c2f40e801d34a51a8a752094d49c77cafebe33/Makefile) разграничава make build за finc0, make finc1 за компилация от seed и make bootstrap за сравнение на следващите поколения. [Историята на finc0](bootstrap/README.md) дава контекст за старите тестове.

- [Ръководство v0.49](docs/guide.md) · [Избрани библиотеки](docs/stdlib.md) · [Пример за аудио](examples/headphone_anc/README.md)
- [Тестови конвенции](testdata/README.md) · [Ранни семантични решения](docs/semantics_decisions.md) · [История на изданията](CHANGELOG.md)
- [Езикови принципи](VISION.md) · [Предложения за v2](DESIGN_V2.md) · [Диференциране, алгебра и comptime](docs/DIFFERENTIABLE_AND_COMPTIME_VISION.md) · [Идеи A–M](../../proposals/FINCORE.md)
