---
status: approved
issue: 4053
spec: spec/2026-12-23-4053-apiserver-egress-sync.md
tiers:
  1: "heavy — RBAC and a job that edits a NetworkPolicy in production"
  2: "standard — messages and comments; one is a string in a POSIX sh script"
  3: "heavy — removes a network security rule on the production cluster"
reviewers:
  - agy (plan) # default plan review; the work is heavy
  - agy (diff) # independent diff review of a security change
files:
  - apps/factory-namespace/manifests/apiserver-egress.yaml
  - apps/factory-namespace/manifests/kustomization.yaml
  - apps/factory-namespace/manifests/networkpolicy-sandbox-jobs.yaml
  - apps/factory-namespace/application.yaml
  - apps/netpol-node-probe/manifests/manifests.yaml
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

factory-gitops, issue olafkfreund/Factory#4053, base `main`. Both PRs say
`Refs olafkfreund/Factory#4053`. The second one closes it, after its checks.
**The owner decides about each merge. Merging deploys to the live cluster.**

Base: `origin/main` plus the one-line change of factory-gitops PR 479
(Factory#4052, address 172.18.0.4). **Order: PR 479, then the
first change, then the second. Do not merge the first change before PR 479.**
Without PR 479 the hand-written address is the agent node; the job would write
the server's address, the gate would pass, and task pods would run with a way to
the agent node on 6443 and 443. Check before the first merge: egress rule 4 on
`main` names the address of `kubectl get endpointslice kubernetes -n default`.

## Decisions (Decided by the manager on the owner's pre-approval of 2026-12-23)

- A CronJob writes the API server's address into its own NetworkPolicy
  `factory-sandbox-jobs-apiserver`. Git holds `192.0.2.1/32` (fails closed).
- Two changes. The first adds the job beside the hand-written address. The second
  removes the address after the job has written the live one. Neither merge has a
  time without a working rule.
- The address does leave in the end. Keeping it would open the agent node after a
  swap.
- The `netpol-gate` script is not changed. Its hint names egress rule 4, and the
  script is copied five times into
  `apps/kyverno-policies/tests/patched-gate-task-pods-on-network-policy.yaml`
  with no generator. A comment on rule 4 sends the reader to the new policy.
- Argo CD ignores only `spec.egress` of the new policy.
- Rights by `resourceNames`: get and patch one NetworkPolicy, get one
  EndpointSlice. No create.
- Only port 6443 on the node address. kube-router filters after address
  translation. ClusterIP keeps 6443 and 443.
- Rejected: fixed node addresses (needs network surgery on the live nodes, lost
  at recreate), a subnet CIDR (opens the load balancer), alert only (jobs stay
  blocked).
- Known limit: the job's token can patch that policy's whole spec.
- Known limit: a failing job keeps the last address. After a swap the old one
  stays allowed on 6443 until a run succeeds. No fallback to the placeholder.

## Done when

| Outcome | Proven by | When |
|---|---|---|
| O1 After a restart that moves addresses, sandboxed jobs start again without an edit | `test_sync` swap case; the live policy holds the live address and keeps it | first change, before and after its merge |
| O2 The rule never allows the agent node or the load balancer once it has followed the address | `test_sync` (only the endpoint address); `test_old_rule_has_no_node_address` | second change |
| O3 A failing job writes no new address and is reported | `test_sync`, `test_api`, `test_job`, `test_rights`, `test_wiring`, `test_policy`; `job-watchdog` covers all CronJobs | first change, before the merge |

## Steps

A tried patch of the first change is `wave4/gitops4053.patch` in the manager's
scratchpad, the second is `wave4/gitops4053-part2.patch`, the test is in
`wave4/gitops4053-tests/`. The text below says what they do.

1. First change. Write `.github/scripts/test_netpol_apiserver_sync.py`, see it
   fail, then add the parts below.
   Deps: none
   red: `python3 -m pytest -q .github/scripts/test_netpol_apiserver_sync.py`
   (7 failed before, 7 passed after; extract `sync.py` first, see Tests)

   a. New `apps/factory-namespace/manifests/apiserver-egress.yaml`, listed in
   `kustomization.yaml` as `- apiserver-egress.yaml`. The policy is exactly:

   ```yaml
   apiVersion: networking.k8s.io/v1
   kind: NetworkPolicy
   metadata:
     name: factory-sandbox-jobs-apiserver
     namespace: factory
     labels:
       app.kubernetes.io/part-of: factory
   spec:
     podSelector:
       matchLabels:
         factory.io/kind: task
       matchExpressions:
         - { key: factory.io/run-kind, operator: DoesNotExist }
     policyTypes:
       - Egress
     egress:
       - to:
           - ipBlock:
               cidr: 192.0.2.1/32
         ports:
           - protocol: TCP
             port: 6443
   ```

   The `matchExpressions` line keeps investigation pods out. They must not reach
   the API server. The test compares this `podSelector` with the one of
   `factory-sandbox-jobs-egress`.

   b. In the same file: ServiceAccount `netpol-apiserver-sync` in `factory`.
   Role and RoleBinding of that name in `factory`
   (`apiGroups: ["networking.k8s.io"]`, `resources: ["networkpolicies"]`,
   `resourceNames: ["factory-sandbox-jobs-apiserver"]`,
   `verbs: ["get", "patch"]`) and in `default`
   (`apiGroups: ["discovery.k8s.io"]`, `resources: ["endpointslices"]`,
   `resourceNames: ["kubernetes"]`, `verbs: ["get"]`). Both bindings name the
   ServiceAccount in `factory`.

   c. In the same file: ConfigMap `netpol-apiserver-sync-script`, key `sync.py`,
   standard library only.
   - GET `/apis/discovery.k8s.io/v1/namespaces/default/endpointslices/kubernetes`.
   - Require one address, ports `[6443]`, IPv4 (`ipaddress.IPv4Address`) in
     `172.16.0.0/12`. Else raise and write nothing.
   - GET the policy under
     `/apis/networking.k8s.io/v1/namespaces/factory/networkpolicies/`. If
     `spec.egress` differs from the one wanted (that address `/32`, TCP 6443),
     merge-patch `{"spec": {"egress": ...}}`. Else write nothing.
   - Call `https://kubernetes.default.svc` with the ServiceAccount token, TLS
     checked against the ServiceAccount `ca.crt`, timeout 15 s, content type
     `application/merge-patch+json`.
   - Keep `extract_embedded_script.py` able to extract it.

   d. In the same file: CronJob `netpol-apiserver-sync` in `factory`.
   - `schedule: "*/2 * * * *"`, `concurrencyPolicy: Forbid`,
     `startingDeadlineSeconds: 60` (else it stops after 100 missed runs),
     `successfulJobsHistoryLimit: 1`, `failedJobsHistoryLimit: 3`.
   - Job: `backoffLimit: 1`, `activeDeadlineSeconds: 100`,
     `restartPolicy: Never`, `serviceAccountName: netpol-apiserver-sync`,
     `enableServiceLinks: false`.
   - Pod labels only `app: netpol-apiserver-sync`. No `factory.io/kind`, or the
     job is under the rule it repairs.
   - Pod: `runAsNonRoot: true`, user and group 65534,
     `seccompProfile: { type: RuntimeDefault }`.
   - Container: the `python:3.12-slim@sha256:646fb0bc...` digest already pinned
     in `apps/job-watchdog`, `python3 /script/sync.py`,
     `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, drop
     `ALL`, requests 10m CPU and 32Mi, memory limit 96Mi, the ConfigMap mounted
     read-only at `/script`.

   e. `apps/factory-namespace/application.yaml`, at the end of `spec`:

   ```yaml
       syncOptions:
         - RespectIgnoreDifferences=true
     ignoreDifferences:
       - group: networking.k8s.io
         kind: NetworkPolicy
         name: factory-sandbox-jobs-apiserver
         namespace: factory
         jsonPointers:
           - /spec/egress
   ```

   (`syncOptions` sits under `syncPolicy`, `ignoreDifferences` under `spec`.)

   f. `.github/workflows/netpol-apiserver-sync-test.yml`: on pull request, push
   to `main` and dispatch; `contents: read`; same pinned checkout and
   setup-python as the other test workflows; extract `sync.py` to
   `/tmp/netpol_apiserver_sync_extracted.py`; run the test with `python3`.

2. First change. Point the reader at the new policy.
   Deps: 1
   - `networkpolicy-sandbox-jobs.yaml`: only add to the comment of egress rule 4
     that a `netpol-gate` failure on this leg is looked up first in
     `factory-sandbox-jobs-apiserver` (`apiserver-egress.yaml`). The rule itself
     does not change.
   - `netpol-node-probe` "UNKNOWN" message: "Either policy is enforced and
     factory-sandbox-jobs-apiserver holds an old API server address (see the
     netpol-apiserver-sync CronJob), or this pod has no network."
   - `docs/runbooks/k3d-restart.md`: the "UNKNOWN" row names the new policy. New
     section "The API server address": the CronJob keeps it; how to compare the
     EndpointSlice with the policy, how to list the jobs, how to start one; what
     a difference and `192.0.2.1` mean.
   Traps: the probe script is POSIX sh inside a ConfigMap; no backticks or quotes
   inside the echo string. Do not edit the gate script or the Kyverno fixture.

3. Second change, its own PR, only after the checks under Post-merge pass.
   Deps: 1, 2
   - Add `test_old_rule_has_no_node_address` to the test: the only `172.18.`
     address left in `networkpolicy-sandbox-jobs.yaml` is `172.18.0.1` (Ollama).
   - Delete the `ipBlock` of the server node in egress rule 4 and its comment.
     Keep `10.43.0.1/32` with 6443 and 443.
   - Rewrite the rule 4 comment: only the ClusterIP is written here; the node
     address is in `factory-sandbox-jobs-apiserver`, kept by the CronJob; do not
     add it back here.
   red: `python3 -m pytest -q .github/scripts/test_netpol_apiserver_sync.py`
   (1 failed, 7 passed with the new test alone; 8 passed after)
   Traps: leave `172.18.0.1/32`. Keep the name "rule 4": the gate hint uses it.

## Post-merge

Owner or manager, on the cluster host. First change:

1. Both applications have synced the merge commit or a later one:
   `kubectl get applications.argoproj.io -n argocd root factory-namespace -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.sync.status}{" "}{.status.sync.revision}{"\n"}{end}'`
   Expected: two lines, both `Synced`, with that commit.
2. The ignore rule is live:
   `kubectl get application factory-namespace -n argocd -o jsonpath='{.spec.ignoreDifferences[0].name} {.spec.ignoreDifferences[0].jsonPointers} {.spec.syncPolicy.syncOptions}'`
   Expected: `factory-sandbox-jobs-apiserver ["/spec/egress"] ["RespectIgnoreDifferences=true"]`.
3. Only then start the first job:
   `kubectl create job -n factory --from=cronjob/netpol-apiserver-sync sync-first`,
   `kubectl wait -n factory --for=condition=complete job/sync-first --timeout=120s`,
   then `kubectl logs -n factory job/sync-first` shows `changed` or `unchanged`.
   Then `kubectl delete job -n factory sync-first`, also when it failed (read the
   log first): nothing else removes it, and a failed one raises a critical alert.
4. `kubectl get netpol factory-sandbox-jobs-apiserver -n factory -o jsonpath='{.spec.egress}'`
   names the address from `kubectl get endpointslice kubernetes -n default`.
5. After at least 10 minutes: the same address is still there,
   `factory-namespace` is Synced, and the last job succeeded. This shows only
   that selfHeal leaves the address alone.
6. A real sync leaves it alone too. While the hand-written address is still
   there, start one sync of `factory-namespace` (Sync button in Argo CD, all
   resources, or `argocd app sync factory-namespace`). Wait until
   `kubectl get application factory-namespace -n argocd -o jsonpath='{.status.operationState.phase} {.status.operationState.finishedAt}'`
   shows `Succeeded` with a new time, and at once repeat check 4. Expected: the
   live address, not `192.0.2.1`. Also `kubectl get netpol
   factory-sandbox-jobs-apiserver -n factory --show-managed-fields -o yaml` shows
   no write of `spec.egress` by Argo CD after `finishedAt`, so a run of the CronJob
   did not hide an overwrite.

If the order differs: `factory-namespace` can sync before `root` has put the
ignore rule on it. Then selfHeal may put `192.0.2.1` back over what a job wrote.
Nothing breaks, because the hand-written address is still there. Once the rule is
live, the next run (at most two minutes) writes the address again and it stays.
The CronJob also starts by itself, before or after these checks.

If the address still flips back after checks 1 and 2 pass, or check 6 fails, do not merge the
second change. Roll the first one back.

Second change: merge only when checks 4, 5 and 6 pass on that day. The new policy
already allows the server, so there is no window. After the merge repeat checks
1 (for the new commit), 4 and 5, and see the next netpol-node-probe Job succeed.

At the next planned restart, confirm O1 (the job log shows `changed` if
addresses moved). Do not restart the cluster only for this.

## Tests

```bash
export SYNC_EXTRACTED="$(mktemp -d)/sync.py"
python3 .github/scripts/extract_embedded_script.py \
  apps/factory-namespace/manifests/apiserver-egress.yaml sync.py "$SYNC_EXTRACTED"
python3 -m pytest -q .github/scripts/test_netpol_apiserver_sync.py  # 7 passed; 8 after step 3
python3 -m pytest -q .github/scripts/test_extract_all_embedded.py   # 4 passed
python3 .github/scripts/check_workflow_duplication.py               # rc 0
kubectl kustomize apps/factory-namespace/manifests                  # builds
```

Run with a temporary HOME. CI runs the test with plain `python3`, which runs all
`test_` functions. The Kyverno CLI and kubeconform are not on the authoring host;
CI (`manifest-validate.yml`) is their check.

## Rollback

First change alone: revert its merge commit on `main` (owner). Argo prunes the new
objects. The hand-written address never left. Check it against
`kubectl get endpointslice kubernetes -n default`.

Second change: revert its merge commit. This restores the hand-written address
from that day; check it and correct it in the same revert PR. To undo both, revert
the second first, wait until `factory-namespace` is Synced on that commit and
the live `factory-sandbox-jobs-egress` names the address of the EndpointSlice,
and only then revert the first. Done back to back, the new policy can go before
the old address is back, and jobs are blocked. Delete a leftover `sync-first` job.

## Deviations

## Evidence

- 1 red: `pytest .github/scripts/test_netpol_apiserver_sync.py` on the old files → 7 failed
- 1: `pytest .github/scripts/test_netpol_apiserver_sync.py` → 7 passed on this branch
- 1: `44 single removals of a guard, on copies` → each made a test fail
- 2: `pytest .github/scripts/test_extract_all_embedded.py; kubectl kustomize apps/factory-namespace/manifests` → 4 passed, builds
- 2: docs/runbooks/k3d-restart.md
- O3: `pytest .github/scripts/test_netpol_apiserver_sync.py` → 7 passed
- 3 red: `pytest .github/scripts/test_netpol_apiserver_sync.py` with the address still in the old rule → 1 failed, 7 passed
- 3: `pytest .github/scripts/test_netpol_apiserver_sync.py` → 8 passed
- O2: `pytest .github/scripts/test_netpol_apiserver_sync.py` → 8 passed
- O1: live after #480 (2026-12-28): the policy holds 172.18.0.4/32, the address of the server node; still there after 15 minutes and right after a real sync of `factory-namespace` (09:45:47 UTC, Succeeded); Argo CD's managed fields hold no `spec.egress`; the job's log says `unchanged`

## Review triage

- agy-plan r1: 5 findings
- agy-plan r1 F1 [blocker] The gate script has five copies in the Kyverno fixture that are not in files => fixed (a0a3f95a5d)
- agy-plan r1 F2 [blocker] The new policy's selector and types are not written out; investigation pods could get API access => fixed (a0a3f95a5d)
- agy-plan r1 F3 Outcome ids differ between intent, spec and plan => fixed (a0a3f95a5d)
- agy-plan r1 F4 The first job could run before the ignore rule is live => fixed (a0a3f95a5d)
- agy-plan r1 F5 Several settings of the job and the ignore rule are left open => fixed (a0a3f95a5d)
- agy-plan r2: 4 findings
- agy-plan r2 F1 [blocker] Nothing tests RespectIgnoreDifferences in a real sync before the second change => fixed (37b064f36c)
- agy-plan r2 F2 [blocker] Merged before PR 479, the first change would open the agent node to task pods => fixed (37b064f36c)
- agy-plan r2 F3 The first job is not waited for and not deleted => fixed (37b064f36c)
- agy-plan r2 F4 The rollback of both changes does not wait for the first revert => fixed (37b064f36c)
- agy-diff r1: 3 findings
- agy-diff r1 F1 The rights test does not check the namespaces => fixed (.github/scripts/test_netpol_apiserver_sync.py)
- agy-diff r1 F2 The evidence is from a copy, not this branch => fixed (plan/2026-12-23-4053-apiserver-egress-sync.md)
- agy-diff r1 F3 Unused import in sync.py => fixed (apps/factory-namespace/manifests/apiserver-egress.yaml)
