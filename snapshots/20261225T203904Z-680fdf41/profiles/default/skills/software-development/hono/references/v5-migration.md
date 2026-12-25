# Hono v5 migration (stable)

Source: https://hono.dev/docs/guides/migrating-to-v5 (also in https://hono.dev/llms-full.txt). v5 is **stable**: v5.0.0 published 2026-12-08; npm `latest` = 5.0.4, `latest-4` = 4.13.27 (the `next` tag, 5.0.0-rc.1, is stale). `npm i hono` = v5; `npm i hono@4` = v4. Verify the installed version before applying any of this; v4 projects keep v4 behavior.

## Runtime / packaging
- ESM only; CommonJS build removed. hono 5 `engines.node` is `>=22.12.0` (v4: `>=16.9.0`); `require('hono')` still works there because 22.12 can `require()` ES modules.
- TypeScript: `moduleResolution` must be `bundler`, `node16`, or `nodenext`; `node` (node10) cannot resolve subpaths such as `hono/cookie`. When compiling to CommonJS use `"module": "nodenext"` (`node16` reports TS1479 for `import { Hono } from 'hono'`).
- Adapters under `hono/<runtime>` are no longer bundled; install the package and import from it:

| Before | After |
| --- | --- |
| `hono/aws-lambda` | `@hono/aws-lambda` |
| `hono/bun` | `@hono/bun` |
| `hono/cloudflare-workers` | `@hono/cloudflare-workers` |
| `hono/deno` | `@hono/deno` |
| `hono/lambda-edge` | `@hono/lambda-edge` |
| `hono/netlify` | `@hono/netlify` |
| `hono/service-worker` | `@hono/service-worker` |
| `hono/vercel` | `@hono/vercel` |

- `hono/cloudflare-pages` is removed without replacement; use Workers with static assets.
- `hono/adapter` (`env()`, `getRuntimeKey()`) stays in `hono`.
- Adapter packages already work on hono >= 4.13.9, so these imports can be migrated before upgrading to v5.

## Behavior and types
- Non-Error throws (string, plain object) now reach `onError` wrapped in an `Error`; original in `err.cause` (the first `onError` argument), thrown string also becomes `err.message`. The `onError` signature is unchanged: `app.onError((err, c) => ...)`. No longer propagates out of `app.fetch()`.
- `c.req.query()` / `c.req.queries()` without a key: `Record<string, string | undefined>` / `Record<string, string[] | undefined>`.
- `c.req.json()` returns `Promise<unknown>` (was `any`); use `c.req.json<T>()` or a validator + `c.req.valid()`.
- `c.json(undefined)` (also function/symbol) throws `TypeError`, like `Response.json()`.
- Wildcards identical in every router: trailing `*` in a segment is a wildcard and may match nothing; `*` mid-segment (`/x*y`) is not a wildcard; a segment that is only `*` matches one non-empty segment. In RegExpRouter, `/x*/y` and `/x/*` cannot be registered together (`UnsupportedPathError`; SmartRouter falls back to TrieRouter).
- Request body is cached as one source: `c.req.json()` returns the same object on every call; `cloneRawRequest()` drops `Content-Length` when the bytes are rebuilt and the length changes (e.g. a BOM).
- Signed cookies (`setSignedCookie`/`getSignedCookie`/`serializeSigned`/`parseSigned`) now sign the cookie name + value. Signed cookies issued by v4 **fail verification** in v5 (users appear logged out); re-set the cookie. The same secret still works.
- An optional param right after a wildcard (`/files/*/:name?`) is no longer supported.
- JSX intrinsic attributes accept signals (`T | SignalLike<T>`): narrow before reading, e.g. `typeof props.href === 'string'`.
- `checkOptionalParameter()` is no longer exported from `hono/utils/url`.
- `getColorEnabledAsync()` (`hono/utils/color`) removed; use `getColorEnabled(c.env)`. `logger()` handles it itself.

## Removed deprecated features
- `app.mount()` -> `app.all('/x/*', mount(handler))` with `import { mount } from 'hono/mount'`.
- `app.fire()` -> `fire(app)` from `@hono/service-worker`.
- `c.req.matchedRoutes` / `c.req.routePath` -> `matchedRoutes(c)` / `routePath(c)` from `hono/route`.
- `toSSG()` hook options `beforeRequestHook`, `afterResponseHook`, `afterGenerateHook` -> pass via `plugins: [{ beforeRequestHook }, defaultPlugin()]` (`defaultPlugin()` is applied only when `plugins` is omitted).
- Bearer Auth: `noAuthenticationHeaderMessage`/`invalidAuthenticationHeaderMessage`/`invalidTokenMessage` -> `noAuthenticationHeader.message`/`invalidAuthenticationHeader.message`/`invalidToken.message`.
- Serve Static: `pathResolve` option removed. SSG: `SSG_DISABLED_RESPONSE` -> `X_HONO_DISABLE_SSG_HEADER_KEY`.
- `timingSafeEqual()` (`hono/utils/buffer`) accepts strings only; `hashFunction` for Basic/Bearer Auth typed `(input: string) => string | null | Promise<string | null>`.
- `getQueryStrings()` (`hono/utils/url`) removed (use `URL`); `UnOfficalStatusCode` -> `UnofficialStatusCode`.
