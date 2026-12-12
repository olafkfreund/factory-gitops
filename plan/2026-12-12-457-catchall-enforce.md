---
status: approved
issue: 457
spec: spec/2026-12-12-457-catchall-enforce.md
coders:
  1: codex # owner rule (2026-12-10): Codex and agy implement, Claude manages
tiers:
  1: "heavy — admission policy change applied to the shared cluster on merge"
reviewers:
  - codex (plan) # agent-team: default plan reviewer; the step is heavy
  - claude (diff) # a provider other than the implementer (Codex)
files:
  - apps/kyverno-policies/manifests/report-first-party-image-outside-coverage-groups.yaml
  - apps/kyverno-policies/PANIC.sh
  - docs/image-signature-admission.md
  - plan/2026-12-12-457-catchall-enforce.md
dependencies: []
---

# Plan: the first-party catch-all denies instead of reporting

factory-gitops, branch `feat/3701-catchall-enforce` off `main`. The PR says `Refs #457` (closed after the live proof) and `Refs olafkfreund/Factory#3701`.

## Decisions carried from the spec

- Manifest `apps/kyverno-policies/manifests/report-first-party-image-outside-coverage-groups.yaml`:
  - `spec.validationFailureAction: Audit` becomes `Enforce`.
  - Rewrite the "AUDIT ONLY: reports, never blocks..." header paragraph: it now denies; it was flipped after a clean Audit period (2026-11-16 to 2026-12-12, 0 `fail` rows; Factory#3701, factory-gitops#457); rollback is `./PANIC.sh 1` or reverting the flip commit.
  - Change the `policies.kyverno.io/description` sentence "AUDIT mode: reported, never denied." to "ENFORCE mode: denied at admission."
  - Validate message: keep the `NO COVERAGE GROUP (Factory#3701): {{ uncovered | join(', ', @) }}.` opener and the remediation sentences; replace "so first-party images here are admitted with no signature check" with "so no signature check can run for first-party images here".
  - Keep `failurePolicy: Ignore`, `background: true`, and match, exclude, context and preconditions unchanged.
- `apps/kyverno-policies/PANIC.sh`:
  - Add `CATCHALL=report-first-party-image-outside-coverage-groups  # Enforce since factory-gitops#457` after the `COVERAGE=` line.
  - Level 1: `for p in "$POLICY" "$COVERAGE" "$CATCHALL"; do`.
  - Level 3 (about lines 138-142): delete the catch-all too, the same way it deletes the other two.
  - `status` (about lines 79-93): also print the catch-all's `validationFailureAction`, and list its standing `fail` rows under their own heading ("existing Pods outside coverage groups"), separately from the signature policy's.
  - In the usage comment, "both policies (signature + coverage)" becomes "all three policies (signature, coverage, catch-all)".
  - Leave `CTX` and the rest unchanged.
- `docs/image-signature-admission.md`:
  - Section "Catch-all for namespaces with no coverage group (Factory#3701)" (about line 1678): replace the "**Audit only: it reports, it never blocks.**" paragraph opener with an enforcing statement (keep the exclude-list and check-E sentences). In its result table, a standing `fail` is an existing Pod admitted before the flip or while Kyverno was down. A denied CREATE leaves no row: denial evidence is the admission response or the controller's `FailedCreate` event.
  - Turn the "**Flipping it to Enforce is the owner's decision.** ... Enforce is off today." paragraph into history: flipped on 2026-12-12 (factory-gitops#457) after 0 `fail` rows since 2026-11-16 (33 `skip` on 2026-12-12). Keep the dry-run proof command as the live check, and keep the rollback.
  - Line ~624 "reported by the Audit-only catch-all" becomes "denied by the catch-all"; line ~1747 "reported, not verified, by the Audit-only catch-all above" becomes "denied by the catch-all above (no verification runs there)".
  - Current operator text, not history, also changes: the summary and rollback lines at the top (about lines 3-8: `./PANIC.sh 1` now returns all three policies to Audit), the rollback description around lines 592-593, and the `FailedCreate` policy identifiers around lines 1597-1600 (add the catch-all).
  - Do not touch the historical Audit sections elsewhere.

## Done when

| Outcome | Proven by | When |
|---|---|---|
| O1 Catch-all is Enforce in git; Kyverno tests, signature-list check and manifest validation green | yq check plus PR CI (manifest-validate) | pre-merge |
| O2 Live: the policy is Enforce, a dry-run first-party Pod in default is denied, no fail row | kubectl checks after Argo sync | post-merge |
| O3 PANIC.sh level 1 covers the catch-all; docs and manifest describe it as enforcing | bash -n plus grep checks | pre-merge |

## Steps

1. Apply the decisions. → verify by (from the worktree root):
   ```bash
   test "$(yq '.spec.validationFailureAction + " " + .spec.failurePolicy' apps/kyverno-policies/manifests/report-first-party-image-outside-coverage-groups.yaml)" = "Enforce Ignore"
   bash -n apps/kyverno-policies/PANIC.sh && grep -n 'for p in "$POLICY" "$COVERAGE" "$CATCHALL"' apps/kyverno-policies/PANIC.sh && grep -c 'CATCHALL' apps/kyverno-policies/PANIC.sh   # >= 4 (definition, level 1, level 3, status)
   ! grep -n "Audit-only catch-all\|AUDIT ONLY\|AUDIT mode\|are admitted with no signature check" docs/image-signature-admission.md apps/kyverno-policies/manifests/report-first-party-image-outside-coverage-groups.yaml
   python3 apps/kyverno-policies/assert-signature-lists-agree.py
   ```
   (If `assert-signature-lists-agree.py` needs arguments or tools that are missing locally, report it; CI runs it with the Kyverno CLI v1.18.2.)
   Red run: the first command exits 1 before the change (the action is `Audit`).
   Deps: none
   Traps:
   - Do not run kubectl or any command against the cluster; the manager does the post-merge checks.
   - Keep edits to the named lines; this doc is long and other sections are history.
   - Never stage, commit or push; the manager does.

## Post-merge

1. Before the merge (manager, read-only, context `k3d-factory`): no Deployment/StatefulSet/DaemonSet/CronJob/Job template outside the excluded namespaces has a first-party image; `CTX=k3d-factory POLICY=report-first-party-image-outside-coverage-groups MIN_RESULTS=30 apps/kyverno-policies/check-report-freshness.sh` reports fresh rows and no `fail`. Then announce on the agent bus: Kyverno catch-all goes Enforce via Argo auto-sync.
2. After Argo syncs: `kubectl --context k3d-factory get clusterpolicy report-first-party-image-outside-coverage-groups -o jsonpath='{.spec.validationFailureAction}'` gives `Enforce`. `kubectl --context k3d-factory -n default run catchall-proof --image=ghcr.io/olafkfreund/aifactory:proof --restart=Never --dry-run=server` exits non-zero with `NO COVERAGE GROUP (Factory#3701)` in its output. After the next background scan, the freshness check above still shows no `fail`. Record the result in the doc's catch-all section in a follow-up commit if it differs from the plan, tick O2 on #457 and close it.

## Tests

The commands under step 1, all green; PR CI green.

## Rollback

`./PANIC.sh 1` (fast; it turns Argo auto-sync off and puts all three policies in Audit). Then revert the merge commit, and once the revert is on `main` run `./PANIC.sh restore` and check that auto-sync is back and the signature and coverage policies are `Enforce` again.

## Deviations

None yet.

## Evidence

- 1: `test "$(yq '.spec.validationFailureAction + " " + .spec.failurePolicy' <catch-all manifest>)" = "Enforce Ignore"` → exit 0; `bash -n PANIC.sh` plus greps → exit 0, `for p in "$POLICY" "$COVERAGE" "$CATCHALL"` at line 105, CATCHALL count 5; stale-wording grep → no match; `python3 apps/kyverno-policies/assert-signature-lists-agree.py` → exit 0 (26 globs, 10 signature rules, 3 coverage rules, 4 namespaces agree)
- 1 red: the same `test "$(yq ...)" = "Enforce Ignore"` before the change → exit 1 (manifest said `Audit Ignore`)
- O1: `test "$(yq ...)" = "Enforce Ignore"` → exit 0
- O3: `grep -c CATCHALL apps/kyverno-policies/PANIC.sh` → 5; `bash -n apps/kyverno-policies/PANIC.sh` → exit 0

## Review triage

- codex-plan r1: 9 findings
- codex-plan r1 F1 [blocker] dormant workload templates are not covered by a clean Pod report => fixed (plan: pre-merge template inventory; run 2026-12-12: none found, 33 Pods outside coverage, none first-party)
- codex-plan r1 F2 [blocker] the report query is not a freshness check and prints nothing on zero rows => fixed (plan: check-report-freshness.sh with POLICY and MIN_RESULTS=30)
- codex-plan r1 F3 PANIC level 3 would leave the catch-all denying => fixed (plan)
- codex-plan r1 F4 revert alone does not restore Argo auto-sync after PANIC 1 => fixed (plan rollback)
- codex-plan r1 F5 a denied CREATE leaves no PolicyReport row => fixed (spec and plan wording; dry run must exit non-zero with the message)
- codex-plan r1 F6 PANIC status and current runbook text omit the catch-all => fixed (plan)
- codex-plan r1 F7 Closes would close #457 before the live proof => fixed (Refs #457)
- codex-plan r1 F8 the yq check exits 0 on Audit => fixed (test assertion)
- codex-plan r1 F9 the deny message says images are admitted => fixed (message wording)
- claude-diff r1: 3 findings
- claude-diff r1 F1 the proof command uses --context k3d-factory while PANIC.sh defaults CTX=factory => rejected: the live context is k3d-factory, so the doc is right; PANIC.sh's CTX=factory default is older than this change and out of scope (operators pass CTX=)
- claude-diff r1 F2 the doc rollback drops the plan's follow-up check and says flip commit => fixed (docs rollback names the merge commit and the status check)
- claude-diff r1 F3 the skip row omits excluded namespaces; Ignore also admits on a webhook timeout => fixed (table wording)
