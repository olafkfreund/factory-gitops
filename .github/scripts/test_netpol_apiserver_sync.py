#!/usr/bin/env python3
"""The API server rule follows the node address, and nothing else (Factory#4053).

Extract first, then run:
    extract_embedded_script.py \
        apps/factory-namespace/manifests/apiserver-egress.yaml \
        sync.py /tmp/netpol_apiserver_sync_extracted.py
"""

import importlib.util
import io
import os
import pathlib
import re
import types
from typing import Any
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "apps/factory-namespace"
EXTRACTED = os.environ.get("SYNC_EXTRACTED", "/tmp/netpol_apiserver_sync_extracted.py")

IGNORE = """\
  ignoreDifferences:
    - group: networking.k8s.io
      kind: NetworkPolicy
      name: factory-sandbox-jobs-apiserver
      namespace: factory
      jsonPointers:
        - /spec/egress
"""


def uncommented(path: pathlib.Path) -> str:
    lines = path.read_text().splitlines()
    return "".join(f"{line}\n" for line in lines if not line.lstrip().startswith("#"))


def docs(name: str) -> list[str]:
    return re.split(r"^---$", uncommented(APP / "manifests" / name), flags=re.M)


def doc(name: str, kind: str) -> str:
    found = [d for d in docs(name) if f"\nkind: {kind}\n" in d]
    assert found, f"no {kind} in {name}"
    return found[0]


def selector(policy: str) -> str:
    """The whole podSelector block, up to the next key of spec."""
    found = re.search(r"^  podSelector:\n(?:    .*\n)+", policy, flags=re.M)
    assert found, "no podSelector"
    return found.group(0)


def test_policy() -> None:
    static = doc("networkpolicy-sandbox-jobs.yaml", "NetworkPolicy")
    owned = doc("apiserver-egress.yaml", "NetworkPolicy")
    # Same pods as the old rule: investigation pods must not reach the API.
    assert selector(owned) == selector(static)
    assert "  policyTypes:\n    - Egress\n  egress:\n" in owned
    assert "Ingress" not in owned
    assert re.findall(r"cidr: (.*)", owned) == ["192.0.2.1/32"], (
        "placeholder, fail closed"
    )
    assert re.findall(r"port: (.*)", owned) == ["6443"]
    # The gate's hint names rule 4, so the file must send the reader on.
    text = (APP / "manifests/networkpolicy-sandbox-jobs.yaml").read_text()
    assert "factory-sandbox-jobs-apiserver" in text


def test_old_rule_has_no_node_address() -> None:
    static = doc("networkpolicy-sandbox-jobs.yaml", "NetworkPolicy")
    # Only the host gateway (Ollama) may be a hand-written address on the node subnet.
    assert set(re.findall(r"172\.18\.\d+\.\d+", static)) == {"172.18.0.1"}


def test_job() -> None:
    cron = doc("apiserver-egress.yaml", "CronJob")
    assert "factory.io/kind" not in cron, (
        "the job must not be under the rule it repairs"
    )
    for line in (
        'schedule: "*/2 * * * *"',
        "concurrencyPolicy: Forbid",
        "startingDeadlineSeconds: 60",  # else 100 missed runs stop the CronJob
        "successfulJobsHistoryLimit: 1",
        "failedJobsHistoryLimit: 3",
        "backoffLimit: 1",
        "activeDeadlineSeconds: 100",
        "serviceAccountName: netpol-apiserver-sync",
        "runAsNonRoot: true",
        "seccompProfile: { type: RuntimeDefault }",
        "allowPrivilegeEscalation: false",
        "readOnlyRootFilesystem: true",
        'capabilities: { drop: ["ALL"] }',
        "configMap: { name: netpol-apiserver-sync-script }",
    ):
        assert f" {line}\n" in cron, f"CronJob lacks {line!r}"
    assert "suspend: true" not in cron


def test_rights() -> None:
    parts = docs("apiserver-egress.yaml")
    roles = [d for d in parts if "\nkind: Role\n" in d]
    rules = [
        re.findall(r"(?:apiGroups|resources|resourceNames|verbs): .*", r) for r in roles
    ]
    assert rules == [
        [
            'apiGroups: ["networking.k8s.io"]',
            'resources: ["networkpolicies"]',
            'resourceNames: ["factory-sandbox-jobs-apiserver"]',
            'verbs: ["get", "patch"]',
        ],
        [
            'apiGroups: ["discovery.k8s.io"]',
            'resources: ["endpointslices"]',
            'resourceNames: ["kubernetes"]',
            'verbs: ["get"]',
        ],
    ]
    bindings = [d for d in parts if "\nkind: RoleBinding\n" in d]
    assert len(bindings) == 2
    # The right to patch is given in `factory`, the right to read in `default`.
    for pair in (roles, bindings):
        assert [re.findall(r"\n  namespace: (\S+)\n", d) for d in pair] == [
            ["factory"],
            ["default"],
        ]
    for binding in bindings:
        assert "kind: Role, name: netpol-apiserver-sync }" in binding
        subject = "- { kind: ServiceAccount, name: netpol-apiserver-sync, namespace: factory }"
        assert subject in binding
    assert "name: netpol-apiserver-sync\n" in doc(
        "apiserver-egress.yaml", "ServiceAccount"
    )


def test_argo_leaves_only_the_address() -> None:
    application = uncommented(APP / "application.yaml")
    assert "\n    syncOptions:\n      - RespectIgnoreDifferences=true\n" in application
    assert application.endswith(IGNORE), (
        "one entry, one field: Argo keeps every other field"
    )


def test_wiring() -> None:
    assert "- apiserver-egress.yaml\n" in uncommented(
        APP / "manifests/kustomization.yaml"
    )
    script_map = doc("apiserver-egress.yaml", "ConfigMap")
    assert "name: netpol-apiserver-sync-script\n" in script_map


def load() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location("sync", EXTRACTED)
    assert spec and spec.loader, f"run extract_embedded_script.py first: {EXTRACTED}"
    sync = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sync)
    return sync


def test_api() -> None:
    """The only code that talks to the cluster: URL, method, headers, body, TLS."""
    sync = load()
    sent: list[Any] = []

    def urlopen(request: Any, context: Any, timeout: int) -> io.BytesIO:
        assert timeout == 15
        sent.append(request)
        return io.BytesIO(b'{"ok": 1}')

    def fake_open(path: str) -> io.StringIO:
        return io.StringIO("tok\n")

    with (
        mock.patch.object(sync, "open", fake_open, create=True),
        mock.patch("ssl.create_default_context") as tls,
        mock.patch("urllib.request.urlopen", urlopen),
    ):
        assert sync.api("/a") == {"ok": 1}
        sync.api("/a", {"spec": {}})
    tls.assert_called_with(
        cafile="/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"
    )
    get, patch = sent
    assert get.full_url == "https://kubernetes.default.svc/a"
    assert (get.get_method(), get.data) == ("GET", None)
    assert get.get_header("Authorization") == "Bearer tok"
    assert (patch.get_method(), patch.data) == ("PATCH", b'{"spec": {}}')
    assert patch.get_header("Content-type") == "application/merge-patch+json"


def endpoint_slice(*addresses: str, port: int = 6443) -> dict[str, Any]:
    return {
        "endpoints": [{"addresses": [a]} for a in addresses],
        "ports": [{"port": port}],
    }


def test_sync() -> None:
    sync = load()
    live = {"spec": {"egress": [{"to": [{"ipBlock": {"cidr": "192.0.2.1/32"}}]}]}}
    state: dict[str, Any] = {"slice": endpoint_slice("172.18.0.3"), "patches": 0}

    def call(path: str, patch: dict[str, Any] | None = None) -> dict[str, Any]:
        if "endpointslices" in path:
            assert path.endswith("/namespaces/default/endpointslices/kubernetes")
            return state["slice"]
        assert path.endswith(
            "/namespaces/factory/networkpolicies/factory-sandbox-jobs-apiserver"
        )
        if patch:
            state["patches"] += 1
            live["spec"].update(patch["spec"])
        return live

    def allowed() -> list[tuple[Any, Any]]:
        return [(p["to"], p["ports"]) for p in live["spec"]["egress"]]

    def only(ip: str) -> list[tuple[Any, Any]]:
        return [
            ([{"ipBlock": {"cidr": f"{ip}/32"}}], [{"protocol": "TCP", "port": 6443}])
        ]

    sync.sync(call)
    assert allowed() == only("172.18.0.3")
    sync.sync(call)
    assert state["patches"] == 1, "no write when nothing moved"

    state["slice"] = endpoint_slice("172.18.0.4")  # the reboot swap
    sync.sync(call)
    assert allowed() == only("172.18.0.4"), "old address (now the agent node) must go"

    for bad in (
        endpoint_slice(),
        endpoint_slice("172.18.0.3", "172.18.0.4"),
        endpoint_slice("8.8.8.8"),
        endpoint_slice("172.18.0.0/16"),
        endpoint_slice("172.18.0.3", port=443),
    ):
        state["slice"] = bad
        try:
            sync.sync(call)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted {bad}")
        assert allowed() == only("172.18.0.4"), (
            "a bad endpoint must not change the rule"
        )


if __name__ == "__main__":
    for name, check in list(globals().items()):
        if name.startswith("test_"):
            check()
    print("OK")
