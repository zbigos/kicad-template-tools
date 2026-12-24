# kicad_negldo

Shared code of the negative adjustable regulator templates. It has no script to run.

| File | Contents |
|---|---|
| `limits.py` | what a datasheet says about a regulator |
| `regulator.py` | options, dividers and checks |
| `drawing.py` | layout around gigalib's IC symbol |

A new part is a folder with a `*_gen.py` that fills in `Limits` and the defaults that differ.
