#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/share/pipx/venvs/ansible/bin:$HOME/.local/bin:$PATH"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"

# OneDrive/WSL paths are world-writable; ansible.cfg in this dir is ignored.
export ANSIBLE_ROLES_PATH="$ROOT/roles"
export ANSIBLE_COLLECTIONS_PATH="$HERE/collections"
export ANSIBLE_HOST_KEY_CHECKING=False
export ANSIBLE_RETRY_FILES_ENABLED=False
export ANSIBLE_GATHERING=explicit
export PHASE0_STATE_DIR="$HERE/.state"

rm -rf .state /tmp/mssql_phase0_reports
mkdir -p .state

echo "===== ansible-core version"
ansible --version | head -2
echo "COLLECTIONS_PATH=$ANSIBLE_COLLECTIONS_PATH"
echo "ROLES_PATH=$ANSIBLE_ROLES_PATH"

echo "===== YAML parse (role + playbooks + phase0 tests)"
python3 - <<'PY'
import pathlib, sys, yaml
root = pathlib.Path('.').resolve().parents[1]
paths = list((root / 'roles' / 'mssql_patch').rglob('*.yml'))
paths += list((root / 'playbooks').glob('*.yml'))
paths += list(pathlib.Path('.').glob('*.yml'))
bad = 0
for p in paths:
    try:
        yaml.safe_load(p.read_text(encoding='utf-8'))
    except Exception as e:
        bad += 1
        print('FAIL', p, e)
print(f'parsed={len(paths)} failures={bad}')
sys.exit(1 if bad else 0)
PY

echo "===== syntax-check production playbooks"
ansible-playbook --syntax-check -i inventory.ini "$ROOT/playbooks/mssql_patch.yml"
ansible-playbook --syntax-check -i inventory.ini "$ROOT/playbooks/mssql_precheck.yml"

echo "===== Precheck OK (production role, execute_patch=false)"
ansible-playbook -i inventory.ini test_precheck_ok.yml --limit h_precheck_ok

echo "===== Precheck guard refuses execute_patch=true"
set +e
ansible-playbook -i inventory.ini "$ROOT/playbooks/mssql_precheck.yml" \
  --limit h_precheck_ok \
  -e mssql_execute_patch=true \
  -e mssql_kb_id=KB5041321 \
  -e mssql_sql_product_major_version=16 \
  -e mssql_servicing_branch=CU \
  -e mssql_target_build=16.0.4135.4 \
  -e mssql_installer_filename=sqlserver2022-cu.exe \
  -e mssql_installer_sha256=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa \
  -e mssql_installer_source_location='C:\mock' \
  > /tmp/phase0_guard.out 2>&1
rc=$?
set -e
if [[ $rc -eq 0 ]]; then
  echo 'FAIL: precheck guard allowed remediation'
  cat /tmp/phase0_guard.out
  exit 1
fi
grep -E 'cannot run remediation|Refuse remediation|Assertion failed|mssql_execute_patch' /tmp/phase0_guard.out | head -8
echo "PRECHECK_GUARD_OK (rc=$rc)"

echo "===== Real role Phase 0 scenarios"
LIMIT='h_already_compliant,h_already_compliant_pending,h_install_rc0,h_install_rc3010,h_install_rc1603,h_stage_fail_pending,h_postcheck_fail'
ansible-playbook -i inventory.ini test_role_phase0.yml --limit "$LIMIT"

echo "===== Wrapper unit test note"
echo "WRAPPER_TEST: run on Windows host via tests/phase0/test_wrapper_exit.ps1 (not executed in WSL)"

echo "===== ansible-core 2.18/2.19"
echo "NOT_AVAILABLE: only ansible-core $(ansible --version 2>/dev/null | sed -n 's/.*core \([0-9.]*\).*/\1/p' | head -1) is installed in this environment"

echo "PHASE0_FINAL_OK"
