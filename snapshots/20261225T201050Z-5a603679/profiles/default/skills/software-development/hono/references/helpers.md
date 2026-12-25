# Helpers and Hono CLI

Sources: https://hono.dev/docs/helpers/<name> (incl. `handler`, `factory`, `jwt`), https://hono.dev/docs/guides/best-practices, https://hono.dev/docs/api/exception, https://hono.dev/docs/api/context (all in https://hono.dev/llms-full.txt). Details not listed: verify against docs.

## Hono CLI (`@hono/cli`, 1.0.1 at last verification)
Source: https://hono.dev/docs/agents/cli (also https://hono.dev/docs/agents, "Hono for Coding Agents"). The `hono` binary exists only when `@hono/cli` is installed (`npm install -D @hono/cli`, or `-g`). It loads the app directly; no server. Output is JSON (`{ "ok": true, "data": ... }` or `{ "ok": false, "error": {code,message,suggestions,docs} }`, exit 1). When installed, prefer `hono request` / `hono batch` / `hono diff` over starting a dev server. To add it: `npx @hono/cli agent-init` (adds `@hono/cli` to devDependencies and writes a "Hono CLI" block to `AGENTS.md` or `CLAUDE.md`). create-hono 0.20 templates already ship an `AGENTS.md` and the CLI. Without it: `app.request()` / `testClient()`.
- Commands: `routes`, `request`, `batch`, `browse` (loads a page, runs JS, fill/click), `snapshot`, `diff`, `benchmark`, `ssg`, `init` (`--template`, `--install`), `agent-init`.
- `hono routes [file] [--verbose|--plain]`; `hono snapshot [file] [--status-only]`; `hono benchmark` (`--hono <version-or-path>` compares Hono versions).
- `hono request [path] [file]` flags: `-X`, `-d` (`@file`, `@-`), `-H`, `--trace`, `--runtime node|bun|deno|workerd|vite`, `--compact`, `--no-bindings`, `-w/--watch`, `-o`, `--plain` (`-i`/`-I`).
- `hono batch <source> [file]`: JSONL steps with `method,path,body,headers,expect,save`; `expect` matches status exactly and body as deep-partial; `save` + `{{id}}` substitution; cookies persist between steps; a step without `expect` passes on 2xx/3xx. Flags: `-H`, `--compact`, `--runtime`, `--no-bindings`.
- `hono snapshot` / `hono diff` / `hono batch` send real requests, so middleware and side effects run; `diff [--base <ref>]` runs the base in a temporary git worktree.
- App file default: `src/index.ts|tsx|js|jsx`. Cloudflare: with a wrangler config `c.env` gets real local bindings (wrangler must be installed; disable with `--no-bindings`); `--runtime workerd` runs the full Workers runtime (no file argument).
- Docs for agents: every hono.dev page is fetchable as Markdown with `Accept: text/markdown`; start from https://hono.dev/llms.txt (also `/llms-full.txt`, `/llms-small.txt`).

## Handler (`hono/handler`, v5 only; absent from 4.13.27)
Source: https://hono.dev/docs/helpers/handler (also https://hono.dev/docs/helpers/factory, https://hono.dev/docs/guides/validation, https://hono.dev/docs/guides/best-practices).
- `defineHandler()` (Experimental): the returned value becomes the Response (object -> JSON like `c.json()`, string/JSX -> HTML like `c.html()`, `null`/`undefined` -> 204, `Response` as is). Call `c.status()` before returning to set status; return `c.json()` when the status must appear in RPC types.
- Middleware goes before the handler and its `Env` flows in: `defineHandler(auth, (c) => c.get('user'))`.
- Validation: `defineHandler({ param, query, json, form, header, cookie, body, response })(async (c, { param, json }) => ...)`; each target takes a Standard Schema (Zod/Valibot/ArkType; no dependency added). `body` reads JSON or form by Content-Type (pair it with `csrf`). `response` validates/transforms the returned value. Invalid request -> 400 `{ error: 'Validation failed', issues: [{ slot, issues }] }`; response mismatch -> 500 `{ error: 'Response validation failed' }` without issues. Both are thrown as `HTTPException` with raw issues in `err.cause.issues`. A schema may be a function `(value, c)` returning the value or a `Response`.
- `handler.respondWith((c, value) => c.html(...))` reuses one handler for an API route and a page route (middleware and validation run in both).
- Typing: `defineHandler<Env, '/users/:id'>(...)`; set `Env` once with `factory.defineHandler()`.
- `defineMiddleware<Env>(async (c, next) => {...})`: same function as `createMiddleware()` under a new name.
- `composeHandlers(auth, logger(), (c) => ...)` (Experimental): one handler from middleware + handler; handler returns a Response as usual.
- The inferred input/response types flow into the `hc` RPC client.

## Factory (`hono/factory`)
- `createFactory<Env>({ defaultAppOptions, initApp })`; `factory.createApp()`, `factory.createMiddleware()`, `factory.createHandlers(...)` (`app.get('/api', ...handlers)`); `createMiddleware<Env>(async (c, next) => {...})` standalone. `createFactory` avoids declaring `Env` twice.
- **Deprecated per docs (v5):** `createMiddleware()` -> `defineMiddleware()`; `factory.createHandlers()` -> `defineHandler()` with the middleware passed before the handler; `factory.createMiddleware()` -> `factory.defineMiddleware()`. On v4 these remain the correct APIs (`hono/handler` does not exist there). `zValidator` / `sValidator` remain fine on v5.
- Docs best-practices: do not make Rails-style controllers with a bare `Context` (path params are not inferred); write handlers inline, or use `defineHandler()` (v5) / `createHandlers()` (v4), and split apps with `app.route()`.

## JWT helper (`hono/jwt`)
Source: https://hono.dev/docs/helpers/jwt
- `sign(payload, secret, alg?)` (default HS256), `verify(token, secret, alg, issuer?, aud?, typ?)`, `decode(token)` (no signature verification; debugging only). The `jwt` middleware is exported from the same module (`middleware-catalog.md`).
- Verification checks `exp`, `nbf`, `iat` when those claims are in the payload; `iss`/`aud` only when passed (`aud` additionally requires the claim to exist). `typ`: if set the token must match, if unset only `JWT` or a missing `typ` is accepted.
- Never hardcode the secret (docs examples do); read it from `c.env` / `process.env`.

## Exceptions
- `HTTPException(status, { message | res, cause })`; `err.getResponse()` in `app.onError`; it is not Context-aware, so headers set on `c` must be re-applied to a new `Response`.

## Other helpers
- Accepts: `hono/accepts` `accepts`. Adapter: `hono/adapter` `env(c)`, `getRuntimeKey()`. ConnInfo: runtime-specific `getConnInfo`. Cookie: `hono/cookie` `getCookie/setCookie/deleteCookie`, signed cookies are async (HMAC SHA-256; v5 signs name + value, so v4-issued signed cookies fail verification and must be re-set), `prefix: 'secure'|'host'` for `__Secure-`/`__Host-`. css: `hono/css` (`css`, `cx`, `keyframes`, `Style`, `createCssContext`). html: `hono/html` (`html`, `raw`). Proxy: `hono/proxy` `proxy(url, init)` (fetch wrapper; do not forward all request headers/credentials unless needed). Route: `hono/route` `routePath`, `matchedRoutes`, `baseRoutePath`, `basePath`. SSG: `hono/ssg` `toSSG`, `defaultPlugin`, `redirectPlugin`. Streaming: `hono/streaming` `stream`, `streamText`, `streamSSE` (`onAbort`; on Workers under Wrangler, `Content-Encoding: Identity` may be needed for `streamText`). Dev: `hono/dev` `showRoutes`, `getRouterName`. Testing: `hono/testing` `testClient(app)` (routes must be chained on the Hono instance for inference).
- WebSocket helper: `upgradeWebSocket` from the runtime package (`@hono/cloudflare-workers`, `@hono/deno`, `@hono/bun` + `websocket`, `@hono/node-server`). Header-modifying middleware (e.g. CORS) on a WebSocket route can fail with "immutable headers" because `upgradeWebSocket()` changes headers internally.

## Context facts
- `c.req.header()` no-arg returns lowercase keys. `c.error` set after `next()` if a handler threw. `c.res` can be replaced after `next()`. Chained `.use()` accumulates `Variables` types. HEAD becomes GET so `app.head()` never runs. Strict routing by default.
