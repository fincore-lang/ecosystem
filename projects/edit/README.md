[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/edit)

# fincore-edit

A modern, zero-GC, zero-libc terminal text editor written in 100% pure [FinCore](https://github.com/fincore-lang/fincore) — inspired by `antirez/kilo`, redesigned with a persistent SumTree piece-table, 2-layer disk paging (`std/paged` + `std/wal`), and built-in `finc lsp` IDE integration.

- **Single static ELF64 binary** — zero libc, zero ncurses, zero `termios.h`, zero `mmap`, zero heap allocations, zero package globals
- **First-class FinCore IDE support:** built-in zero-libc `finc lsp` JSON-RPC client (live diagnostics with gutter `E`/`W` markers & underlines, floating TrueColor hover popup, cross-file/package Go-to-Definition, jump-back stack, references, document symbols) + rich FinCore syntax highlighting (including `capability`, `Guarded`, `Globals`, `Pure`, `Signal`, `FiberPark`/`Wake`)
- **Multi-GB editing in O(1) static RAM:** persistent SumTree piece-table backed by 2-layer `std/paged` + `std/wal` demand paging, 100% compiler-synthesized `[auto]byte` I/O buffers, and runtime CPUID `Mem.L2CacheBytes()` LRU page-cache tuning on a pure static stack
- **Provably total pure core:** `buffer`, `core`, `syntax`, `input`, and `render` are `pure` (Layer-2 Total — compile-time proven terminating, zero syscalls, zero `Unsafe`)

## Why it improves on `kilo`

| Capability | `antirez/kilo` (C) | `fincore-edit` (FinCore) |
|---|---|---|
| Buffer structure | `malloc`/`realloc` per line | Persistent SumTree piece-table + 2-layer `std/paged`/`std/wal` (multi-GB files in O(1) static stack RAM, 100% `[auto]byte` I/O buffers) |
| Undo / Redo | None | O(1) persistent SumTree snapshot Undo/Redo (`Ctrl+Z` / `Ctrl+Y`) with save-point tracking |
| Unicode / UTF-8 | Raw bytes (breaks Cyrillic/wide chars) | UTF-8 codepoint navigation, display width, and tab alignment |
| Syntax highlighting | C only | Multi-language TrueColor (`.fc` with keywords/capabilities/builtins/calls, C/C++, Go, Rust, Python, JSON, Markdown, Shell) with multi-line `/* ... */` |
| LSP / Diagnostics | None | Built-in zero-libc `finc lsp` client: live diagnostics, floating Hover (`Alt+K`), Go to Definition (`F12` / `Alt+G` / `Ctrl+]`), Jump Back (`Alt+Left` / `Ctrl+O`), Jump Diagnostics (`Alt+N`/`Alt+P`) |
| Command Palette & Themes | None | Fuzzy Command/File/Symbol Palette (`Ctrl+P`), live Omarchy `colors.toml` theme sync (dark & light) with Catppuccin Mocha fallback |
| Rendering | Multiple writes per frame | Single-write synchronized output (`\x1b[?2026h`..`\x1b[?2026l`), TrueColor, line-number gutter |
| Editing ergonomics | Basic arrows + find | Auto-indent, smart Home, bracket matching, `Shift`/`Ctrl` selection, `Ctrl+D` duplicate, `Alt+Up/Down` move line, `Ctrl+G` goto line, streaming large-file search |
| Clipboard & Paste | None | Internal zero-copy clipboard + **OSC 52** system clipboard sync + **Bracketed Paste** (`\x1b[200~`) |
| Mouse | None | SGR 1006 click, drag-to-select, wheel scroll |
| File save safety | Direct `O_TRUNC` overwrite | Crash-safe atomic save (`write`/stream temp + `fdatasync` + `rename`) |
| Terminal safety | Manual `atexit` | Lexical `defer tty.Restore(sys)` guarantees clean TTY restoration |

## Build & Run

```bash
finc build --deny-warnings --max-stack=4194304 -o edit .
./edit main.fc
./edit main.fc:42
```

## Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+P` | Fuzzy Command / File / Symbol Palette |
| `Ctrl+S` | Atomic save (`fdatasync` + `rename`, prompts filename if unnamed) |
| `Ctrl+Z` / `Ctrl+Y` | O(1) Undo / Redo (also `Ctrl+Shift+Z`) |
| `Ctrl+F` | Live incremental search (streams disk-backed large files in chunks) |
| `Ctrl+G` | Go to line |
| `Alt+K` | LSP Hover popup (FinCore type, effects & signature at cursor) |
| `F12` / `Alt+G` / `Ctrl+]` | LSP Go to Definition (jumps across files & packages, centers viewport) |
| `Alt+Left` / `Ctrl+O` | Jump back to previous file & cursor position |
| `Alt+N` / `Alt+P` | Jump to Next / Previous LSP diagnostic |
| `Ctrl+C` / `Ctrl+X` / `Ctrl+V` | Copy / Cut (selection or current line) / Paste (+ OSC 52 sync) |
| `Ctrl+A` | Select all |
| `Ctrl+D` / `Ctrl+K` | Duplicate line / Delete line |
| `Alt+Up` / `Alt+Down` | Move current line up / down |
| `Shift+Arrows` / `Ctrl+Arrows` | Extend selection / Jump by word |
| `Home` / `End` | Smart Home (indent ↔ col 0) / End (`Ctrl+Home`/`End` = file bounds) |
| `Tab` / `Shift+Tab` | Indent / Unindent |
| `Mouse` | Click cursor, drag select, wheel scroll |
| `Ctrl+Q` | Quit (warns once on unsaved changes) |

## Tests

```bash
finc test -v ./buffer ./syntax ./input ./render ./lsp .
```
