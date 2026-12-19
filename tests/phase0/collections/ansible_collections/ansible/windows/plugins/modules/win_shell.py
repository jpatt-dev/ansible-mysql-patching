#!/usr/bin/python
# Mock ansible.windows.win_shell for offline WSUS simplified role tests.
from __future__ import absolute_import, division, print_function
__metaclass__ = type

import json
import os
import re

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.ansible.windows.plugins.module_utils.phase0_state import (
    is_installed,
    pending_cleared,
    read_json,
)


def current_host():
    return os.environ.get('PHASE0_HOST') or os.environ.get('INVENTORY_HOSTNAME') or 'unknown'


def scenario(hostname):
    return read_json(hostname, 'scenario', default={}) or {}


def pending_payload(hostname, scen):
    if scen.get('pending_reboot_malformed'):
        return None, 'NOT_JSON_PENDING_REBOOT'
    if scen.get('pending_reboot_empty'):
        return None, ''
    if scen.get('pending_reboot_fail'):
        return {'ok': False, 'pending_reboot': None, 'reasons': [], 'error': 'mock pending probe failed'}, None
    want = bool(scen.get('pending_reboot', False))
    if pending_cleared(hostname):
        want = False
    reasons = ['WU_RebootRequired'] if want else []
    return {'ok': True, 'pending_reboot': want, 'reasons': reasons}, None


def registry_payload(hostname, scen):
    instances = scen.get('instances') or [{
        'instance_id': 'MSSQL16.MSSQLSERVER',
        'instance_name': 'MSSQLSERVER',
        'is_default': True,
        'service_name': 'MSSQLSERVER',
        'agent_service_name': 'SQLSERVERAGENT',
        'registry_version': scen.get('registry_version', scen.get('build_before', '16.0.4125.3')),
        'edition': 'Enterprise Edition',
    }]
    if is_installed(hostname) and scen.get('hide_instance_after_install'):
        hide = str(scen.get('hide_instance_after_install'))
        instances = [i for i in instances if str(i.get('instance_name')) != hide]
    return {'instances': instances, 'error': None}


def extract_instance_name(script):
    match = re.search(r"\$instanceName\s*=\s*'([^']+)'", script)
    if match:
        return match.group(1)
    return 'MSSQLSERVER'


def instance_config(scen, instance_name):
    for item in scen.get('instances') or []:
        if str(item.get('instance_name', '')) == str(instance_name):
            return item
    return {}


def current_build(hostname, scen, instance_name='MSSQLSERVER'):
    cfg = instance_config(scen, instance_name)
    before = cfg.get('build_before', scen.get('build_before', '16.0.4125.3'))
    after = cfg.get('build_after', scen.get('build_after', '16.0.4135.4'))
    if is_installed(hostname) and not scen.get('postcheck_fail', False):
        return after
    return before


def serverproperty_payload(hostname, scen, instance_name='MSSQLSERVER'):
    cfg = instance_config(scen, instance_name)
    service_state = cfg.get('service_state', scen.get('service_state', 'Running'))
    if str(service_state).lower() not in ('running', 'started'):
        return {
            'ok': False,
            'error': 'SQL instance service not running: ' + str(service_state),
            'service_state': str(service_state),
        }
    if is_installed(hostname) and scen.get('postcheck_probe_fail'):
        return {
            'ok': False,
            'error': scen.get('postcheck_probe_error', 'mock post-patch SERVERPROPERTY probe failure'),
            'service_state': 'Running',
        }
    if cfg.get('probe_fail', scen.get('probe_fail')):
        return {
            'ok': False,
            'error': scen.get('probe_error', 'mock SERVERPROPERTY probe failure'),
            'service_state': 'Running',
        }

    build = current_build(hostname, scen, instance_name)
    if cfg.get('unknown_version', scen.get('unknown_version')):
        return {
            'ok': True,
            'product_version': '',
            'product_level': '',
            'product_update_level': '',
            'product_update_reference': '',
            'is_clustered': False,
            'is_hadr_enabled': False,
            'major_version': 0,
            'servicing_branch_inferred': 'unknown',
            'server': 'localhost',
            'service_state': 'Running',
        }

    major = int(str(build).split('.')[0])
    branch = cfg.get('servicing_branch', scen.get('servicing_branch', 'CU'))
    update_level = 'CU15' if branch == 'CU' else 'GDR'
    return {
        'ok': True,
        'product_version': build,
        'product_level': 'RTM',
        'product_update_level': update_level,
        'product_update_reference': scen.get('kb_id', 'KB5041321'),
        'is_clustered': bool(cfg.get('is_clustered', scen.get('is_clustered', False))),
        'is_hadr_enabled': bool(cfg.get('is_hadr_enabled', scen.get('is_hadr_enabled', False))),
        'major_version': major,
        'servicing_branch_inferred': branch,
        'server': 'localhost' if instance_name == 'MSSQLSERVER' else ('localhost\\' + instance_name),
        'service_state': 'Running',
    }


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            _raw_params=dict(type='str'),
            free_form=dict(type='str'),
            executable=dict(type='str'),
            creates=dict(type='str'),
            removes=dict(type='str'),
            chdir=dict(type='str'),
            stdin=dict(type='str'),
        ),
        supports_check_mode=True,
    )
    script = module.params.get('_raw_params') or module.params.get('free_form') or ''
    hostname = current_host()
    scen = scenario(hostname)

    stdout = ''
    rc = 0

    if 'RebootPending' in script or ('pending_reboot' in script and 'ConvertTo-Json' in script):
        payload, raw = pending_payload(hostname, scen)
        if raw is not None:
            stdout = raw
        else:
            stdout = json.dumps(payload, separators=(',', ':'))
    elif 'Instance Names\\SQL' in script or 'Instance Names\\\\SQL' in script:
        stdout = json.dumps(registry_payload(hostname, scen), separators=(',', ':'))
    elif 'SERVERPROPERTY' in script or 'ProductVersion' in script:
        instance_name = extract_instance_name(script)
        stdout = json.dumps(
            serverproperty_payload(hostname, scen, instance_name),
            separators=(',', ':'),
        )
    elif 'Get-PSDrive' in script:
        stdout = str(int(scen.get('free_disk_mb', 20480)))
    elif 'Win32_OperatingSystem' in script or 'Win32_ComputerSystem' in script:
        stdout = json.dumps({
            'hostname': hostname,
            'fqdn': hostname + '.lab.local',
            'os_release': 'Windows Server 2022',
            'os_build': '20348.1',
        }, separators=(',', ':'))
    elif 'sys.databases' in script or 'unexpected_count' in script or 'state_desc' in script:
        if scen.get('db_validation_malformed'):
            stdout = 'NOT_JSON_DB_VALIDATION'
        elif scen.get('db_validation_fail'):
            stdout = json.dumps({'ok': False, 'unexpected_count': 0, 'exit_code': 1}, separators=(',', ':'))
        else:
            stdout = json.dumps({'ok': True, 'unexpected_count': 0, 'exit_code': 0}, separators=(',', ':'))
    else:
        stdout = json.dumps({'ok': True, 'mock': True, 'unmatched': True}, separators=(',', ':'))

    module.exit_json(changed=False, rc=rc, stdout=stdout, stderr='', cmd=script[:200])


if __name__ == '__main__':
    run_module()
