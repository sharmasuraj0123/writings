# Lab files for "Platonic Representation Hypothesis, taken apart"

These are the scripts and evidence files that the four parts cite. Each number in a post
names a file under `results/` or `scratch/` here. The author ran everything from
`~/prh-ref/lab`, which had the same layout plus a Python `venv/`.

- `guard.py`: the wrapper every heavy job ran under. It stops a job that goes over a memory
  or time limit (the lab machine had an 8 GB, 2-CPU container).
- `results/paper/`: checks against the paper's released code.
- `results/lab/`: the small-model alignment grid (`scripts/`, `out/`, `logs/`).
- `results/critique/`: null and nesting checks.
- `results/theory/`: the PMI toy world.
- `results/translate/`, `results/brains/`: Part 3 replays.
- `results/field/`: citation and reception queries (OpenAlex, Semantic Scholar, arXiv).
- `scratch/`: a few working files that the posts cite directly.

Not included: model weights, downloaded datasets and the extracted feature tensors (`*.pt`).
The extraction scripts rebuild them. These are small-model sanity checks, not a reproduction
of the paper's experiments.
