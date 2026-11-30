---
status: approved
issue: 448
author: olafkfreund
---

# Intent: Enable RFactory standup publication for one private repository

## Problem

The RFactory notes page can publish an approved file through CFactory. An isolated browser run verified the exact bytes in a GitHub pull request. The shared deployment still lacks the project binding and scoped service credential it needs for approved production notes. [RFactory #58](https://github.com/olafkfreund/RFactory/issues/58)

## Proposed outcome

Use the existing `tfactory-testing` RFactory project and a dedicated private GitHub destination, proposed as `olafkfreund/rfactory-standup-notes`. A signed-in approver can explicitly select that repository, preview the exact Markdown and visibility, and confirm one dated file in a pull request. Publication is available only for the selected production destination. A lost result stays checkable by operation ID.

## Affected users and systems

Approvers and meeting participants on the shared RFactory project page, the shared CFactory service and its repository binding, the GitOps manifests, and the dedicated GitHub repository. The public `ai-mirror` PR remains evidence of the isolated check.

## Constraints

- Keep the destination private and verify its immutable GitHub repository identity. A change to public or unknown visibility blocks the write.
- Keep the production authorization limited to the chosen project and repository. Retain existing project access and approval requirements. Use a dedicated notes service credential with the required CFactory scopes.
- Manage workload configuration declaratively. Use the existing runtime credential provisioning paths. Keep credential values out of Git, logs, command output and the publication audit.
- Stop new confirmations during rollback while preserving existing downloads, read-only status and the metadata needed for reconciliation.
- Use synthetic notes for the production smoke check. Verify the shared workflow before closing [RFactory #58](https://github.com/olafkfreund/RFactory/issues/58).

## Open questions

None. The owner delegated destination selection. The spec will establish how to enforce the single private repository and provision its scoped credentials.
