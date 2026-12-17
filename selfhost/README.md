# Продължаване на самохостването от main · 17.12.2026

[Цел и критерий за край](../NOW.md) · [Модел на зависимостите](model/REPORT.txt) · [Работни единици по функции](model/unit_members_G_verify_depth.tsv) · [Ред](model/schedule_G_verify_depth_3.tsv)

Работата е спряна по желание на автора. Няма автоматично продължаване. Целта остава компилатор на High-MIR, който възпроизвежда собствения си изпълним файл за Linux x64. Още няма K1. Текущият инструмент за четене, форматиране и изпълнение на .hmir е zerogo, изграден с finc.

## На нова машина

Под Linux x64 с Git, Make, Python 3 и инструментите за bootstrap на finc започнете в празна директория. Седемте хранилища са едно до друго. Използвайте пълни копия, за да останат достъпни и основите на пачовете.

```bash
set -e
for repo in ecosystem fincore fmir fsolve fverify fcodegen zerogo; do
    git clone --recurse-submodules "https://github.com/fincore-lang/$repo.git"
done
export FINCORE_WORKSPACE="$PWD"
export FINCROOT="$PWD/fincore" FINCORE_ROOT="$PWD/fincore"
export FINC="$PWD/fincore/bin/finc"
export PATH="$PWD/fincore/bin:$PATH"
make -C fincore finc
for lib in fmir fsolve fverify fcodegen; do
    echo "override github.com/fincore-lang/$lib $PWD/$lib"
done > finc.local
make -C zerogo build
python3 ecosystem/selfhost/check.py
```

Създайте finc.local след bootstrap. Без този файл зависимостите са по издадените версии. Командата за проверка събира отделните текстове по ред на зависимостите във временна директория и сверява броя изпълнени тестове с броя декларации. При различни резултати вижте и фиксираните ревизии по-долу.

## Локална проверка на 17.12.2026

Със събраните копия и локални зависимости на Linux x64 минаха 398 теста на петте проекта с код и 112 проверки на `zerogo/scripts/check_high.py`. За повторение изпълнете `make -k test` във всяко от fmir, fverify, fcodegen, fsolve и zerogo, после `python3 scripts/check_high.py` в zerogo с инсталиран Go за еталонните програми.

Отделно [check.py](check.py) изпълни 90 теста на самия пренос. Получихме blake3 31/31, softfloat 24/24, cnf + rup + cdcl 19/19, ir 7/7 и frame 9/9. Тук frame използва действителния ir. В ir е включен и преди блокираният тест с два низа по 100 байта. Резултатите имат предимство пред старите бележки. Не са проверени като цяло eval, highmir, opt, x64, profile и sat.

## Какво е запазено

| Хранилище | Ревизия | Какво се намира в main |
|---|---|---|
| fincore | c3e06f7 | Компилатор за bootstrap |
| [fmir](https://github.com/fincore-lang/fmir/tree/437834e/hm) | 437834e | blake3, softfloat, ir, eval и първите две части на highmir |
| [fsolve](https://github.com/fincore-lang/fsolve/tree/a520167/hm) | a520167 | cnf, rup, cdcl и незавършен sat |
| [fcodegen](https://github.com/fincore-lang/fcodegen/tree/f36ebfb/hm) | f36ebfb | frame, opt, типове на profile и част от x64 |
| [fverify](https://github.com/fincore-lang/fverify/commit/74be226) | f04b71e | Поправка за дължината на константен текст и зависимости |
| [zerogo](https://github.com/fincore-lang/zerogo/tree/4c7dfd4/testdata/hmir) | 4c7dfd4 | Команди за High-MIR, тестове за файлове, текстове и срезове |

Файловете в hm са текущият пренос. Те още не влизат в основната компилация на .fc. При първо продължаване проверете следните места.

1. [Изглед на типове и изпълнение на тестове](notes/maintenance.txt). Пазете името при достъп през поле или елемент, без името да влияе на хеша. Проверете дали trap, грешен подпис и празен набор тестове се отчитат коректно.
2. [ir](notes/ir/RESUME.txt) и [highmir#0](notes/highmir0/RESUME.txt). Покрийте таблиците и модула с тестове. После [highmir#1](notes/highmir1/RESUME.txt) и highverify. Примерите за дефекта над осем байта предхождат поправката във fverify. Повторете ги с новия инструмент.
3. [eval](notes/eval/RESUME.txt), [frame и opt](notes/opt-frame/RESUME.txt), [x64](notes/x64-0/RESUME.txt). Повторете подхода на frame с реални зависимости и за останалите пакети. Проверете отново PutStrZ. Отделно остават [решателят](notes/cnf/RESUME.txt) и [договорите на softfloat](notes/hash-float/RESUME.txt).

В notes са запазени технически бележки, минимални примери и помощни скриптове като текст. Старите имена на копия, локални комити и пътища в тях са исторически. Използвайте таблицата за действителния код. Прегледайте скриптовете преди адаптиране. За нов модел изпълнете в model командите `python3 extract.py` и `python3 model.py`. Стойностите за време са оценки.

## Отложено триене

Петте набора в cleanup пазят отделния експеримент за премахване на стари компоненти. В fcodegen остават два неуспешни теста, описани в [бележките](notes/maintenance.txt). Не прилагайте експеримента към работещата версия. За да възстановите точно едно от петте състояния, в отделно чисто пълно копие на съответния проект с историята от main изпълнете следното. Дайте абсолютен FINCORE_WORKSPACE към общата директория.

```bash
set -e
repo=fcodegen
p="$FINCORE_WORKSPACE/ecosystem/selfhost/cleanup/$repo"
test -z "$(git status --porcelain)"
git switch -c "rk/$repo-cleanup-main" "$(cat "$p/base")"
git apply --index "$p/changes.patch"
git --literal-pathspecs rm --pathspec-from-file="$p/removed.txt"
test "$(git write-tree)" = "$(cat "$p/tree")"
```

Същият процес важи за fmir, fsolve, fverify и zerogo. За общия експеримент насочете локалните зависимости към петте възстановени копия. Пачовете са преди поправката за текстовете и преди преноса в hm. Пренесете само проверените промени върху новия main.
