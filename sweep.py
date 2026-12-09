"""Sweep failure probability and plot results. Run AFTER resilience.py works."""
import matplotlib
matplotlib.use("Agg")            # lets the plot save to a file without a window
import matplotlib.pyplot as plt
from resilience import build_graph, simulate

# ============== SETTINGS (students edit here) ==============
GRAPH_TYPES = ["campus", "hub", "random"]
PROBS  = [0.1, 0.2, 0.3, 0.4, 0.5]
TRIALS = 2000
SEED   = 42
SHOW_LABELS = True      # True = print each estimate on the plot
# ===========================================================

plt.figure(figsize=(6, 4))
print("graph    p     P(connected)   +/-     avg hops   share in largest group")
for kind in GRAPH_TYPES:
    G, src, dst = build_graph(kind, SEED)
    xs, ys, errs = [], [], []
    for p in PROBS:
        f, m, h, share = simulate(G, src, dst, p, "random", TRIALS, SEED)
        print(f"{kind:<8} {p:<5} {f:<14.3f} {m:<7.3f} {h:<10.2f} {share:.3f}")
        xs.append(p); ys.append(f); errs.append(m)
    plt.errorbar(xs, ys, yerr=errs, marker="o", capsize=3, label=kind)
    if SHOW_LABELS:
        for x, y in zip(xs, ys):
            plt.annotate(f"{y:.2f}", (x, y), textcoords="offset points",
                         xytext=(0, 9), ha="center", fontsize=8)
plt.xlabel("Router failure probability p")
plt.ylabel("Probability source can reach destination")
plt.title("Random failures")
plt.ylim(0, 1.1)
plt.legend(loc="lower left"); plt.grid(alpha=0.3); plt.tight_layout()
plt.savefig("random_failures.png", dpi=150)
print("Saved plot to random_failures.png")
