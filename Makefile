.PHONY: run test

test:
	pytest -v

run:
	pytest -v && python -m src.main
	