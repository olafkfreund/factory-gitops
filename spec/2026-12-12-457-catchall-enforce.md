---
status: approved
issue: 457
intent: intent/2026-12-12-457-catchall-enforce.md
---

# Spec: the first-party catch-all denies instead of reporting

## Design

- `apps/kyverno-policies/manifests/report-first-party-image-outside-coverage-groups.yaml`: `validationFailureAction: Audit` becomes `Enforce`. The header comment's "AUDIT ONLY" paragraph and the `policies.kyverno.io/description` text say it denies, record that it was flipped after a clean Audit period (2026-11-16 to 2026-12-12; Factory#3701, factory-gitops#457), and name the rollback (`./PANIC.sh 1` or revert). Nothing else changes: same match, exclude, precondition and `failurePolicy: Ignore`, `background: true`.
- `apps/kyverno-policies/PANIC.sh`: add `CATCHALL=report-first-party-image-outside-coverage-groups` next to `POLICY` and `COVERAGE`. Level 1 loops over all three (`for p in "$POLICY" "$COVERAGE" "$CATCHALL"`), level 3 deletes all three, and `status` prints the catch-all's action and its standing `fail` rows separately. The usage comment ("both policies") says all three. The validate message keeps `NO COVERAGE GROUP (Factory#3701)` and its remediation but no longer says the image "is admitted".
- `docs/image-signature-admission.md`: in "Catch-all for namespaces with no coverage group (Factory#3701)" (about line 1678), replace "Audit only: it reports, it never blocks" with the enforcing description. A denied CREATE leaves no Pod and so no PolicyReport row: denial evidence is the admission response or the controller's `FailedCreate` event. A standing `fail` row is an existing Pod admitted before the flip or while Kyverno was down. Keep the flip procedure as history with the flip date and the clean-period evidence, and record the post-sync dry-run proof. Update the two "Audit-only catch-all" mentions (about lines 624 and 1747).
- Tests: `apps/kyverno-policies/tests/kyverno-test-first-party-outside-coverage.yaml` expects `fail`/`skip` results, which do not depend on the action, so it needs no change. CI (`manifest-validate.yml`, Kyverno CLI v1.18.2 and `assert-signature-lists-agree.py`) proves O1.

## Alternatives rejected

- `failurePolicy: Fail`: the coverage and signature policies use `Ignore`; changing the failure mode is a separate decision (an unavailable Kyverno would then block every Pod in the cluster outside the excluded namespaces).
- Adding a coverage group per namespace instead: no first-party workload runs outside the four namespaces today.

## Risks

- A future first-party workload in a new namespace is denied until that namespace gets a coverage group. That is the intended effect, and the deny message says what to do.
- Argo auto-sync applies the change on merge: announce first. `PANIC.sh 1` is the fast rollback.

## Verification

- O1: CI on the PR (Kyverno CLI tests, `assert-signature-lists-agree.py`, manifest validation) green. Locally: `yq '.spec.validationFailureAction' <manifest>` gives `Enforce`.
- Pre-merge (manager, read-only): no Deployment, StatefulSet, DaemonSet, CronJob or Job template outside the excluded namespaces uses a first-party image (a dormant template would get `FailedCreate` on its next Pod), and `check-report-freshness.sh` with `POLICY=<catch-all>` and `MIN_RESULTS=30` reports fresh rows with no `fail`.
- O2: after sync, `kubectl --context k3d-factory get clusterpolicy report-first-party-image-outside-coverage-groups -o jsonpath='{.spec.validationFailureAction}'` gives `Enforce`. `kubectl --context k3d-factory -n default run catchall-proof --image=ghcr.io/olafkfreund/aifactory:proof --restart=Never --dry-run=server` exits non-zero with `NO COVERAGE GROUP (Factory#3701)` in its output. A fresh-report check shows no standing `fail` row.
- O3: `bash -n apps/kyverno-policies/PANIC.sh`, and grep shows the level-1 loop names `$CATCHALL`; the doc and manifest no longer say Audit-only.
