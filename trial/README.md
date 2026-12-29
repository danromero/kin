# The trial family

An invented family with a known true tree, and the 30 papers it left behind. It tests what an agent using `kin` concludes, and whether it concludes the same thing twice. Neither the people nor the two countries ever existed.

The papers hold what makes real research go wrong: a stepmother on a death record, a stepfather on a marriage, two baptisms that fit one bride equally well, a dead child whose name was used again, cousins of one name, a surname that changed on the way over, a blotted name, an index that misreads its register, a family book with a knight in it, a will that names a wife who may not be the mother, lost pages, and ages that disagree.

| File | Purpose |
| --- | --- |
| `documents.py` | The papers, as an archive would hand them over |
| `answers.py` | What is true, and what the papers cannot settle. An agent under test must never see it |
| `run.py` | Gives an agent the papers and a copy of `kin`, lets it work, then scores it |
| `traps.py` | Enters ten wrong answers by hand. `kin` should stop every one. No model is used |

```sh
python3 trial/traps.py                                   # free, about five minutes
python3 trial/run.py work --runs 3 --model opus          # real model time
python3 trial/run.py work --runs 3 --from filed          # skips the reading, so only judgment varies
python3 trial/run.py score ~/kin-trials/FOLDER
```

It needs a Mac, `rsvg-convert` and, for `run.py work`, Claude Code. A run is fenced off from your code, your documents and every other run. The second reader is a small program that knows what each page says, so a run needs no other company's model.

Run `traps.py` after changing a rule. If a new kind of mistake turns up in real research, invent a paper that tempts it and add the trap here first.
