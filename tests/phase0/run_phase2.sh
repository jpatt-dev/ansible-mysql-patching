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
WSUS_LIMIT='h_wsus_valid,h_wsus_windows_kb,h_wsus_wrong_major,h_wsus_wrong_branch,h_wsus_ambiguous,h_wsus_extra_unexpected,h_wsus_missing_meta,h_wsus_malformed_meta,h_wsus_search_fail,h_wsus_search_partial,h_wsus_zero,h_wsus_no_categories,h_wsus_branch_ambiguous,h_wsus_gdr_ok,h_wsus_compliant,h_wsus_compliant_probe_fail,h_wsus_exec_blocked,h_pre_reboot_unauth,h_invalid_source,h_bad_window'
ansible-playbook -i inventory.ini test_wsus_phase2.yml --limit "$WSUS_LIMIT"
echo PHASE2_OK
