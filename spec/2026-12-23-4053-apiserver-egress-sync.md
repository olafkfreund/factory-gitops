---
status: approved
issue: 4053
intent: intent/2026-12-23-4053-apiserver-egress-sync.md
---

# Spec: a CronJob keeps the API server address in its own NetworkPolicy

Decided by the manager on the owner's pre-approval of 2026-12-23.

## Design

- New `apps/factory-namespace/manifests/apiserver-egress.yaml`:
  - NetworkPolicy `factory-sandbox-jobs-apiserver`: same podSelector as
    `factory-sandbox-jobs-egress`, Egress only, TCP 6443. Git holds the
    unroutable `192.0.2.1/32`.
  - CronJob `netpol-apiserver-sync` (every 2 minutes), stock pinned
    `python:3.12-slim`, stdlib script in a ConfigMap. It reads the
    `default/kubernetes` EndpointSlice and merge-patches `spec.egress`. It
    refuses anything but one address in 172.16.0.0/12 on port 6443.
  - ServiceAccount with two Roles limited by `resourceNames`: get and patch on
    that one policy, get on that one EndpointSlice. No create, no delete.
- `apps/factory-namespace/application.yaml`: `ignoreDifferences` on that
  policy's `/spec/egress`, plus `RespectIgnoreDifferences=true`.
- The work is two changes. Decided by the manager on the owner's pre-approval of
  2026-12-23.
  - First: the new objects, the ignore rule, the test and the messages. The
    hand-written address stays. Policies add up, so no time is left without a
    working rule.
  - Second, after the job has written the live address: the node address block
    leaves `factory-sandbox-jobs-egress`. The ClusterIP entry stays.
- The node probe message and the runbook name the new policy and CronJob.
- The `netpol-gate` failure hint is not changed. The gate script is copied five
  times into a Kyverno test fixture and nothing generates it. The hint names
  egress rule 4; a comment on rule 4 sends the reader to the new policy.

Why this shape: kube-router (k3s) filters after address translation, so the
ClusterIP entry does not match. Factory#4052 showed it: the ClusterIP entry was
present and the gate still failed on a wrong node address.

## Alternatives rejected

- Fixed node addresses. The cluster is created by `modules/containers/k3d.nix`
  in nixos_config with no `--subnet`; live containers have no static address
  (serverlb .2, agent .3, server .4). k3d assigns fixed addresses only at
  create. Doing it by hand needs `docker network disconnect` and `connect --ip`
  on the live nodes, is lost at the next recreate, and a dynamically addressed
  container can take the reserved address first.
- A rule without the node address. A subnet CIDR on 6443 opens the load
  balancer, which proxies the API on 6443. The ClusterIP alone does not match.
- Additive policy that leaves the old static address in Git for good. Policies
  add up, so after a swap the static entry opens the agent node. That breaks O2.
  It stays only until the second change.
- One change that adds the job and removes the address together. Task pods would
  lose the API until the first run, and longer if the job or the ignore rule did
  not work.
- Changing the `netpol-gate` hint and the five copies of the script in the
  fixture. It edits a Fail-policy patch for a message.
- The job patches `factory-sandbox-jobs-egress` itself. Its token could then
  rewrite the whole rule set, and Argo would have to ignore that whole list.
- The job creates the policy. `create` cannot be limited by resource name.
- A long-running watch Deployment. Faster, but `job-watchdog` already reports
  failing CronJobs and would not see a silent loop.
- Alert only. Jobs stay blocked until a person acts.

## Risks

- The job's token can patch the one policy's whole spec, so a compromised job
  pod could widen task egress. The script is fixed in Git, and Argo restores
  every field except `spec.egress`.
- Between a restart and the first run (about 2 minutes) the gate refuses jobs.
  In the same window the old address may belong to another node on 6443,
  including the load balancer. If the job keeps failing (refused endpoint, no
  scheduling, API error), that lasts until a run succeeds: the rule does not
  fall back to the placeholder. Today it lasts until a person edits.
- Until the second change, a swap still leaves the old address allowed by the
  static entry, as today. The second change ends that.
- `RespectIgnoreDifferences` acts only during a sync, so its effect is seen only on
  the live Argo. The plan has the owner start one sync while the hand-written
  address is still there, before the second change.
- PR 479 must be merged first. Otherwise the gate would pass while the
  hand-written address still opens the agent node.
- The API server address must stay in 172.16.0.0/12 and there must be one server.

## Verification

- O1: `.github/scripts/test_netpol_apiserver_sync.py` (address swap); after the
  merge, the live policy equals the live EndpointSlice.
- O2: the same test (the job writes only the endpoint address; in the second
  change, no hand-written node address is left in the old rule).
- O3: the same test (placeholder in Git, refused input leaves the last value, job
  outside the rule, deployment wiring, the API call); `job-watchdog` covers every
  CronJob.
