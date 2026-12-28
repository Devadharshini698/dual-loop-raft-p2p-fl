# Revision 11.8A communication measurements

Measured bytes across two scheduled rounds, including four-byte frame headers.

| Mode | Direct | Client to relay | Relay to server | Receipt requests | Replies | Total |
|---|---:|---:|---:|---:|---:|---:|
| N1 or N2 healthy |9750|0|0|2180|2550|14480|
| N1 blocked or relay unavailable |7800|0|0|0|656|8456|
| N2 blocked |7800|1956|1956|2180|2714|16606|
| N2 delayed ACK |9750|1956|1956|2180|2878|18720|
| N2 lost ACK |9750|1956|1956|2180|2714|18556|

Each update contains 168 numeric bytes, 424 bytes including NumPy headers. Direct frames contain 971 serialized bytes plus framing. Each relay leg carries 974 plus framing. Both duplicate cases spent 3912 bytes on the two extra deliveries across two hops. Successful sendall counts include delayed replies even if clients timed out. Two simultaneous N1 prints interleaved the FRAME prefix. The verifier restores the second prefix using the intact timestamp and size fields. Use verified_identity.json for corrected counts. Framework and consensus bytes are outside this table.
