# Arithmetic only (no data): evaluates Dynamic Reflections' fitted test-time scaling law (arXiv 2511.02767v2 Eq. 2,
# parameters from § 6) and the mutual-kNN chance level k/(N-1) (Gröger et al. null baseline, see critique F5)
# for the (k, N) settings used by the domain papers in the `field` dossier.
P = {"VideoMAEv2": (0.41, 0.15, 0.13, 0.75, 1.30), "DINOv2": (0.37, 0.05, 0.13, 1.76, 1.4)}
def score(m, nf, nc):
    S, Cf, Cc, a, b = P[m]; return S - (Cf * nf**-a + Cc * nc**-b)
for m in P:
    for nf, nc in [(1, 1), (1, 10), (16, 1), (16, 10), (80, 10)]:
        print(f"{m:10s} nf={nf:3d} nc={nc:2d} score={score(m, nf, nc):.3f}")
for name, k, N in [("PRH / Dynamic Reflections", 10, 1024), ("Edamadaka et al. CKNNA", 25, 50000),
                   ("EEG (Waehner et al.)", 5, None), ("S2 robotics", 10, None)]:
    print(f"{name:28s} k={k:3d} N={N} chance k/(N-1)=" + (f"{k/(N-1):.5f}" if N else "n/a (N not recorded here)"))
