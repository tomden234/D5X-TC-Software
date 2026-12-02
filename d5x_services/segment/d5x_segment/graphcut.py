# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Multi-label graph cut (alpha-expansion, Boykov/Veksler/Zabih 2001) with a Potts smoothness term.

This is the optimisation step of CGAL's ``segmentation_from_sdf_values`` re-implemented on top of
``scipy.sparse.csgraph.maximum_flow``. Energy:

    E(f) = sum_p D[p, f_p] + sum_(p,q) w_pq * [f_p != f_q]
"""
from __future__ import annotations

import numpy as np
from scipy import sparse
from scipy.sparse import csgraph

_INF = 1 << 29


def energy(data_cost: np.ndarray, pairs: np.ndarray, weights: np.ndarray, labels: np.ndarray) -> float:
    unary = data_cost[np.arange(len(labels)), labels].sum()
    pair = weights[labels[pairs[:, 0]] != labels[pairs[:, 1]]].sum()
    return float(unary + pair)


def _expand(data_cost: np.ndarray, pairs: np.ndarray, weights: np.ndarray,
            labels: np.ndarray, alpha: int, scale: float) -> np.ndarray:
    """One alpha-expansion move; returns the new labelling.

    Cut convention: nodes on the source side keep their label, nodes on the sink side take alpha.
    """
    n = len(labels)
    s, t = n, n + 1
    D_keep = data_cost[np.arange(n), labels]
    D_alpha = data_cost[:, alpha]
    is_alpha = labels == alpha

    cap_sp = np.rint(D_alpha * scale).astype(np.int64)            # s -> p : cost of taking alpha
    cap_pt = np.where(is_alpha, _INF, np.rint(D_keep * scale)).astype(np.int64)  # p -> t : cost of keeping

    p, q = pairs[:, 0], pairs[:, 1]
    w = np.rint(weights * scale).astype(np.int64)
    fp, fq = labels[p], labels[q]
    ap, aq = is_alpha[p], is_alpha[q]

    rows, cols, caps = [], [], []

    def add(u, v, c):
        rows.append(np.asarray(u, dtype=np.int64))
        cols.append(np.asarray(v, dtype=np.int64))
        caps.append(np.asarray(c, dtype=np.int64))

    # equal labels, neither alpha: plain symmetric n-link
    m_eq = (fp == fq) & ~ap
    add(p[m_eq], q[m_eq], w[m_eq])
    add(q[m_eq], p[m_eq], w[m_eq])
    # exactly one endpoint is alpha: the other pays w when it keeps its label
    m_pa = ap & ~aq
    np.add.at(cap_pt, q[m_pa], w[m_pa])
    m_qa = aq & ~ap
    np.add.at(cap_pt, p[m_qa], w[m_qa])
    # different labels, neither alpha: auxiliary node
    m_aux = (fp != fq) & ~ap & ~aq
    k = int(m_aux.sum())
    aux = n + 2 + np.arange(k)
    pa, qa, wa = p[m_aux], q[m_aux], w[m_aux]
    add(pa, aux, wa)
    add(aux, pa, wa)
    add(aux, qa, wa)
    add(qa, aux, wa)
    add(aux, np.full(k, t), wa)

    nodes = n + 2 + k
    add(np.full(n, s), np.arange(n), cap_sp)
    add(np.arange(n), np.full(n, t), np.minimum(cap_pt, _INF))
    r = np.concatenate(rows)
    c = np.concatenate(cols)
    v = np.concatenate(caps)
    keep = v > 0
    cap = sparse.csr_matrix((v[keep].astype(np.int32), (r[keep], c[keep])), shape=(nodes, nodes))
    cap.sum_duplicates()
    res = csgraph.maximum_flow(cap, s, t, method="dinic")
    flow = res.flow if hasattr(res, "flow") else res.residual  # scipy >= 1.8: .flow
    residual = (cap - flow).tocsr()
    residual.data = (residual.data > 0).astype(np.int8)
    residual.eliminate_zeros()
    reach = csgraph.breadth_first_order(residual, s, directed=True, return_predecessors=False)
    source_side = np.zeros(nodes, dtype=bool)
    source_side[reach] = True
    new = labels.copy()
    new[~source_side[:n]] = alpha
    return new


def alpha_expansion(data_cost: np.ndarray, pairs: np.ndarray, weights: np.ndarray,
                    init: np.ndarray | None = None, cycles: int = 3, scale: float | None = None) -> np.ndarray:
    """Minimise the Potts energy. ``data_cost`` (n, k), ``pairs`` (e, 2), ``weights`` (e,) >= 0."""
    n, k = data_cost.shape
    labels = np.argmin(data_cost, axis=1) if init is None else init.astype(np.int64).copy()
    if k <= 1 or len(pairs) == 0:
        return labels
    if scale is None:
        # integer capacities: keep the total below int32 range with a safety margin
        total = float(data_cost.max(initial=0.0)) * n + float(weights.sum())
        scale = float(np.clip(1.5e9 / max(total, 1e-9), 1.0, 1000.0))
    best = energy(data_cost, pairs, weights, labels)
    for _ in range(cycles):
        improved = False
        for alpha in range(k):
            cand = _expand(data_cost, pairs, weights, labels, alpha, scale)
            e = energy(data_cost, pairs, weights, cand)
            if e < best - 1e-9:
                best, labels, improved = e, cand, True
        if not improved:
            break
    return labels
