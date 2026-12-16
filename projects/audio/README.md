[Documentation index](../../README.md) · [Source code](https://github.com/fincore-lang/audio)

# `github.com/fincore-lang/audio`

Zero-GC, zero-heap, zero-`libc`, cross-platform native audio I/O for FinCore.

## Backends

- **Linux (`on linux`):** Pure-FinCore PulseAudio / PipeWire Native Wire Protocol v16 client directly over Linux `AF_UNIX` sockets (`$XDG_RUNTIME_DIR/pulse/native`) via FinCore's root `Syscall` capability — **0 `.so` dependencies**, 100% static ELF64.
- **Windows (`on windows`):** Native `winmm.dll` (`waveIn*`/`waveOut*` 4-buffer ring + `CALLBACK_EVENT`) and `kernel32.dll` — **0 MinGW, 0 `msvcrt`/`ucrt`**, standalone PE32+ `.exe`.

## API Summary

- `audio.ListDevices(list *DeviceList, sys Syscall, fs FS, env Env) i64`
- `audio.OpenRecord(st *Stream, sys Syscall, fs FS, env Env, appName string, streamName string, rate u32, fragBytes u32) i64`
- `audio.OpenRecordDev(st *Stream, sys Syscall, fs FS, env Env, appName string, streamName string, devName const []byte, rate u32, fragBytes u32) i64`
- `audio.OpenPlayback(st *Stream, sys Syscall, fs FS, env Env, appName string, streamName string, rate u32) i64`
- `audio.OpenPlaybackDev(st *Stream, sys Syscall, fs FS, env Env, appName string, streamName string, devName const []byte, rate u32, tlengthBytes u32) i64`
- `(s *Stream) ReadS16LE / WriteS16LE / Drain / Close`
- `audio.StreamFileCreate / StreamFileOpenRead / WriteBytes / ReadBytes / Close`
