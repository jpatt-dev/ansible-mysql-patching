#!/usr/bin/python
from __future__ import absolute_import, division, print_function
__metaclass__ = type

from ansible.module_utils.basic import AnsibleModule


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            src=dict(type='str'),
            dest=dict(type='str', required=True),
            remote_src=dict(type='bool', default=False),
            force=dict(type='bool', default=True),
            content=dict(type='str'),
        ),
        supports_check_mode=True,
    )
    module.exit_json(changed=True, dest=module.params['dest'], checksum='abc')


if __name__ == '__main__':
    run_module()
