#!/usr/bin/python
from __future__ import absolute_import, division, print_function
__metaclass__ = type

from ansible.module_utils.basic import AnsibleModule


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            path=dict(type='str', required=True),
            state=dict(type='str', default='file'),
        ),
        supports_check_mode=True,
    )
    module.exit_json(changed=False, path=module.params['path'], state=module.params['state'])


if __name__ == '__main__':
    run_module()
