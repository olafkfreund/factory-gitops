---
status: draft
issue: 4053
spec: spec/2026-12-23-4053-apiserver-egress-sync.md
tiers:
  1: "heavy — network security rule on the production cluster"
  2: "heavy — RBAC and a job that edits a NetworkPolicy in production"
  3: "standard — messages only, but one sits inside a Fail-policy Kyverno patch"
reviewers:
  - agy (plan) # default plan review; the work is heavy
  - agy (diff) # independent diff review of a security change
files:
  - apps/factory-namespace/manifests/apiserver-egress.yaml
  - apps/factory-namespace/manifests/kustomization.yaml
  - apps/factory-namespace/manifests/networkpolicy-sandbox-jobs.yaml
  - apps/factory-namespace/application.yaml
  - apps/netpol-node-probe/manifests/manifests.yaml
  - apps/kyverno-policies/manifests/gate-task-pods-on-network-policy.yaml
  - .github/scripts/test_netpol_apiserver_sync.py
  - .github/workflows/netpol-apiserver-sync-test.yml
  - docs/runbooks/k3d-restart.md
  - intent/2026-12-23-4053-apiserver-egress-sync.md
  - spec/2026-12-23-4053-apiserver-egress-sync.md
  - plan/2026-12-23-4053-apiserver-egress-sync.md
dependencies:
  - .github/workflows/netpol-apiserver-sync-test.yml # new uses: lines, same pins as the other test workflows
---

# Plan: the sandbox rule follows the API server address

factory-gitops, issue olafkfreund/Factory#4053, base `main`. The PR says
`Refs olafkfreund/Factory#4053` and closes it only after the post-merge checks.
**The owner decides about the merge. Merging deploys to the live cluster.**

Precondition: factory-gitops PR 479 (Factory#4052, address 172.18.0.4) is merged
first. This change removes the line it edits.

## Decisions (Decided by the manager on the owner's pre-approval of 2026-12-23)

- A CronJob writes the API server's address into its own NetworkPolicy
  `factory-sandbox-jobs-apiserver`. Git holds `192.0.2.1/32` (fails closed).
- The hand-written node address leaves `factory-sandbox-jobs-egress`. Keeping
  it would open the agent node after a swap.
- Argo CD ignores only `spec.egress` of the new policy
  (`ignoreDifferences` + `RespectIgnoreDifferences=true`).
- Rights by `resourceNames`: get and patch one NetworkPolicy, get one
  EndpointSlice. No create.
- Only port 6443 on the node address. kube-router filters after address
  translation, so 443 was never needed there. ClusterIP keeps 6443 and 443.
- Rejected: fixed node addresses (needs network surgery on the live nodes, lost
  at recreate), a subnet CIDR (opens the load balancer), alert only (jobs stay
  blocked).
- Known limit: the job's token can patch that policy's whole spec.
- Known limit: a failing job keeps the last address. After a swap the old one
  stays allowed on 6443 (only that port) until a run succeeds. No fallback to the
  placeholder.

## Done when

| Outcome | Proven by | When |
|---|---|---|
| O1 After a restart that moves addresses, sandboxed jobs start again without an edit | `test_netpol_apiserver_sync.py` swap case | pre-merge |
| O2 The rule never allows the agent node or the load balancer once it has followed the address | same test: only the endpoint address, no hand-written node address | pre-merge |
| O3 A failing job writes no new address and is reported | same test: placeholder, refused input keeps the last value, job outside the rule, wiring, API call; job-watchdog covers all CronJobs | pre-merge |
| O4 The live policy holds the live address and Argo CD leaves it there | Post-merge steps 1 to 3 | post-merge |

## Steps

A tried patch of all steps exists (`wave4/gitops4053.patch` in the manager's
scratchpad). The text below is enough without it.

1. `networkpolicy-sandbox-jobs.yaml`, egress rule 4 (about lines 190-213):
   delete the `ipBlock` for `172.18.0.x/32` and its comment, keep
   `10.43.0.1/32` with ports 6443 and 443, and rewrite the rule comment to say
   why the node address now lives in `apiserver-egress.yaml` and must not be
   added back. Write `.github/scripts/test_netpol_apiserver_sync.py` first and
   see it fail on the old file.
   Deps: none
   Traps: leave `172.18.0.1/32` (Ollama). Keep "rule 4" numbering: comments
   refer to it.
   Skills: none
2. New `apiserver-egress.yaml` (NetworkPolicy, ServiceAccount, Role and
   RoleBinding in `factory` and in `default`, ConfigMap `sync.py`, CronJob
   `*/2 * * * *`), add it to `kustomization.yaml`, add `ignoreDifferences` and
   `RespectIgnoreDifferences=true` to `application.yaml`, add the workflow
   `netpol-apiserver-sync-test.yml`.
   `sync.py`: read
   `/apis/discovery.k8s.io/v1/namespaces/default/endpointslices/kubernetes`;
   require one address, IPv4 in 172.16.0.0/12, ports `[6443]`, else raise;
   merge-patch `spec.egress` only when it differs.
   Deps: 1
   Traps: the job pod must not carry `factory.io/kind` (it would be under the
   rule it repairs). `startingDeadlineSeconds: 60` or the CronJob stops after
   100 missed runs. Use the python image digest already pinned in the repo. The
   script must be extractable by `extract_embedded_script.py`.
   Skills: none
3. `netpol-node-probe` "UNKNOWN" message: name the new policy and CronJob.
   `gate-task-pods-on-network-policy.yaml`: the same in `allow_hint` (it sends
   the operator to rule 4, which no longer holds a node address) and in the two
   comments beside it.
   `docs/runbooks/k3d-restart.md`: same in the symptom table, plus a section
   "The API server address" (what keeps it, how to check, how to run it at
   once).
   Deps: 2
   Traps: the probe script is POSIX sh inside a ConfigMap; no backticks or
   quotes inside the echo string. The gate script is inside a Kyverno patch: no
   dollar-paren anywhere, comments included. Its Kyverno checks run in
   `manifest-validate.yml`; they must pass before the merge.
   Skills: none

## What happens at the merge

1. Argo CD's root app updates the `factory-namespace` Application
   (ignoreDifferences). The Kyverno policy app syncs the new gate message; only
   new pods get it.
2. `factory-namespace` syncs: the new objects appear and the static node address
   is removed.
3. Until the first CronJob run (up to about 2 minutes plus pod start) sandboxed
   jobs cannot reach the API: `netpol-gate` refuses new ones, and a running
   verify job cannot dispatch lanes. Merge with no task Jobs running
   (`kubectl get jobs -n factory`) and post on the agent bus first.
4. A netpol-node-probe run inside that window may fail once.

If the sync lands before the Application change, selfHeal may put the
placeholder back once; the next run repairs it.

## Post-merge

Owner or manager, on the cluster host.

1. Close the window at once:
   `kubectl create job -n factory --from=cronjob/netpol-apiserver-sync sync-first`,
   then `kubectl logs -n factory job/sync-first` shows `changed` or `unchanged`.
2. `kubectl get netpol factory-sandbox-jobs-apiserver -n factory -o jsonpath='{.spec.egress}'`
   names the address from `kubectl get endpointslice kubernetes -n default`.
3. After at least 10 minutes: `factory-namespace` is Synced, the address is
   still there, and the next netpol-node-probe Job succeeded. If the address
   flips back to `192.0.2.1`, roll back.
4. At the next planned restart, confirm O1 (the job log shows `changed` if
   addresses moved). Do not restart the cluster only for this.

## Tests

```bash
python3 .github/scripts/extract_embedded_script.py \
  apps/factory-namespace/manifests/apiserver-egress.yaml sync.py /tmp/netpol_apiserver_sync_extracted.py
python3 .github/scripts/test_netpol_apiserver_sync.py          # OK
python3 .github/scripts/check_workflow_duplication.py          # rc 0
python3 .github/scripts/test_extract_all_embedded.py           # 4 passed
kubectl kustomize apps/factory-namespace/manifests             # builds
```

The Kyverno CLI and kubeconform are not on the authoring host; CI
(`manifest-validate.yml`) is their check.

Run with a temporary HOME.

## Rollback

Revert the merge commit on `main` (owner). Argo prunes the new objects and
restores the static entry. That entry holds the address from the day of the
merge: check `kubectl get endpointslice kubernetes -n default` and correct it in
the same revert PR.

## Deviations

## Evidence

## Review triage
