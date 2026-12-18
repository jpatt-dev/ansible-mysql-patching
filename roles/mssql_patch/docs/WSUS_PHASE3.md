# MSSQL WSUS-only patching

## Status

Production WSUS remediation remains **disabled** by default
(`mssql_wsus_remediation_enabled: false`).

Enable only after:

1. Client ServiceNow/AAP change-validation workflow is integrated.
2. `mssql_wsus_product_categories_by_major` is populated with DEV-verified
   product category strings (no generic fallback).
3. Offline regression and controlled DEV review are complete.

## Architecture

WSUS-only installation via `ansible.windows.win_updates`:

- `server_selection: managed_server`
- verified SQL product `category_names` from host-discovered majors
- anchored KB `accept_list` (`^{digits}$`, `^KB{digits}$`)
- `reboot: false` (Ansible owns authorized post-patch reboot)

There is **no** executable staging, checksum validation, source selection,
or mandatory operator KB / major / branch / target-build input.

SQL instances, versions, and builds are discovered dynamically. Mixed majors
across hosts and within a host are supported.

## Inventory boundary (required)

Reference playbooks retain `hosts: mssql_hosts`. Do **not** change that pattern
in this repository to `hosts: all`.

Required controls:

1. Dedicated AAP inventory whose membership is only approved MSSQL hosts.
2. `patch_require_explicit_limit: true`.
3. Explicit Limit that is not `all`, `*`, or `mssql_hosts`.
4. Serial execution (`patch_serial`).

## Selection and revalidation

1. Search managed WSUS with verified product categories for majors on the host.
2. Positively verify each module-selected update (SQL identity, category match,
   major-year title signal, plain CU **or** plain GDR). CU+GDR titles fail closed.
3. Accept **all** positively verified MSSQL updates (multi-update supported).
4. Build a non-empty anchored KB accept_list. Empty selection never means install everything.
5. Immediately before install, re-resolve with the effective accept_list and require
   exact GUID set + accept_list match. Block unexpected, malformed, or drifted results.
6. Revalidate maintenance window remaining time after final resolve.

Successful search with zero applicable SQL updates is `none_applicable` — distinct
from failed discovery or ambiguous selection. The role does **not** claim exact
target-build compliance.

## Change-validation integration contract

Reuse the common ServiceNow/AAP workflow. This role does **not** implement a
ServiceNow API client.

Workflow may publish only:

- `mssql_change_validated`
- `mssql_change_validation_source`
- `change_ticket_id`
- `mssql_change_authorized_hosts` (affected CIs)
- `mssql_maintenance_window_start` / `mssql_maintenance_window_end`

Do **not** publish internal safety facts (`patch_status`, `mssql_remediation_eligible`,
`mssql_wsus_*` resolve/install facts, etc.). Launch overrides of those facts fail closed.

## Residual risk

`win_updates` cannot pin by GUID. Mitigations: verified categories, anchored KB
filters, mandatory pre-install re-resolve with set equality, typed install-result
validation. Residual TOCTOU remains between final search and install.
