# Evidence finalization and correction boundary

The original verification manifests are unchanged. The separate create-only reconciliation.json records both SHA-256 values, original and complete lengths, exact ANSI/CRLF suffix, timestamp and prefix match per file. Only three named paths are eligible.

| Trial | Native file | Original bytes | Complete bytes |
|---|---|---:|---:|
| 42-smoke-N2 | loopback-319f4bd7/supernode1.log | 8514 | 8569 |
| 42-C9-N2 | loopback-56034c39/supernode2.log | 8693 | 8748 |
| 42-C10-N2 | loopback-2e03da65/supernode1.log | 7143 | 7198 |

Each suffix consists of one 55-byte SuperExec graceful termination line. The exact prefixes match. This supports delayed shutdown output. Historical writer timing was not independently observed. The new index checks all 906 pinned paths, including failed-run material. Their current hashes are a prospective baseline where no earlier hash existed. Unrecognized content, changed prefix, further extension, missing files and altered frozen inputs block execution.

The external launcher holds a helper at a one-byte barrier until it is assigned to a Windows Job Object. All application descendants inherit job membership. No process limits, kill-on-close policy or breakaway permission are set. Membership is observed until the launch helper exits and the job has zero active members. Failure to establish ownership, query membership or drain within 60 seconds after helper exit blocks sealing. A fixed delay alone cannot release the gate. Only after closing output handles does the frozen verifier run. The runner creates a fresh read-only ZIP of selected logs, journals, databases, WAL files, verification and other trial evidence, compares archived payloads and live hashes and records the ZIP digest. Resume checks the archive, indexed live evidence and verifier hashes. A failed seal or active writer cannot yield an accepted result.

This covers descendants on the same Windows host. It cannot certify outside services or malicious file replacement. Read-only files and local checksums do not provide external write-once storage. Retain original working directories. Do not distribute unsanitized logs or checkpoints. No native Flower shutdown under the new observer has yet been qualified. Windows descendant-output regression tests used short Python processes only.
