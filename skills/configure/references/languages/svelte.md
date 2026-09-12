# Svelte

Globs: `**/*.svelte`. Exclude: `**/node_modules/**`, `**/.svelte-kit/**`, `**/build/**`. Roots:
`package.json`. Loads alongside `typescript.md` when both are present; `<script lang="ts">`
blocks are TypeScript but live in `.svelte` files, so the Svelte language must own the glob.

| Check | Command (`post`) | Needs | Rung | Default |
| :-- | :-- | :-- | :-- | :-- |
| formatted | `{"run": "cd {root} && npx --no-install prettier --list-different {file}", "failOnOutput": true}` | prettier + `prettier-plugin-svelte` | 4 | on if config exists |
| lint | `cd {root} && npx --no-install eslint {file}` | `eslint-plugin-svelte` in `eslint.config.*` | 4 | on if config exists |
| component types | `cd {root} && npx --no-install svelte-check --threshold error` | `svelte-check` | 3 (gate; whole project) | gate |
| types in `<script>` | LSP plugin `typescript-lsp@claude-plugins-official` | | 5 | install (partial: TS server sees `.ts`, not `.svelte`) |

There is no official Svelte code-intelligence plugin as of 2.1.269; `svelte-language-server` can
be wired with a custom `.lsp.json` (see plugins-reference). Until then `svelte-check` in the
gate is the type rung.

Refuse rules commonly ruled on (Svelte 5):

| Rule | `refuse` entry |
| :-- | :-- |
| No legacy `export let` props | `{"pattern": "^\\s*export let\\b", "reason": "Svelte 5: use $props()", "selftest": "export let name"}` |
| No `$:` reactive statements | `{"pattern": "^\\s*\\$:", "reason": "Svelte 5: use $derived / $effect", "selftest": "$: double = n * 2"}` |
| No `on:click` directives | `{"pattern": "\\bon:[a-z]+=", "reason": "Svelte 5: use onclick={}", "selftest": "<button on:click={f}>"}` |
| No `<style>` with global | `{"pattern": ":global\\(", "selftest": ":global(body)"}` |

Prose (`rules/svelte.md`, `paths: "**/*.svelte"`): runes conventions, component size, where
state lives.
