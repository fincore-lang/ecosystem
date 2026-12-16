[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/pg)

# pg

Pure-[FinCore](https://github.com/fincore-lang/fincore) PostgreSQL v3.0 wire-protocol driver (zero `libpq`, zero `libc`, zero GC).

## Features
- **Authentication:** `SCRAM-SHA-256`, `MD5`, cleartext, and `trust`
- **Extended Query Protocol:** pipelined `Parse`/`Bind`/`Describe`/`Execute`/`Sync` with typed `std/sql` parameters
- **Scoped Lifetimes:** `pg.Open` and `db.WithTx` (automatic `COMMIT` on `nil`, `ROLLBACK` on error, `Terminate` on close)
- **Zero-Copy Streaming:** `db.Query` with early-stop draining + `db.QueryRow` into stack `sql.RowBuf`
- **Structured Diagnostics:** SQLSTATE error inspection via `db.LastError()`

## Install

```bash
finc get github.com/fincore-lang/pg@v0.1.0
```

## Usage

```go
import (
	"github.com/fincore-lang/pg"
	"std/sql"
)
```

## Test

Runs a full in-process PostgreSQL v3.0 mock server verifying SCRAM-SHA-256, MD5, transactions, streaming queries, early stop, and SQLSTATE error responses:

```bash
finc test -v .
```
