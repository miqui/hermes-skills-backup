---
name: golang-openapi
description: "Use when building, serving, validating, or generating Go code from OpenAPI 3.2 contracts. Spec-first Go workflow with a verified tool-support matrix (libopenapi, kin-openapi, oapi-codegen, ogen, huma), go:embed spec serving, and a labelled legacy appendix for swaggo/swag (Swagger 2.0 / 3.1 RC) and Swagger UI wiring."
version: 2.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [golang, go, openapi, openapi-3-2, spec-first, libopenapi, oapi-codegen, api-contract, swaggo-legacy]
    related_skills: [openapi-specification, openapi-api-designer, api-governance, golang-security, go-builder, golang-testing, golang-lint]
---

# Go + OpenAPI 3.2

## Overview

Go-side workflow for an **OpenAPI 3.2.0** contract: author the document spec-first, load/validate it from Go, serve it, and check or generate code against it. The document itself (syntax, `$self`, nested tags with `parent`/`kind`, the `query` Path Item field and `additionalOperations`, `itemSchema`, migration) belongs to `openapi-specification`; follow it and do not restate it here. This skill covers only the Go tooling around it.

Hard rule: the contract declares `openapi: 3.2.0`. Annotation generators that emit older versions (swag, see Legacy Appendix) are not a path to 3.2. Never relabel their output as 3.2.0.

## When to Use

- Starting or maintaining a Go service whose contract is OpenAPI 3.2
- Choosing a Go library or generator and needing to know what really supports 3.2
- Loading, validating, or diffing a 3.2 document in Go code or CI
- Embedding and serving the spec and a docs UI from a Go binary
- Maintaining existing swaggo/swag code (Legacy Appendix)

Not for: authoring spec content (`openapi-specification`), API design (`openapi-api-designer`), governance gates (`api-governance`), gRPC-only services.

## 1. Spec-first workflow

1. Write `api/openapi.yaml` (`openapi: 3.2.0`) per `openapi-specification`; lint it in CI.
2. Validate it with a 3.2-aware tool (section 3).
3. Implement handlers; check them against the contract in tests (`golang-testing`).
4. Embed the spec in the binary and serve it (section 4).
5. Diff the spec on every PR for breaking changes (`api-governance`).

Prefer spec-first: no mainstream Go annotation generator emits 3.2 (matrix below).

## 2. Tool-support matrix

Verified 2026-12-26. "Tested" means run here on minimal 3.2 documents; other statements quote the vendor. "Partial" never implies the untested features.

| Tool | 3.2 status | Source |
| --- | --- | --- |
| `pb33f/libopenapi` | **Supported** (vendor): "full support for OpenAPI 3, 3.1 and 3.2"; also Overlays, Arazzo | README, v0.46.0 |
| `pb33f/libopenapi-validator` | Document validation: **supported**. Request/response validation: checks `query` bodies and `additionalOperations`, **not** `itemSchema` items or `querystring` | tested v0.17.1 |
| `getkin/kin-openapi` | **Partial.** README lists `itemSchema`, `query`, `additionalOperations`; `Validate` rejects other 3.2 fields (table below) | tested v0.154.0 |
| `oapi-codegen` | **Partial**, see table below | tested v2.9.0 |
| `ogen` | **Partial**, see table below. Full 3.2 tracked in #1610 (open) | tested v1.27.0 |
| `huma` | **3.1 only**: emits `3.1.0` by default; 3.2 is discussion #900 (no timeframe) | v2.41.0 source, #900 |
| `swag` v1 (v1.16.6) | **Swagger 2.0 output only** | tested |
| `swag` v2 (v2.0.0-rc6, release candidate) | 2.0 by default, OpenAPI **3.1** with `--v3.1`; **not 3.2** | tested |
| Redoc | 3.x claims 3.2 since 3.0.0 (`additionalOperations`, `querystring`, `itemSchema`, nested tags); 2.x rejects it. Latest 3.4.2. Rendering **not tested** | maintainer comment on #2773, npm |
| Scalar | Parser README: "support for OpenAPI 3.2, 3.1, 3.0 and Swagger 2.0". Docs-UI rendering **not tested** | scalar repo |
| Swagger UI | "Basic" 3.2 since v5.32.0; `query` try-it-out fix v5.32.15; `additionalOperations` v5.34.0; latest v5.36.0. Tested v5.36.0: shows `query`, `PURGE` (no "Try it out" by default) and a `querystring` parameter; `parent` tags render flat | releases, tested |

Feature by feature (tested; `Validate` is kin-openapi's document check):

| 3.2 feature | `oapi-codegen` v2.9.0 | `ogen` v1.27.0 | `kin-openapi` v0.154.0 |
| --- | --- | --- | --- |
| `query` | Generated and round-tripped: client, all 9 server targets, strict (std-http) | Generated and round-tripped: client, server | `Validate` ok |
| `additionalOperations` (`PURGE`) | Same as `query` | Same as `query` | `Validate` ok |
| Response `itemSchema` (JSONL, SSE) | Untyped: `Body []byte` | Untyped: `io.Reader`, no item checks | `Validate` ok; item checking not tested |
| Request `itemSchema` (JSONL) | Untyped: `io.Reader` | Untyped: `io.Reader` | `Validate` ok |
| `in: querystring` | **Silently dropped** (exit 0, no parameter) | Generation fails: `unknown parameter location` | `Validate` fails |
| Tag `summary` / `parent` / `kind` | Accepted | Accepted | `Validate` fails |
| `$self` (relative `$ref` resolution not tested) | Accepted | Accepted | `Validate` fails |
| OAuth2 `deviceAuthorization` | Accepted, no flow code | Accepted, no flow code | `Validate` fails |

Other 3.2 features were not tested. Re-check before committing to a tool; this moves fast.

## 3. Load and validate a 3.2 document (libopenapi)

```go
import (
    "fmt"
    "os"

    "github.com/pb33f/libopenapi"
    validator "github.com/pb33f/libopenapi-validator"
)

func CheckSpec(path string) error {
    b, err := os.ReadFile(path)
    if err != nil {
        return err
    }
    doc, err := libopenapi.NewDocument(b) // documented
    if err != nil {
        return err
    }
    if _, err := doc.BuildV3Model(); err != nil { // documented; v3 model covers 3.x
        return err
    }
    v, errs := validator.NewValidator(doc) // documented: (Validator, []error)
    if len(errs) > 0 {
        return errs[0]
    }
    ok, verrs := v.ValidateDocument() // verified 2026-10-18: (bool, []*errors.ValidationError)
    if !ok {
        for _, e := range verrs {
            fmt.Println(e.Message, "|", e.HowToFix)
        }
        return fmt.Errorf("invalid OpenAPI document")
    }
    return nil
}
```

- Use as a test/CI helper, not request-path code.
- Spec with relative `$ref` files: `libopenapi.NewDocumentWithConfiguration(b, &datamodel.DocumentConfiguration{AllowFileReferences: true, BasePath: dir})` (documented; add import `github.com/pb33f/libopenapi/datamodel`).
- `ValidateHttpRequest(*http.Request)` on the validator is documented; use it in contract tests or middleware. A pass does not cover `itemSchema` or `querystring` (section 5).
- pb33f APIs shift between minors: pin versions and confirm signatures with `go doc`.

## 4. Embed and serve the spec

```go
import (
    _ "embed" // required for go:embed into a []byte
    "net/http"
)

//go:embed openapi.yaml
var spec []byte // openapi.yaml sits next to this file

func specHandler(w http.ResponseWriter, r *http.Request) {
    w.Header().Set("Content-Type", "application/yaml")
    _, _ = w.Write(spec)
}

func routes() *http.ServeMux {
    mux := http.NewServeMux()
    mux.HandleFunc("GET /openapi.yaml", specHandler) // Go 1.22+ patterns
    return mux
}
```

- Embed one canonical file (bundle `$ref`s first, or use `embed.FS`).
- Keep `$self` and `servers` in the spec, not patched in Go code.
- Gate the spec and any docs UI per environment (`golang-security`).
- Point a UI at `/openapi.yaml`: self-hosted Swagger UI with `SwaggerUIBundle({url: "/openapi.yaml", dom_id: "#ui"})` (tested v5.36.0), or Scalar via its CDN script with `data-url` (snippet unverified). Render a 3.2-only construct (a `query` operation, `itemSchema`, nested tags) before trusting the UI.

## 5. Code generation and server choices

- `query` and `additionalOperations`: generate from the 3.2 document itself with `oapi-codegen` >= v2.9.0 or `ogen` (tested v1.27.0). With oapi-codegen on chi or Fiber, register each custom method at startup or route registration panics: chi `chi.RegisterMethod("QUERY")`; Fiber `fiber.Config{RequestMethods: append(slices.Clone(fiber.DefaultMethods), "QUERY")}`.
- `in: querystring`: parse and validate `r.URL.RawQuery` by hand. Neither generator nor libopenapi-validator does it.
- `itemSchema`: check every item yourself. Take `ItemSchema.Schema()` from the libopenapi v3 media type and call `schema_validation.NewSchemaValidator().ValidateSchemaString(schema, line)` (libopenapi-validator; tested with JSONL, not SSE). With oapi-codegen, stream through the raw `Client`, which returns `*http.Response`; `ClientWithResponses` reads the whole body first.
- Do not down-level the contract to suit a tool; hand-write the missing part.
- huma: emits 3.1; do not claim 3.2 for it.
- Never bump `openapi:` to `3.2.0` without migrating constructs (`openapi-specification`).

## 6. Cross-references

- `openapi-specification`: 3.2 syntax, validation, migration (authoritative for the contract)
- `openapi-api-designer`: resource/capability design before writing the spec
- `api-governance`: lifecycle, breaking-change review, publication gates
- `golang-security`: hardening and gating spec/docs endpoints
- `go-builder`: service layout and build setup
- `golang-testing`: contract tests against the spec
- `golang-lint`: lint config for generated/embedded code

## 7. Common Mistakes

| Mistake | Fix |
| --- | --- |
| Relabelling swag output as `3.2.0` | Never. swag emits 2.0 (v1) or 3.1 (v2 rc). Migrate per `openapi-specification` |
| Assuming "supports OpenAPI 3.x" includes 3.2 | Check the matrix per feature; 3.2 support is mostly partial |
| Server URLs/`$self` set in Go code, drifting from the spec | Keep them in the spec |
| Validating only at runtime | Validate in CI with libopenapi |
| Trusting vendor "3.2 support" claims | Render your own spec first |
| Trusting a successful generator run | oapi-codegen v2.9.0 drops `querystring` silently; compare generated parameters with the spec |

## 8. Verification Checklist

- [ ] Served/embedded document declares `openapi: 3.2.0`
- [ ] Document validates with libopenapi(-validator) in CI
- [ ] The generator/server version you use is confirmed for each 3.2 feature you feed it
- [ ] `GET /openapi.yaml` returns the embedded bytes
- [ ] Docs UI renders a 3.2-only construct from your spec, or the fallback is deliberate
- [ ] Spec and docs endpoints are gated per environment
- [ ] No swag output is published as 3.2

## 9. Legacy Appendix: swaggo/swag

> **swag v1 (v1.16.x) emits Swagger 2.0. swag v2 (v2.0.0-rc6, release candidate) has opt-in OpenAPI 3.1 output. Neither emits 3.2.** Never relabel the `swagger`/`openapi` field to `3.2.0`. Use this only to maintain existing swag code or as migration input.

- Annotations, security definitions, struct tags, common mistakes: [references/swag-legacy.md](./references/swag-legacy.md)
- CLI, generics, dynamic config, MIME aliases: [references/swag-cli.md](./references/swag-cli.md)
- `docs.SwaggerInfo.Host/BasePath/Schemes` are 2.0-only; in OAS 3.x they become `servers`.

Swagger UI wiring (blank-import the generated package: `import _ "yourmodule/docs"`):

```go
import (
    swaggerFiles "github.com/swaggo/files"
    ginSwagger "github.com/swaggo/gin-swagger"
    echoSwagger "github.com/swaggo/echo-swagger/v2" // Echo v5: github.com/labstack/echo/v5
    fiberSwagger "github.com/swaggo/fiber-swagger"
    httpSwagger "github.com/swaggo/http-swagger/v2"
)

r.GET("/swagger/*any", ginSwagger.WrapHandler(swaggerFiles.Handler)) // Gin
e.GET("/swagger/*", echoSwagger.WrapHandler)                         // Echo v5 (Swagger 2.0 UI)
app.Get("/swagger/*", fiberSwagger.WrapHandler)                      // Fiber
// net/http and chi: httpSwagger.Handler takes options, NOT swaggerFiles.Handler
mux.Handle("/swagger/", httpSwagger.Handler(httpSwagger.URL("/swagger/doc.json"))) // net/http
r.Get("/swagger/*", httpSwagger.Handler(httpSwagger.URL("/swagger/doc.json"))) // chi
```

`echoSwagger.WrapHandlerV3` serves the document registered by swag v2 (OpenAPI **3.1** with `--v3.1`; the echo-swagger README heading says 3.0). The other handlers above read swag v1's registry and return 500 for `doc.json` with swag v2 docs (Fiber not checked). Not 3.2.

UI path: `/swagger/index.html`. The bundled Swagger UI is old: these wrappers default to 4.15.5 (`swaggo/files` v1.0.1 or `files/v2` v2.0.0), which renders 2.0/3.0, **not 3.1**. For 3.1 with echo-swagger/v2 or http-swagger/v2, run `go get github.com/swaggo/files/v2@v2.0.2` (Swagger UI 5.18.2); gin-swagger and fiber-swagger stay on 4.15.5. None renders 3.2 (needs >= 5.32.0; serve a current Swagger UI yourself).
