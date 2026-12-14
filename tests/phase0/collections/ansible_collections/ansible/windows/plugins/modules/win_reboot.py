#!/usr/bin/python
from __future__ import absolute_import, division, print_function
__metaclass__ = type

import os

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.ansible.windows.plugins.module_utils.phase0_state import record_reboot


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            reboot_timeout=dict(type='int'),
            pre_reboot_delay=dict(type='int'),
            post_reboot_delay=dict(type='int'),
            msg=dict(type='str'),
        ),
        supports_check_mode=True,
    )
    hostname = os.environ.get('PHASE0_HOST') or 'unknown'
    count = record_reboot(hostname)
    module.exit_json(changed=True, rebooted=True, elapsed=1, reboot_count=count)


if __name__ == '__main__':
    run_module()
