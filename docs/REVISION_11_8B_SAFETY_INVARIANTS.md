# 11.8B safety invariants

I1, I2, I3, I7, I8 and I9 are checked on completed rounds through unique membership, committed entries, contiguous bases, staged records and numerical reconstruction. I4 requires comparison across restarts. I5 requires delayed arrivals with a preserved checkpoint. I6 requires the original client journal and matching completed receipt. I10 requires inspection of consensus changes and property tests. No Raft core edits. The four-round development prefix cannot settle the restart properties.
