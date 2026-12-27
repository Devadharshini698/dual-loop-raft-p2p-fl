"""Validated, bounded single-host fault scenario for the existing recovery probe."""
import json
from pathlib import Path


def read_scenario(path):
    data=json.loads(Path(path).read_text(encoding='utf8'))
    return validate_scenario(data)


def validate_scenario(data):
    if not isinstance(data,dict) or set(data)!={'trigger','source','target','duration_ms','recovery'}:
        raise ValueError('expected a single directed outage and recovery schedule')
    supported = {('round_2_staged', 'consecutive_leader_crashes'),
                 ('between_rounds', 'none'), ('after_learning', 'none')}
    if (data['trigger'], data['recovery']) not in supported:
        raise ValueError('unsupported trigger or recovery')
    if data['source']!='leader' or data['target']!='first_follower':
        raise ValueError('unsupported endpoint selector')
    if type(data['duration_ms']) is not int or not 100<=data['duration_ms']<=3000:
        raise ValueError('duration must be 100–3000 ms')
    return data


if __name__ == '__main__':
    import sys
    print(json.dumps(read_scenario(sys.argv[1]), indent=2))
