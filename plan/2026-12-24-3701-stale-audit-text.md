---
status: approved
issue: 3701
tiers:
  1: "standard: comment, message-string and README edits in ten files with a parsed-YAML equality check"
  2: "light: documentation"
reviewers:
  - agy (plan) # default plan review; Codex is paused
  - agy (diff) # a provider other than the implementer
files:
  - apps/kyverno-policies/application.yaml
  - apps/kyverno/application.yaml
  - apps/kyverno/manifests/kustomization.yaml
  - apps/kyverno-policies/manifests/deploy-dryrun-sa-dryrun-only.yaml
  - .github/workflows/manifest-validate.yml
  - apps/kyverno-policies/manifests/verify-factory-image-signatures.yaml
  - apps/kyverno-policies/manifests/require-first-party-signature-coverage.yaml
  - apps/kyverno-runner-probe/application.yaml
  - apps/kyverno-runner-probe/manifests/manifests.yaml
  - apps/kyverno-runner-probe/README.md
  - docs/image-signature-admission.md
  - plan/2026-12-24-3701-stale-audit-text.md
dependencies: []
---

# Plan: remove the remaining Audit-era text around the signature policies (Factory#3701)

Decided by the manager on the owner's pre-approval of 2026-12-23.

## Why

The issue is `olafkfreund/Factory#3701`. Most of it is done:

- Item 1, namespaces with no coverage group: catch-all added (factory-gitops#342),
  then flipped to Enforce (factory-gitops#458, which closed factory-gitops#457;
  the files cite #457).
- Item 2, offline ephemeral-container tests for `factory`, `gateway` and `fides`:
  done (factory-gitops#336, #344). The live `kubectl debug` check is still open
  and is the owner's.
- Item 3, the four Audit-era points in `docs/image-signature-admission.md`: done
  (factory-gitops#336, #344).
- Stale `gateway` skip rows: gone (issue comment of 2026-11-16).

What is left in files: comments that still say these policies only report. For
example `verify-factory-image-signatures.yaml` says "AUDIT/WARN ONLY ... do NOT
deny" and "a report signal here, not a gate" above `validationFailureAction:
Enforce`. A reader could believe an unsigned image is admitted.

## Proposed outcome

- **O1.** Of the lines in `apps`, `.github`, `docs` and `scripts` that contain
  `audit` (any case) or `522`, none says the signature or coverage policies only
  report today. Dated records may say it about the past. The two live strings
  under Design / Rejected are the exception.
- **O2.** No manifest changes once parsed, so Argo CD has nothing new to apply.
- **O3.** The live ephemeral-container check is written as exact commands with an
  explicit context.

The same three files of `apps/kyverno-runner-probe` carried this text too, so
they are included.

Decided by the manager on the owner's pre-approval of 2026-12-23: after three
reviews found more stale lines, one complete sweep was made over those four
folders. 428 lines matched: 354 correct, 53 historical, 21 stale. Two of the
stale lines are the live strings. The patch fixes or marks the rest. The sweep
covers only lines with those two words. It does not prove anything about other
wording.

## Design

Edit comments, Markdown and one CI error message only. Dated records in the document stay, marked as
historical where they read as current advice.

Rejected:

- Changing the live strings too. Two remain stale: the
  `policies.kyverno.io/description` annotation of
  `verify-factory-image-signatures` ("AUDIT mode: ... never denied", and it names
  only `factory`), and the coverage denial message ("nothing but Audit noise").
  Changing them alters a live Enforce ClusterPolicy on merge. That makes the task
  heavy, for two sentences.
- A CI check for the word "Audit". The word is correct in many historical passages.
- New policy tests. The ephemeral-container cases already exist and pass.

Risk: a comment edit that damages YAML. Step 1 compares the parsed documents.

## Done when

| Outcome | Proven by | When |
|---|---|---|
| O1 no matching line says report-only | the grep and marker blocks in Tests print nothing | pre-merge |
| O2 parsed manifests unchanged | the yq comparison in Tests prints nothing | pre-merge |
| O3 live check has exact commands | the live-check block in Tests prints nothing | pre-merge |

## Steps

1. Comments, one README section and one CI message string. No manifest value
   changes.
   - `apps/kyverno/application.yaml:7-9`: replace "AUDIT-ONLY ... path to
     Enforce" with "The signature policy (Factory#522) and the coverage policy
     (Factory#3664) are Enforce: a violating Pod is denied."
   - `apps/kyverno-policies/manifests/deploy-dryrun-sa-dryrun-only.yaml:27-28`:
     "Unlike the signature policies here, which are Audit" becomes "Like the
     signature policies here".
   - `.github/workflows/manifest-validate.yml`, comment above the ratchet
     (lines 589-595): no policy in `apps/kyverno-policies` checks
     `securityContext`, so none rejects such a pod. The signature policy checks
     images, not hardening. This step is CI-side. Do not claim it is the only
     enforcement anywhere.
   - Same file, message at lines 825-828: "Kyverno is in Audit mode
     (Factory#522) and will ADMIT this pod" becomes "No Kyverno policy checks
     securityContext, so the pod is admitted". The check itself is unchanged.
   - `apps/kyverno-policies/application.yaml:9`: "AUDIT MODE ONLY." becomes
     "The signature and coverage policies ENFORCE."
   - `apps/kyverno/manifests/kustomization.yaml:11-13`: the signature and
     coverage policies are Enforce with `failurePolicy: Ignore`, so a Kyverno
     outage does not block admission through them.
     `gate-task-pods-on-network-policy` is the one (scoped) `Fail` policy.
   - `apps/kyverno-policies/manifests/verify-factory-image-signatures.yaml`: the
     comment "WHAT THIS NOW BLOCKS" names the four namespaces the rules match
     instead of "every namespace except kube-system and kyverno". Also:
     - line 22: "is in Audit that is" becomes "was in Audit that was";
     - line 53: drop "and especially before Factory#522 flips this to Enforce";
     - lines 187-189: delete the "AUDIT/WARN ONLY" line and the empty `#` line.
       Extend the existing "ENFORCE since Factory#522" line with ": a violating
       Pod is denied." Do not add a second ENFORCE line;
     - lines 213-214: a Kyverno outage or webhook timeout admits, but a webhook
       that answers and cannot verify still denies;
     - line 250: drop "Audit phase:";
     - line 577: "nothing but Audit noise" becomes "nothing but denied Pods".
   - `apps/kyverno-policies/manifests/require-first-party-signature-coverage.yaml`,
     above "Measured on kyverno v1.18.2" (about line 106): add "HISTORICAL
     (this paragraph and the next): measured at Audit. At Enforce the Pod is
     denied."
   - `apps/kyverno-runner-probe/manifests/manifests.yaml`, header comments only
     (above the first `---`): line 16 "Enforce is" becomes "Enforce was". Mark
     lines 122-131 HISTORICAL, in the past tense, and add "The policy is Enforce
     now (Factory#3664): a Pod it matches and fails is denied."
   - `apps/kyverno-runner-probe/application.yaml:15`: "Factory#522 must read
     THIS ... before flipping" becomes "Factory#522's flip to Enforce was to be
     judged from THIS, not from the at-rest board."
   - `apps/kyverno-runner-probe/README.md:140`: heading becomes "The #522 gate
     had a third term". Say the flip has happened and keep the SQL.
   → verify by the yq comparison, the list script and the suites in Tests.
   Deps: none
   Traps: do not touch the annotation or the `message:` string. Do not edit the
   `probe.py` text inside the probe ConfigMap: that changes a manifest value. The gate policy
   makes the Kyverno CLI segfault unless `matchConditions` is removed on a copy.
   Skills: none
2. `docs/image-signature-admission.md`:
   - "Reading the audit results": replace "check what would have been denied" with
     "a denied CREATE leaves no PolicyReport row; the reports show what the
     background scan finds on existing Pods". Keep the heading (anchor).
   - Same section, dry-run probe: at Enforce a failing image is denied, not
     warned; the "green light for the next phase" line is historical.
   - "Observing a deny": add "Historical: this was run on 2026-08-05, while the
     policy was still `Audit`."
   - "Re-measurement, 2026-08-07": mark "do not flip yet" and the
     "Recommendation" subsection as historical.
   - "Notes": digest pinning "can ride along with the Enforce move" becomes "these
     policies do not do" it.
   - "Live check: kubectl debug": add `--context k3d-factory` to every `kubectl`
     command and `--field-selector=status.phase=Running` to the Pod lookup.
   → verify by the grep in Tests.
   Deps: none
   Traps: keep dated measurements as they are.
   Skills: none

## Post-merge

The commands name the context `k3d-factory`, as the catch-all section of the
document does. Some scripts here use `factory`. Use the name your kubeconfig has.

Owner only. It writes to the production cluster. It is not part of this change
and does not block the merge. Expected: each `debug` is denied with
`require-first-party-signature-coverage` in the message.

```bash
kubectl --context k3d-factory get validatingwebhookconfiguration -o json \
  | jq -r '.items[] | select(.metadata.name|test("kyverno")) | .webhooks[].rules[].resources[]' \
  | grep -c 'pods/ephemeralcontainers'          # expect >= 1
for ns in factory gateway fides; do
  POD=$(kubectl --context k3d-factory -n "$ns" get pod \
    --field-selector=status.phase=Running -o name | head -1)
  kubectl --context k3d-factory -n "$ns" debug "$POD" \
    --image=ghcr.io/olafkfreund/not-a-rule:1 -- true
  kubectl --context k3d-factory -n "$ns" get "$POD" \
    -o jsonpath='{.spec.ephemeralContainers}'; echo   # expect empty
done
```

If one is admitted, delete that Pod (this removes the ephemeral container) and
keep item 2 of Factory#3701 open. If all three are denied, post the output on
Factory#3701.

Before closing Factory#3701: the PR description and the issue comment must list
the two live strings under Design / Rejected as still stale. Close only if the
owner accepts that, or after a follow-up fixes them.

## Tests

From the repo root. The grep must print nothing. Before the change it prints
the stale lines:

```bash
D=docs/image-signature-admission.md
grep -rniE 'AUDIT.ONLY|AUDIT MODE ONLY|AUDIT/WARN ONLY|does NOT deny|do NOT deny|which are Audit|in Audit mode|not a gate|report signal here|# Audit phase:|validationFailureAction: Audit \(see|ride along|what would (have been|be) denied|returns the reason as a warning|light for the next phase|it CONSTRAINS NOTHING|policy is `Audit` for everything|Enforce is "Audit is quiet|emit no admission warning at Audit|neither channel says|flips this to Enforce|must read THIS|gate has a third term now' \
  apps/kyverno apps/kyverno-policies apps/kyverno-runner-probe .github/workflows "$D"
```

The markers and the live-check commands must hold. Prints nothing:

```bash
D=docs/image-signature-admission.md
P=apps/kyverno-policies/manifests
has() { grep -qF "$2" "$1" || echo "$1 lacks: $2"; }
has $P/require-first-party-signature-coverage.yaml 'HISTORICAL (this paragraph and the next)'
has $P/verify-factory-image-signatures.yaml 'was in Audit that was'
has $P/verify-factory-image-signatures.yaml 'nothing but denied Pods'
has apps/kyverno/application.yaml 'coverage policy (Factory#3664)'
has apps/kyverno-runner-probe/README.md 'Historical: the flip to `Enforce` has happened.'
has $D 'as of that date: **do not flip yet**'
has $D 'Historical: this was run on 2026-08-05'
has $D 'Historical (2026-08-07): the flip has since happened.'
live=$(awk '/^## Live check: kubectl debug/{f=1;next} /^## /{f=0} f' $D)
grep 'kubectl ' <<<"$live" | grep -v -- '--context k3d-factory'
grep -qF -- '--field-selector=status.phase=Running' <<<"$live" || echo "no Running selector"
```

The comparison must print nothing, and the list script must print `ok`:

```bash
for y in apps/kyverno/application.yaml apps/kyverno/manifests/kustomization.yaml apps/kyverno-policies/application.yaml apps/kyverno-policies/manifests/*.yaml apps/kyverno-runner-probe/application.yaml apps/kyverno-runner-probe/manifests/manifests.yaml; do
  [ "$(git show origin/main:"$y" | yq -o=json)" = "$(yq -o=json "$y")" ] || echo "CHANGED $y"
done
python3 apps/kyverno-policies/assert-signature-lists-agree.py
```

For the workflow, the file must parse and the edited step's Python must compile:

```bash
yq -o=json .github/workflows/manifest-validate.yml | python3 -I -c '
import json,re,sys
for job in json.load(sys.stdin)["jobs"].values():
    for s in job["steps"]:
        for m in re.finditer(r"<<-?\s*.?(PY\w*|EOF).?[^\n]*\n(.*?)\n\s*\1\s*$", s.get("run",""), re.S|re.M):
            if "import " in m.group(2): compile(m.group(2), s.get("name","?"), "exec")
'
```

Kyverno suites with the CLI version CI uses (v1.18.2):

```bash
tmp=$(mktemp -d); cp -r apps "$tmp/"
yq -i 'del(.spec.webhookConfiguration.matchConditions)' "$tmp/apps/kyverno-policies/manifests/gate-task-pods-on-network-policy.yaml"
for f in "$tmp"/apps/kyverno-policies/tests/kyverno-test*.yaml; do
  kyverno test "$(dirname "$f")" -f "$(basename "$f")" | grep 'Test Summary'
done
```

Expected: 3, 13, 16, 8, 171 and 34 passed, 0 failed.

A trial of the change on 2026-12-24 passed all of the above, with the suites run
without network. Each of the 29 changed blocks was undone alone on a copy, and
the grep, marker or comparison blocks failed every time.

## Rollback

Revert the merge commit. Nothing live changes.

## Deviations

None yet.

## Evidence

- 1: 8935dbd822
- 1: `check.sh` (the blocks in Tests as one script) → exit 0, before the change exit 1 with 10 failures
- 1: `kyverno test` 1.18.2 on the six suites → 245 passed, 0 failed
- 2: docs/image-signature-admission.md
- O1: `check.sh`, stale phrases → none, before the change exit 1
- O2: `check.sh`, parsed manifests against the old copy → equal
- O3: `check.sh`, live check section → every kubectl line names its context

## Review triage

- agy-plan r1: 5 findings
- agy-plan r1 F1 [blocker] High `.github/workflows/manifest-validate.yml:589-595`: Missed stale Audit-era comment in a file Step 1 already edits. It states: `"The fleet's Kyverno policy is \`Audit\ => fixed (d3357dc9da)
- agy-plan r1 F2 Medium `apps/kyverno-runner-probe/manifests/manifests.yaml:122-131`: Missed stale Audit-era comment stating `require-first-party-signature-coverage` `"CANNOT close it for => fixed (d3357dc9da)
- agy-plan r1 F3 Low `apps/kyverno-policies/manifests/verify-factory-image-signatures.yaml:53`: Missed stale present/future-tense phrase `"before Factory#522 flips this to Enforce"`, not  => fixed (d3357dc9da)
- agy-plan r1 F4 Low `plan/2026-12-24-3701-stale-audit-text.md:67-69` (and `:27`): Proposed replacement for `apps/kyverno/application.yaml:7-9` (`"The signature and coverage policies are  => fixed (d3357dc9da)
- agy-plan r1 F5 Low `plan/2026-12-24-3701-stale-audit-text.md:82-84`: Replacing `verify-factory-image-signatures.yaml:187` with `"ENFORCE since Factory#522: a violating Pod is denied."`  => fixed (d3357dc9da)
- agy-plan r2: 0 findings
- agy-diff r1: 1 finding
- agy-diff r1 F1 Low plan/2026-12-24-3701-stale-audit-text.md:204-224 (and apps/kyverno-policies/manifests/verify-factory-image-signatures.yaml:191-193): The namespace-scope fix in the "W => rejected: true, but it is a one-time check of a comment; the rule names were read from the parsed policy
