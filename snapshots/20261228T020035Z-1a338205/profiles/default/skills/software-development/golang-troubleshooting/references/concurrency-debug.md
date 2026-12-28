# Concurrency Debugging

## Goroutine Leaks

**Symptoms:** Memory slowly increasing, goroutine count growing, no obvious CPU spike.

**Diagnosis:**

Use pprof goroutine profile (see [pprof.md](./pprof.md)) with `?debug=2` for human-readable output, then look for goroutines stuck in `chan receive`.

```go
// Programmatic monitoring — log goroutine count to detect leaks
go func() {
    for {
        log.Printf("goroutines: %d", runtime.NumGoroutine())
        time.Sleep(3 * time.Second)
    }
}()

// In tests, use goleak to detect goroutine leaks
// import "go.uber.org/goleak"
// func TestMain(m *testing.M) { goleak.VerifyTestMain(m) }
```

**Common causes:**

```go
// 1. Unclosed channel — goroutine blocks forever
// BAD
for {
    job := <-jobs
    process(job)
}
// GOOD
for {
    select {
    case job, ok := <-jobs:
        if !ok { return }
        process(job)
    case <-ctx.Done():
        return
    }
}

// 2. Forgotten response body close — leaks HTTP connection
// Always defer resp.Body.Close() after HTTP calls.
// See production-debug.md for the correct pattern.

// 3. time.After in loop — allocates a new timer every iteration. Un-fired timers are
// kept until they fire only with a Go <=1.22 toolchain, or a 1.23-1.26 toolchain
// building a main module with go < 1.23 (or GODEBUG=asynctimerchan=1). Go 1.27
// removed that setting: unreferenced timers are collected, whatever go.mod says.
// Still prefer a reusable timer in hot loops.
// BAD: the other case usually wins, abandoning one timer per iteration
for {
    select {
    case m := <-msgs:
        handle(m)
    case <-time.After(time.Minute):
        idle()
    }
}
// GOOD (needs Go 1.23+ timer semantics; under the old ones Reset can leave a stale tick)
t := time.NewTimer(time.Minute)
defer t.Stop()
for {
    t.Reset(time.Minute)
    select {
    case m := <-msgs:
        handle(m)
    case <-t.C:
        idle()
    case <-ctx.Done():
        return
    }
}
```

**Leak profile (Go 1.27+):** `goroutineleak` reports goroutines blocked on a channel or `sync` primitive that nothing runnable can reach.

```bash
curl -fsS "http://localhost:6060/debug/pprof/goroutineleak?debug=1"
```

In code: `pprof.Lookup("goroutineleak").WriteTo(os.Stderr, 1)` (`runtime/pprof`). `debug=2` dumps every goroutine and marks the leaked ones `(leaked)`. An empty result is not proof: leaks on primitives reachable from globals or runnable goroutines can be missed.

## Race Conditions

**Symptoms:** Intermittent failures, "sometimes works sometimes doesn't", different results on different machines.

**Diagnosis:** Race conditions MUST be tested with the `-race` flag:

```bash
go test -race ./...
go run -race main.go
# Finds only races that actually execute during the run; typical cost 2-20x time, 5-10x memory
```

**Common patterns:**

- Shared map without mutex
- Shared variable without atomic
- Publishing reference before initialization
- go func() accessing outer variables without synchronization

## Deadlocks

**Symptoms:** Program hangs; goroutines stuck in states such as `chan receive`, `chan send`, `select`, `sync.Mutex.Lock`, `sync.RWMutex.RLock`, `sync.WaitGroup.Wait`.

The runtime exits with `fatal error: all goroutines are asleep - deadlock!` only when nothing could wake any goroutine. A pending timer, open network listener, or `signal.Notify` suppresses it, so servers just hang.

**Diagnosis:**

```bash
curl "http://localhost:6060/debug/pprof/goroutine?debug=2"

# No pprof server: dump all goroutines. This KILLS the process.
kill -QUIT "$PID"   # or Ctrl-\ ; no dump if the program catches SIGQUIT with signal.Notify
```

Or from code:

```go
buf := make([]byte, 1<<20)
n := runtime.Stack(buf, true) // true = all goroutines
os.Stderr.Write(buf[:n])
```

**Common patterns:**

1. **Circular wait** — A waits for B, B waits for A
2. **Forgotten channel send** — sender goroutine exited
3. **Wrong lock order** — always acquire locks in the same order
