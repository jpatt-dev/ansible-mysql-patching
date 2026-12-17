#!/usr/bin/python
# Mock ansible.windows.win_updates for Phase 2 WSUS resolve tests.
from __future__ import absolute_import, division, print_function
__metaclass__ = type

import os
import re

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.ansible.windows.plugins.module_utils.phase0_state import read_json


def current_host():
    return os.environ.get('PHASE0_HOST') or os.environ.get('INVENTORY_HOSTNAME') or 'unknown'


def scenario(hostname):
    return read_json(hostname, 'scenario', default={}) or {}


def kb_matches(accept_list, kb_values):
    if not accept_list:
        return True
    # Malformed kb (string/null) cannot match accept_list filters.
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
        # Omit installed entirely when scenario wants missing key.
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

    if state != 'searched':
        module.fail_json(msg='Phase 2 mock win_updates only supports state=searched')

    if module.params.get('server_selection') != 'managed_server':
        module.fail_json(msg='Phase 2 mock requires server_selection=managed_server')

    updates = {}
    raw_updates = scen.get('wsus_updates')
    if raw_updates is None:
        # Default synthetic SQL CU update for the requested KB when tests opt in.
        if scen.get('wsus_default_update', False):
            kb = str(scen.get('kb_id', 'KB5041321')).upper()
            digits = kb[2:] if kb.startswith('KB') else kb
            raw_updates = [{
                'id': scen.get('wsus_update_id', '11111111-2222-3333-4444-555555555555'),
                'title': scen.get(
                    'wsus_update_title',
                    'Cumulative Update 15 for SQL Server 2022 (KB{0})'.format(digits),
                ),
                'kb': [digits],
                'categories': scen.get('wsus_categories', ['SQL Server 2022']),
                'installed': False,
            }]
        else:
            raw_updates = []

    accept_list = module.params.get('accept_list') or []
    category_names = module.params.get('category_names') or []
    bypass_filters = bool(scen.get('wsus_return_all', False))
    preserve_raw = bool(scen.get('wsus_preserve_raw_meta', False))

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

    if scen.get('wsus_search_fail'):
        # Failed search may still carry a partial updates mapping; callers must
        # not treat that as a successful empty/partial catalog result.
        fail_kwargs = {
            'msg': scen.get('wsus_search_error', 'mock WSUS search failure'),
        }
        if scen.get('wsus_search_partial_updates'):
            fail_kwargs['updates'] = updates
            fail_kwargs['found_update_count'] = len(updates)
        module.fail_json(**fail_kwargs)

    module.exit_json(
        changed=False,
        reboot_required=False,
        found_update_count=len(updates),
        installed_update_count=0,
        failed_update_count=0,
        updates=updates,
        filtered_updates={},
    )


if __name__ == '__main__':
    run_module()
