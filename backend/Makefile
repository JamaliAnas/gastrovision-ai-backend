PYTHON=python

.PHONY: test audit ci

test:
	$(PYTHON) -m pytest

audit:
	@if command -v pip-audit > /dev/null 2>&1; then pip-audit; else echo "pip-audit not installed; skipping"; fi

sast:
	@if command -v bandit > /dev/null 2>&1; then bandit -q -r . || exit 1; else echo "bandit not installed; skipping"; fi

ci: test audit sast
