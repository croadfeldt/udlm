# Network provisioning — segment → gateway → address services → allocation (the flow)

**What this settles:** how the network family composes into one implementation. A **virtual network**
segment (VLAN-backed) gets a **gateway**; address services (a **DHCP scope** over an **IP address pool**,
a **DNS zone**, an **address service**) attach; and **IP addresses** allocate from the pool. A **lighter**
flow: it **builds on [request-realization](request-realization.md)** and documents only what network
provisioning adds: the **subnet-overlap** gate and the segment → services → allocation dependency chain.

> **Use Cases:** `network/provision-virtual-network`, `network/configure-dhcp-scope`,
> `network/configure-dns-zone`, `network/allocate-ip-from-pool`,
> `network/composite-segment-with-services` (positive); `network/overlapping-subnet-refused`
> (must-reject). **Persona:** platform-engineer · **Profiles:** dev / prod.

**In one breath.** A `Subnet` declares the virtual network it is inside (`network`) and the VLAN that carries
it (`segment`). A policy refuses it if the subnet overlaps
an existing segment, naming the conflict rather than silently co-existing
(`network/overlapping-subnet-refused`). No UDLM rule states this yet. An address `depends_on` its pool,
and a pool is inside its subnet. A gateway, a DHCP scope and a DNS zone only point at the segment
(`references`), so no walk orders them after it: a policy does. Exhaustion or overlap is surfaced at its
root.

## The flow

```mermaid
flowchart TD
    A["Intent: virtual network<br/>subnet + VLAN"] --> B{"Subnet overlaps an<br/>existing segment?"}
    B -->|overlaps| B1["Refuse — name the conflicting<br/>segment (not silent co-existence)"]
    B -->|free| C["Realize segment + gateway"]
    C --> D["Attach address services<br/>DHCP scope over IP pool · DNS zone · address service"]
    D --> E{"Pool has free addresses?"}
    E -->|exhausted| E1["Refuse allocation —<br/>name the exhausted pool"]
    E -->|available| F["Allocate IP addresses from the pool<br/>bind connection profiles"]
    F --> G["Record the segment→services→<br/>address chain + provenance"]
```

## What network provisioning adds

- **The overlap gate** — a subnet is a shared, exclusive resource; a policy refuses a new segment whose
  subnet overlaps an existing one, naming the conflict. This is a must-reject, not a warning. No UDLM rule
  states it yet; the use case is its only source.
- **A segment→services→allocation chain** — IP addresses `depends_on` their pool, and the pool is
  inside its subnet. A gateway, a DHCP scope and a DNS zone reference the segment, and a policy orders
  them after it. A failure at any link surfaces at its root (ADR-052), never a half-configured segment.
- **Pool exhaustion is a named refusal** — an allocation against an exhausted pool is refused naming the
  pool, not left indefinitely pending.

## What UDLM does not decide

Which SDN or fabric realizes the segment, or how a provider naturalizes a VLAN, scope or zone into native
form (the naturalization boundary, DCM ADR-023); the reclamation policy for released addresses (a control-plane
policy decides). UDLM defines the network resource shapes, the dependency
contract, and the surfacing contract.

## Where each piece is specified

| Piece | Contract |
|---|---|
| Operational dependency + root-cause surfacing + reserve | ADR-052 / ADR-011 |
| The network resource shapes + examples | `registry/generated/virtual-network.json`, `vlan.json`, `subnet.json`, `network-gateway.json`, `dhcpscope.json`, `ipaddress-pool.json`, `ipaddress.json`, `dnszone.json`, `address-service.json`, `connection-profile.json` (`spec_examples`; register row 055) |
| Observed fabric (switch/VLAN discovery) | `docs/flows/estate-observation-lifecycle.md` |
| Corpus | `use-cases/network/` |
