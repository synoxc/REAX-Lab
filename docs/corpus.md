# Reference corpus

| ID | Input | Provenance |
|---|---|---|
| `meter-10` | [Pulse Meter 1.0](../reax/reference/meter/1.0.py) | Original MIT reference |
| `meter-11` | [Pulse Meter 1.1](../reax/reference/meter/1.1.py) | Original MIT reference |
| `itsdangerous-212` | [ItsDangerous 2.1.2 encoding.py](../reax/reference/itsdangerous/2.1.2.py) | [Pinned upstream source](https://github.com/pallets/itsdangerous/blob/49d263f60b6f78df8924be51262eeb5216ab1468/src/itsdangerous/encoding.py), BSD-3-Clause |
| `itsdangerous-220` | [ItsDangerous 2.2.0 encoding.py](../reax/reference/itsdangerous/2.2.0.py) | [Pinned upstream source](https://github.com/pallets/itsdangerous/blob/096c8d42545d3b68ea21a4f890fb2b2d8979c0bd/src/itsdangerous/encoding.py), BSD-3-Clause |
| `orbit-10` | [Orbit CLI ELF](../reax/reference/orbit/orbit.elf) | Original MIT reference compiled from [orbit.c](../reax/reference/orbit/orbit.c) |

The two upstream files are verbatim module snapshots. They are analyzed as source excerpts without installing their package. The manifest hashes are in [datasets.py](../reax/datasets.py). List the observed metadata and hashes with `python -m reax catalog`.

## Rebuild Orbit CLI

The shipped x86-64 Linux artifact was built with GCC 14.2.0 (Debian 14.2.0-19), GNU ld 2.44, and the host glibc toolchain. Build to a temporary output file and compare bytes:

```sh
out=$(mktemp)
cc -O0 -Wl,--build-id=none reax/reference/orbit/orbit.c -o "$out"
cmp reax/reference/orbit/orbit.elf "$out"
rm "$out"
```

The shipped artifact is non-executable on disk. Cross-toolchain builds can have different hashes and are separate artifacts. The ELF hash identifies the analyzed build while the source hash identifies the linked evidence.
