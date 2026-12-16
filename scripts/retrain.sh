#!/usr/bin/env bash
# Run only in a clean, isolated candidate worktree with offline dependencies installed.
set -eu
export PYTHONPATH=src OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1
mkdir -p artifacts reports/eda
python scripts/prepare.py "$1"
python scripts/eda.py
python scripts/candidates.py
python scripts/context_model.py "$1"
python scripts/select_release.py
python scripts/package_release.py
python - <<'PY'
import json, subprocess
current=json.loads(subprocess.check_output(['git','show','HEAD:reports/release.json']))
candidate=json.load(open('reports/release.json'))
baseline=json.loads(subprocess.check_output(['git','show','HEAD:reports/validation.json']))[current['champion']]
challenger=json.load(open('reports/validation.json'))[candidate['champion']]
assert candidate['dataset']==current['dataset'], "New dataset requires a paired baseline re-evaluation"
if challenger['cost']>baseline['cost'] or challenger['brier']>baseline['brier']:
 raise SystemExit('Regression on selection window. Keep incumbent.')
print('Candidate only. Review calibration and slices, assign a new immutable version and run integration tests before promotion.')
PY
