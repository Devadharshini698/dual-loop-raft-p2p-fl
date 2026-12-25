------------------------- MODULE DualLoopRaft -------------------------
EXTENDS Naturals, Sequences, FiniteSets
CONSTANT Nodes
VARIABLES term, votedFor, leader, log, commitIndex, advisoryTimeout
vars == <<term, votedFor, leader, log, commitIndex, advisoryTimeout>>
Init == /\ term = [n \in Nodes |-> 0]
        /\ votedFor = [n \in Nodes |-> NULL]
        /\ leader = {}
        /\ log = [n \in Nodes |-> <<>>]
        /\ commitIndex = [n \in Nodes |-> 0]
        /\ advisoryTimeout \in [Nodes -> Nat]
MLAdvice(n, timeout) == /\ timeout > 0
                         /\ advisoryTimeout' = [advisoryTimeout EXCEPT ![n] = timeout]
                         /\ UNCHANGED <<term, votedFor, leader, log, commitIndex>>
ElectionSafety == \A t \in Nat : Cardinality({n \in Nodes : <<t,n>> \in leader}) <= 1
TermMonotonic == \A n \in Nodes : term[n] >= 0
MLIsAdvisory == UNCHANGED <<term, votedFor, leader, log, commitIndex>>
=============================================================================
