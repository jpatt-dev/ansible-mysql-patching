# WSUS Phase 3 — controlled installation

## Status

Production WSUS remediation remains **disabled** by default
(`mssql_wsus_remediation_enabled: false`).

Enable only after:

1. Client ServiceNow/AAP change-validation workflow is integrated.
2. `mssql_wsus_product_categories_by_major` is populated with DEV-verified
   product category strings (no generic fallback).
3. Offline Phase 3 regression and controlled DEV review are complete.

## Path separation

| Source | Tasks | Notes |
|--------|-------|-------|
| `executable` | `reboot(pre)` → `stage` → `apply` → `reboot(post)` | Existing EXE path |
| `wsus` | `apply_wsus` → `reboot(post)` | No pre-patch reboot; no EXE staging |

There is **no fallback** from WSUS to executable installation.

## Residual risk: GUID cannot be pinned

`ansible.windows.win_updates` does **not** accept an update GUID as an
install pin. This role uses:

- `server_selection: managed_server`
- verified product `category_names`
- anchored KB `accept_list` patterns (`^{digits}$`, `^KB{digits}$`)
- `reboot: false`

Mitigations:

1. Fail-closed resolve requiring exactly one module-selected update.
2. Re-resolve immediately before install; block if GUID/KB/categories drift.
3. Post-install validation that exactly one update was installed and its GUID
   matches the resolved GUID.

Residual TOCTOU risk remains between the final search and install if the
managed catalog changes in that window.

## Change-validation integration contract

Do **not** implement ServiceNow API calls in this role. The client's common
ServiceNow repository owns change creation and validation through its dedicated
MSSQL AAP workflow.

### Inputs the workflow must set before remediation

| Variable | Required | Meaning |
|----------|----------|---------|
| `mssql_change_validated` | yes (`true`) | Upstream workflow confirmed the change is approved/implementable |
| `change_ticket_id` | yes (non-empty) | Change record identifier (for example `CHG0123456`) |
| `mssql_change_validation_source` | recommended | Provenance string (for example `servicenow_mssql_aap_workflow`) |
| `mssql_maintenance_window_start` / `end` | yes | Active UTC ISO-8601 window covering job runtime |

### Explicitly rejected

- Operator survey boolean alone (for example “I approve”) without
  `mssql_change_validated=true` from the workflow.
- Empty `change_ticket_id` even if a boolean is true.
- Duplicate ServiceNow REST calls inside `mssql_patch`.

### Suggested AAP composition

1. ServiceNow workflow job validates/creates the change and sets the facts above.
2. MSSQL patch job template consumes those extra vars / survey outputs.
3. Only then may `mssql_wsus_remediation_enabled` be true in that controlled
   environment.

## Outcome normalization

WSUS installs set existing role facts:

- `patch_attempted`, `patch_status` (`success` / `reboot_required` / `failed` / `blocked`)
- `mssql_installer_result_normalized` (`success` / `reboot_required` / `failed`)
- `mssql_installer_return_code: not_available` (never fabricate EXE return codes)
- `mssql_reboot_required` from `win_updates.reboot_required`
- Additive WSUS evidence fields on the host result (`wsus_*`)
