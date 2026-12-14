#!/usr/bin/python
from __future__ import absolute_import, division, print_function
__metaclass__ = type

import os

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.ansible.windows.plugins.module_utils.phase0_state import read_json


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            path=dict(type='str', required=True),
            checksum_algorithm=dict(type='str', default='sha256'),
            get_checksum=dict(type='bool', default=False),
            get_size=dict(type='bool', default=True),
            get_md5=dict(type='bool', default=False),
        ),
        supports_check_mode=True,
    )
    hostname = os.environ.get('PHASE0_HOST') or 'unknown'
    scen = read_json(hostname, 'scenario', default={}) or {}
    checksum = (scen.get('installer_sha256') or 'a' * 64).lower()
    exists = not bool(scen.get('stage_fail', False))
    # After a failed stage "copy", subsequent stats can still fail if stage_fail set.
    module.exit_json(
        changed=False,
        stat={
            'exists': exists,
            'isreg': exists,
            'checksum': checksum if exists else None,
            'size': 1024 if exists else 0,
        },
    )


if __name__ == '__main__':
    run_module()
