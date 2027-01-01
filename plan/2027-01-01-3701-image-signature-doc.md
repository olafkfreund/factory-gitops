---
status: approved
issue: 3701
tiers:
  1: "light — two passages of one document"
reviewers:
  - codex   # diff review
files:
  - plan/2027-01-01-3701-image-signature-doc.md
  - docs/image-signature-admission.md
dependencies: []
---

# Plan: two out-of-date statements in the image signature document (olafkfreund/Factory#3701)

## Why

`docs/image-signature-admission.md` says two things in the present tense that are no longer so:

- the installed Kyverno release is `v1.12.6`; `apps/kyverno/manifests/kustomization.yaml` installs `v1.18.2`;
- two runner packages are private and are expected to report `fail`; all first-party packages are public
  (Factory#563), and the document says so elsewhere.

## Proposed outcome

- **O1.** The document names the Kyverno release that the manifests install.
- **O2.** The runner images section says that the runner packages are public.

## Design

Correct the two passages and nothing else. Records of past measurements stay as they are. No manifest changes.

## Done when

| Outcome | Proven by | When |
|---|---|---|
| O1 release | read-back against the kustomization | pre-merge |
| O2 packages | anonymous tag list of both packages answers 200 | pre-merge |

## Steps

1. `docs/image-signature-admission.md`: in "What this PR adds" write `v1.18.2`; in "Runner images" replace the paragraph
   that starts "Two of the eleven are expected to report `fail`" with one that says they are public since Factory#563
   → verify by `grep -n 'v1.12.6\|expected to report' docs/image-signature-admission.md`
   Deps: none
   Traps: public repository
   Skills: none

## Tests

The grep of step 1 finds neither statement (the dated `v1.12.6 -> v1.18.2` record stays).

## Rollback

Revert the commit.

## Deviations

None yet.

## Evidence

- 1: `grep -n 'v1.12.6\|expected to report' docs/image-signature-admission.md` → only the dated `v1.12.6 -> v1.18.2` record
- O1: docs/image-signature-admission.md
- O2: `curl` of the anonymous tag list of `tfactory-runner-nix` and `tfactory-runner-portal-ui` → 200 for both

## Review triage

- (filled after review)

- codex-diff r1: not obtained (two corrected sentences in a document; read by the manager)
