# This project's own make targets (seeded by template-core; ours to change).
# `presets-check` is what this repository checked before it joined the template. It runs on the host, because it needs a GitHub token.
HOST_TARGETS += presets-check release

# One pinned Node for every npx here and in CI (the host's may be older than Renovate supports),
# with its own npm cache so native modules built for another Node are never reused.
export NPX := uvx --from nodejs-wheel==24.19.0 npx --yes --cache $(HOME)/.cache/config-renovate/npm

presets-check: ## host: Renovate's validator over the presets, the owner check and tests, then real Renovate resolving them (needs a GitHub token)
	$(NPX) --package renovate@44.257.5 -- renovate-config-validator --strict --no-global default.json5 project.json5 renovate.json5
	python3 tools/owner.py check
	python3 -m unittest discover -s tools -p 'test_*.py'
	python3 tools/resolve_presets.py

release: ## host: tag a green main whose presets changed (`dk release tag`): VERSION=vX.Y.Z [ARGS=--dry-run]
	$(if $(VERSION),,$(error VERSION is required, e.g. make release VERSION=v1.0.0))
	python3 tools/dev.py dk release tag $(VERSION) $(ARGS)
