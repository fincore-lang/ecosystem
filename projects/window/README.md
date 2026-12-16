[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/window)

# window

Zero-SDL3, zero-GC cross-platform native window, keyboard, gamepad, and Vulkan surface library for [FinCore](https://github.com/fincore-lang/fincore).

## Backends

| Platform | Window & Input | Vulkan Surface | Gamepad | External Deps |
|----------|---------------|----------------|---------|---------------|
| **Linux (Wayland)** | Native `libwayland-client` + `xdg-shell` (auto-selected via `WAYLAND_DISPLAY`) | `VK_KHR_wayland_surface` | Direct `/dev/input/js0` (hot-plug) | **ZERO SDL3** |
| **Linux (X11)** | Native `libxcb` (auto-fallback, or force with `FINC_X11=1`) | `VK_KHR_xcb_surface` | Direct `/dev/input/js0` (hot-plug) | **ZERO SDL3** |
| **Windows** | Native Win32 (`user32.dll` + `kernel32.dll`) | `VK_KHR_win32_surface` | Native XInput (`xinput1_4.dll`, hot-plug) | **ZERO SDL3.dll** |

## Install

```bash
finc get github.com/fincore-lang/window@v0.4.0
```

## Quick Example

```finc
package main

import "github.com/fincore-lang/window"

func main() error with Div {
	var win window.Window
	if !win.Open("Hello FinCore", 800, 600) {
		return ErrIO
	}
	// Create Vulkan surface with:
	//   extPtr := win.VulkanExtensions(&extCount)
	//   win.CreateVulkanSurface(vkInstance, &vkSurface)

	running := true
	for running {
		var ev window.Event
		for win.PollEvent(&ev) {
			if ev.Kind == window.EventQuit || (ev.Kind == window.EventKeyDown && ev.Key == window.KeyEscape) {
				running = false
			}
			if ev.Kind == window.EventButtonDown && ev.Key == window.PadA {
				// Gamepad A button pressed!
			}
		}
	}
	return nil
}
```
