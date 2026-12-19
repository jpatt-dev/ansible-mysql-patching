#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/share/pipx/venvs/ansible/bin:$HOME/.local/bin:$PATH"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export ANSIBLE_ROLES_PATH="$ROOT/roles"
export ANSIBLE_COLLECTIONS_PATH="$HERE/collections"
export ANSIBLE_HOST_KEY_CHECKING=False
export ANSIBLE_RETRY_FILES_ENABLED=False
export ANSIBLE_GATHERING=explicit
export PHASE0_STATE_DIR="$HERE/.state"
rm -rf .state && mkdir -p .state
WSUS3_LIMIT='h_wsus3_success,h_wsus3_multi,h_wsus3_mixed,h_wsus3_reresolve_drift,h_wsus3_unexpected_install,h_wsus3_install_fail,h_wsus3_window_expired,h_wsus3_window_short,h_wsus3_no_change_auth,h_wsus3_unauthorized_host,h_wsus3_reboot_auth,h_wsus3_reboot_unauth,h_wsus3_postcheck_fail,h_wsus3_probe_fail,h_wsus3_missing_instance,h_wsus3_db_malformed,h_wsus3_build_unchanged,h_wsus3_build_regressed,h_wsus3_none,h_wsus3_malformed_install,h_wsus3_installed_false,h_wsus3_gdr_ok,h_wsus3_kill_switch,h_wsus3_fact_override,h_wsus3_fact_started_at,h_wsus3_fact_bypass,h_wsus3_fact_host_result'
ansible-playbook -i inventory.ini test_wsus_phase3.yml --limit "$WSUS3_LIMIT"
echo "PHASE3_OK"
