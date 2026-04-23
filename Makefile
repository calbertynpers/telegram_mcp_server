.PHONY: venv install

venv:
	uv sync && chflags -R nohidden .venv

# Non-editable install — recommended for MCP client use on macOS.
# Copies the package into site-packages so there is no .pth dependency
# and the UF_HIDDEN / Python 3.14 interaction cannot break imports.
install:
	uv sync && .venv/bin/pip install . && chflags -R nohidden .venv 2>/dev/null || true
