# Diagnostic Tools

## Runtime Diagnostics (GODEBUG)

### GC Tracing

```bash
GODEBUG=gctrace=1 ./app
```

**Output** (illustrative):

```
gc 123 @45.670s 4%: 0.8+10+0.3 ms clock, 6+5/10/0+2 ms cpu, 512->530->150 MB, 600 MB goal, 1 MB stacks, 0 MB globals, 8 P
```

| Field            | Meaning                                    |
| ---------------- | ------------------------------------------ |
| 4%               | GC CPU overhead (if >10%, over-allocating) |
| 512->530->150 MB | Heap size at GC start -> heap size at GC end -> live heap after GC |
| Long pauses      | Long STW/mark-assist pauses: check GC CPU %, allocation rate, goroutine stack scanning |

### Scheduler Tracing

```bash
GODEBUG=schedtrace=1000,scheddetail=1 ./app
```

| Signal               | Meaning                            |
| -------------------- | ---------------------------------- |
| runqueue high        | CPU saturation, goroutines waiting |
| idleprocs=0          | Fully busy, at capacity            |
| spinningthreads      | Threads looking for work (idle P hunting), not lock contention |
| threads keeps growing, idlethreads low | Many threads blocked in syscalls/cgo (threads > gomaxprocs alone is normal) |

### GOTRACEBACK

Get full stack traces on panic:

```bash
GOTRACEBACK=all ./app
```

| Level    | Shows                                 |
| -------- | ------------------------------------- |
| `none`   | No stack traces                       |
| `single` | Current goroutine only (default; all are printed if there is no current goroutine, e.g. the deadlock error) |
| `all`    | All user goroutines (useful for panics that involve other goroutines) |
| `system` | All goroutines + runtime frames       |
| `crash`  | Like `system`, then aborts the process in an OS-specific way (e.g. SIGABRT, so a core dump can be produced) |

Go 1.27+: for modules with `go` >= 1.27, goroutine header lines also show `runtime/pprof` labels. If labels hold sensitive data, opt out with `GODEBUG=tracebacklabels=0`.

---

## Delve Debugger

### Installation

```bash
go install github.com/go-delve/delve/cmd/dlv@v1.27.2
```

Or as a module tool: `go get -tool github.com/go-delve/delve/cmd/dlv@v1.27.2`, then `go tool dlv ...`.

### Basic Usage

```bash
dlv debug ./cmd/myapp          # debug a program
dlv test ./mypackage           # debug a test
dlv attach 12345               # attach to running process
dlv exec ./myapp -- --flag=v   # execute binary with args
```

### Common Commands

```
break main.main      # set breakpoint
break file.go:42     # break at line
continue             # continue execution
next                 # step over (n)
step                 # step into (s)
stepout              # step out
print variable       # print variable
locals               # print all locals
args                 # print function arguments
goroutines           # list all goroutines
goroutine 5          # switch to goroutine 5
stack                # show stack trace
```

### IDE Integration

**VS Code:**

```json
// .vscode/launch.json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Launch Package",
      "type": "go",
      "request": "launch",
      "mode": "auto",
      "program": "${workspaceFolder}",
      "env": { "GOTRACEBACK": "all" }
    }
  ]
}
```

**GoLand:** Run -> Edit Configurations -> Go Build. Click gutter to set breakpoints. Use Debugger tab.

---

## Escape Analysis

```bash
go build -gcflags='-m' ./...      # which values escape to the heap
go build -gcflags='-m -m' ./pkg   # more detail on why
```

## Execution Tracing

For latency spikes, scheduler delay, GC pauses, and blocking. See [production-debug.md](./production-debug.md) for the flight recorder.

```bash
go test -trace=trace.out ./pkg && go tool trace trace.out   # one package at a time

# from a running service (add -u "$PPROF_USERNAME" if pprof requires auth)
curl -fsS -o trace.out "http://localhost:6060/debug/pprof/trace?seconds=5" && go tool trace trace.out
```
