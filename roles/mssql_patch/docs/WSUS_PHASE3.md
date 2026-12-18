# WSUS Phase 3 — controlled installation

## Status

Production WSUS remediation remains **disabled** by default
(`mssql_wsus_remediation_enabled: false`).

Enable only after:

1. Client ServiceNow/AAP change-validation workflow is integrated.
2. `mssql_wsus_product_categories_by_major` is populated with DEV-verified
   product category strings (no generic fallback).
3. Offline Phase 3 regression and controlled DEV review are complete.

## Job Template pin (required)

The client MSSQL AAP job template **must** set:

```yaml
mssql_patch_source: wsus
```

as a **non-prompted** job-template / survey-fixed variable.

- Do **not** expose `executable` as a survey choice on the WSUS MSSQL workflow.
- Keep the legacy executable path on a separate job template / workflow.
- There is no automatic fallback from WSUS to executable installation.
- `mssql_execute_patch` and `mssql_wsus_remediation_enabled` are job-template /
  controlled-environment settings — **not** ServiceNow workflow outputs.

## Inventory boundary (required)

Reference playbooks retain `hosts: mssql_hosts`. Do **not** change that pattern
in this repository to `hosts: all`.

Required controls:

1. Use a dedicated AAP inventory whose membership is **only approved MSSQL hosts**.
2. Keep `patch_require_explicit_limit: true`.
3. Every launch must supply an explicit Limit that is **not** `all`, `*`, or
   `mssql_hosts` (see `patch_unsafe_targets`).
4. Inventory membership is an additional boundary, not a replacement for Limit
   validation.

## Path separation

| Source | Tasks | Notes |
|--------|-------|-------|
| `executable` | `reboot(pre)` → `stage` → `apply` → `reboot(post)` | Legacy EXE path (isolated JT) |
| `wsus` | `apply_wsus` → `reboot(post)` | No pre-patch reboot; no EXE staging |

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
3. Revalidate maintenance window after final resolve (minimum remaining duration).
4. Post-install validation of typed result fields, exact GUID, and `installed: true`.

Residual TOCTOU risk remains between the final search and install if the
managed catalog changes in that window.

## Servicing branch policy

Plain CU titles and plain GDR titles are accepted when they match the requested
`mssql_servicing_branch`. Titles that signal **both** CU and GDR remain
**fail-closed** until the DBA team approves an explicit combined-branch policy.
Do not invent title conventions beyond verified CU / GDR markers.

## Change-validation integration contract

Do **not** implement ServiceNow API calls in this role. The client's common
ServiceNow repository owns change creation and validation through its dedicated
MSSQL AAP workflow.

### Variables the ServiceNow workflow is authorized to publish

Only verified change information and affected hosts:

| Variable | Required | Meaning |
|----------|----------|---------|
| `mssql_change_validated` | yes (`true`) | Upstream workflow confirmed the change is approved/implementable |
| `change_ticket_id` | yes (non-empty) | Change record identifier (for example `CHG0123456`) |
| `mssql_change_validation_source` | recommended | Provenance string (for example `servicenow_mssql_aap_workflow`) |
| `mssql_change_authorized_hosts` | yes (non-empty list) | Inventory hostnames from verified affected CIs; each target must be present |
| `mssql_maintenance_window_start` / `end` | yes when remediating | UTC ISO-8601 window from the verified change |

### Must not be published by the ServiceNow workflow

- `mssql_patch_source` (job-template pin only)
- `mssql_wsus_remediation_enabled` (controlled environment / JT only)
- `mssql_execute_patch` (execution authorization / JT only)
- Any internal role safety facts (code-owned reserved list in `tasks/main.yml`),
  including for example `mssql_job_started_at`, `patch_status`,
  `mssql_remediation_eligible`, `mssql_wsus_resolve_status`,
  `mssql_host_result`, reboot/pending-reboot outcomes, and lifecycle flags

Also rejected:

- Operator survey boolean alone without `mssql_change_validated=true`
- Empty `change_ticket_id`
- Empty or malformed `mssql_change_authorized_hosts`
- Duplicate ServiceNow REST calls inside `mssql_patch`
- Survey choice of `mssql_patch_source=executable` on the WSUS JT
- Emptying or rewriting the reserved safety-fact list via extra vars

### Suggested AAP composition

1. ServiceNow workflow validates the change and publishes only the authorized
   change/host variables above (including `mssql_change_authorized_hosts` from
   verified affected CIs).
2. MSSQL WSUS job template pins `mssql_patch_source: wsus` (non-prompted), sets
   execution/remediation controls for that environment, and consumes workflow
   change outputs.
3. Only then may `mssql_wsus_remediation_enabled` be true in that controlled
   environment.

## Outcome normalization

WSUS installs set existing role facts:

- `patch_attempted`, `patch_status` (`success` / `reboot_required` / `failed` / `blocked`)
- `mssql_installer_result_normalized` (`success` / `reboot_required` / `failed`)
- `mssql_installer_return_code: not_available` (never fabricate EXE return codes)
- `mssql_reboot_required` from typed `win_updates.reboot_required`
- Additive WSUS evidence fields on the host result (`wsus_*`)
