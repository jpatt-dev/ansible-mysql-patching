#!/usr/bin/python
from __future__ import absolute_import, division, print_function
__metaclass__ = type

from ansible.module_utils.basic import AnsibleModule


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type='str'),
        ),
        supports_check_mode=True,
    )
    name = module.params.get('name') or 'MSSQLSERVER'
    module.exit_json(
        changed=False,
        exists=True,
        services=[{
            'name': name,
            'display_name': name,
            'state': 'started',
            'start_mode': 'auto',
            'path': 'C:\\mock\\sqlservr.exe',
        }],
    )


if __name__ == '__main__':
    run_module()
