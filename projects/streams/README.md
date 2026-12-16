[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/streams)

# finc-streams

A **zero-GC, compile-time-verified Incremental Streaming Datalog (DBSP)** engine with **power-loss-safe `O_APPEND` + `fdatasync(2)` WAL** crash recovery, **native Kafka/Redpanda binary wire protocol (Produce v3 / Fetch v4 / RecordBatch v2 + CRC32C)**, **Go-style CSP `select` multi-fiber actor concurrency**, **Lustre synchronous spike detection (`std/flow` + `|>`)**, and an **embedded live Web Dashboard** — written 100% in **FinCore v0.13**.

Think **Feldera / Materialize / Kafka Streams** compiled into a **192 KB standalone static binary** (`FROM scratch` container!) with an **852 KB exact worst-case RAM certificate (`finc mem`, including M:N fiber stacks)**.

## Quickstart with Docker Compose (Redpanda + Console + Live Dashboard)

```sh
# 1. Start Redpanda, topic initializer, Redpanda Console, and finc-streams:
docker compose up -d --build

# 2. Open the embedded Live DBSP Dashboard:
#    http://localhost:8080
#
# 3. Inspect raw Kafka topics (`transfers` & `fraud-alerts`) in Redpanda Console:
#    http://localhost:8081
#
# 4. Or tail the live Δalert output stream directly from Redpanda:
docker compose exec redpanda rpk topic consume fraud-alerts --brokers 172.28.0.10:9092 -o start

# 5. Test WAL crash recovery:
docker compose restart finc-streams
```

Every button/form in the dashboard sends events through the full live pipeline:
`Browser → HTTP POST /events → Kafka Produce v3 → Redpanda (transfers) → Kafka Fetch v4 → O_APPEND+fdatasync WAL → Pure DBSP Datalog → Kafka Produce v3 → Redpanda (fraud-alerts) → Live SVG Graph & Δalert Feed`.

You can also publish JSON events directly into the `transfers` topic from `rpk` or Redpanda Console and watch the DBSP graph & `fraud-alerts` update automatically!

## Declarative Streaming Datalog Rules (`topology/fraud.fc` — `package topology pure`)

```prolog
transfer(From, To)  <- SlidingWindow(window = 5m)   % emits +1 on arrival, -1 on expiration!
tainted(X)          :- sanctioned(X)
tainted(Y)          :- tainted(X), transfer(X, Y)   % live incremental recursive graph!
alert(Acc)          :- tainted(Acc), !whitelisted(Acc)
volume(Acc)         =  incremental Z-Set sum of incoming transfer amounts
```

## Compile-Time Capability Isolation (`E5004`)

| Package | Ceiling | Compiler Guarantee |
| :--- | :--- | :--- |
| `topology/` | `package topology pure` | 100% Layer-2 Total, zero I/O, zero `Net`, zero `FS`, zero `Div`, zero `Unsafe` |
| `wal/` | `package wal with FS, Syscall, Unsafe` | Power-loss-safe `O_APPEND` + `fdatasync(2)` WAL + torn-write recovery (zero `Net`, zero `Div`) |
| `kafka/` | `package kafka with Net, Div` | Zero-libc Kafka / Redpanda wire protocol (`ApiVersions`, `Metadata`, `Produce v3`, `Fetch v4`, KIP-98 `RecordBatch v2`, Castagnoli `CRC32C`) |
| `server/` | `package server with Net, Stdio, Syscall, Div, Unsafe` | Embedded Web Dashboard (`GET /`), HTTP/JSON API (`POST /events`, `GET /views`), and live Kafka/Redpanda DBSP bridge |

## Build, Test & Benchmark

```sh
make build        # compiles 184 KB static binary bin/finc-streams
make test         # WAL crash-recovery self-test + topology & kafka wire unit tests
make bench        # 50,000 incremental DBSP events throughput benchmark
make mem          # exact static RAM & WCSE certificate (636 KB worst-case RAM)

# Mode 1 — Standalone HTTP + Embedded Live UI (no Docker/Kafka needed!):
./bin/finc-streams --serve=127.0.0.1:8080 --wal=/tmp/streams.wal

# Mode 2 — HTTP + Live UI bridged to Kafka / Redpanda:
./bin/finc-streams --serve=0.0.0.0:8080 --kafka=172.28.0.10:9092 --in-topic=transfers --out-topic=fraud-alerts --wal=/data/streams.wal

# Mode 3 — Headless Kafka / Redpanda worker:
./bin/finc-streams --headless --kafka=172.28.0.10:9092 --in-topic=transfers --out-topic=fraud-alerts --wal=/data/streams.wal
```
