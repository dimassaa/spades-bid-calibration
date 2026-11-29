PYTHON ?= .venv/bin/python
UV ?= uv
ARTIFACTS ?= $(shell if [ -f artifacts/manifest.json ]; then echo artifacts; else echo artifacts/smoke; fi)
export MPLBACKEND := Agg
export PYTHONHASHSEED := 0

.PHONY: setup test smoke full verify report figures reproduce pilot clean

setup:
	$(UV) venv --python 3.12 --allow-existing .venv
	$(UV) pip install --python $(PYTHON) -e ".[dev]"

test:
	$(PYTHON) -m pytest -q

smoke:
	$(PYTHON) -m spadescal.cli run --smoke --workers 1 --out artifacts/smoke

full:
	$(PYTHON) -m spadescal.cli run --full --workers 12 --out artifacts

figures:
	$(PYTHON) -m spadescal.figures --in $(ARTIFACTS)/summaries --out $(ARTIFACTS)/figures

verify:
	$(PYTHON) scripts/verify.py --artifacts $(ARTIFACTS)

report:
	$(PYTHON) scripts/build_report.py --artifacts $(ARTIFACTS) --out reports

reproduce: full verify figures report

pilot:
	$(PYTHON) scripts/pilot_power.py --boards 300 --out artifacts_pilot

clean:
	rm -rf artifacts/smoke artifacts_pilot .pytest_cache
