# TypeScript / JavaScript

Globs: `**/*.{ts,tsx,js,jsx,mts,cts}`. Exclude: `**/node_modules/**`, `**/dist/**`, `**/build/**`,
`**/*.d.ts`. Roots: `package.json`.

| Check | Command (`post`) | Needs | Rung | Default |
| :-- | :-- | :-- | :-- | :-- |
| formatted (prettier) | `{"run": "cd {root} && npx --no-install prettier --list-different {file}", "failOnOutput": true}` | prettier in `devDependencies` + config | 4 | on if config exists |
| formatted (biome) | `cd {root} && npx --no-install biome format {file}` | `biome.json` | 4 | on if config exists |
| lint | `cd {root} && npx --no-install eslint {file}` | `eslint.config.*` | 4 | on if config exists |
| types | `"lsp": "typescript-lsp", "lspBinary": "typescript-language-server"` on the language, and `claude plugin install typescript-lsp@claude-plugins-official` | `typescript-language-server` on PATH | B+ | install |
| whole-project typecheck | `tsc --noEmit -p {root}` | `tsconfig.json` | 3 (gate, too slow per edit) | gate |

`--no-install` makes a missing tool fail loudly instead of downloading one; a check that would
run against nothing is not offered.

Refuse rules commonly ruled on:

| Rule | `refuse` entry |
| :-- | :-- |
| No `any` | `{"pattern": ":\\s*any\\b|<any>|as any\\b", "selftest": "const x: any = 1"}` |
| No `console.log` in src | `{"pattern": "\\bconsole\\.log\\(", "selftest": "console.log(x)"}` scoped by `paths: ["src/**/*.ts"]` |
| No `// @ts-ignore` | `{"pattern": "@ts-ignore", "selftest": "// @ts-ignore"}` |
| No `eslint-disable` | `{"pattern": "eslint-disable", "selftest": "// eslint-disable-next-line"}` |
| No default exports | `{"pattern": "^export default\\b", "selftest": "export default x"}` |

Prose (`rules/typescript.md`, `paths: "**/*.{ts,tsx}"`): import order, module boundaries,
naming, when to reach for a type vs an interface.
