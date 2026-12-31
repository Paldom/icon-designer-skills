.PHONY: check validate lint evals test hooks live release-check

## check: run every quality gate (what CI runs)
check: validate lint evals test

## validate: validate SKILL.md files, evals, security rules, and plugin manifests
validate:
	python3 scripts/validate_skills.py

## lint: ruff over the Python in this repo (config: ruff.toml)
#  uvx runs the pinned version with no local install; a PATH ruff is the fallback
#  and refuses to run if it is the wrong version (required-version in ruff.toml).
lint:
	@if command -v uvx >/dev/null 2>&1; then \
		uvx --from 'ruff==0.17.6' ruff check . && uvx --from 'ruff==0.17.6' ruff format --check .; \
	else \
		ruff check . && ruff format --check .; \
	fi

## evals: score every trigger case against every description (routing + ratchet)
#  --min-rank1 is the checked-in ratchet floor: raise it deliberately as the
#  number improves, never lower it to get green. Add the flag once the repo has
#  a few skills and a number worth defending.
evals:
	python3 scripts/run_evals.py

## test: self-checks for the scorer, the security rules and the bundled scripts
test:
	python3 scripts/test_run_evals.py
	python3 scripts/test_validate_skills.py
	python3 scripts/test_live_evals.py
	for script in skills/*/scripts/*.py; do python3 $$script --selfcheck || exit 1; done

## live: measure every skill against a real agent — routing, then outcome
#  Needs a logged-in `claude` CLI and spends quota, so it is never part of `check`
#  and never runs in CI. Appends to skills/<name>/evals/evidence.jsonl.
live:
	@python3 scripts/live_evals.py route; r=$$?; \
	python3 scripts/live_evals.py lift; l=$$?; \
	exit $$(( r > l ? r : l ))

## release-check: the gate, plus current and passing live evidence for every skill
release-check: check
	python3 scripts/live_evals.py status --require

## hooks: install the commit-time layer (pre-commit + pre-push)
hooks:
	pre-commit install --install-hooks
