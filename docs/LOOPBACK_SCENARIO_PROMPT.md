# Optional AI scenario authoring

Use the following prompt in your existing chat assistant. The laptop runs the experiment offline. The assistant never runs commands or supplies observations.

> Translate my description into one JSON object. The only supported situation is a one-way outage from the current Raft leader to the first follower after round two is staged, followed by the existing consecutive leader crash and quorum restoration exercise. Use exactly the fields in this example. Only duration_ms can change. It must be an integer from 100 to 3000. If the situation is ambiguous or requires any unsupported behavior, explain why and return no JSON. Never add predictions, commands, paths, or extra fields.
>
> {"trigger":"round_2_staged","source":"leader","target":"first_follower","duration_ms":1200,"recovery":"consecutive_leader_crashes"}
>
> Situation — A temporary uplink interruption prevents one follower from hearing the leader for 1.2 seconds. Then exercise consecutive leader failures.

Save the JSON as scenario.json and inspect the validated plan using `python loopback_scenario.py scenario.json`. The runner repeats validation before starting processes. Run `python run_loopback_flower_resume.py --raft-manifests --raft-faults --scenario scenario.json --port 19900` in the Flower environment. The existing Observatory reads the latest run from work. The fault schedule is fixed by the validated input. OS scheduling and election outcomes can vary.
