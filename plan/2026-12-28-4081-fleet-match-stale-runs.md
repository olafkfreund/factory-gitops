---
status: approved
issue: 4081
tiers:
  1: "standard - local new logic with a regression check in the built-in self-test"
reviewers:
  - agy (plan)  # can the change hide a real mismatch
  - agy (diff)  # a provider other than the implementer
files:
  - apps/fleet-match/manifests/manifests.yaml
  - plan/2026-12-28-4081-fleet-match-stale-runs.md
dependencies: []
---

# Plan: the fleet check trusts a running HEAD over an incomplete run list

## Why

On 2026-12-28 the check raised a critical alert for TFactory twice (Factory#4079, #4080) while the
service ran main's newest commit. GitHub's list of deploy runs lacked the newest run in those
rounds, so an older build counted as the newest.

## Proposed outcome

- **O1.** No alert when a Deployment and its ready pod run main's newest commit and the run list lacks that commit's run.
- **O2.** Another Deployment that lags behind, or a pod that never rolled out, is still reported in that case.

## Design

In `assess()`: if a successful run is known, no run in the list is for HEAD, and some Deployment
asks for an image of HEAD, then HEAD is the expected build and its commit age the age. An image
tag of HEAD can only come from a build of HEAD.

Not changed: a run for HEAD in the list (failed, cancelled, in flight) keeps its meaning, and an
unreadable list stays a blind spot.

Rejected: reading the list again (it may lack the run again); alerting only after two rounds
(delays real alerts, and #4079 would still be wrong if it lasted two rounds).

Risk: a hand-made image tagged with HEAD's hash would count as built. `carries()` already trusts tags.

## Done when

| Outcome | Proven by | When |
|---|---|---|
| O1 no false alert | self-test case `seen` in `match.py selftest` | pre-merge |
| O2 real lag still reported | self-test cases `lag` and `unready` | pre-merge |

## Steps

1. `apps/fleet-match/manifests/manifests.yaml`, `assess()` and `_selftest()`: the rule above and the three cases -> verify by `python3 match.py selftest` on the extracted script, red without the rule.
   Deps: none
   Traps: the script is embedded in YAML, keep the indentation; merging to main deploys it.
   Skills: none

## Tests

Extract `match.py` from the manifest and run `python3 match.py selftest`: exit 0, `selftest OK`.

## Rollback

Revert the commit; ArgoCD puts the old script back.

## Deviations

None yet.

## Evidence

- 1 red: `python3 match.py selftest` without the rule → AssertionError, both false problems of #4080
- 1: `python3 match.py selftest` → exit 0, selftest OK
- O1: `python3 match.py selftest` → case `seen` passes
- O2: `python3 match.py selftest` → cases `lag` and `unready` pass

## Review triage

- agy-plan r1: 2 findings
- agy-plan r1 F1 No test for a failed run of HEAD in the list => fixed (apps/fleet-match/manifests/manifests.yaml)
- agy-plan r1 F2 The lag test did not say which Deployment is reported => fixed (apps/fleet-match/manifests/manifests.yaml)
- agy-diff r1: 0 findings
