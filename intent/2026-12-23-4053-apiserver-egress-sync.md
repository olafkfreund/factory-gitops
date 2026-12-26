---
status: approved
issue: 4053
author: olafkfreund
---

# Intent: a cluster restart must not leave the sandbox rule on an old API address

Issue: olafkfreund/Factory#4053.

## Problem

`factory-sandbox-jobs-egress` names the server node's address by hand. Docker
hands out node addresses in start order. After a restart the server and agent
can swap. `netpol-gate` then refuses every sandboxed job until someone edits the
file (Factory#871, #4035, #4052). The stale address is also wrong the other way:
it then belongs to the agent node, which task pods must not reach.

## Proposed outcome

- **O1.** After a restart that moves addresses, sandboxed jobs start again without an edit.
- **O2.** The rule never allows the agent node or the load balancer once it has followed the address.
- **O3.** If the automation fails, it writes no new address: the last one stays (the
  placeholder if it never succeeded) and the failure is reported.

## Affected users and systems

The live cluster `k3d-factory` (Argo CD deploys `main`), namespace `factory`,
AIFactory build Jobs and TFactory verify Jobs.

## Constraints

No recreation of the cluster. No new image or dependency. Fail closed. The owner
decides about the merge.

## Open questions

None. Settled here (Decided by the manager on the owner's pre-approval of 2026-12-23):

- Automate, do not only alert: an alert still leaves every job blocked until a person acts.
- The hand-written node address is removed, not kept beside the automatic one.
- It is removed in a second, small change, after the job has written the live
  address. So no merge leaves a time without a working rule. O1 and O3 hold after
  the first change. O2 holds after the second.
- The `netpol-gate` hint text stays as it is. Rule 4, which it names, gets a
  comment that sends the reader to the new policy.
