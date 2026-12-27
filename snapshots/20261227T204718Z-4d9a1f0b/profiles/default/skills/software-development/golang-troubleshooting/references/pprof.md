# pprof Reference

## Enable pprof HTTP Server

Pprof endpoints MUST be protected with basic auth — NEVER expose them publicly. They leak sensitive runtime information (goroutine stacks, memory contents) and can be abused to DoS your service (CPU profiling is expensive). Pprof SHOULD be toggled via a `PPROF_ENABLED` environment variable.

### Quick Setup (Development)

```go
import _ "net/http/pprof"

func main() {
    go func() {
        log.Println(http.ListenAndServe("localhost:6060", nil))
    }()
    // ... rest of app
}
```

### Secure Setup (Production)

For production, protect endpoints with basic auth:

```go
// WARNING: importing net/http/pprof (even non-blank) runs its init(), which registers
// /debug/pprof/* with NO auth on http.DefaultServeMux, whatever PPROF_ENABLED says.
// Never serve DefaultServeMux on a reachable listener: give the server your own Handler
// (&http.Server{Handler: mux}); never http.ListenAndServe(addr, nil) on a reachable address.
import "net/http/pprof"

func setupPprof(mux *http.ServeMux) {
    if os.Getenv("PPROF_ENABLED") != "true" {
        return
    }

    // Fail closed: refuse to start pprof without credentials.
    if os.Getenv("PPROF_USERNAME") == "" || os.Getenv("PPROF_PASSWORD") == "" {
        slog.Error("PPROF_USERNAME and PPROF_PASSWORD must be set; pprof disabled")
        return
    }

    // Protect pprof endpoints with basic auth — never expose unauthenticated
    auth := basicAuth(
        os.Getenv("PPROF_USERNAME"),
        os.Getenv("PPROF_PASSWORD"),
    )

    mux.Handle("/debug/pprof/", auth(http.HandlerFunc(pprof.Index)))
    mux.Handle("/debug/pprof/cmdline", auth(http.HandlerFunc(pprof.Cmdline)))
    mux.Handle("/debug/pprof/profile", auth(http.HandlerFunc(pprof.Profile)))
    mux.Handle("/debug/pprof/symbol", auth(http.HandlerFunc(pprof.Symbol)))
    mux.Handle("/debug/pprof/trace", auth(http.HandlerFunc(pprof.Trace)))

    slog.Info("pprof endpoints enabled (basic auth required)")
}

// basicAuth wraps an http.Handler with HTTP Basic Authentication.
func basicAuth(username, password string) func(http.Handler) http.Handler {
    return func(next http.Handler) http.Handler {
        return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
            u, p, ok := r.BasicAuth()
            if !ok || subtle.ConstantTimeCompare([]byte(u), []byte(username)) != 1 || subtle.ConstantTimeCompare([]byte(p), []byte(password)) != 1 {
                w.Header().Set("WWW-Authenticate", `Basic realm="pprof"`)
                http.Error(w, "unauthorized", http.StatusUnauthorized)
                return
            }
            next.ServeHTTP(w, r)
        })
    }
}
```

## Profile Types

| Profile | Command | What It Shows |
| --- | --- | --- |
| **CPU** | `go tool pprof 'http://localhost:6060/debug/pprof/profile?seconds=30'` | Where CPU time is spent |
| **Heap** | `go tool pprof 'http://localhost:6060/debug/pprof/heap'` | Memory allocations, live objects |
| **Goroutine** | `go tool pprof 'http://localhost:6060/debug/pprof/goroutine'` | Stack traces of all goroutines |
| **Block** | `go tool pprof 'http://localhost:6060/debug/pprof/block'` | Blocking operations (needs `runtime.SetBlockProfileRate(n)`; off by default) |
| **Mutex** | `go tool pprof 'http://localhost:6060/debug/pprof/mutex'` | Lock contention (needs `runtime.SetMutexProfileFraction(n)`; off by default) |
| **Alloc** | `go tool pprof -alloc_space 'http://localhost:6060/debug/pprof/heap'` | Cumulative allocations (not current heap) |

## Capturing Profiles

```bash
# CPU profiles SHOULD capture at least 30 seconds for meaningful data (30s default).
# net/http/pprof extends the server's WriteTimeout for the capture; proxy,
# load-balancer and client timeouts must still exceed it.

# Against the secured server above (HOST = your address, served over TLS):
#   -f  fail on HTTP errors (without it a 401 body is silently saved as the "profile")
#   -u  with no password, curl prompts for it (keeps it out of shell history);
#       non-interactive: replace -u ... with --netrc-file <file, mode 0600>
# Localhost dev server without auth: drop -u and use http://localhost:6060.
# Check each command succeeded: after a failure, an older file of the same name may remain.
curl -fsS -u "$PPROF_USERNAME" -o cpu.prof "https://HOST/debug/pprof/profile?seconds=30"

# Heap snapshot
curl -fsS -u "$PPROF_USERNAME" -o heap.prof "https://HOST/debug/pprof/heap"

# Goroutine dump (human-readable)
curl -fsS -u "$PPROF_USERNAME" -o goroutines.txt "https://HOST/debug/pprof/goroutine?debug=2"

# Goroutine profile (for pprof analysis)
curl -fsS -u "$PPROF_USERNAME" -o goroutine.prof "https://HOST/debug/pprof/goroutine"

# Mutex contention
curl -fsS -u "$PPROF_USERNAME" -o mutex.prof "https://HOST/debug/pprof/mutex"

# Block profile
curl -fsS -u "$PPROF_USERNAME" -o block.prof "https://HOST/debug/pprof/block"
```

## Analyzing and Interpreting Profiles

Use this section as the starting point for interpreting profiles: `top`, `list`, `peek`, flat vs cumulative time, GC churn, memory leaks, and iterative before/after comparisons. For compiler-specific follow-up such as escape analysis or inlining decisions, continue with direct Go toolchain diagnostics in the active repo.

**Quick start:**

```bash
go tool pprof cpu.prof          # interactive analysis
go tool pprof -http=:8080 cpu.prof  # graphical flamegraph
go tool pprof -base heap1.prof heap2.prof  # compare heap snapshots
```

## Remote Profiling (Production)

The `go tool pprof 'http://localhost:6060/...'` forms under Profile Types assume an unauthenticated localhost server. For production, capture with the `curl` commands above and run `go tool pprof` on the saved file; `https://user:password@host` URLs leave the password in shell history and the process list.

**Safety:** Idle pprof endpoints cost nothing, but CPU profiling adds measurable overhead during capture (default 30s); mutex/block profiling must be enabled (`SetMutexProfileFraction`/`SetBlockProfileRate`) and add cost. Heap is a sampled snapshot. Basic auth over plain HTTP exposes credentials: bind to localhost or use TLS.

---

For continuous profiling in production, pair pprof capture with your observability stack and incident workflow. Keep profiling access controlled and compare captures over time rather than relying on a single snapshot.
