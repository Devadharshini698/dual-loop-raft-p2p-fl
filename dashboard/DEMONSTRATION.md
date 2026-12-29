# Four-minute presentation for judges

Open [Research Overview](http://127.0.0.1:8512/#overview) and click **Presentation Mode**. Presenter Notes are optional and visible on the projected screen. The top Next and Previous buttons move between guided steps. Controls inside a diagram or timeline move within that example.

| Time | Step and action | Suggested explanation |
| --- | --- | --- |
| 0:00–0:25 | 01 · Point to the two progress cards | “If a training client loses a reply, should it resend the update? A missing reply can hide a successful delivery. We need to establish whether that update actually changed the saved model.” |
| 0:25–0:45 | 02 · Follow clients → collector → ServerApp → voters → SQLite | “Flower uses gRPC for control. Updates travel by TCP. The ServerApp passes a manifest through a local inbox. Raft voters replicate it over UDP. SQLite stores the model and receipts.” |
| 0:45–1:05 | 03 · Probe → Local terms → Step-down | “On the right, Node 1 asks Node 4 about Node 3. Recent contact informs a local timeout only. On the left, candidate 3 has reached term 8. Leader 1 stays in term 7 until the request arrives.” |
| 1:05–1:25 | 04 · RequestVote → Majority → Rejoined | “Node 2 first votes for itself. Grants from 3 and 4 give the required three votes. Node 1 restarts with boot ID 5 and follows Node 2. Flower still needs a durable checkpoint.” |
| 1:25–1:45 | 05 · Point to the relay at stage 3 | “A transport failure permits one extra attempt by a different route. The relay must preserve identity, sample count and payload.” |
| 1:45–2:05 | 06 · Select Validate | “A lost response produced two matching copies. Six deliveries give five unique inputs, so no client gets double weight.” |
| 2:05–2:35 | 07 · Jump to failure, then Final outcome | “Now we are reading a recorded native run. In MR3, the client timed out. The retained membership, checkpoint and receipt later established inclusion.” |
| 2:35–3:00 | 08 · Jump to failure, then open MR3 vs MR4 | “MR4 had delivery, yet publication stopped after nine rounds. Client leadership reports are context, not votes. This was an unexpected noncompletion.” |
| 3:00–3:25 | 09 · Show Model integrity, then Explorer | “Of 70 native configurations, 60 finished all planned rounds. The audit found 332 exact matches among 332 reference comparisons. It did not compare all 367 checkpoints.” |
| 3:25–4:00 | 10 · Close on the evidence and its limits | “On eight paired schedules, direct delivery reached 29 of 80 scheduled checkpoints and the relay policy reached 71. It allowed another attempt and used 302,107 more adapter bytes. We observed no duplicate or unauthorized durable applications. Recovery relied on surviving storage and explicit resubmission.” |

## If asked about AI

Exit, open **AI & Telemetry**, choose **Load drift paused** and press Play. Select a feature to explain its scale. The uncalibrated detector score uses a 0.60 score gate. Silence can independently activate the compound alarm. The four percentages are scripted. The drift curve uses synthetic checks. Scroll down to the separate saved simulator studies. The shared classifier recognized all 270 crash observations, yet called 360 of 889 link failures crashes. Standard and shared policies each produced six unnecessary handovers across 140 trials. The evidence does not support an AI superiority claim. Learned decisions never authorize Raft votes or checkpoints.

## Navigation and backup

- Left and Right move the tour. Space toggles active playback. Use Enter for a focused button. Search and editable controls retain keyboard input.
- Escape or Exit leaves presentation mode. Restart returns to step 1. Each guided scenario begins paused. A browser refresh leaves presentation mode and opens the current section with default local controls.
- The [five dashboard screenshots](../docs/images/) are static Chrome captures. Identify them as recorded images if used instead of the interactive demo.
