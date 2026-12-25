// Optional type-aware ESLint flat-config baseline for a TypeScript project.
// Verified with ESLint 10.17.0, typescript-eslint 8.77.0, TypeScript 6.0.3.
// `defineConfig` requires ESLint 9.22 or newer.
// typescript-eslint needs the TypeScript 6 API (peer range <6.1.0). For a
// TypeScript 7 project see references/migration-and-toolchain.md.
// Install and version the packages in the target repository before using it.
import eslint from '@eslint/js';
import { defineConfig, globalIgnores } from 'eslint/config';
import tseslint from 'typescript-eslint';
import { dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const tsconfigRootDir = dirname(fileURLToPath(import.meta.url));

export default defineConfig(
  globalIgnores(['dist/**', 'build/**', 'coverage/**']),
  // Applies to JavaScript too. Declare the runtime globals JS files use.
  eslint.configs.recommended,
  {
    // Type-aware rules only for TypeScript. Every matched file must belong to
    // a tsconfig (or be listed in projectService.allowDefaultProject).
    files: ['**/*.{ts,tsx,mts,cts}'],
    extends: [
      tseslint.configs.strictTypeChecked,
      tseslint.configs.stylisticTypeChecked,
    ],
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir,
      },
    },
    rules: {
      '@typescript-eslint/no-unused-vars': ['error', {
        argsIgnorePattern: '^_',
        varsIgnorePattern: '^_',
      }],
      '@typescript-eslint/consistent-type-imports': ['error', {
        prefer: 'type-imports',
        fixStyle: 'inline-type-imports',
      }],
      // The stylistic preset defaults to `interface`; this skill uses `type`.
      '@typescript-eslint/consistent-type-definitions': ['error', 'type'],
      '@typescript-eslint/no-floating-promises': 'error',
      '@typescript-eslint/no-misused-promises': 'error',
      '@typescript-eslint/await-thenable': 'error',
      '@typescript-eslint/prefer-nullish-coalescing': 'error',
      '@typescript-eslint/prefer-optional-chain': 'error',
      '@typescript-eslint/consistent-type-assertions': ['error', {
        assertionStyle: 'as',
        objectLiteralTypeAssertions: 'never',
      }],
      '@typescript-eslint/naming-convention': ['error', {
        selector: 'typeAlias',
        format: ['PascalCase'],
      }],
    },
  },
);
