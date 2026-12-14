# Minimal action plugin so free-form win_shell scripts reach the mock module.
from __future__ import absolute_import, division, print_function
__metaclass__ = type

from ansible.plugins.action import ActionBase


class ActionModule(ActionBase):
    TRANSFERS_FILES = False

    def run(self, tmp=None, task_vars=None):
        task_vars = task_vars or {}
        module_args = dict(self._task.args)
        if '_raw_params' not in module_args and self._task.args:
            # Preserve free-form content when provided as the task's raw arg.
            raw = self._task.args.get('_raw_params')
            if raw is None and isinstance(self._task.args, dict) and len(self._task.args) == 0:
                raw = ''
            if raw is not None:
                module_args['_raw_params'] = raw

        return self._execute_module(
            module_name='ansible.windows.win_shell',
            module_args=module_args,
            task_vars=task_vars,
        )
