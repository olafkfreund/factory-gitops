---
status: approved
issue: 448
intent: intent/2026-11-30-448-private-standup-publication.md
amends: spec/2026-11-30-448-private-standup-publication.md
---

# Spec amendment: Mount a GitHub credential for notes publication

## Design

- Register the initialized private repository `olafkfreund/rfactory-standup-notes` (GitHub ID `1477760711`, default branch `main`) on the existing GitHub.com connection in CFactory tenant `default`. Bind it as an additional repository to `tfactory-testing` with canonical project ID `5d78d4b9-35f9-4445-92c1-78f3ff60a494`. Keep the existing default repository and shared connection credential.
- Add the optional absolute file setting `CFACTORY_NOTES_PUBLICATION_GITHUB_TOKEN_FILE` in CFactory. A deployment that sets it must also pin a publication tenant, configure exactly one project and GitHub repository ID in the private map, and leave the public map empty. Reject malformed or incompatible configuration. Deployments with the file setting omitted retain the existing connection-credential path.
- Wire the file setting into the notes MCP service. In its shared destination check, validate the pinned tenant, canonical project, repository membership and exact GitHub API origin before reading the token. Use that token for the existing GitHub verification and publication requests. Verify immutable repository ID and private visibility before authorization. Apply the same check to preview, dispatch revalidation, replay and status. Read the file at use time so rotation takes effect when the mount refreshes. A missing, unreadable, invalid or rejected file credential produces the existing safe refusal or unconfirmed result. File mode has no fallback to an installation, the shared connection credential or an environment token.
- Provision a fine-grained GitHub credential restricted to the notes repository with repository metadata read, contents read/write and pull requests read/write permissions. Keep the recovery copy in the operator's encrypted credential store. Provision it out of band as `Secret/cfactory-notes-github` in namespace `factory` and mount it read-only through a Secret volume in the CFactory backend container only. Use the existing non-root workload group to grant read access to the file. Mount the directory so updates can reach the pod. Keep the token out of Git, application environment variables, RFactory, command arguments, logs and evidence. Document provisioning, rotation, revocation and restore in the GitOps secret inventory.
- Promote the CFactory code with the publication tenant unset. Stage the repository binding, mount and separate RFactory MCP key, then load the pinned tenant, production allowlists and token-file setting together while RFactory publication is off. Turn on RFactory only after the running policy and credential pass the read-only preflight. The RFactory confirmation, dedicated `notes_read` and `notes_write` key, and production synthetic acceptance from the approved spec still apply.
- For rollback use RFactory drain and revoke the dedicated MCP key's `notes_write` scope when needed. Keep the notes GitHub file setting, read-capable credential, binding and ledgers in place for reconciliation. Disable CFactory publication if reverting to a build that lacks mounted-credential support.

## Alternatives rejected

- A second GitHub.com connection contradicts CFactory's one-connection-per-host model. The existing production connection serves 55 repositories, so replacing its credential with the notes token would break access for other workflows.
- Using the existing shared token for notes would give publication access to a broader credential than it needs. Keeping a separate file also allows independent rotation and revocation.

## Risks

- A wrong file, a missing mount or an expired credential stops notes operations and can delay reconciliation. Verify the projected file under the backend UID and check the destination before enabling RFactory. Preserve working read access through a rotation or drain.
- The immutable ID and confirmed private visibility are checked on each destination authorization. Treat an already dispatched GitHub operation as potentially completed and reconcile by operation ID before retrying.

## Verification

- Test enabled file mode with the exact policy and reject invalid settings, missing files, wrong tenant/project/repository, changed identity and public or unknown visibility. Verify the file token is used on the approved GitHub origin, shared credential lookup is never invoked in file mode, and existing connection mode still works. Check that blocked operations perform no GitHub writes and valid replay and status remain read-only.
- Verify the running CFactory image and mount metadata, test read-only discovery for the approved and an alternate repository, and check that existing shared credentials still serve their normal routes. Provision and rotate with credential values suppressed from output. Verify failure behavior with local fixtures.
- Confirm one signed-in synthetic publication from shared RFactory. Verify one dated Markdown file in one private PR, matching SHA-256 for preview, download and the committed file, and read-only recovery of the same PR. Record non-secret evidence before closing GitOps #448 and RFactory #58.
