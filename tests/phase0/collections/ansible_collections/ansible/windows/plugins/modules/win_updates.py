#!/usr/bin/python
# Mock ansible.windows.win_updates for Phase 2/3 WSUS resolve and install tests.
from __future__ import absolute_import, division, print_function
__metaclass__ = type

import os
import re

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.ansible.windows.plugins.module_utils.phase0_state import (
    mark_installed,
    read_json,
    write_json,
)


def current_host():
    return os.environ.get('PHASE0_HOST') or os.environ.get('INVENTORY_HOSTNAME') or 'unknown'


def scenario(hostname):
    return read_json(hostname, 'scenario', default={}) or {}


def kb_matches(accept_list, kb_values):
    if not accept_list:
        return True
    if isinstance(kb_values, str) or not isinstance(kb_values, (list, tuple)):
        return False
    norm = []
    for kb in kb_values or []:
        text = str(kb).strip().upper()
        if text.startswith('KB'):
            text = text[2:]
        norm.append(text)
    for entry in accept_list:
        pattern = str(entry)
        for kb in norm:
            candidates = [kb, 'KB' + kb]
            for cand in candidates:
                try:
                    if re.search(pattern, cand, flags=re.IGNORECASE):
                        return True
                except re.error:
                    if pattern.lower() in cand.lower():
                        return True
    return False


def category_matches(category_names, update_categories):
    if not category_names:
        return False
    if isinstance(update_categories, str) or not isinstance(update_categories, (list, tuple)):
        return False
    wanted = [str(c).strip().lower() for c in category_names]
    have = [str(c).strip().lower() for c in (update_categories or [])]
    if '*' in wanted:
        return True
    return any(c in have for c in wanted)


def build_update_payload(item, preserve_raw=False):
    guid = item.get('id') or item.get('guid')
    if not guid:
        return None, None
    if preserve_raw:
        payload = {
            'title': item['title'] if 'title' in item else None,
            'kb': item['kb'] if 'kb' in item else None,
            'categories': item['categories'] if 'categories' in item else None,
            'downloaded': False,
            'id': str(guid),
        }
        if 'installed' in item:
            payload['installed'] = item.get('installed')
        return str(guid), payload

    payload = {
        'title': item.get('title', ''),
        'kb': item.get('kb', []),
        'categories': item.get('categories', []),
        'installed': bool(item.get('installed', False)),
        'downloaded': False,
        'id': str(guid),
    }
    return str(guid), payload


def default_raw_updates(scen):
    if scen.get('wsus_default_update', False):
        kb = str(scen.get('kb_id', 'KB5041321')).upper()
        digits = kb[2:] if kb.startswith('KB') else kb
        return [{
            'id': scen.get('wsus_update_id', '11111111-2222-3333-4444-555555555555'),
            'title': scen.get(
                'wsus_update_title',
                'Cumulative Update 15 for SQL Server 2022 (KB{0})'.format(digits),
            ),
            'kb': [digits],
            'categories': scen.get('wsus_categories', ['SQL Server 2022']),
            'installed': False,
        }]
    return []


def collect_updates(hostname, scen, module, search_count):
    raw_updates = scen.get('wsus_updates')
    if raw_updates is None:
        raw_updates = default_raw_updates(scen)

    # After the first successful search, optionally swap GUID(s) to simulate
    # catalog drift on the immediate pre-install re-resolve.
    prior_guids = read_json(hostname, 'wsus_last_search_guids', default=None)
    prior_guid = read_json(hostname, 'wsus_last_search_guid', default=None)
    if scen.get('wsus_reresolve_change_guid') and (prior_guids or prior_guid):
        alt = []
        for idx, item in enumerate(raw_updates):
            cloned = dict(item)
            if scen.get('wsus_reresolve_guids') and idx < len(scen.get('wsus_reresolve_guids')):
                cloned['id'] = scen.get('wsus_reresolve_guids')[idx]
            else:
                cloned['id'] = scen.get(
                    'wsus_reresolve_guid',
                    'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee',
                )
            alt.append(cloned)
        raw_updates = alt

    accept_list = module.params.get('accept_list') or []
    category_names = module.params.get('category_names') or []
    bypass_filters = bool(scen.get('wsus_return_all', False))
    preserve_raw = bool(scen.get('wsus_preserve_raw_meta', False))

    updates = {}
    for item in raw_updates:
        if not bypass_filters:
            if not category_matches(category_names, item.get('categories')):
                continue
            if not kb_matches(accept_list, item.get('kb')):
                continue
        guid, payload = build_update_payload(item, preserve_raw=preserve_raw)
        if not guid:
            continue
        updates[guid] = payload
    return updates


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            state=dict(type='str', default='installed'),
            category_names=dict(type='list', elements='str', default=['CriticalUpdates', 'SecurityUpdates', 'UpdateRollups']),
            accept_list=dict(type='list', elements='str'),
            reject_list=dict(type='list', elements='str'),
            server_selection=dict(type='str', default='default'),
            reboot=dict(type='bool', default=False),
            reboot_timeout=dict(type='int'),
            log_path=dict(type='str'),
            skip_optional=dict(type='bool', default=False),
        ),
        supports_check_mode=True,
    )

    hostname = current_host()
    scen = scenario(hostname)
    state = module.params.get('state') or 'installed'

    if module.params.get('server_selection') != 'managed_server':
        module.fail_json(msg='Phase 2/3 mock requires server_selection=managed_server')

    if module.params.get('reboot') is not False:
        module.fail_json(msg='Phase 2/3 mock requires reboot=false (Ansible owns reboot)')

    search_meta = read_json(hostname, 'wsus_search_count', default={'count': 0}) or {'count': 0}

    if state == 'searched':
        search_meta['count'] = int(search_meta.get('count', 0)) + 1
        write_json(hostname, 'wsus_search_count', search_meta)
        updates = collect_updates(hostname, scen, module, search_meta['count'])

        if scen.get('wsus_search_fail'):
            fail_kwargs = {
                'msg': scen.get('wsus_search_error', 'mock WSUS search failure'),
            }
            if scen.get('wsus_search_partial_updates'):
                fail_kwargs['updates'] = updates
                fail_kwargs['found_update_count'] = len(updates)
            module.fail_json(**fail_kwargs)

        if updates:
            guids = sorted(updates.keys())
            write_json(hostname, 'wsus_last_search_guids', guids)
            write_json(hostname, 'wsus_last_search_guid', guids[0])

        module.exit_json(
            changed=False,
            reboot_required=False,
            found_update_count=len(updates),
            installed_update_count=0,
            failed_update_count=0,
            updates=updates,
            filtered_updates={},
        )

    if state != 'installed':
        module.fail_json(msg='Phase 2/3 mock win_updates only supports state=searched|installed')

    # Install path
    if scen.get('wsus_install_fail'):
        module.fail_json(msg=scen.get('wsus_install_error', 'mock WSUS install failure'))

    # Use the latest resolved catalog view (post re-resolve search count).
    updates = collect_updates(hostname, scen, module, max(int(search_meta.get('count', 0)), 1))
    if not updates and scen.get('wsus_default_update', False):
        updates = collect_updates(hostname, dict(scen, wsus_updates=None), module, 1)

    installed = {}
    if scen.get('wsus_install_unexpected_guid'):
        unexpected_id = str(scen.get('wsus_install_unexpected_guid'))
        sample = next(iter(updates.values()), {
            'title': 'Unexpected Windows update',
            'kb': ['5041321'],
            'categories': ['Windows Server 2022'],
            'installed': True,
            'downloaded': True,
            'id': unexpected_id,
        })
        installed[unexpected_id] = dict(sample, installed=True, downloaded=True, id=unexpected_id)
    else:
        for guid, payload in updates.items():
            installed[guid] = dict(payload, installed=True, downloaded=True)

    failed_count = int(scen.get('wsus_install_failed_count', 0))
    reboot_required = bool(scen.get('wsus_install_reboot_required', False))

    if scen.get('wsus_install_installed_false'):
        for guid in list(installed.keys()):
            installed[guid] = dict(installed[guid], installed=False)

    mark_installed(hostname, 0 if failed_count == 0 else 1)
    write_json(hostname, 'wsus_installed', {
        'guids': list(installed.keys()),
        'reboot_required': reboot_required,
    })

    if scen.get('wsus_install_omit_result_fields'):
        # Malformed success-shaped payload missing required typed fields.
        module.exit_json(
            changed=len(installed) > 0,
            updates=installed,
            filtered_updates={},
        )

    module.exit_json(
        changed=len(installed) > 0,
        reboot_required=reboot_required,
        found_update_count=len(updates),
        installed_update_count=len(installed),
        failed_update_count=failed_count,
        updates=installed,
        filtered_updates={},
    )


if __name__ == '__main__':
    run_module()
