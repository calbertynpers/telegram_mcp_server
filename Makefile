.PHONY: venv

venv:
	uv sync && chflags -R nohidden .venv
