import random

from backend.analysis.callgraph import CallGraph, bfs_path, find_leaks
from backend.analysis.relations import (bfs_reachable, has, is_reflexive, is_symmetric, is_transitive,
                                        to_bitrows, warshall, warshall_matrix)


def test_warshall_ejemplo_a_mano():
    # 1→2→3, 4 aislado (índices 0..3)
    W = warshall(to_bitrows(4, [(0, 1), (1, 2)]))
    assert has(W, 0, 2)          # (1,3) ∈ cierre
    assert not has(W, 0, 3)      # (1,4) ∉ cierre
    assert not has(W, 3, 0)
    assert is_transitive(W)


def test_warshall_matriz_y_bits_coinciden():
    m = [[False, True, False], [False, False, True], [True, False, False]]
    wm = warshall_matrix(m)
    wb = warshall(to_bitrows(3, [(0, 1), (1, 2), (2, 0)]))
    for i in range(3):
        for j in range(3):
            assert wm[i][j] == has(wb, i, j) is True   # ciclo: todos alcanzan a todos


def test_warshall_coincide_con_bfs_en_20_grafos_aleatorios():
    rnd = random.Random(7)
    for _ in range(20):
        n = rnd.randint(2, 25)
        edges = {(rnd.randrange(n), rnd.randrange(n)) for _ in range(rnd.randint(0, n * 2))}
        W = warshall(to_bitrows(n, edges))
        adj = {}
        for a, b in edges:
            adj.setdefault(a, []).append(b)
        for i in range(n):
            reach = bfs_reachable(adj, i)
            assert {j for j in range(n) if has(W, i, j)} == reach


def test_propiedades():
    R = to_bitrows(2, [(0, 0), (1, 1), (0, 1)])
    assert is_reflexive(R) and not is_symmetric(R) and is_transitive(R)


def _toy_graph():
    g = CallGraph()
    main = g.add_method("com.faro.Main.onCreate", "com.faro.Main")
    getloc = g.add_method("com.faro.Loc.get", "com.faro.Loc")
    lm = g.add_method("LocationManager.getLastKnownLocation", "android.location.LocationManager")
    send = g.add_method("com.faro.Net.send", "com.faro.Net")
    ad = g.add_method("com.google.android.gms.ads.AdView.load", "com.google.android.gms.ads.AdView")
    lonely = g.add_method("com.faro.Other.x", "com.faro.Other")
    g.add_edge(main, getloc)
    g.add_edge(getloc, lm)
    g.add_edge(main, ad)
    g.add_edge(lonely, send)
    g.source_calls[getloc] = [("LOC", "LocationManager.getLastKnownLocation")]
    g.sinks[ad] = "Google AdMob"
    return g, main, getloc, ad


def test_bfs_guarda_el_camino():
    g, main, getloc, ad = _toy_graph()
    assert bfs_path(g.adj, main, g.sinks) == [main, ad]
    assert bfs_path(g.adj, getloc, g.sinks) is None


def test_fuga_desde_el_llamador_del_metodo_que_lee_el_dato():
    g, *_ = _toy_graph()
    leaks = find_leaks(g, data_labels={"LOC": "Tu ubicación"})
    assert len(leaks) == 1
    lk = leaks[0]
    assert lk["data"] == "LOC" and lk["sink"] == "Google AdMob" and lk["data_label"] == "Tu ubicación"
    assert lk["path"][0] == "LocationManager.getLastKnownLocation"
    assert lk["path"][-1].startswith("com.google.android.gms.ads")
    assert "com.faro.Main.onCreate" in lk["path"]


def test_sin_camino_no_hay_fuga():
    g = CallGraph()
    a = g.add_method("A.read", "A")
    b = g.add_method("B.net", "B")
    g.source_calls[a] = [("LOC", "x")]
    g.sinks[b] = "internet"
    assert find_leaks(g) == []
    # con Warshall desactivado (subgrafo "grande") el resultado es el mismo
    assert find_leaks(g, max_warshall_nodes=0) == []
    g.add_edge(a, b)
    assert len(find_leaks(g)) == 1 and len(find_leaks(g, max_warshall_nodes=0)) == 1
