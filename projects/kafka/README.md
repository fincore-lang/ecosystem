[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/kafka)

# github.com/fincore-lang/kafka

Pure-FinCore, zero-GC, zero-libc Apache Kafka / Redpanda binary TCP wire protocol client (`ApiVersions v0`, `Metadata v0`, `Produce v3`, `Fetch v4`, KIP-98 `RecordBatch v2` with Castagnoli CRC-32C) with **compile-time typed JSON and Protobuf v2/v3 record codecs**.

- **Zero heap allocations & zero `unsafe`** — pure codecs are Layer-2 provably total; TCP client isolates effects to `with Net, Div`.
- **Zero-codegen Protobuf v2 (with extensions) & v3** — composes directly with [`github.com/fincore-lang/protobuf`](https://github.com/fincore-lang/protobuf) via `embed("*.proto")` + `El(pb.Message(...))`.
- **Comptime struct JSON** — composes directly with `std/json` (`MarshalStruct` / `UnmarshalStruct`).

## Usage

```go
package main

import (
    "github.com/fincore-lang/kafka"
    pb "github.com/fincore-lang/protobuf"
)

const tradeProto = embed("trade_v2.proto")

type TradeEvent = El(pb.Message(tradeProto, "TradeEvent"))

func send(c *kafka.Client, conn *Conn, ev const *TradeEvent) error with Div {
    _, err := kafka.ProduceProto[TradeEvent](c, conn, "trades", 0, const []byte("ETHUSD"), ev)
    return err
}
```

## Testing

```bash
make test
```
