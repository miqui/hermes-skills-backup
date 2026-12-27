# Middleware catalog

Sources: https://hono.dev/docs/middleware/builtin/<name> and https://hono.dev/docs/middleware/third-party (in https://hono.dev/llms-full.txt). Option names beyond those listed: verify against docs. Docs examples sometimes show literal secrets; use `c.env`/`process.env` instead.

## Built-in (import from `hono/<name>`)
| Middleware | Import | Notes |
| --- | --- | --- |
| Basic Auth | `hono/basic-auth` `basicAuth` | needs username/password from env, not literals |
| Bearer Auth | `hono/bearer-auth` `bearerAuth` | v5: message options renamed (`noAuthenticationHeader.message` ...) |
| Body Limit | `hono/body-limit` `bodyLimit` | `maxSize` default 100KB; uses Content-Length, else streams; `onError`. Bun needs `maxRequestBodySize` for larger |
| Cache | `hono/cache` `cache` | Web Cache API; documented for Cloudflare Workers (custom domains) and Deno (needs `wait: true`; does not respect headers). Options: `cacheName` (required), `cacheControl`, `vary`, `keyGenerator`, `cacheableStatusCodes` (default `[200]`), `wait`, `onCacheNotAvailable`, `maxQueryBodySize` (64 KiB; QUERY requests are cached too). Shared cache: register after auth and use `Cache-Control: private`/`no-store` or `vary: 'Cookie'` for per-user responses. Cache hit ignores `If-None-Match`; put `etag()` before `cache()` for 304 |
| Combine | `hono/combine` `some`, `every`, `except` | compose middleware conditionally |
| Compress | `hono/compress` `compress` | gzip/deflate by `Accept-Encoding`; not needed on Cloudflare Workers / Deno Deploy (auto-compressed). Options: `encoding`, `threshold` (default 1024 bytes), `contentTypeFilter` (RegExp or function; `COMPRESSIBLE_CONTENT_TYPE_REGEX` exported) |
| Context Storage | `hono/context-storage` `contextStorage`, `getContext`, `tryGetContext` | stores `Context` in `AsyncLocalStorage` so `getContext<Env>()` works outside handlers; `tryGetContext()` returns `undefined` instead of throwing. On Workers needs the `nodejs_compat` or `nodejs_als` flag |
| CORS | `hono/cors` `cors` | "CORS should be called before the route"; default allowMethods `['GET','HEAD','PUT','POST','DELETE','PATCH','QUERY']`; allowMethods may be a callback |
| CSRF | `hono/csrf` `csrf` | checks `Origin` and `Sec-Fetch-Site` (allowed if either passes); only unsafe methods with form content types (`application/x-www-form-urlencoded`, `multipart/form-data`, `text/plain`); options for allowed `origin` and `secFetchSite` values |
| ETag | `hono/etag` `etag`, `RETAINED_304_HEADERS` | |
| IP Restriction | `hono/ip-restriction` `ipRestriction` | needs runtime conninfo (`getConnInfo`) |
| JSX Renderer | `hono/jsx-renderer` `jsxRenderer`, `useRequestContext` | see `jsx.md` |
| JWK Auth | `hono/jwk` `jwk` | rejects `HS256/384/512`; asymmetric only |
| JWT Auth | `hono/jwt` `jwt` | `secret` and `alg` required; payload `c.get('jwtPayload')`; `verification.iss` not checked unless set; `verification` also takes `aud`, `nbf`/`iat`/`exp` (default `true`), `typ` (if set must match; if unset only `JWT` or no `typ` accepted); `cookie`, `headerName`, `realm` options; helper `sign(payload, secret, alg?)`, `verify`, `decode` (see `helpers.md`), `verifyWithJwks` |
| Language | `hono/language` `languageDetector` | |
| Logger | `hono/logger` `logger` | |
| Method Not Allowed | `hono/method-not-allowed` `methodNotAllowed({ app })` | 405 with `Allow` header when path matches but method does not |
| Method Override | `hono/method-override` `methodOverride` | |
| Mount | `hono/mount` `mount` | replaces `app.mount()` (removed in v5) |
| Powered By | `hono/powered-by` `poweredBy` | |
| Pretty JSON | `hono/pretty-json` `prettyJSON` | |
| Request ID | `hono/request-id` `requestId` | |
| Secure Headers | `hono/secure-headers` `secureHeaders`, `NONCE` | CSP options; `NONCE` works with `hono/css` `<Style nonce>` |
| Server-Timing | `hono/timing` `timing`, `setMetric`, `startTime`, `endTime`, `wrapTime` (type `TimingVariables`) | options `total`, `enabled` (boolean or `(c) => boolean`), `totalDescription`, `autoEnd`, `crossOrigin` (default `false`); on Cloudflare Workers timers show only the time of the last I/O, so metrics may be inaccurate |
| Timeout | `hono/timeout` `timeout(ms)` | custom exception factory (e.g. `HTTPException(408, ...)`) |
| Trailing Slash | `hono/trailing-slash` `trimTrailingSlash` | |

## Rules of thumb
- Register CORS before routes (and before auth when preflight must pass); use explicit origins.
- Create env-dependent middleware inside `app.use((c, next) => mw({ ...c.env... })(c, next))`.
- JWT: always pass `alg`. JWK: asymmetric algs only.
- CSRF does not protect JSON POSTs by itself; anchor origin regexes with `$`.

## Third-party (not bundled; https://github.com/honojs/middleware)
Auth: Auth.js, Casbin, Clerk, Cloudflare Access, OAuth Providers, OIDC Auth, Firebase Auth, Stytch (and others listed on the page). Validators: Zod (`@hono/zod-validator`), Ajv, ArkType, Class Validator, Conform, Effect Schema, Standard Schema (`@hono/standard-validator`), TypeBox, Typia. Review any third-party package before adding it.
