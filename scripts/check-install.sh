#!/usr/bin/env bash
# Exercise the wheel rebuilt from the sdist in a disposable installation.
set -eu
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
unset PYTHONPATH
python3 -m build --outdir "$work/dist"
python3 -m venv "$work/env"
cd "$work"
. env/bin/activate
set -- dist/*.whl
python -m pip install "$1[pytest]"
python -m pip check
tar -xzf dist/*.tar.gz
prefix=$(python -IB -c 'import undertow.javascript as js; print(js.__path__[0])')
(cd "$prefix" && npm ci --ignore-scripts --no-audit)
python -IB undertow-*/tests/installed_cli.py -v
