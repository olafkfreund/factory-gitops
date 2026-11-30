---
status: approved
issue: 448
intent: intent/2026-11-30-448-private-standup-publication.md
---

# Spec: Enable RFactory standup publication for one private repository

## Design

- Use the existing `tfactory-testing` production project, canonical ID `5d78d4b9-35f9-4445-92c1-78f3ff60a494`. Create and initialize the dedicated private repository `olafkfreund/rfactory-standup-notes`, then verify its visibility, immutable GitHub repository ID and default branch. Register it as an additional CFactory repository for this project in tenant `default`. Preserve the project's default repository and existing RFactory project access. Use a tenant-managed GitHub credential or installation restricted to the dedicated repository, with the permissions required to verify the destination and open the notes PR.
- Add `CFACTORY_NOTES_PUBLICATION_PRIVATE_ALLOWLIST` alongside the existing tenant and public allowlist settings in CFactory's `apps/backend/cfactory/config.py`. Use the existing project-ID to positive-integer GitHub repository-ID map format. An omitted private map preserves existing behavior, an explicit empty map denies all private destinations, and malformed input fails configuration validation. Apply the private map in `apps/backend/cfactory/notes_publication.py` at the shared destination check, using the canonical project and current GitHub identity and visibility. The check covers destination preview, dispatch revalidation, replay and status. Production sets the private map to the single verified pair and keeps the public map empty. A replacement repository with the same name, a different project or an unsupported visibility fails the check.
- Issue a dedicated CFactory key with `notes_read` and `notes_write` only. Add it to the existing agenix-managed CFactory key inventory, preserving the other entries and the legacy single-key Secret field. Provision the RFactory copy as a separate runtime Kubernetes Secret, so the existing `rfactory-keys` bootstrap and rotation can run independently. Document its provisioning and rotation alongside the existing Secret inventory in `docs/secrets-management.md`. In `apps/rfactory/manifests/manifests.yaml`, reuse the init container to stage the key as a dedicated mode-`0600` file in the existing memory volume. Point `scope.source.notes_publication_key_file` at that file through the existing RFactory scope provisioning path. Keep key material out of tracked files, command output and evidence.
- Promote the CFactory build with the private authorization check through its normal release path. Load and verify the restricted production policy in `apps/cfactory/manifests/manifests.yaml` and stage the RFactory key and scope with publication disabled. Enable `RFACTORY_NOTES_PUBLICATION=on` only after confirming that the running CFactory enforces the selected pair and that the required credential and project binding are in place. The existing signed-in approver flow remains responsible for preview and explicit confirmation of exact bytes.
- Roll back activation with `RFACTORY_NOTES_PUBLICATION=drain` and remove `notes_write` from the dedicated CFactory key when write access needs to be revoked. Preserve `notes_read`, the destination policy and binding, and both services' operation state so an authorized approver can reconcile a previously confirmed operation. Treat an already dispatched operation as potentially completed and check it by operation ID.

## Alternatives rejected

- A filter confined to the RFactory UI or scope would leave direct calls with the dedicated MCP credential outside the filter. The server-side policy applies to both entry points.
- An empty public allowlist alone still allows every eligible private destination in the configured tenant. A GitHub credential restricted to one repository also leaves policy dependent on which CFactory connection a request selects.
- Reusing the isolated public test repository would expose the production output to the public. The private repository also keeps notes separate from the project's default development repository.

## Risks

- The private allowlist defaults to existing behavior for other deployments. Set the exact production map before exposing publication tools and verify it from the running service before turning on RFactory.
- Wrong credential scope, a missing mounted key, a stale project binding or an unexpected repository identity can prevent publication or RFactory startup. Stage with publication disabled and check both services' readiness before activation.
- Changing the destination identity or visibility, removing read access or losing the operation state can leave an earlier result unresolved. Retain the binding, read access and state through drain and reconciliation.

## Verification

- Exercise CFactory's configuration and shared authorization checks for an omitted map, an explicit empty map, the allowed pair, a different private repository, a different project, a replacement ID and public or unknown visibility. Confirm that blocked writes create no branch, file or PR. Run the CFactory tests and the GitOps validation and verify the deployed images and readiness.
- With the dedicated credential, check the selected destination and a different eligible repository in production using read-only discovery. Verify the generic credentials have no publication write access. Record only non-secret evidence.
- Use a signed-in approver on the shared RFactory deployment to preview and confirm one synthetic standup note. Verify one PR with one dated Markdown file in the selected private repository. Compare its SHA-256 to the preview and download, then verify that checking the known operation ID returns the same PR without another write. Verify drain behavior in tests and preserve the operation metadata.
- Record production evidence on GitOps #448 and RFactory #58 without publishing the private note or its contents. Close RFactory #58 once the shared acceptance check passes.
