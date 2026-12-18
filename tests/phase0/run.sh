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
  -e mssql_patch_source=executable \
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

echo "===== Remediation disabled by default"
ansible-playbook -i inventory.ini test_execute_default.yml --limit h_install_rc0

echo "===== Real role Phase 0/1 scenarios"
LIMIT='h_already_compliant,h_already_compliant_pending,h_install_rc0,h_install_rc3010,h_install_rc1603,h_stage_fail,h_stage_fail_pending,h_postcheck_fail,h_probe_fail,h_unknown_version,h_clustered,h_pending_malformed,h_reboot_unauthorized'
ansible-playbook -i inventory.ini test_role_phase0.yml --limit "$LIMIT"

echo "===== Failed host produces reporting then failed job status"
rm -rf /tmp/mssql_phase0_fail_gate_reports
set +e
ansible-playbook -i inventory.ini test_job_fail_gate.yml --limit h_install_rc1603 \
  > /tmp/phase1_fail_gate.out 2>&1
fail_gate_rc=$?
set -e
if [[ "${fail_gate_rc}" -eq 0 ]]; then
  echo 'FAIL: job fail gate allowed failed host to succeed'
  cat /tmp/phase1_fail_gate.out
  exit 1
fi
grep -E 'Fail closed|PATCH_INSTALL_FAILED|Assert reporting completed' /tmp/phase1_fail_gate.out | head -12
if ! compgen -G /tmp/mssql_phase0_fail_gate_reports/*.json >/dev/null; then
  echo 'FAIL: report artifact missing before fail gate'
  exit 1
fi
echo "JOB_FAIL_GATE_OK (rc=${fail_gate_rc}, report present)"

echo "===== Phase 2 WSUS resolve and source selection"
WSUS_LIMIT='h_wsus_valid,h_wsus_windows_kb,h_wsus_wrong_major,h_wsus_wrong_branch,h_wsus_ambiguous,h_wsus_extra_unexpected,h_wsus_missing_meta,h_wsus_malformed_meta,h_wsus_search_fail,h_wsus_search_partial,h_wsus_zero,h_wsus_no_categories,h_wsus_branch_ambiguous,h_wsus_gdr_ok,h_wsus_compliant,h_wsus_compliant_probe_fail,h_wsus_exec_blocked,h_pre_reboot_unauth,h_invalid_source,h_bad_window'
ansible-playbook -i inventory.ini test_wsus_phase2.yml --limit "$WSUS_LIMIT"

echo "===== Phase 3 WSUS controlled installation"
WSUS3_LIMIT='h_wsus3_success,h_wsus3_reresolve_drift,h_wsus3_unexpected_install,h_wsus3_install_fail,h_wsus3_window_expired,h_wsus3_window_short,h_wsus3_no_change_auth,h_wsus3_unauthorized_host,h_wsus3_reboot_auth,h_wsus3_reboot_unauth,h_wsus3_postcheck_fail,h_wsus3_compliant,h_wsus3_no_exe_fallback,h_wsus3_malformed_install,h_wsus3_installed_false,h_wsus3_gdr_ok,h_wsus3_kill_switch,h_wsus3_fact_override,h_wsus3_fact_started_at,h_wsus3_fact_bypass,h_wsus3_fact_host_result'
ansible-playbook -i inventory.ini test_wsus_phase3.yml --limit "$WSUS3_LIMIT"

echo "===== Wrapper unit test note"
echo "WRAPPER_TEST: run on Windows host via tests/phase0/test_wrapper_exit.ps1 (not executed in WSL)"

echo "===== ansible-core 2.18/2.19"
echo "NOT_AVAILABLE: only ansible-core $(ansible --version 2>/dev/null | sed -n 's/.*core \([0-9.]*\).*/\1/p' | head -1) is installed in this environment"

echo "PHASE0_FINAL_OK"
