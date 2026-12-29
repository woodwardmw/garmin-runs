PY = .venv/bin/python
DATA_REPO ?= https://github.com/woodwardmw/garmin-runs-data.git

.PHONY: setup data sync import save rebuild dashboard open

# After a run, plug in the watch, then: make sync
sync: import save dashboard open

# New machine: make setup data rebuild dashboard
setup:
	python3 -m venv .venv
	$(PY) -m pip install -q -r requirements.txt

data:
	test -d data/.git || git clone $(DATA_REPO) data

# From the watch, or from an export: make import FROM=~/Downloads/export.zip
import:
	$(PY) import_fit.py $(FROM)

# Commit and push new .fit files to the private data repo
save:
	cd data && git add fit && (git diff --cached --quiet || (git commit -q -m "Add activities" && git push -q && echo "Pushed new activities"))

# Recreate data/runs.db from the .fit files
rebuild:
	rm -f data/runs.db
	$(PY) import_fit.py data/fit

dashboard:
	$(PY) build_dashboard.py

open:
	xdg-open dashboard.html >/dev/null 2>&1 &
