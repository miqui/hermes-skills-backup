# Migration and Toolchain Selection

> **Scope:** Inspect the repository before changing its compiler, module, package-manager, linter, formatter, or test-runner configuration. This is a decision guide, not a mandate to adopt pnpm, Vite, Vitest, Prettier, or a particular Node version.

## When to Read This

Read this when incrementally migrating JavaScript to TypeScript, moving CommonJS to ESM, or deciding which TypeScript configuration shape matches an existing project.

## Incremental JavaScript Migration

Prefer a reversible, file-by-file migration over a large rename-only conversion.

1. **Prepare:** add a `tsconfig` that includes the intended source files. During the transition, `allowJs: true` and `checkJs: false` can permit JavaScript and TypeScript to coexist.
2. **Convert behaviorally isolated modules:** rename one module, resolve its errors, and run the relevant tests before proceeding.
3. **Use JSDoc as a bridge:** type JavaScript that cannot yet be converted, especially public functions and data boundaries.
4. **Tighten in stages:** enable `noImplicitAny`, then null checking, then `strict`; consider `noUncheckedIndexedAccess` and `exactOptionalPropertyTypes` after the codebase is ready.
5. **Remove transition settings:** do not leave `allowJs`, broad suppressions, or `skipLibCheck` enabled merely because they made the first migration pass easier.

```js
/**
 * @template TValue
 * @param {TValue[]} values
 * @returns {TValue | undefined}
 */
export function first(values) {
	return values[0];
}
```

## CommonJS to ESM

Adopt ESM only after checking package consumers, test runners, bundlers, and Node/runtime support.

- Set `"type": "module"` in `package.json` when the package is intentionally ESM.
- Replace `require`/`module.exports` with `import`/`export`.
- For Node-aware ESM resolution, use `.js` runtime extensions in relative TypeScript imports when the project’s module-resolution mode requires them.
- Do not apply `.js` extension rules to bundler-managed aliases or a repository whose existing module strategy differs.

## Choose the Configuration Shape From the Runtime

| Project type | Typical direction | Verify first |
| --- | --- | --- |
| Browser/bundler application | `moduleResolution: "bundler"`, DOM libraries, `jsx: "react-jsx"` only for React | Bundler, framework, browser targets, alias support |
| Node ESM service/library | `module` and `moduleResolution` set to `NodeNext` | Node version, package `type`, publish format, relative-import rules |
| Library | Declarations and maps may be emitted | Package exports, bundler/transpiler, consumer expectations |
| Monorepo | Project references may help, but add only when the build graph needs them | Workspace scripts, package boundaries, build cache strategy |

Use the templates in this skill only as starting points. Preserve existing project settings where they encode runtime compatibility.

## Toolchain Checks

Before adding or changing a tool, inspect:

- `package.json` scripts and package-manager lockfile
- TypeScript version and existing `tsconfig*` files
- the active Node/runtime version and deployment target
- lint, formatting, and test configuration
- CI commands and generated-output expectations

Do not copy a configuration just because it is newer or labeled “enterprise.” A strict compiler option or type-aware ESLint rule is valuable only if its runtime assumptions, performance cost, and migration impact are understood.

## TypeScript 6 and 7

> Verified 2026-12-25 by running `tsc` 6.0.3 and 7.1.2 on fixtures, plus the TypeScript 6.0, 7.0, and 7.1 release posts and typescript-eslint's docs. Check the repository's installed `typescript` version first; everything here is conditional on it.

**What each version is.** 6.0 is the last JavaScript-based compiler: it keeps the 5.9 API and turns options that 7.0 removes into deprecation errors. 7.x is the native Go port. 7.0 shipped with no JS API; 7.1 added a new, different one. Per the 7.0 post, code that compiles cleanly on 6.0 (with `stableTypeOrdering` on and no `ignoreDeprecations`) should compile identically on 7.x.

**Upgrade order.** Move to 6.0 first, fix deprecations without `"ignoreDeprecations": "6.0"`, then move to 7. The setting only silences 6.0; 7.1.2 still rejects `baseUrl` with `ignoreDeprecations` set (TS5102).

### Removed options and values

Each is a deprecation error in 6.0.3 (TS5101 option / TS5107 value) and a removal error in 7.1.2 (TS5102 / TS5108). Both observed.

| Removed | Use instead |
| --- | --- |
| `baseUrl` | Drop it; write the prefix into each `paths` target (`"@/*": ["./src/*"]`). If it was a lookup root, add `"*": ["./src/*"]`. |
| `moduleResolution: node` / `node10` / `classic` | `bundler` (bundled code) or `nodenext` (code Node runs directly) |
| `module: amd`, `umd`, `system`, `none` | `esnext` or `preserve` with a bundler; `nodenext` for Node |
| `target: es5` | `es2015` or newer, or an external transpiler |
| `downlevelIteration`, `outFile` | A bundler or other tool |
| `esModuleInterop: false`, `allowSyntheticDefaultImports: false`, `alwaysStrict: false` | Delete them; the safe behavior is always on |

`import ... asserts {}` fails to parse; use `with {}`. The `module` keyword for namespaces is still reported (TS1540); use `namespace`.

### Changed defaults (6.0 and 7.x)

| Option | New default | Effect |
| --- | --- | --- |
| `strict` | `true` | Set `strict: false` explicitly to keep the old behavior |
| `module` | `esnext` | |
| `target` | newest stable ES year (`es2025` on 6.0.3, `es2026` lib on 7.1.2) | Floats between releases; pin `target` and `lib` for a known runtime |
| `types` | `[]` | No `@types/*` globals load. `process` fails with TS2591 until `"types": ["node"]`. `["*"]` restores the old behavior (not recommended) |
| `rootDir` | the `tsconfig.json` directory | Emit that used to infer `./src` now fails with TS5011; set `"rootDir": "./src"` |
| `noUncheckedSideEffectImports` | `true` | `import "./x.css"` needs a resolvable file or ambient `declare module "*.css"` (TS2882) |
| `libReplacement` | `false` | |
| `stableTypeOrdering` | `true`; cannot be disabled in 7 | Type and declaration-emit ordering can differ from 6 |

Not verified by fixture: `libReplacement` and `stableTypeOrdering` (release notes only). `strict`, `types`, `rootDir`, and side-effect imports were reproduced identically on both compilers.

### CLI and tooling changes

- `tsc src/a.ts` when a `tsconfig.json` is present fails with TS5112 on 6.0.3 and 7.1.2 unless `--ignoreConfig` is passed. Use `tsc -p .` or `tsc --ignoreConfig file.ts`.
- New 7.x flags: `--checkers`, `--builders`, `--singleThreaded`. Defaults are 4 checkers; differing checker counts may surface order-dependent results, so pin one value across CI and local runs. These come from the 7.0 post; not exercised here.
- The binary is still `tsc`, but `typescript@7` does **not** expose the old programmatic API: `require("typescript")` returns 2 keys and no `createProgram` on 7.1.2, while 6.0.3 returns the full API (observed).
- 7.1.2 exports a new API as sub-paths (`typescript/sync`, `typescript/async`, `typescript/ast`, `typescript/fs`, …; observed in its `exports`). They do not exist in 6.0.3. Tools written for `import ts from "typescript"` must be updated for it or kept on 6.

### typescript-eslint and other API consumers

State on 2026-12-25 (typescript-eslint 8.77.0, peer `typescript >=4.8.4 <6.1.0`, ESLint `^8.57 || ^9 || ^10`):

- With `typescript` resolving to 7.1.2, ESLint fails at config load: `typescript-eslint does not support TS 7.0` (reproduced). npm may also refuse to install because of the peer range (reported in typescript-eslint#12518).
- **Supported default: lint against the TypeScript 6 API.** The TypeScript team ships `@typescript/typescript6`, which re-exports the 6.0 API and a `tsc6` binary, and recommends npm aliases because tools import `typescript` by name (TypeScript 7.0 post). Alias `typescript` to it and give TS 7 its own name:

  ```json
  {
    "devDependencies": {
      "typescript": "npm:@typescript/typescript6@^6.0.2",
      "@typescript/native": "npm:typescript@^7.1.2"
    }
  }
  ```

  `npx tsc` then runs 7.x (the `@typescript/native` package provides `tsc`), `npx tsc6` runs 6.x, and ESLint loads 6.x. Verified 2026-12-25 with this alias install: `tsc` printed `Version 7.1.2`, `tsc6` printed `Version 6.0.3`, both compilers gave the same diagnostics with the tsconfig template, and ESLint gave the same 11 findings as a TS 6-only install.
- **Experimental native backend (opt-in).** typescript-eslint's parser can read types from the 7.1 compiler: `parserOptions: { projectService: { EXPERIMENTAL_backend: 'tsgo' } }`. It requires classic TypeScript 6 installed side by side, `@typescript/native` aliased to a TS 7.1 build, Node that can `require()` ES modules, and `projectService` (not `project`/`programs`). It does not yet support `extraFileExtensions`, `allowDefaultProject`, or `defaultProject`. The docs show a nightly alias (`>=7.1.0-dev.20261009.1`); typescript-eslint#13457 (formal 7.1 support) was still open on 2026-12-24. Observed: with `@typescript/native` = 7.1.2 the backend loaded and matched the classic findings on a small fixture; without it the run failed with `The experimental tsgo backend could not be loaded`. Performance is reported to be slower than classic on larger projects (typescript-eslint PR #12803, issue #13151), so measure before adopting. Do not make it the default.
- `onUnsupportedTypeScriptVersion` only controls a version warning; it does not supply the missing API, so do not use it to work around TS 7.
- Other tools that import `typescript` (doc generators, codemods, test transformers, framework checkers) were not checked here; confirm each tool's TS 7 status, or keep it on the TS 6 alias.

### Migration checklist

1. Read `typescript` and `typescript-eslint` versions from the lockfile; list every tool that imports `typescript`.
2. Upgrade to 6.0.x, run `tsc -p .`, fix TS5101/TS5107 and the default changes above (`types`, `rootDir`, side-effect imports) without `ignoreDeprecations`.
3. Keep ESLint/typed-lint tooling on the TS 6 API (alias above) and run type-checking on 7.x.
4. Run `tsc -p .` and lint in CI; compare diagnostics between 6 and 7 before deleting the 6 alias.