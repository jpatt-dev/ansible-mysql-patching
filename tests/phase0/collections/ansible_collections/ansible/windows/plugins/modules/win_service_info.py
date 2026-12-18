#!/usr/bin/python
from __future__ import absolute_import, division, print_function
__metaclass__ = type

import os

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.ansible.windows.plugins.module_utils.phase0_state import (
    is_installed,
    read_json,
)


def current_host():
    return os.environ.get('PHASE0_HOST') or os.environ.get('INVENTORY_HOSTNAME') or 'unknown'


def scenario(hostname):
    return read_json(hostname, 'scenario', default={}) or {}


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type='str'),
        ),
        supports_check_mode=True,
    )
    name = module.params.get('name') or 'MSSQLSERVER'
    hostname = current_host()
    scen = scenario(hostname)

    if name == 'ClusSvc':
        present = bool(scen.get('cluster_service_present', False))
        if not present:
            module.exit_json(changed=False, exists=False, services=[])
        module.exit_json(
            changed=False,
            exists=True,
            services=[{
                'name': 'ClusSvc',
                'display_name': 'Cluster Service',
                'state': 'started',
                'start_mode': 'auto',
                'path': 'C:\\Windows\\cluster\\clussvc.exe',
            }],
        )

    raw_state = str(scen.get('service_state', 'started')).lower()
    if scen.get('postcheck_fail') and is_installed(hostname):
        raw_state = 'stopped'
    if raw_state in ('running', 'started'):
        state = 'started'
    elif raw_state in ('stopped', 'stop'):
        state = 'stopped'
    else:
        state = raw_state

    exists = not bool(scen.get('service_missing', False))
    if not exists:
        module.exit_json(changed=False, exists=False, services=[])

    module.exit_json(
        changed=False,
        exists=True,
        services=[{
            'name': name,
            'display_name': name,
            'state': state,
            'start_mode': 'auto',
            'path': 'C:\\mock\\sqlservr.exe',
        }],
    )


if __name__ == '__main__':
    run_module()
