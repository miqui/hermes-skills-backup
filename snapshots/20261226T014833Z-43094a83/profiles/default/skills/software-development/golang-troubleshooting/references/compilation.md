# Compilation Issues

## Start Here

```bash
go build ./... 2>&1                      # fix the first error first; later ones are often fallout
go build -gcflags=-e ./...               # list all errors in a package, not only the first 10
go env GOFLAGS GOOS GOARCH GOWORK GOCACHE   # unexpected settings change what gets built
GOOS=linux GOARCH=arm64 go build ./...   # cross-compile check (cgo is off by default here)
go clean -cache                          # last resort: the next build recompiles everything
```

## Module Problems

```bash
go clean -modcache      # clean module cache
go mod download         # re-download dependencies
go mod verify           # verify dependencies
go mod tidy             # tidy dependencies
go mod why <package>    # why is this dependency here?
```

## CGO Issues

```bash
go env CGO_ENABLED CGO_CFLAGS CGO_LDFLAGS   # CGO_ENABLED=0 is the default when cross-compiling
# Setting these replaces the default "-O2 -g", so keep it. Homebrew paths shown.
export CGO_CFLAGS="-O2 -g -I$(brew --prefix)/include"   # headers
export CGO_LDFLAGS="-O2 -g -L$(brew --prefix)/lib"      # libraries
# macOS: brew install pkg-config
# Ubuntu: apt install pkg-config
```

## Version Mismatch

```bash
go version                             # toolchain in use in this directory
go env GOTOOLCHAIN                     # "local" blocks auto-download: "go.mod requires go >= X (running go Y; GOTOOLCHAIN=local)"
go get go@1.27.5                       # raise the module's required Go version (adjusts dependencies too)
GOTOOLCHAIN=go1.27.5 go build ./...    # try one specific toolchain (downloaded if missing)
```

## Removed GODEBUG Settings (Go 1.27)

Go 1.27 removed `asynctimerchan`, `gotypesalias`, `tls10server`, `tls3des`, `tlsrsakex`, `tlsunsafeekm` and `x509keypairleaf`. A `godebug` line in `go.mod` or a `//go:debug` directive still asking for the old behavior fails the build with `removed GODEBUG "..." set to old value`: delete the line. The same old value in the `GODEBUG` environment variable crashes the program at startup.
