# D21 focused review and resolution

A separate read-only reviewer inspected the new policy/composition modules and tests. No real data or approvals were accessed by the reviewer.

One P2 finding: PublicationService recovery checks ran after target metadata initialization. A new synthetic regression failed (recovery-red.txt), proving leftover metadata. The coordinator moved the same recovery check under the admission management lock before DDL, retaining the original later check. The 18-test final run passes, including no metadata on recovery rejection. No re-review or broad unrelated regression was run.

The reviewer found no activation/real-write path in the unactivated contracts: simulation/derivation always executable=false; real sources are refused; legacy core validators are unchanged. This is not approval of the governance policy or evidence of real business acceptance.
