# Известни дефекти на досегашния път

Досегашният път на ZeroGo минава през `golower` и `ir.Module`. Тези дефекти остават непоправени, докато новият път през High-MIR го замести. Проверени са на 17.12.2026 с zerogo `1ac7ad6` и Go 1.27.5 за Linux x86-64.

## `exec.Command(...).Output()` връща празен текст

Запишете програмата във файл `out.go`:

```go
package main

import (
	"fmt"
	"os/exec"
)

func main() {
	c := exec.Command("echo", "hi")
	fmt.Println("start", c.Start())
	fmt.Println("wait", c.Wait())
	out, err := exec.Command("echo", "ho").Output()
	fmt.Printf("%q %v\n", out, err)
}
```

Изпълнете `bin/zerogo build -o out out.go && ./out` от корена на `zerogo`.

| | Изход на третия ред |
|---|---|
| Go | `"ho\n" <nil>` |
| ZeroGo | `"" invalid argument` |

`Start` и `Wait` работят. Детето се изпълнява и записва текста си в тръбата, но родителят затваря своя край, без да чете от него. Причината не е намерена.

Девет теста от `$GOROOT/test` зависят от това: `linkmain_run.go`, `linkx_run.go`, `nosplit.go` и във `fixedbugs` `issue14636.go`, `issue21317.go`, `issue22660.go`, `issue22662b.go`, `issue52127.go`, `issue9862_run.go`.

## Рамка над 2 GiB е отказ

Тестът `fixedbugs/bug361.go` съдържа `buf := [1<<30]byte{}`. Компилаторът прави две копия в рамката. Отместването на x86-64 стига до 2 GiB, затова отговорът е `zerogo: fMIR x64 codegen failed`.

Изпълнете `bin/zerogo build -o bug361 $(go env GOROOT)/test/fixedbugs/bug361.go`, за да видите отказа. Версия 2e28b7e приемаше програмата, но готовият файл падаше с код 139.
