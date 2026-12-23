# Contributing

Thanks for helping improve Icon Designer Skills! This repo distributes Agent Skills, so the
bar is: every skill must trigger reliably, do one thing well, and pass the validator.

## Proposing a skill

Open a [skill proposal issue](https://github.com/Paldom/icon-designer-skills/issues/new?template=skill_proposal.md)
first for anything non-trivial. Say what the skill does, when it should trigger, when it should
NOT trigger, and what Claude currently gets wrong without it ("a good skill is a scar,
not a resume" — if you can't name the failure it fixes, it probably shouldn't exist).

## Authoring workflow (eval-first)

1. Read [docs/skill-authoring.md](docs/skill-authoring.md) and [docs/evals.md](docs/evals.md).
2. Scope **one** purpose per skill. Split anything broader.
3. Write trigger evals **before** the skill body: `skills/<name>/evals/evals.json`
   with ≥8 should-trigger and ≥8 should-not-trigger prompts, and quality cases that
   carry deterministic `checks`.
4. Draft `skills/<name>/SKILL.md`. Frontmatter rules that break silently if violated:
   - `name`: kebab-case, must equal the folder name.
   - `description`: **single line** (no YAML `|`/`>` block scalars — they silently
     disable the skill), third person, states what it does + when to use it + when not.
5. Validate: `make check` (also runs on every file write via hooks, and in CI).
6. Measure it against a real agent: `python3 scripts/live_evals.py route --skill <name>`
   and `lift --skill <name>` ([docs/evals.md](docs/evals.md)). Include the resulting
   `evals/evidence.jsonl`. Changing an existing skill? It goes through `compare`.
7. Update the README skill catalog table and `CHANGELOG.md`.

If you work with Claude Code in this repo, the bundled `add-skill` skill walks
these steps for you.

## Pull requests

- One skill (or one focused change) per PR; keep diffs reviewable.
- CI must be green — `make check` locally reproduces it.
- Never commit `.local/` content or use `git commit --no-verify` (a hook blocks it
  for agent sessions; reviewers will bounce it for humans).
- Fill in the PR template checklist.

**Reviewing PRs safely:** this repo ships executable enforcement (`.claude/` hooks
run in any Claude Code session here; `make check` runs `scripts/`). Review diffs to
`.claude/**`, `scripts/**`, `Makefile`, and `.github/workflows/**` **in the GitHub
UI before checking out a PR branch** and starting Claude Code or running `make`.
These paths are CODEOWNERS-protected; maintainers should also enable a ruleset on
`main` (require PR + **code-owner review** + the `validate` check, block force
pushes) — CODEOWNERS does nothing until the ruleset requires code-owner review,
and client-side hooks are convenience; the ruleset is the real gate.

## Local development

`make check` is the whole gate: validator (frontmatter, evals, security rules,
manifests) → ruff → trigger-eval scoring → self-checks.

**Everything this repo ships stays Python 3.10+ stdlib-only** — skills run on other
people's machines after `npx skills add`, so a runtime dependency is not ours to
add. Linting and hooks are dev tooling, pinned in `requirements-dev.txt`, and
`make check` runs ruff through `uvx` so no local install is required.

Optional but recommended, once per clone:

```bash
make hooks      # pre-commit install --install-hooks
```

That adds the commit-time layer (hygiene, ruff, private-key detection) and a
pre-push `make check`. It is convenience, not enforcement — `--no-verify` bypasses
it silently, which is why CI runs every one of the same checks.
