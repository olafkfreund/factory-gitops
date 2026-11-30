---
status: approved
issue: 448
spec: spec/2026-11-30-448-notes-only-github-credential.md
amends: plan/2026-11-30-448-private-standup-publication.md
coders:
  1: codex # Implement and exercise the credential boundary in CFactory.
  4: agy # Wire the existing Kubernetes mounts and document secret recovery and rotation.
  5: manager # Change the production flag after verifying the live preflight.
reviewers:
  - agy # Check the plan for fail-closed configuration, staging and rollback.
  - claude # Review the implementation independently of both code workers.
files:
  - plan/2026-11-30-448-notes-only-github-credential.md
  - apps/cfactory/manifests/manifests.yaml
  - apps/rfactory/manifests/manifests.yaml
  - docs/secrets-management.md
  - "CFactory:apps/backend/cfactory/config.py"
  - "CFactory:apps/backend/cfactory/mcp.py"
  - "CFactory:apps/backend/cfactory/notes_publication.py"
  - "CFactory:tests/test_notes_publication.py"
  - "CFactory:tests/test_notes_publication_mcp.py"
  - "nixos_config:secrets/factory-secret-cfactory-api-keys.age"
dependencies: []
---

# Plan amendment: Mount the notes-only GitHub credential

The private allowlist is deployed in CFactory at `sha-10b5c5d`, with publication off. The private repository `olafkfreund/rfactory-standup-notes` exists with immutable GitHub ID `1477760711` and default branch `main`. Use CFactory tenant `default` and the existing `tfactory-testing` project, canonical ID `5d78d4b9-35f9-4445-92c1-78f3ff60a494`. Add the repository to that project on the existing GitHub.com connection. Preserve the current default repository, shared GitHub credential, project access and approval flow.

This amendment carries forward the remaining original rollout, including a dedicated RFactory-to-CFactory key, the read-only preflight and signed-in acceptance. Complete the CFactory code and release through `dev` and a promotion PR to `main`. Use the GitOps issue branch for the staged rollout and a follow-up PR for enabling RFactory. Link both approved artifacts and this plan from the PRs. The manager handles commits, GitHub and live cluster operations. Announce each shared rollout on the agent bus and verify the cluster context. Obtain specific owner approval if any build or deploy needs p510.

## Steps

1. **Implement and test the mounted credential mode.** In CFactory `apps/backend/cfactory/config.py` alongside the publication settings around line 226, add optional `CFACTORY_NOTES_PUBLICATION_GITHUB_TOKEN_FILE`. Validate a supplied path as absolute and nonblank. With that setting present require a pinned tenant, a private map containing exactly one canonical project and one positive immutable GitHub ID, and an empty public map. An omitted setting preserves existing configuration and connection credential behavior. In `apps/backend/cfactory/mcp.py` around line 1632 pass the file setting to the notes service. In `apps/backend/cfactory/notes_publication.py` around line 114 use the existing pinned tenant and project membership checks and exact GitHub.com origin, and check the selected project before reading the mount. Read the file at each destination authorization so Kubernetes volume refresh supports rotation. Accept one nonempty UTF-8 token with a trailing line ending, refuse unreadable or malformed contents, and route through the existing GitHub provider and immutable identity and private visibility checks. File mode must never look up a connection credential or fall back after I/O, identity or provider rejection. Keep preview, each dispatch recheck, replay and status on the same path. In `tests/test_notes_publication.py` and `tests/test_notes_publication_mcp.py` exercise configured and omitted modes, invalid settings, missing, unreadable and malformed files, token refresh, wrong tenant/project/repository/host, replacement ID and public or unknown visibility. Use a fake provider to check the token reaches only the GitHub endpoint, no disallowed operations write, a working connection credential cannot rescue a failed file credential, and valid replay and status remain read-only. Check new failures avoid emitting the token. Run focused and full backend tests, changed-file Ruff and mypy ratchet, and PR CI.
2. **Promote with publication off.** Promote the tested CFactory build through the normal release path. On `k3d-factory` in namespace `factory`, verify the running digest, ready replicas and backend health. Confirm the tenant is still unset and the live MCP tool list has zero notes publication tools before enabling production settings.
3. **Register the destination and provision credentials.** Verify the repository ID, private visibility and default branch again before registration. Add it to the existing CFactory GitHub.com connection with `aifactory_project_id` set to the approved canonical project ID and `make_default=false`. Verify the project lookup and unchanged default. Provision a fine-grained GitHub token limited to that repository with Metadata read, Contents read/write and Pull requests read/write. Use the owner's encrypted credential store for recovery and transfer through a protected file or standard input to `Secret/cfactory-notes-github` field `github-token` in namespace `factory`. Avoid passing values as arguments, storing them in a client-side apply annotation, or including them in evidence. Separately, append a distinct RFactory MCP key with only `notes_read` and `notes_write` to the existing agenix inventory and sync `Secret/cfactory-api-keys` preserving the existing entries and legacy `api-key` field. Use the existing `nixos_config/modules/containers/k3d.nix` seed path. Provision the same MCP key as field `cfactory-notes-publication-key` in `Secret/rfactory-notes-publication`. Point the operator's existing `scope.cluster.json` source field `notes_publication_key_file` to `/run/rfactory/keys/cfactory-notes-publication-key` and update `Secret/rfactory-config` through the existing bootstrap with the other values preserved.
4. **Stage the mounts and restricted policy.** In `apps/cfactory/manifests/manifests.yaml` (backend container around line 201), mount only the `github-token` Secret item at `/run/cfactory/notes-github/github-token` using a read-only directory volume in the backend container. Use the existing supplemental workload group for read access, set the Secret item mode to `0440`, and avoid a `subPath` mount so projected files refresh. Set the token-file setting, tenant `default`, public map `{}` and private map `{"5d78d4b9-35f9-4445-92c1-78f3ff60a494":[1477760711]}` in the same rollout. In `apps/rfactory/manifests/manifests.yaml` (the `stage-keys` init container around line 130), mount the separate MCP Secret only into the existing key init container and stage its copy under the app UID with mode `0600` in the existing memory volume. Keep RFactory publication off. Update the Secret inventory, rotation ledger and documentation in `docs/secrets-management.md` for both independent credentials, including recovery after Secret loss, verifying a refreshed token before revocation, and preserving the existing shared credential. Run the GitOps validation. Check live images, ready replicas, mount access under the backend and RFactory UIDs, and RFactory downloads with publication off. With the dedicated MCP key, use read-only destination discovery for the approved pair and an alternate registered repository. Confirm shared GitHub and MCP credentials retain their normal read paths and the general MCP keys lack publication write access. Use local tests to prove refusals independent of GitHub permissions.
5. **Enable RFactory only after the preflight passes.** Confirm a signed-in approver is available for acceptance on the selected project. Use a separate GitOps PR to set `RFACTORY_NOTES_PUBLICATION=on`. Require passing GitOps CI and ready RFactory replicas, and verify the approver sees the publication option.
6. **Verify shared acceptance.** Use one synthetic note from a signed-in approver on shared RFactory. Select the private repository, verify its identity and visibility in preview, download the Markdown and confirm once. Verify on GitHub that one PR adds one dated file and compare the SHA-256 of the preview, download and committed bytes. Check the operation ID and verify it returns the same PR with no repeat write. Check drain behavior in the RFactory tests. Post only non-secret verification on GitOps #448 and RFactory #58 and close both after acceptance passes. Reconcile any ambiguous write before retrying.

## Tests

- CFactory from the feature worktree with its existing development environment. Run `just bootstrap` if the virtual environment is absent, then `just test tests/test_notes_publication.py tests/test_notes_publication_mcp.py tests/test_notes_publication_store.py`, `just test` and required PR CI.
- GitOps. Run `kustomize build apps/cfactory/manifests`, `kustomize build apps/rfactory/manifests` and `python3 scripts/rotation-ledger-check.py --validate-only docs/secrets-management.md`. Require the blocking manifest validation workflow and verify the running digests, readiness, mounted file metadata and restricted policy.
- RFactory. Run `node --test web/test/notes.test.js web/test/server.test.js` with workspace dependencies. Verify in drain that new preview and confirmation are blocked while downloads and read-only operation status work. Complete the live acceptance in step 6.

## Rollback

If preflight fails, keep RFactory off. After activation, switch to `RFACTORY_NOTES_PUBLICATION=drain` and, when central write access must be cut, remove `notes_write` while retaining `notes_read`. Keep the notes GitHub file setting, usable read access, allowlists, project binding and both ledgers for reconciliation. Check already dispatched operations by ID. If CFactory must revert to an older build, remove the publication tenant setting before exposing the older executable to traffic, keep RFactory drained and the write scope revoked, and resume read-only reconciliation when the guarded build is back.

## Deviations

- Step 3 uses the existing agenix `factory-secrets` GitHub token as a temporary exception approved by the owner. The token has broader GitHub permissions. The dedicated backend-only mount, pinned tenant, single private repository allowlist, empty public allowlist and refusal without fallback still apply. Replace the temporary token with a fine-grained token for the private repository when available. Coordinate rotation with the other consumers of the shared token.
