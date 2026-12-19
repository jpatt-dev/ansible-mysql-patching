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
WSUS_LIMIT='h_wsus_valid,h_wsus_multi,h_wsus_mixed,h_wsus_os_exclude,h_wsus_os_only,h_wsus_wrong_major,h_wsus_cat_title_mismatch,h_wsus_no_branch,h_wsus_branch_ambiguous,h_wsus_branch_transition,h_wsus_gdr_ok,h_wsus_malformed,h_wsus_missing_meta,h_wsus_search_fail,h_wsus_search_partial,h_wsus_zero,h_wsus_no_categories,h_wsus_exec_blocked,h_topology_clustered,h_topology_probe_fail,h_topology_unknown_version,h_pending_reboot,h_pending_malformed,h_bad_window'
ansible-playbook -i inventory.ini test_wsus_phase2.yml --limit "$WSUS_LIMIT"
echo "PHASE2_OK"
