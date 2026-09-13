# Python

Globs: `**/*.py`. Exclude: `**/.venv/**`, `**/venv/**`, `**/__pycache__/**`, `**/migrations/**`.
Roots: `pyproject.toml`, `setup.py`, `requirements.txt`.

| Check | Command (`post`) | Needs | Rung | Default |
| :-- | :-- | :-- | :-- | :-- |
| lint | `cd {root} && ruff check {file}` | `ruff` | 4 | on if ruff config exists |
| formatted | `cd {root} && ruff format --check {file}` | `ruff` | 4 | on if ruff config exists |
| types | `"lsp": "pyright-lsp", "lspBinary": "pyright-langserver"` on the language, and `claude plugin install pyright-lsp@claude-plugins-official` | `pyright-langserver` on PATH | B+ | install |
| types (whole project) | `cd {root} && mypy {pkg}` or `pyright` | config | 3 (gate) | gate |

Refuse rules commonly ruled on:

| Rule | `refuse` entry |
| :-- | :-- |
| No bare `except:` | `{"pattern": "^\\s*except\\s*:", "selftest": "except:"}` |
| No `print(` in library code | `{"pattern": "^\\s*print\\(", "selftest": "print(x)"}` scoped by `paths` |
| No `import *` | `{"pattern": "^\\s*from\\s+\\S+\\s+import\\s+\\*", "selftest": "from os import *"}` |
| No `# type: ignore` | `{"pattern": "#\\s*type:\\s*ignore", "selftest": "x = 1  # type: ignore"}` |
| No `subprocess` with `shell=True` | `{"pattern": "shell\\s*=\\s*True", "selftest": "subprocess.run(c, shell=True)"}` |

Prose (`rules/python.md`, `paths: "**/*.py"`): docstring policy, dataclass vs pydantic,
how tests are named.
