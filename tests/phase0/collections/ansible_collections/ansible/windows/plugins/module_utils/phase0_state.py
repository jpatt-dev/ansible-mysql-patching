# Shared state for Phase 0 mock ansible.windows modules.
import json
import os


def state_dir():
    path = os.environ.get('PHASE0_STATE_DIR')
    if not path:
        raise RuntimeError('PHASE0_STATE_DIR is required for Phase 0 mock modules')
    os.makedirs(path, exist_ok=True)
    return path


def host_key(hostname):
    return hostname.replace('/', '_').replace('\\', '_')


def _path(hostname, suffix):
    return os.path.join(state_dir(), f'{host_key(hostname)}.{suffix}')


def read_json(hostname, suffix, default=None):
    path = _path(hostname, suffix)
    if not os.path.exists(path):
        return default
    with open(path, 'r', encoding='utf-8') as fh:
        return json.load(fh)


def write_json(hostname, suffix, value):
    path = _path(hostname, suffix)
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(value, fh)


def record_reboot(hostname):
    path = _path(hostname, 'reboots')
    count = 0
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as fh:
            count = int(fh.read().strip() or '0')
    count += 1
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(str(count))
    write_json(hostname, 'pending_cleared', True)
    return count


def reboot_count(hostname):
    path = _path(hostname, 'reboots')
    if not os.path.exists(path):
        return 0
    with open(path, 'r', encoding='utf-8') as fh:
        return int(fh.read().strip() or '0')


def mark_installed(hostname, exit_code):
    write_json(hostname, 'installed', {'exit_code': int(exit_code)})


def is_installed(hostname):
    data = read_json(hostname, 'installed')
    return data is not None


def pending_cleared(hostname):
    return bool(read_json(hostname, 'pending_cleared', False))
