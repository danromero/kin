.PHONY: setup test leaks check
setup:
	git config core.hooksPath .githooks
	@echo "Hooks enabled. If you keep a family folder, run: git config kin.family PATH"
test:
	@cd tests && ls test_*.py | sed 's/\.py$$//' | xargs -P 6 -n 1 python3 -m unittest -q
leaks:
	python3 scripts/leaks.py files
check: leaks test
