# Worked example — the fleet-manager service: one hub, three topologies

**What this settles:** how the multi-cluster management plane models in practice — the three real
topologies, the edges that express them, and why shutdown order falls out correctly in each,
including the reflexive self-managed case. Relationship semantics per ADR-043 (meaning in the typed
target, ordering in `edge_type`, names only where they add information).

## The cast

| handle | type | what it is |
|---|---|---|
| `hub-prod` | `Workload` (`service_kind: fleet_manager`) | the fleet manager (hosted-control-planes style; whether a spoke is hosted or imported is the spoke's edge type, not a flag) |
| `cluster-mgmt` | `KubernetesCluster` | the cluster hub-prod runs on |
| `cluster-hcp-a` | `KubernetesCluster` | a hosted-control-plane spoke (control plane lives inside hub-prod) |
| `cluster-edge-1` | `KubernetesCluster` | an imported spoke (existed before the hub; adopted into the fleet) |

## The edges

```yaml
# hub-prod — runs on cluster-mgmt; it can be moved, so it depends on the cluster and is not inside it
- edge_type: depends_on        # ordering: cluster-mgmt must outlive hub-prod (`needs`, from the class)
  relation: runs_on
  target_handle: cluster-mgmt

# cluster-hcp-a — hub-provisioned, control plane hosted in the hub
- edge_type: contained_by      # ordering: hub-prod must outlive cluster-hcp-a
  target_handle: hub-prod

# cluster-edge-1 — imported (OCM ManagedCluster semantics)
- edge_type: depends_on        # ordering only; an imported cluster SURVIVES hub loss
  target_handle: hub-prod      # `uses`, from the class: degrade-don't-break (DEP-006)

# cluster-mgmt — ALSO managed by the hub it hosts (the self-managed pattern)
- edge_type: depends_on        # `uses`, from the class: the cluster keeps running without the hub.
  target_handle: hub-prod      # It closes a cycle with hub-prod's runs_on. A cycle with a `uses`
                               # edge is `degraded` and a policy decides (ERL-003); it is never
                               # rejected. This edge is what the derived roles: [hub] marker reads from.
```

## Why the order falls out right

Walking only the ordering edges (`contained_by`/`depends_on`): shutdown =
`cluster-hcp-a` → `cluster-edge-1`'s management detach → `hub-prod` → `cluster-mgmt`.
The one cycle, `hub-prod` → `cluster-mgmt` → `hub-prod`, is `degraded`: dropping the `uses` edge
gives the order above, and the policy that accepts it records that it did (graph-integrity: a
breakable cycle is a recorded decision, not a silent one). Startup is the reverse; `cluster-edge-1` starts independently (`uses`) and re-attaches when the hub
returns.

## The outputs a binder consumes

At Realized, `hub-prod` publishes outputs such as `hub_ready`, `api_endpoint` and
`managed_cluster_count` (illustrative here; the `Workload` class declares `endpoints` today). A
spoke-provisioning request binds on `hub_ready`; a fleet dashboard binds `managed_cluster_count`
(a published reading of the inbound edges, not a second source of truth).

## The rehydration question this example plants

`hub-prod`'s intent store lives on `cluster-mgmt` — the cluster it manages. Rehydrating the hub
after losing that cluster means replaying hub intent from the estate (the repo, not the hub) and
re-adopting the surviving spokes: `cluster-edge-1` re-attaches (`uses` edge, nothing lost);
`cluster-hcp-a` is gone with its control plane and rebuilds from *its* intent. The corpus UC
`multi-cluster/self-managed-hub-rehydration` validates exactly this.
