# GitHub Actions runner pilot

Factory [#3981](https://github.com/olafkfreund/Factory/issues/3981) tests one disposable GitHub runner at a time in the existing private [factory-runners repository](https://github.com/olafkfreund/factory-runners). The applications are staged in `staged-applications.yaml`, outside the root application's `apps/**/application.yaml` match. They use manual sync.

## Offline checks

Pull the two ARC charts by the OCI digests recorded in the approved Factory plan. Render the controller with `controller-values.json`, release `factory-arc-controller` and namespace `factory-arc-system`. Render the scale set with `scale-set-values.json`, release `factory-arc-pilot` and namespace `factory-ci-runners`. Compare each output with its committed manifest. The controller Kustomization supplies the four Git commit-pinned CRDs separately, and each must match the corresponding chart CRD byte-for-byte.

```sh
helm lint "$chart" -f "$values"
helm template "$release" "$chart" -n "$namespace" \
  --kube-version "$kube_version" -f "$values" | yq eval '.' -
kustomize build apps/arc-pilot/controller
kustomize build apps/arc-pilot/namespace-policy
```

Render against Kubernetes 1.31.5 and 1.35.10 in offline review. Check that the release and service account names match the role binding, the scale set targets the exact repository at zero idle and one maximum runner, and the worker template uses the pinned images, one unprivileged runner, an ephemeral workspace and token automount disabled. Verify the startup probe is an init container, its label is covered by the worker NetworkPolicy, and no volume or env source refers to long-lived credentials.

## Owner activation

1. The owner selected p620, documented as running k3s v1.35.10. Before proceeding, verify the exact kubeconfig context points to p620, confirm the server version and check that both pilot namespace names are free. Verify the cluster's network ranges, CNI, and admission rules agree with the rendered policy. Confirm the default-branch workflow SHA corresponds to the reviewed smoke file.
2. Install a dedicated GitHub App on only `olafkfreund/factory-runners`, with repository Administration read/write and Metadata read. Confirm that the App installation can list and register runners in the selected repository. If that installation is unavailable to the account owner, stop and agree on a revised pilot scope before choosing another credential or repository. Use the cluster's approved out-of-band method to provide Kubernetes Secret `factory-arc-pilot-app` in `factory-ci-runners`. ARC expects `github_app_id`, `github_app_installation_id`, and `github_app_private_key`. The manifests contain only the Secret name. [GitHub App authentication](https://docs.github.com/en/actions/how-tos/manage-runners/use-actions-runner-controller/authenticate-to-the-api) · [Factory secret management](../../docs/secrets-management.md)
3. Import the three reviewed Applications as an owner action. Compare ArgoCD's generated objects with the pinned offline render before syncing. Sync namespaces and policy first, then the controller. Wait for its Deployment and ARC CRDs before syncing the scale set. Verify the listener is healthy and the worker count is zero before dispatching anything.
4. Verify the runner's startup network check against an owner-operated control, including a reachable kubelet and API destination before the deny policy, and successful DNS and GitHub connectivity. Check the worker's actual labels and bootstrap. Inspect only credential references. The runner receives ARC's transient JIT config, while the App installation credentials stay with ARC and the job has no Kubernetes API token. Stop if any part of isolation or eligibility is inconclusive.

## Lifecycle smoke

Start a watch before dispatching so the short-lived registration and pod can be observed. Use the confirmed cluster context explicitly on Kubernetes commands throughout.

```sh
repo=olafkfreund/factory-runners
kubectl --context "$pilot_context" -n factory-ci-runners get pods \
  -l factory.io/ci-runner=github-arc-pilot -w
```

Dispatch `arc-pilot.yml` on the reviewed default-branch revision with input `mode=success`. The job emits `pilot-started` and waits 20 seconds. Observe the job, runner registration and pod while they exist. After the success case is clean, dispatch with `mode=hold` and cancel the exact run from the Actions page after the marker appears. The hold lasts at most 120 seconds and the job timeout is five minutes.

Record UTC timestamps, the run and job IDs, the source SHA, the runner ID and name, ARC's `EphemeralRunner.status.runnerId`, and the pod name and UID. Use the ARC resource and pod ownership references to associate the worker with the scale set. The two cases must use distinct pod UIDs. Record the maximum number of worker pods observed.

```sh
gh api "repos/$repo/actions/runs/$run_id/jobs" \
  --jq '.jobs[] | {id, status, conclusion, runner_id, runner_name}'
gh api "repos/$repo/actions/runners/$runner_id" \
  --jq '{id, name, status, busy}'
kubectl --context "$pilot_context" -n factory-ci-runners \
  get ephemeralrunners.actions.github.com \
  -o 'custom-columns=NAME:.metadata.name,RUNNER:.status.runnerId,RUN:.status.workflowRunId'
kubectl --context "$pilot_context" -n factory-ci-runners \
  get pods -l factory.io/ci-runner=github-arc-pilot \
  -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,PHASE:.status.phase'
```

After each terminal conclusion, poll about every 15 seconds for up to ten minutes. Require the exact runner registration and pod to be absent, the recorded workflow conclusion to match the case, and the scale set to return to zero workers. Confirm the GitHub lookup succeeded for the same runner while it was active with the same access before treating a later 404 as deletion evidence. A visibility or authorization error, an unobserved runner, or a surviving resource leaves the case unverified. Keep the GitHub job logs and sanitized evidence outside the worker.

## Orphans and rollback

Stop dispatching and drain the scale set. Wait for ARC to finish cleanup before intervening. For a stranded resource, correlate the repository, scale set, runner ID and name, associated job, and pod UID. Confirm the identified job is terminal and the runner is idle. The owner can remove the exact pilot registration in GitHub and delete an orphan pod only after rechecking its UID and ownership. Recheck absence from both systems.

While the controller is still running, delete the `factory-arc-pilot` Application in Argo CD with foreground cascading deletion. Wait for the pilot `AutoscalingRunnerSet`, its `EphemeralRunnerSet` and `EphemeralRunner` objects, and the scale set's ServiceAccount, Role and RoleBinding to disappear. If any of these remain, keep the controller running and investigate its cleanup before continuing.

Remove the controller Application non-cascading and clean up only the reviewed controller resources. Retain ARC CRDs until the owner verifies there are no other consumers. Retire the dedicated App installation and Secret, then delete the `factory-arc-policy` Application with foreground cascading deletion to remove the pilot policies and namespaces. Verify the existing Factory services and CI on completion.
