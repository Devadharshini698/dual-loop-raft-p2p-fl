# Revision 11.8A correctness validation

Independent ordinary Windows PowerShell output supplied by the owner reported 373 passed in 69.92s (0:01:09), exit 0, no warnings or skips reported. The earlier managed run failed during cleanup with WinError 5. The 26 focused tests passed in 13.36s. Native race and lost ACK runs subsequently reached durable checkpoints. The post-run verifier and reports were added after the suite. All seven source manifests matched the working application and runner.
