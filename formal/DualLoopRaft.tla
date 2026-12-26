---- MODULE DualLoopRaft ----
EXTENDS Integers, FiniteSets, Sequences

CONSTANTS Nodes, MaxTerm, MaxLog
NoVote == 0
Kinds == {"receipt", "encoder"}
Quorums == {q \in SUBSET Nodes : 2 * Cardinality(q) > Cardinality(Nodes)}
Prefix(s, n) == SubSeq(s, 1, n)
Starts(s, p) == Len(s) >= Len(p) /\ Prefix(s, Len(p)) = p
LastTerm(s) == IF s = <<>> THEN 0 ELSE s[Len(s)].term
Empty == [from |-> NoVote, to |-> NoVote, term |-> 0, log |-> <<>>, commit |-> 0]

VARIABLES term, vote, active, up, log, commit, elected, certificates,
          msg, cursor, pending, receipt, version, advised, oldTerm
vars == <<term, vote, active, up, log, commit, elected, certificates,
          msg, cursor, pending, receipt, version, advised, oldTerm>>
application == <<cursor, pending, receipt, version>>
history == <<elected, certificates>>

Init ==
    /\ term = [n \in Nodes |-> 0]
    /\ oldTerm = term
    /\ vote = [n \in Nodes |-> NoVote]
    /\ active = {} /\ up = Nodes
    /\ log = [n \in Nodes |-> <<>>]
    /\ commit = [n \in Nodes |-> 0]
    /\ elected = {} /\ certificates = {}
    /\ msg = Empty
    /\ cursor = [n \in Nodes |-> 0] /\ pending = {}
    /\ receipt = {} /\ version = [n \in Nodes |-> 0] /\ advised = FALSE

Elect(n, t, q) ==
    /\ n \in q /\ q \subseteq up /\ t > term[n]
    /\ \A p \in q :
        /\ (term[p] < t \/ (term[p] = t /\ vote[p] \in {NoVote, n}))
        /\ (LastTerm(log[n]) > LastTerm(log[p])
            \/ (LastTerm(log[n]) = LastTerm(log[p]) /\ Len(log[n]) >= Len(log[p])))
    /\ term' = [p \in Nodes |-> IF p \in q THEN t ELSE term[p]]
    /\ vote' = [p \in Nodes |-> IF p \in q THEN n ELSE vote[p]]
    /\ active' = (active \ q) \cup {n}
    /\ elected' = elected \cup {[term |-> t, node |-> n, log |-> log[n]]}
    /\ UNCHANGED <<up, log, commit, certificates, msg, application, advised>>

AppendEntry(n, kind) ==
    /\ n \in active /\ Len(log[n]) < MaxLog
    /\ log' = [log EXCEPT ![n] = Append(@, [term |-> term[n], kind |-> kind])]
    /\ UNCHANGED <<term, vote, active, up, commit, history, msg, application, advised>>

Send(n, p) ==
    /\ n \in active /\ n # p
    /\ msg' = [from |-> n, to |-> p, term |-> term[n], log |-> log[n], commit |-> commit[n]]
    /\ UNCHANGED <<term, vote, active, up, log, commit, history, application, advised>>

Deliver(p) ==
    /\ msg.to = p /\ p \in up /\ msg.term >= term[p]
    /\ vote' = [vote EXCEPT ![p] = IF msg.term > term[p] THEN NoVote ELSE @]
    /\ term' = [term EXCEPT ![p] = msg.term]
    /\ active' = active \ {p}
    /\ log' = [log EXCEPT ![p] = IF Starts(@, msg.log) THEN @ ELSE msg.log]
    /\ commit' = [commit EXCEPT ![p] = IF msg.commit > @ THEN msg.commit ELSE @]
    /\ UNCHANGED <<up, history, msg, application, advised>>

Commit(n, i) ==
    /\ n \in active /\ i > commit[n] /\ i <= Len(log[n])
    /\ LET p == Prefix(log[n], i) IN
        /\ p[i].term = term[n]
        /\ \E q \in Quorums : \A k \in q : Starts(log[k], p)
        /\ certificates' = certificates \cup {[term |-> term[n], log |-> p]}
    /\ commit' = [commit EXCEPT ![n] = i]
    /\ UNCHANGED <<term, vote, active, up, log, elected, msg, application, advised>>

Crash(n) ==
    /\ n \in up
    /\ up' = up \ {n} /\ pending' = pending \ {n} /\ active' = active \ {n}
    /\ UNCHANGED <<term, vote, log, commit, history, msg, cursor, receipt, version, advised>>

Restart(n) ==
    /\ n \notin up /\ up' = up \cup {n}
    /\ UNCHANGED <<term, vote, active, log, commit, history, msg, application, advised>>

BeginApply(n) ==
    /\ n \in up \ pending /\ cursor[n] < commit[n]
    /\ pending' = pending \cup {n}
    /\ UNCHANGED <<term, vote, active, up, log, commit, history, msg, cursor,
                   receipt, version, advised>>

FinishApply(n) ==
    /\ n \in pending \cap up
    /\ LET e == log[n][cursor[n] + 1] IN
        /\ receipt' = IF e.kind = "receipt" THEN receipt \cup {n} ELSE receipt
        /\ version' = [version EXCEPT ![n] =
                       IF e.kind = "encoder" /\ e.term > @ THEN e.term ELSE @]
    /\ cursor' = [cursor EXCEPT ![n] = @ + 1]
    /\ pending' = pending \ {n}
    /\ UNCHANGED <<term, vote, active, up, log, commit, history, msg, advised>>

Advice ==
    /\ advised' = ~advised
    /\ UNCHANGED <<term, vote, active, up, log, commit, history, msg, application>>

Step ==
    \/ Advice
    \/ \E n \in Nodes :
         \/ \E t \in 1..MaxTerm, q \in Quorums : Elect(n, t, q)
         \/ \E p \in Nodes : Send(n, p)
         \/ \E k \in Kinds : AppendEntry(n, k)
         \/ \E i \in 1..MaxLog : Commit(n, i)
         \/ Deliver(n) \/ Crash(n) \/ Restart(n) \/ BeginApply(n) \/ FinishApply(n)

Next == Step /\ oldTerm' = term
Spec == Init /\ [][Next]_vars

ElectionSafety ==
    \A a, b \in elected : a.term = b.term => a.node = b.node
LeaderCompleteness ==
    \A e \in elected, c \in certificates : c.term < e.term => Starts(e.log, c.log)
LogMatching ==
    \A a,b \in Nodes : \A i \in 1..Len(log[a]), j \in 1..Len(log[b]) :
        (i = j /\ log[a][i].term = log[b][j].term) => Prefix(log[a], i) = Prefix(log[b], i)
CommittedPrefix ==
    \A a,b \in Nodes :
        LET i == IF commit[a] < commit[b] THEN commit[a] ELSE commit[b] IN
        Prefix(log[a], i) = Prefix(log[b], i)
TermMonotonic == \A n \in Nodes : term[n] >= oldTerm[n]
Application ==
    \A n \in Nodes :
        /\ cursor[n] <= commit[n] /\ commit[n] <= Len(log[n])
        /\ ((n \in receipt) <=> (\E i \in 1..cursor[n] : log[n][i].kind = "receipt"))
        /\ version[n] \in {0} \cup {log[n][i].term : i \in 1..cursor[n]}
        /\ \A i \in 1..cursor[n] : log[n][i].kind = "encoder" => version[n] >= log[n][i].term
Safety == ElectionSafety /\ LeaderCompleteness /\ LogMatching /\ CommittedPrefix
          /\ TermMonotonic /\ Application
====
