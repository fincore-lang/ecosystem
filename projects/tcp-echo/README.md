[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/tcp-echo)

# tcp-echo

**40-line** zero-GC, zero-`libc`, zero-`Context` M:N cooperative **pure-FinCore** TCP echo server with zerolog-style ANSI structured logging (`std/log`).

## The Entire Server (`main.fc` — 40 lines)

```go
package main

import (
	"std/fiber"
	"std/log"
	"std/net"
	"std/signals"
)

func handleConn(conn net.Conn, lg log.Logger) error with Guarded {
	var peer [32]byte
	lg.InfoStr("conn accepted", "remote", conn.PeerAddr(peer[:]))
	var total u64 = 0
	for {
		data := conn.Read()?
		if len(data) == 0 {
			lg.InfoKV("conn closed", "bytes", total)
			return nil
		}
		conn.WriteAll(data)?
		total += u64(len(data))
	}
}

func main(n net.Net, sig signals.Signals, rt fiber.Runtime, io Stdio, clock Clock) error with Guarded {
	lg := log.New(io, clock, log.LevelInfo)
	ln := n.ListenTCP("0.0.0.0:8080")?
	lg.InfoKV("tcp-echo listening", "port", u64(ln.Port()))
	conns := rt.NewScope(4, 10000)
	sig.CancelOn(&conns, signals.SIGINT, signals.SIGTERM)
	for {
		conn, err := ln.Accept()
		if err != nil {
			break
		}
		conns.Go(func() { _ = handleConn(conn, lg) })
	}
	lg.Info("tcp-echo shutting down")
	return nil
}
```

## Highlights

- **Pure-FinCore Effect-Based M:N Fibers (`std/fiber`):** Zero fiber scheduler assembly — the `epoll(7)` event loop, ready ring, backpressure, and 10,000-fiber `mmap` slab are written in FinCore over one-shot continuations (`effect.s`).
- **AutoDrop Structured Concurrency — Zero `scope` keyword, zero `defer Close()`:** `fiber.Scope`, `net.Listener`, and `net.Conn` are opaque `linear` types with deterministic LIFO `Drop()`.
- **Slice-Returning `conn.Read()?` with Zero `<'a>` Lifetimes:** `conn.Read()` returns `(const []byte, error)` from `Conn`'s internal 4 KiB read page; a subsequent `conn.Read()` statically invalidates previous slices (`E3003`), while `const *Conn.WriteAll(data)` has zero aliasing conflict.
- **SML-Style `.fci` Package Signatures (`:>`) & Zero-Cost Capability Injection:** `std/fiber/fiber.fci`, `std/net/net.fci`, and `std/signals/signals.fci` seal internal representations opaquely (`E2005`), and `net.Net` / `signals.Signals` inject into `main(...)` with 0 runtime bytes.
- **37 KB standalone static binary** (`zero libc`, `zero GC`, `zero Context`).

## Quick Start

```bash
# Type-check & run tests (unit + 16 concurrent client fibers over loopback)
make test

# Build standalone 37 KB static binary
make build

# Run on 0.0.0.0:8080
./tcp-echo
```
