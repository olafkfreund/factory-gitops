---
status: draft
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

factory-gitops, branch `feat/3701-catchall-enforce` off `main`. The PR says `Closes #457` and `Refs olafkfreund/Factory#3701`.

## Decisions carried from the spec

- Manifest `apps/kyverno-policies/manifests/report-first-party-image-outside-coverage-groups.yaml`:
  - `spec.validationFailureAction: Audit` becomes `Enforce`.
  - Rewrite the "AUDIT ONLY: reports, never blocks..." header paragraph: it now denies; it was flipped after a clean Audit period (2026-11-16 to 2026-12-12, 0 `fail` rows; Factory#3701, factory-gitops#457); rollback is `./PANIC.sh 1` or reverting the flip commit.
  - Change the `policies.kyverno.io/description` sentence "AUDIT mode: reported, never denied." to "ENFORCE mode: denied at admission."
  - Keep `failurePolicy: Ignore`, `background: true`, and match, exclude, context, preconditions and message unchanged.
- `apps/kyverno-policies/PANIC.sh`:
  - Add `CATCHALL=report-first-party-image-outside-coverage-groups  # Enforce since factory-gitops#457` after the `COVERAGE=` line.
  - Level 1: `for p in "$POLICY" "$COVERAGE" "$CATCHALL"; do`.
  - In the usage comment, "both policies (signature + coverage)" becomes "all three policies (signature, coverage, catch-all)".
  - Nothing else.
- `docs/image-signature-admission.md`:
  - Section "Catch-all for namespaces with no coverage group (Factory#3701)" (about line 1678): replace the "**Audit only: it reports, it never blocks.**" paragraph opener with an enforcing statement (keep the exclude-list and check-E sentences). In the result table text, `fail` means a denied Pod, or on a background scan a Pod admitted before the flip or while Kyverno was down.
  - Turn the "**Flipping it to Enforce is the owner's decision.** ... Enforce is off today." paragraph into history: flipped on 2026-12-12 (factory-gitops#457) after 0 `fail` rows since 2026-11-16 (33 `skip` on 2026-12-12). Keep the dry-run proof command as the live check, and keep the rollback.
  - Line ~624 "reported by the Audit-only catch-all" becomes "denied by the catch-all"; line ~1747 "reported, not verified, by the Audit-only catch-all above" becomes "denied by the catch-all above (no verification runs there)".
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
   yq '.spec.validationFailureAction, .spec.failurePolicy' apps/kyverno-policies/manifests/report-first-party-image-outside-coverage-groups.yaml   # Enforce, Ignore
   bash -n apps/kyverno-policies/PANIC.sh && grep -n 'for p in "$POLICY" "$COVERAGE" "$CATCHALL"' apps/kyverno-policies/PANIC.sh
   ! grep -n "Audit-only catch-all\|AUDIT ONLY\|AUDIT mode" docs/image-signature-admission.md apps/kyverno-policies/manifests/report-first-party-image-outside-coverage-groups.yaml
   python3 apps/kyverno-policies/assert-signature-lists-agree.py
   ```
   (If `assert-signature-lists-agree.py` needs arguments or tools that are missing locally, report it; CI runs it with the Kyverno CLI v1.18.2.)
   Red run: the first command prints `Audit` before the change.
   Deps: none
   Traps:
   - Do not run kubectl or any command against the cluster; the manager does the post-merge checks.
   - Keep edits to the named lines; this doc is long and other sections are history.
   - Never stage, commit or push; the manager does.

## Post-merge

1. Before the merge, the manager announces on the agent bus: Kyverno catch-all goes Enforce via Argo auto-sync.
2. After Argo syncs: `kubectl --context factory get clusterpolicy report-first-party-image-outside-coverage-groups -o jsonpath='{.spec.validationFailureAction}'` gives `Enforce`. `kubectl --context factory -n default run catchall-proof --image=ghcr.io/olafkfreund/aifactory:proof --restart=Never --dry-run=server` is denied with `NO COVERAGE GROUP (Factory#3701)`. The doc's PolicyReport `fail` query returns nothing. Tick O2 on #457 and close it.

## Tests

The commands under step 1, all green; PR CI green.

## Rollback

`./PANIC.sh 1` (fast), then revert the merge commit.

## Deviations

None yet.

## Evidence

## Review triage
