[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/pi)

# finc-pi

A minimalist, **compile-time capability-isolated**, **durable** terminal coding agent inspired by [`pi.dev`](https://pi.dev/) — built 100% in **FinCore** with **zero `libc`, zero OpenSSL, zero Node.js, and zero GC**.

## Why `finc-pi` is Structurally Different from TypeScript/Python Agents

| Package | Compile-Time Ceiling (`E5004`) | What the Compiler Proves |
| :--- | :--- | :--- |
| `protocol/` | `package protocol pure` | Zero I/O, zero `Div`, zero `Unsafe` — pure JSON/SSE wire encoding & parsing |
| `extensions/` | `package extensions pure` | Extensions **cannot** read files, spawn shells, read API keys, or touch the network |
| `session/` | `package session with FS` | Tree-structured durable WAL (`std/durable`) — crash recovery & `/fork <seq>` time-travel |
| `tools/` | `package tools with FS, Exec, Div` | Pi's 4 primitives (`read`, `write`, `edit`, `bash` with empty env) — **no `Net`, no `Env`** |
| `llm/` | `package llm with Net, Syscall, Div, Unsafe` | Pure-FinCore RFC 8446 TLS 1.3 + UDP DNS + SSE streaming (Anthropic, OpenAI, Ollama) — **no `FS`, no `Exec`** |
| `tui/` | `package tui with Stdio, Div` | Minimalist ANSI TUI — **no `FS`, no `Net`, no `Exec`, no `Env`** |

## Build, Inspect & Run

```sh
# Build standalone static native binary (zero external toolchain)
finc build -o bin/finc-pi .

# Run offline self-test & unit tests
./bin/finc-pi --test
finc test ./protocol
finc test ./extensions

# Verify compile-time totality & static RAM certificate
finc check --json .
finc mem .

# Inspect package capability isolation live in FinCore Living Studio
finc studio --port=7700 .

# Interactive session (auto-detects ANTHROPIC_API_KEY / OPENAI_API_KEY, or local Ollama)
./bin/finc-pi
./bin/finc-pi --provider=ollama --model=qwen2.5-coder:7b
./bin/finc-pi --provider=anthropic --wal=work.wal --fork=2
./bin/finc-pi --print="Explain main.fc in 3 bullets"
```
