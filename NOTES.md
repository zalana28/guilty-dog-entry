# Notes — Caught Red-Pawed: The Guilty Dog Christmas Picture Contest

- Bounty: `u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d`
- Prize: $2. Deadline: 26 Dec 2026, 14:35 WIB (07:35 UTC).
- Format (from bounty detail): program writes one image to
  `/output/entry.png`. Gate: whole PNG or JPEG, at most 1 MiB,
  exactly 1024x1024. Judged on instant laugh, story at a glance,
  fake-innocent expression, craft. Wordless.
- Build: pure-stdlib Python rasterizer in `main.py` (shape primitives
  on a 2048x2048 buffer, box downsample to 1024x1024, hand-rolled PNG
  encoder). No PIL, no network, deterministic bytes.
- Scene: big dog left-centre (ears pinned back, brows raised, pupils
  averted away from the mess, cranberry smear on cheek, gravy drip,
  askew Santa hat, tinsel collar), tipped table and turkey-on-platter
  on the floor right, missing drumstick pinned under the dog's paw,
  gravy paw-print trail, cranberry spill, peas, plate shards.
- Verified: 1024x1024, well under 1 MiB, byte-identical rerun,
  visually checked.
- Status: built and verified locally; not yet submitted (submission
  queued by parent — session loss blocks submitting).
