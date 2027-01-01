# Contributing

## Commit messages

This repo uses [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<optional scope>): <short imperative summary>

<optional body: what changed and why>
```

Types:

| Type | Use for |
| --- | --- |
| `init` | the very first commit |
| `feat` | a new feature or user-visible capability |
| `fix` | a bug fix |
| `style` | look and layout (no behaviour change) |
| `perf` | speed or smoothness improvements |
| `refactor` | code changes that don't change behaviour |
| `docs` | README, guides, comments |
| `test` | adding or changing tests |
| `build` | build, packaging and tooling |
| `ci` | GitHub workflows and repository automation (`.github/workflows/`, `dependabot.yml`) |
| `chore` | everything else (version bumps, housekeeping) |

Scopes in use: `readme`, or the launcher changed (`ps1`, `bat`, `py`, `sh`).
Keep the subject lowercase, under ~72 characters, without a trailing full stop.
Write in British English (behaviour, colour, licence) and dates as 1 December 2026.

## Pull requests

Open a pull request against `master` and fill in the template: summary, changed files, why, impact and testing.
Tick only the checks you actually ran.

Pull requests are squash-merged, so the title becomes the commit message: write it as a Conventional Commit too. Keep a
bug fix in its own `fix:` pull request.

## Before committing

Run the same checks as CI:

```bash
python -m unittest discover -s tests -v
ruff check --select E4,E7,E9,F,I,BLE,SIM,PLW1510 start_minecraft.py tests tools
shellcheck start_minecraft.sh
```

The PowerShell and batch launcher tests run only on Windows, and are skipped elsewhere.
