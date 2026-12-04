# Step 3 — where the shape comes from

The validator in step 2 checked your record's envelope: its ids, its state, its links. It did not
check `cpu.count`. Fields are judged against the class by the conformance suite (step 9), and only
when the record pins the class version the registry serves. A class is written once and served
compiled; you will look at both.

## Do this

1. Open [`registry/classes/resource/compute/machine/vm.yaml`](../../registry/classes/resource/compute/machine/vm.yaml).
   This is `Machine.VM` as its author wrote it. Find `elements:`. Each element is one field a VM
   has, with its `schema` and a sentence saying what it is for. Find `cpu`.
2. Notice `parent: Machine`. A VM is a kind of Machine, and `Machine` is written in
   [`registry/classes/resource/compute/machine/_base.yaml`](../../registry/classes/resource/compute/machine/_base.yaml).
   Find `cpu` there too. The parent says what every machine's CPU field is; the VM says only what
   it adds or requires, such as `count` being mandatory. A child refines its parent and never
   contradicts it; a gate checks that.
3. Open [`registry/generated/machine.vm.json`](../../registry/generated/machine.vm.json). This is
   the served spec: the parent's elements and the VM's own, compiled into one flat shape. It is
   what a record's `type_ref` names, at one version. The file you are reading is 2.8.0, the
   version you pinned in step 2.
4. Find `outputs` in the same file. Those are the fields a provider reports back after it builds a
   VM — the ones step 1 called "what came back".

## Three tiers

A class sits in one of three tiers, and the tier says how portable its fields are:

- **Base** — what every provider of this kind of thing can fill: `Machine`.
- **Type** — one shape of it: `Machine.VM`, `Machine.BareMetalHost`.
- **Provider** — one provider's own fields, portable to nobody else: `Machine.VM.CExampleCloud` is
  the worked example.

The conformance suite holds a record's fields to the Base and Type elements of the class version
it pins. Provider fields are allowed only when the record names that provider.

## Done when

You can point at the line that defines `cpu.count`, say which tier it lives in, and say what the
difference is between the authored class and the served spec.

Next: [Step 4 — the four states](04-the-four-states.md).
