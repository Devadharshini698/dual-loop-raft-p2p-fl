"""Run two matched blocks serially, preserving logs and failures for every attempt."""
import json
from pathlib import Path
import subprocess
import sys
from loopback_scenario import read_scenario
from summarize_validation import report
from experiment_artifacts import provenance, run_directory, sidecar


def main():
    cases = [('factory','original'), ('edge','lossless'), ('factory','int16'),
             ('retail','int16'), ('unreliable','lossless'), ('retail','original')]
    folder = Path('docs/validation')
    output = run_directory('native') / 'native_validation.json'
    metadata = provenance("native_validation",42,{"cases":cases,"arguments":sys.argv[1:],
                          "data_splits": {"train": 90, "validation": 30, "test": 30}},
                         "Loopback processes, UDP logs, SQLite and sampled socket counters",
                         "Paired healthy and interrupted jobs. Model, prefix, accuracy and traffic verification.")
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
            lines = process.stdout.splitlines()
            if not lines or not Path(lines[0]).is_dir():
                root = output.parent / f"failed-{i}"
                root.mkdir()
            else:
                root = Path(lines[0])
            (root/'controller.log').write_text(process.stdout+process.stderr,encoding='utf8')
        attempts.append(dict(case=case,plan=plan,mode=mode,run=root.name,status=status))
        roots.append(root)
        result = report(roots)
        if status and not any(f['run']==root.name for f in result['failures']):
            result['failures'].append(dict(run=root.name,error=f"process exited {status}"))
        failed = {a['run'] for a in attempts if a['status']}
        result['runs'] = [r for r in result['runs'] if r['run'] not in failed]
        if failed:
            result['descriptive'] = {}  # Do not publish an apparently complete comparison.
        result['attempts'] = attempts
        temporary = output.with_name(f"attempt-{i}.json")
        temporary.write_text(json.dumps(result,indent=2))
        sidecar(temporary,metadata)
        if i == len(cases)-1:
            output.write_bytes(temporary.read_bytes())
            sidecar(output,metadata)
            print(output)
        print(attempts[-1],result['failures'],flush=True)


if __name__ == '__main__':
    main()
