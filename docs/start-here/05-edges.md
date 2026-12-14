# Step 5 — edges

A VM sits on a host, uses a volume, holds an address. UDLM writes those as edges on the record,
and nothing else: there is no "bundle" type, no stack object, no parent that owns children. The
graph is the edges.

## Do this

1. Open [`registry/examples/example-vm-app01-realized-record.yaml`](../../registry/examples/example-vm-app01-realized-record.yaml)
   and find `dependencies`. Three edges. Each has:
   - `edge_type`: one of four words. `depends_on` (needs it to run), `contained_by` (lives inside
     it), `binds_to` (takes a value from it), `references` (points at it, nothing more).
   - `target_uuid` and `target_handle`: the other thing's identity, and its readable name.
   - `requirement` (not on these edges): on a `depends_on` edge, what the VM asks of the target.
     `needs` means it can't work without it, so the target is built first and waited for. `wants`
     means it works without it, but the target is brought up with it. `uses` means it uses the target
     if it's there, and never waits or fails for it. The class declares the value, and a record
     states it only to differ. So the volume edge here carries none: the VM class says `needs`.
   - `resolved_at`: when the link was made.
2. Look at the third edge. It takes the IP address's `address` (`target_field`) and puts it in
   `outputs.primary_ip` (`bound_field`). That is how an output on one thing becomes an input on
   another: the edge says which field is bound, so a change at the far end is traceable to this
   record. An edge that takes one named output is a `binds_to` (register row 194).
3. Open the discovered record's `dependencies`. The scan did not know the uuids; it found a host by
   its SMBIOS uuid and a disk by a provider path, and wrote those as `target_key`. Matching a key
   back to an entity is the control plane's job, not the record's.

## Why only four words

The four words are all a tool needs to order and walk the estate. A class may also name an edge
(`host`, `disk`, `attaches_to`). The name says what the edge means and never changes how it orders,
so a tool that does not know a name falls back to the four words.

## Done when

Run:

```bash
python3 tests/check_graph_integrity.py
```

It prints a node count and `0 integrity violation(s)`. Then say, for each of the three edges on
the realized record, which of the four words it uses and why that one.

Next: [Step 6 — a layer](06-a-layer.md).
