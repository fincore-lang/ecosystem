[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/protobuf)

# protobuf

Zero-`protoc`, zero-codegen, zero-GC Protocol Buffers **v2 (including proto2 extensions)** and **v3** for [FinCore](https://github.com/fincore-lang/fincore).

Types and extension descriptors are synthesized directly from `.proto` files at **compile time** via `embed("...")` + `El(pb.Message(...))` — no C++ `protoc`, no generated `.pb.fc` files, no runtime reflection, and 100% Layer-2 Total (`!Div`) wire parsing.

## Install

```bash
finc get github.com/fincore-lang/protobuf@v0.1.0
```

## Usage (Zero Codegen!)

```go
import pb "github.com/fincore-lang/protobuf"

const orderProto = embed("order_v2.proto")

// Synthesized at compile time straight from order_v2.proto:
type Order = El(pb.Message(orderProto, "Order"))
const ExtTraceID = pb.Extension(orderProto, "Order", "trace_id")

func roundTrip() error {
	var o Order
	o.id = 1001
	pb.SetExtBytes[Order](&o, ExtTraceID, const []byte("tr-9f8e7d"))?

	var buf [512]byte
	n := pb.Encode[Order](&o, buf[:])?

	var dec Order
	pb.Decode[Order](buf[:n], &dec)?
	return nil
}
```

## Test

```bash
finc test -v .
```
