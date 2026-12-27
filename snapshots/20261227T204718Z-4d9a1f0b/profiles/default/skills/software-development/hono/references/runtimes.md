# Runtime Getting Started notes

Sources: https://hono.dev/docs/getting-started/<runtime> (cloudflare-workers, deno, bun, nodejs, aws-lambda, vercel, netlify, fastly, service-worker), as published in https://hono.dev/llms-full.txt. The current docs show v5-style `@hono/*` adapter imports; on v4 some adapters are `hono/<runtime>` (see `v5-migration.md`; v5 is stable). Adapter packages (`@hono/bun` 1.0.2, `@hono/cloudflare-workers` 1.0.1, `@hono/deno`, ...) already work on hono >= 4.13.9, so imports can migrate before upgrading to v5. Verify against the installed version.

All runtimes: scaffold with `npm create hono@latest my-app` (pick the template; also yarn/pnpm/bun/deno equivalents) and test with `await app.request('http://localhost/')`.

## Cloudflare Workers
Source: https://hono.dev/docs/getting-started/cloudflare-workers
- **Wrangler-based projects** (bullets through the middleware-env one below): `export default app`; dev on `http://localhost:8787` (`npm run dev`, Wrangler), deploy `npm run deploy`. Port: Wrangler config or CLI options.
- Other handlers (`scheduled`, ...): `export default { fetch: app.fetch, scheduled: async (batch, env) => {} }`.
- Static files: Workers Static Assets, `"assets": { "directory": "public" }` in `wrangler.jsonc`.
- Types: `@cloudflare/workers-types`; or `wrangler types --env-interface CloudflareBindings` and `new Hono<{ Bindings: CloudflareBindings }>()`.
- Bindings via `c.env` (typed with `Bindings`). Testing: `@cloudflare/vitest-pool-workers` recommended.
- `process.env` is not available by default; use `c.env`, or enable `nodejs_compat_populate_process_env` (see the page). Set secrets in Cloudflare config, never in source.
- Middleware that needs env values (e.g. Basic Auth credentials) must be built inside a middleware: `app.use('/auth/*', (c, next) => basicAuth({ username: c.env.USERNAME, password: c.env.PASSWORD })(c, next))`.
- The docs page "Cloudflare Workers + Vite" says the create-hono `cloudflare-workers` template now uses Vite and that page moved here. The bullets above (Wrangler dev/deploy, `wrangler.jsonc`, `wrangler types`) apply to Wrangler-based projects; the current create-hono starter and docs page lead with a Vite-based flow (see the docs page, `llms-full.txt` section "# Cloudflare Workers"), so check which setup your project uses.
- Cloudflare Pages (https://hono.dev/llms-full.txt, "Cloudflare Pages" section): the page is marked **v4-only**; Cloudflare recommends Workers for new projects, and `hono/cloudflare-pages` is removed in v5 without replacement. Use Workers + static assets.

## Deno
Source: https://hono.dev/docs/getting-started/deno
- `deno init --npm hono --template=deno my-app`; `Deno.serve(app.fetch)`; `deno task start` (port 8000). Port: `Deno.serve({ port: 8787 }, app.fetch)`.
- Static: `serveStatic` from `@hono/deno` (`deno add jsr:@hono/deno`); options `root`, `path`, `rewriteRequestPath`, `mimes`, `onFound`, `onNotFound`, `precompressed`.
- Tests: `Deno.test` + `@std/assert`, `deno test`. Hono is on npm and JSR (`npm:hono` / `jsr:@hono/hono`).

## Bun
Source: https://hono.dev/docs/getting-started/bun
- `bun create hono@latest my-app`, or `bun add hono` plus `"dev": "bun run --hot src/index.ts"`. `export default app`; `bun run dev` (port 3000).
- Port: `export default { port: 3000, fetch: app.fetch }`. Static: `serveStatic` from `@hono/bun` (same options as Deno). Larger bodies than Bun's default limit also need `maxRequestBodySize` (see body-limit docs).

## Node.js
Source: https://hono.dev/docs/getting-started/nodejs
- Needs the `@hono/node-server` adapter. The docs page still says Node 18.14.1+/19.7.0+/20+ for the adapter, but hono 5 itself needs Node >=22.12.0 (v4: >=16.9.0), and `@hono/node-server` 2.x needs Node >=20 (peer `hono ^4 || ^5`); the 1.x line (1.19.20) is the older one. Use the latest of the line you are on (security fixes: see `SKILL.md` Minimum patched versions). `import { serve } from '@hono/node-server'; serve(app)` (port 3000; `serve({ fetch: app.fetch, port: 8787 })`).
- `serve()` returns the server; close it yourself on SIGINT/SIGTERM.
- WebSocket: built into `@hono/node-server` (`upgradeWebSocket`, `websocket: { server: new WebSocketServer({ noServer: true }) }` with `ws`); `@hono/node-ws` is deprecated.
- Raw Node objects: `c.env.incoming` / `c.env.outgoing` (`HttpBindings` / `Http2Bindings` types).
- Static: `serveStatic` from `@hono/node-server/serve-static`; `root` resolves from `process.cwd()` (use `fileURLToPath(new URL('./', import.meta.url))` for source-relative).
- HTTP/2 via `createServer` (`node:http2`) / `createSecureServer` with `serverOptions` (key/cert read from files; do not commit keys). Docs include a Dockerfile example (non-root user, `node:22-alpine`).

## AWS Lambda
Source: https://hono.dev/docs/getting-started/aws-lambda
- Node.js 18+ runtime; `npm i hono @hono/aws-lambda`; `export const handler = handle(app)`; the docs deploy with AWS CDK (`NodejsFunction`, Function URL).
- Binary responses: set a binary `Content-Type` and Hono base64-encodes `c.body(buffer)`.
- Lambda objects via `c.env`: `Bindings = { event: LambdaEvent; lambdaContext: LambdaContext }`; request context at `c.env.event.requestContext`. (Before v3.10.0 `ApiGatewayRequestContext` binding is deprecated.)
- Response streaming: `streamHandle(app)` from `@hono/aws-lambda` with the Function URL invoke mode changed (see page). The docs' example uses `authType: NONE`; choose real auth for production.

## Vercel
Source: https://hono.dev/docs/getting-started/vercel
- Zero-config: `export default app` from `index.ts`/`src/index.ts`; `vercel dev` (localhost:3000); `vercel deploy`. Needs Vercel CLI. Further: https://vercel.com/docs/frameworks/backend/hono

## Netlify (Edge Functions, Deno)
Source: https://hono.dev/docs/getting-started/netlify
- `netlify/edge-functions/index.ts`: `import { Hono } from 'jsr:@hono/hono'; import { handle } from 'jsr:@hono/netlify'; export default handle(app)`. `netlify dev` (localhost:8888); `netlify deploy --prod`.
- Netlify `Context` via `c.env.context` (`Bindings: { context: Context }`).

## Fastly Compute
Source: https://hono.dev/docs/getting-started/fastly
- `import { fire } from '@fastly/hono-fastly-compute'; fire(app)`; `npm run start` (localhost:7676), `npm run deploy`. Use `Hono` from `'hono'`, not `'hono/quick'`, with top-level `fire`.
- Platform resources (KV, Config/Secret Stores, Backends, ...) via `buildFire({ siteData: 'KVStore:site-data' })` and `Bindings: typeof fire.Bindings`.

## Service Worker
Source: https://hono.dev/docs/getting-started/service-worker
- `npm i hono @hono/service-worker`; in `sw.ts`: `self.addEventListener('fetch', handle(app))` or `fire(app)` (`@hono/service-worker`). Register the worker with `navigator.serviceWorker.register('/sw.ts', { scope: '/sw', type: 'module' })`. The example uses Vite (`vite dev`, port 5173) and `new Hono().basePath('/sw')`.

## Other platforms (docs sections in https://hono.dev/llms-full.txt; page slugs not confirmed offline)
Each section below is condensed from the docs section of the same name; details beyond these bullets: verify against docs.

### Alibaba Cloud Function Compute
Source: https://hono.dev/llms-full.txt ("Alibaba Cloud Function Compute")
- Third-party adapter `hono-alibaba-cloud-fc3-adapter`: `export const handler = handle(app)`; bundle with esbuild (`--platform=node --target=node20`) and deploy with Serverless Devs (`s deploy -y`, `runtime: 'nodejs20'`).
- Add cloud credentials interactively with `npx s config add`; never commit AccessKey values.

### Azure Functions
Source: https://hono.dev/llms-full.txt ("Azure Functions")
- Third-party adapter `@marplex/hono-azurefunc-adapter` (`azureHonoHandler(honoApp.fetch)`); Azure Functions V4 on Node.js 18+, registered via `app.http(..., { route: '{*proxy}', authLevel: 'anonymous' })`.
- The default route prefix is `/api`; set `extensions.http.routePrefix` to `""` in `host.json` or start every Hono route with `/api`. Local: `npm run start` (port 7071); deploy: `func azure functionapp publish <name>`.

### Google Cloud Run
Source: https://hono.dev/llms-full.txt ("Google Cloud Run")
- Container-based: no Dockerfile -> default Node.js build; add a `Dockerfile` to use Deno/Bun or a custom Node image. Listen on port 8080 (`serve({ fetch: app.fetch, port: 8080 })`).
- Deploy: `gcloud run deploy my-app --source . --allow-unauthenticated` (this makes the service public; choose auth deliberately). Requires `run.googleapis.com` and `cloudbuild.googleapis.com` enabled.

### Fly.io
Source: https://hono.dev/llms-full.txt ("Fly.io")
- Container-based; the create-hono `nodejs` starter runs unchanged. `fly launch` detects Node.js, writes a `Dockerfile` and `fly.toml`, and adds `@flydotio/dockerfile` to dev dependencies; redeploy with `fly deploy`.

### Supabase Edge Functions
Source: https://hono.dev/llms-full.txt ("Supabase Edge Functions")
- Deno-based: `import { Hono } from 'jsr:@hono/hono'`, `new Hono().basePath('/<function-name>')`, `Deno.serve(app.fetch)`.
- Local: `supabase functions serve --no-verify-jwt` (skips JWT verification; local development only). Deploy: `supabase functions deploy [name]`.

### Prisma Compute
Source: https://hono.dev/llms-full.txt ("Prisma Compute")
- Runs the app on Bun, so a Bun-style Hono app needs no adapter; start with `Bun.serve({ port: service.port(), hostname: '0.0.0.0', fetch: app.fetch })`. Described with Prisma Composer; deploy: `bun run build` then `npx prisma deploy`. The Prisma CLI needs Node.js 22.18+.
- Idle services are suspended and open DB connections die on resume, so open and close a connection per request.

### Next.js
Source: https://hono.dev/llms-full.txt ("Next.js")
- Node.js runtime. App Router: `app/api/[[...route]]/route.ts` with `new Hono().basePath('/api')` and `export const GET = handle(app)` (`handle` from `@hono/vercel`).
- Pages Router: `getRequestListener(app.fetch)` from `@hono/node-server`, `config.api.bodyParser = false`, and set `NODEJS_HELPERS=0` on Vercel.

### WebAssembly (WASI)
Source: https://hono.dev/llms-full.txt ("WebAssembly (w/ WASI)")
- Hono works with WASI-enabled WebAssembly (StarlingMonkey + `componentize-js` + `jco` / `@bytecodealliance/jco-std`); no starter is available per the docs.

### Tencent CloudBase
Source: https://hono.dev/llms-full.txt ("Tencent CloudBase")
- HTTP Cloud Functions must listen on port 9000 (`serve({ fetch: app.fetch, port: 9000 })`). Needs an executable `scf_bootstrap` (LF line endings) whose Node path matches the function runtime (docs: Node.js 20.19). Deploy: `tcb fn deploy <function-name> --httpFn`.
