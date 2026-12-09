"""INST346 Mini-Project: Network Resilience Simulator (student starter code)

HOW TO USE: Edit ONLY the values in the SETTINGS block, then run the file.
"""
import random
import networkx as nx

# ===================== SETTINGS (students edit here) =====================
GRAPH_TYPE = "random"    # "campus", "hub", or "random"
FAIL_PROB  = 0.20        # chance each router fails (0.0 to 1.0)
TRIALS     = 1000        # number of simulated trials
ATTACK_MODE = "random"   # "random" or "targeted"
SEED       = 42          # same seed -> same results
PLOT_MAP   = True        # True = save a picture of the network (map_<GRAPH_TYPE>.png)
# =========================================================================

# Fixed positions so the campus map shows core / distribution / access layers
CAMPUS_POS = {"C1": (-1.5, 2), "C2": (1.5, 2),
              "D1": (-3.2, 1), "D2": (-1.1, 1), "D3": (1.1, 1), "D4": (3.2, 1),
              "A1": (-3.9, 0), "A2": (-2.5, 0), "A3": (-1.1, 0),
              "A4": (1.1, 0), "A5": (2.5, 0), "A6": (3.9, 0)}

def build_graph(kind, seed):
    if kind == "campus":
        # Weak hierarchical campus: 2 core, 4 distribution, 6 access routers
        G = nx.Graph()
        G.add_edge("C1", "C2")
        for d, c in [("D1","C1"),("D2","C1"),("D3","C2"),("D4","C2")]:
            G.add_edge(d, c)
        for a, d in [("A1","D1"),("A2","D1"),("A3","D2"),
                     ("A4","D3"),("A5","D4"),("A6","D4")]:
            G.add_edge(a, d)
        # >>> Project Task 7: add 2-4 extra links here, e.g. G.add_edge("D1","C2")
        return G, "A1", "A6"
    if kind == "hub":
        G = nx.barabasi_albert_graph(25, 2, seed=seed)
        return G, 3, 16
    if kind == "random":
        G = nx.erdos_renyi_graph(25, 0.20, seed=seed)
        return G, 3, 16
    raise ValueError("GRAPH_TYPE must be campus, hub, or random")

def plot_map(G, src, dst, kind, seed, filename):
    """Save a picture of the network: green = source/destination, blue = busiest
    router(s), orange dashed line = one shortest path from source to destination."""
    import matplotlib
    matplotlib.use("Agg")            # save to a file; no window needed
    import matplotlib.pyplot as plt

    if kind == "campus" and all(n in CAMPUS_POS for n in G.nodes):
        pos = CAMPUS_POS             # tidy layers: core, distribution, access
    else:
        pos = nx.spring_layout(G, seed=seed)
    top = max(d for _, d in G.degree)
    busiest = [n for n, d in G.degree if d == top]
    path = nx.shortest_path(G, src, dst)
    colors = ["#2e9e5b" if n in (src, dst) else "#2a78d6" if n in busiest else "white"
              for n in G.nodes]
    plt.figure(figsize=(8, 5.5))
    nx.draw_networkx_edges(G, pos, edge_color="#c9ccd1", width=1.4)
    nx.draw_networkx_edges(G, pos, edgelist=list(zip(path, path[1:])),
                           edge_color="#e8833a", width=3, style="dashed")
    nx.draw_networkx_nodes(G, pos, node_color=colors, edgecolors="#1f2933",
                           node_size=[250 + 55 * G.degree(n) for n in G.nodes])
    nx.draw_networkx_labels(G, pos, font_size=9)
    plt.title(f"Network map: {kind} ({G.number_of_nodes()} routers, "
              f"{G.number_of_edges()} links)")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(filename, dpi=150, facecolor="white")
    plt.close()

def run_trial(G, src, dst, p, mode, rng):
    """One trial: fail some routers, then check whether src can still reach dst."""
    H = G.copy()
    others = [n for n in H.nodes if n not in (src, dst)]
    if mode == "random":
        failed = [n for n in others if rng.random() < p]
    else:  # targeted: remove highest-degree routers first
        k = int(p * len(others))
        ranked = sorted(others, key=lambda n: (-G.degree(n), str(n)))
        failed = ranked[:k]
    H.remove_nodes_from(failed)
    # Share of surviving routers that are in the biggest connected group
    biggest = max(len(c) for c in nx.connected_components(H))
    share = biggest / H.number_of_nodes()
    if nx.has_path(H, src, dst):
        hops = nx.shortest_path_length(H, src, dst)   # hop count (routing metric)
        return True, hops, share
    return False, None, share

def simulate(G, src, dst, p, mode, trials, seed):
    rng = random.Random(seed)
    ok, hop_list, shares = 0, [], []
    for _ in range(trials):
        connected, hops, share = run_trial(G, src, dst, p, mode, rng)
        shares.append(share)
        if connected:
            ok += 1
            hop_list.append(hops)
    f = ok / trials
    margin = 1.96 * (f * (1 - f) / trials) ** 0.5   # approx. 95% range
    avg_hops = sum(hop_list) / len(hop_list) if hop_list else float("nan")
    avg_share = sum(shares) / len(shares)
    return f, margin, avg_hops, avg_share

if __name__ == "__main__":
    G, SRC, DST = build_graph(GRAPH_TYPE, SEED)
    print(f"Graph: {GRAPH_TYPE} | nodes={G.number_of_nodes()} edges={G.number_of_edges()}")
    degrees = dict(G.degree)
    top = max(degrees.values())
    busiest = sorted((n for n, d in degrees.items() if d == top), key=str)
    print(f"Largest degree: {top} (router(s): {', '.join(str(n) for n in busiest)})")
    print(f"Path exists with no failures? {nx.has_path(G, SRC, DST)} "
          f"(hops = {nx.shortest_path_length(G, SRC, DST)})")
    f, m, h, share = simulate(G, SRC, DST, FAIL_PROB, ATTACK_MODE, TRIALS, SEED)
    print(f"Mode={ATTACK_MODE}, p={FAIL_PROB}, trials={TRIALS}")
    print(f"Probability {SRC} can reach {DST}: {f:.3f}  (about +/- {m:.3f})")
    print(f"Average hop count when a path exists: {h:.2f}")
    print(f"Average share of surviving routers in largest group: {share:.3f}")
    if PLOT_MAP:
        filename = f"map_{GRAPH_TYPE}.png"
        plot_map(G, SRC, DST, GRAPH_TYPE, SEED, filename)
        print(f"Saved network map to {filename}")
