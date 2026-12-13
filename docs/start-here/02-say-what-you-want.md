# Step 2 — say what you want

An intent record is the one a person writes. It says what you want, nothing about how. You will
copy one and change five things.

## Do this

1. Copy [`registry/examples/example-vm-app01-intent-record.yaml`](../../registry/examples/example-vm-app01-intent-record.yaml)
   to a new file beside it, named `example-vm-mine-intent-record.yaml`.
2. Change five things:
   - `handle`: a name of your own, lowercase, such as `lab/vm/mine-01`;
   - `fields.cpu.count`: `2`;
   - `fields.memory.size`: `4Gi`;
   - `type_version`: the `version` at the top of
     [`registry/generated/machine.vm.json`](../../registry/generated/machine.vm.json), and the same
     number at the end of `type_ref`, so your fields are judged against the class version the
     registry serves;
   - delete the `supersedes` and `integrity` blocks at the bottom: they seal the example's bytes,
     not yours.
3. Give the record its own identities. `entity_uuid` is a random v4 uuid (`python3 -c "import uuid;
   print(uuid.uuid4())"`). `record_uuid` is a v7 uuid; the simplest way is to take the example's and
   change its last digits.
4. Check it:

```bash
python3 registry/tools/validate.py
```

The line for your file should say `ok`. If it says `FAIL`, the lines under it name the part of
the envelope that is wrong. The validator does not check `fields`. To check them too, run
`python3 tests/conformance.py registry/examples` and read the `payload.fields` line.

## What you did not have to write

Everything a machine knows better than you: who will build it (`provider`), what it will get
(`outputs`), where it landed (`sovereignty.locality`), the integrity seal. An intent record carries
the envelope, `fields`, and `provenance` saying who set each field. The rest arrives on the later
records. The shipped example also carries `supersedes` and `integrity`, because it replaces an
earlier intent and is sealed. You deleted both above.

## Done when

`validate.py` says ok for your file. Then delete it. It was yours to learn with, not to commit,
and the gates in step 7 read every file in `registry/examples`. A shipped example has to say what
it proves, and step 7 covers that.

Next: [Step 3 — where the shape comes from](03-where-the-shape-comes-from.md).
