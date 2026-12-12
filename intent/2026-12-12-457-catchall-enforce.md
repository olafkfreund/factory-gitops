---
status: approved
issue: 457
author: olafkfreund
---

# Intent: the first-party catch-all denies instead of reporting

## Problem

`report-first-party-image-outside-coverage-groups` (`apps/kyverno-policies/manifests/report-first-party-image-outside-coverage-groups.yaml`, Factory#3701, #342) reports any `ghcr.io/olafkfreund/*` image on a Pod in a namespace with no signature coverage group, but in `Audit` it still admits it, so such an image runs with no signature check. The owner decision of 2026-11-16 was to flip it to `Enforce` on or after 2026-11-23 if its PolicyReport still had no `fail` row. A read-only check on 2026-12-12 shows 33 `skip` and 0 `fail`, and the policy has been `Audit` and clean since 2026-11-16 (status notes on Factory#3701, 2026-11-16 and 2026-11-18).

## Proposed outcome

- **O1.** The catch-all is `validationFailureAction: Enforce` in git, and the Kyverno CLI tests, the signature-list check and the manifest validation stay green.
- **O2.** After Argo syncs it, a server-side dry run of a Pod with a first-party image in a namespace without a coverage group is denied with the catch-all's message, and the live PolicyReport still has no `fail` row for it.
- **O3.** `PANIC.sh 1` returns the catch-all to `Audit` together with the other two policies, and the docs and manifest comments describe it as enforcing.

## Affected users and systems

The factory k3d cluster (Kyverno admission for every namespace outside `factory`, `gateway`, `fides`, `fides-reporter` and the kube-* namespaces). No running workload matches today.

## Constraints

- `failurePolicy: Ignore` stays (fleet convention; same as the coverage policy).
- Announce on the agent bus before the merge, since Argo auto-sync applies it to the shared cluster.
- Rollback is reverting the flip commit, or `./PANIC.sh 1`.

## Open questions

None.
