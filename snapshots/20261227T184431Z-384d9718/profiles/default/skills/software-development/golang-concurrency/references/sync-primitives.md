# Sync Primitives Deep Dive

## sync.Mutex

Protects shared state with exclusive access. MUST hold the lock for the shortest time possible — NEVER hold a mutex across I/O, network calls, or channel operations.

```go
type SafeCache struct {
    mu    sync.Mutex
    items map[string]string
}

func (c *SafeCache) Get(key string) (string, bool) {
    c.mu.Lock()
    defer c.mu.Unlock()
    v, ok := c.items[key]
    return v, ok
}

func (c *SafeCache) Set(key, value string) {
    c.mu.Lock()
    defer c.mu.Unlock()
    c.items[key] = value
}
```

### Embedding Convention

Embed the mutex as an unexported field, placed directly above the fields it protects:

```go
type Registry struct {
    mu      sync.Mutex // protects entries
    entries map[string]Entry
}
```

## sync.RWMutex

SHOULD be used when reads greatly outnumber writes. Multiple goroutines can hold `RLock` simultaneously; `Lock` is exclusive.

```go
type Config struct {
    mu     sync.RWMutex
    values map[string]string
}

func (c *Config) Get(key string) string {
    c.mu.RLock()
    defer c.mu.RUnlock()
    return c.values[key]
}

func (c *Config) Set(key, value string) {
    c.mu.Lock()
    defer c.mu.Unlock()
    c.values[key] = value
}
```

**Pitfall**: Do not upgrade RLock to Lock — this deadlocks. Release RLock first, then acquire Lock.

## sync/atomic

Lock-free operations for simple values. SHOULD be preferred over Mutex for simple counter operations. Faster than mutex for low-contention counters and flags.

```go
// ✓ Good — atomic for a simple counter
var requestCount atomic.Int64

func handleRequest() {
    requestCount.Add(1)
}

func getCount() int64 {
    return requestCount.Load()
}
```

```go
// ✓ Good — atomic.Bool for a shutdown flag
var shuttingDown atomic.Bool

func shutdown() {
    shuttingDown.Store(true)
}

func isRunning() bool {
    return !shuttingDown.Load()
}
```

Go 1.19+ provides typed atomics (`atomic.Int64`, `atomic.Bool`, `atomic.Pointer[T]`) — prefer these over raw `atomic.AddInt64`/`atomic.LoadInt64`.

## sync.Map

SHOULD only be used for the two patterns it is optimized for (`Clear` removes all entries, Go 1.23+): (1) keys are written once and read many times, (2) multiple goroutines read/write disjoint key sets. For other patterns, a plain `map` + `sync.RWMutex` is faster.

```go
var cache sync.Map

func Get(key string) (any, bool) {
    return cache.Load(key)
}

func Set(key string, value any) {
    cache.Store(key, value)
}

func GetOrSet(key string, compute func() any) any {
    if v, ok := cache.Load(key); ok {
        return v
    }
    v, _ := cache.LoadOrStore(key, compute())
    return v
}
```

Note: `compute()` runs on every miss, even if another goroutine stores a value first (`LoadOrStore` then returns the winner's value and discards yours). If `compute` is expensive or has side effects, wrap it in `singleflight`.
**When NOT to use `sync.Map`**: when you need a length (there is no `Len`), compile-time type safety, or atomic multi-key updates, or when writes are frequent and keys overlap heavily. Use `sync.RWMutex` + `map` instead.

## sync.Pool

Reuse temporary objects to reduce GC pressure. Objects in the pool may be reclaimed at any GC cycle — do not store persistent state.

```go
var bufPool = sync.Pool{
    New: func() any {
        return new(bytes.Buffer)
    },
}

func process(data []byte) string {
    buf := bufPool.Get().(*bytes.Buffer)
    defer func() {
        buf.Reset()
        bufPool.Put(buf)
    }()

    buf.Write(data)
    // ... transform ...
    return buf.String()
}
```

**Rules**:

- Always `Reset()` before `Put()` — returning dirty objects causes bugs
- Do not assume an object from `Get()` is zeroed — the `New` func only runs if the pool is empty
- Best for short-lived, frequently allocated objects (buffers, encoders, temporary structs)

## sync.Once

MUST be used for one-time initialization. Execute exactly once, regardless of how many goroutines call it concurrently. Thread-safe by design.

```go
type DBClient struct {
    initOnce  sync.Once
    closeOnce sync.Once
    conn      *sql.DB
}

func (c *DBClient) getConn() *sql.DB {
    c.initOnce.Do(func() {
        var err error
        c.conn, err = sql.Open("postgres", dsn) // dsn: package-level config, defined elsewhere
        if err != nil {
            panic(fmt.Sprintf("db init: %v", err))
        }
    })
    return c.conn
}

func (c *DBClient) Close() error {
    var err error
    c.closeOnce.Do(func() {
        c.initOnce.Do(func() {}) // wait for an in-flight init; no open after Close
        if c.conn != nil {       // getConn may never have run (it returns nil after Close)
            err = c.conn.Close()
        }
    })
    return err
}
```

A function passed to `Do` that panics still counts as done: later `Do` calls will NOT retry it (and `getConn` above would return a nil `conn` after a recovered panic). `sync.OnceFunc`/`OnceValue`/`OnceValues` do not retry either (they cache what `f` returned, errors included, and re-panic on every call after a panic). If init can fail and must be retried, use a mutex plus explicit state and mark it done only on success.

Go 1.21+ also provides `sync.OnceFunc`, `sync.OnceValue`, and `sync.OnceValues` for simpler use cases:

```go
var loadConfig = sync.OnceValue(func() *Config {
    cfg, err := parseConfig("config.yaml")
    if err != nil {
        panic(err)
    }
    return cfg
})

// Usage: cfg := loadConfig()
```

## sync.WaitGroup

Coordinate goroutine completion. Call `Add` before launching the goroutine, `Done` inside the goroutine, `Wait` in the caller.

```go
func processAll(ctx context.Context, items []Item) {
    var wg sync.WaitGroup
    for _, item := range items {
        wg.Add(1) // Add BEFORE go
        go func() { // Go 1.22+ per-iteration `item`; pass it as a parameter only for go < 1.22
            defer wg.Done()
            process(ctx, item)
        }()
    }
    wg.Wait() // blocks until all goroutines finish
}
```

```go
// ✗ Bad — Add inside the goroutine (race: Wait may return before Add runs)
go func() {
    wg.Add(1)
    defer wg.Done()
    process(item)
}()
```

### Go 1.25+: wg.Go()

Go 1.25 added `sync.WaitGroup.Go`, which eliminates the manual `Add`/`Done` bookkeeping (not available in 1.24):

```go
// imports: context, errors, sync
func processAll(ctx context.Context, items []Item) error {
    var wg sync.WaitGroup
    var mu sync.Mutex
    var errs []error

    for _, item := range items {
        // Go 1.22+ scopes loop variables per iteration, so no copy is needed
        wg.Go(func() {
            if err := process(ctx, item); err != nil {
                mu.Lock()
                errs = append(errs, err)
                mu.Unlock()
            }
        })
    }

    wg.Wait()
    return errors.Join(errs...)
}
```

**Benefits of `wg.Go()`**:

- No risk of forgetting `Add` or `Done`
- Cleaner, less error-prone API
- Semantically clearer: "do this concurrently"
- Automatically handles Add/Done internally

**When to use**: Go 1.25+ projects where all concurrent work needs to complete and you want simpler code.

## golang.org/x/sync/singleflight

Deduplicates concurrent calls for the same key. When multiple goroutines request the same resource simultaneously, only one executes; the rest wait and share the result.

```go
var group singleflight.Group

func GetUser(ctx context.Context, id string) (*User, error) {
    ch := group.DoChan(id, func() (any, error) {
        // Only one call runs per id and every waiter shares it,
        // so detach from the first caller's cancellation.
        qctx, cancel := context.WithTimeout(context.WithoutCancel(ctx), 5*time.Second)
        defer cancel()
        return db.QueryUser(qctx, id)
    })
    select {
    case r := <-ch:
        if r.Err != nil {
            return nil, r.Err
        }
        return r.Val.(*User), nil
    case <-ctx.Done(): // this caller gives up; the shared call keeps running
        return nil, ctx.Err()
    }
}
```

All waiters get the same pointer; treat the result as read-only. A panic in a `DoChan` function cannot be recovered by callers and crashes the process.

**Use cases**: cache stampede prevention, deduplicating expensive lookups (DB, API), rate-limited external service calls.

## golang.org/x/sync/errgroup

Goroutine group with error propagation. Returns the first error from any goroutine. With `WithContext`, cancels remaining goroutines on first error.

```go
// Loop-variable capture below relies on Go 1.22+ per-iteration scoping (go.mod go >= 1.22).
func fetchAll(ctx context.Context, urls []string) ([]Response, error) {
    g, ctx := errgroup.WithContext(ctx) // cancel siblings on first error
    results := make([]Response, len(urls))

    for i, url := range urls {
        g.Go(func() error {
            resp, err := fetch(ctx, url)
            if err != nil {
                return fmt.Errorf("fetching %s: %w", url, err)
            }
            results[i] = resp // safe: each goroutine writes to its own index
            return nil
        })
    }

    if err := g.Wait(); err != nil {
        return nil, err
    }
    return results, nil
}
```

### Bounded Concurrency with SetLimit

SHOULD use `SetLimit` to bound concurrency and avoid unbounded goroutine spawning.

```go
g, ctx := errgroup.WithContext(ctx)
g.SetLimit(10) // at most 10 goroutines run concurrently

var skipped error
for _, task := range tasks {
    if ctx.Err() != nil { // stop submitting after the first error or cancellation
        skipped = context.Cause(ctx)
        break
    }
    g.Go(func() error {
        return process(ctx, task)
    })
}
if err := g.Wait(); err != nil {
    return err
}
return skipped // non-nil if the caller cancelled and tasks were never submitted
```

Use the `ctx` from `WithContext` inside tasks; it is cancelled when `Wait` returns, so don't reuse it afterwards. `g.TryGo` is the non-blocking alternative to `g.Go` when the limit is reached.

This replaces hand-rolled worker pools for most use cases.

→ See the main `golang-concurrency` skill for the high-level decision rules around channels, locks, cancellation, and lifecycle ownership.
