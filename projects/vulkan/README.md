[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/vulkan)

# vulkan

Pure-FinCore Vulkan 1.0/1.3 C FFI bindings (`libvulkan.so.1`, zero GC).

## Installation

```bash
finc get github.com/fincore-lang/vulkan@v0.5.0
```

`finc.mod` automatically inherits `link vulkan` from this module — consumers do not need to declare `link vulkan` themselves.

## Usage

```go
import vk "github.com/fincore-lang/vulkan"
```

Window/surface creation is intentionally decoupled (pair with [`github.com/fincore-lang/window`](https://github.com/fincore-lang/window) or any Wayland/X11/GLFW toolkit).
