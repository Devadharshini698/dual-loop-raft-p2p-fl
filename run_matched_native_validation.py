"""Run two matched blocks serially, preserving logs and failures for every attempt."""
import json
from pathlib import Path
import subprocess
import sys
from loopback_scenario import read_scenario
from summarize_validation import report


def main():
    cases = [('factory','original'), ('edge','lossless'), ('factory','int16'),
             ('retail','int16'), ('unreliable','lossless'), ('retail','original')]
    folder = Path('docs/validation')
    output = Path('results/matched/native_validation.json')
    attempts = []
    roots = []
    for i, (case, mode) in enumerate(cases):
        path = folder / f'{case}.json'
        plan = read_scenario(path)
        args = [sys.executable, 'run_loopback_flower_resume.py', '--raft-manifests',
                '--raft-faults', '--scenario', str(path), '--validation-encoder', mode,
                '--port', str(20100+i*200)]
        if i == 0 and len(sys.argv)>1:
            root = Path(sys.argv[1])
            status = 0 if (root/'matched_resume_evidence.json').exists() else 1
        else:
            process = subprocess.run(args, capture_output=True, text=True)
            status = process.returncode
            root = Path(process.stdout.splitlines()[0])
            (root/'controller.log').write_text(process.stdout+process.stderr,encoding='utf8')
        attempts.append(dict(case=case,plan=plan,mode=mode,run=root.name,status=status))
        roots.append(root)
        result = report(roots)
        result['attempts'] = attempts
        temporary = output.with_suffix('.tmp')
        temporary.write_text(json.dumps(result,indent=2))
        temporary.replace(output)
        print(attempts[-1],result['failures'],flush=True)


if __name__ == '__main__':
    main()
