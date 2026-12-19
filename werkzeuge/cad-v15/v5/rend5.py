"""D5X-TC v5 - Netz + Z-Buffer-Renderer (numba) fuer Zeichnungsansichten und Isometrien aus dem CAD-Zwilling."""
import math, os, pickle
import numpy as np
from numba import njit

_mcache = {}
PROJ = {
    "front": np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float),     # Blick nach +y
    "back": np.array([[-1, 0, 0], [0, 0, 1], [0, 1, 0]], float),
    "left": np.array([[0, -1, 0], [0, 0, 1], [-1, 0, 0]], float),     # Betrachter links (bei -x), Blick nach +x
    "right": np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float),
    "top": np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1]], float),
}


def iso(az=-35.0, el=24.0):
    """Betrachter-Richtung: az gegen -y (0 = von vorn), el ueber der Waagerechten."""
    a, e = math.radians(az), math.radians(el)
    d = np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])       # zum Betrachter
    u = np.array([math.cos(a), math.sin(a), 0.0])
    v = np.cross(d, u)
    return np.array([u, v, d])


def _mesh_shape(shape, tol=0.35, ang=0.35):
    V, T = shape.tessellate(tol, ang)
    V = np.array([(p.x, p.y, p.z) for p in V], np.float64); T = np.array(T, np.int64).reshape(-1, 3)
    if len(T) == 0: return V, T, np.zeros((0, 2), np.int64)
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    key = e[:, 0] * (len(V) + 1) + e[:, 1]
    uq, idx, cnt = np.unique(key, return_index=True, return_counts=True)
    return V, T, e[idx[cnt == 1]]


def mesh(p):
    if "mesh" in p: return p["mesh"]
    if "mkey" in p:
        if p["mkey"] not in _mcache: _mcache[p["mkey"]] = _mesh_shape(p["mbase"], 0.25, 0.3)
        V, T, E = _mcache[p["mkey"]]
        p["mesh"] = (V @ np.asarray(p["mR"]).T + np.asarray(p["mt"]), T, E)
    else:
        p["mesh"] = _mesh_shape(p["shape"])
    return p["mesh"]


@njit(cache=True)
def _raster(P, col, zbuf, img, clip):
    h, w = zbuf.shape
    for i in range(P.shape[0]):
        x0, y0, z0 = P[i, 0, 0], P[i, 0, 1], P[i, 0, 2]
        x1, y1, z1 = P[i, 1, 0], P[i, 1, 1], P[i, 1, 2]
        x2, y2, z2 = P[i, 2, 0], P[i, 2, 1], P[i, 2, 2]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9: continue
        xa = int(max(0, math.floor(min(x0, x1, x2)))); xb = int(min(w - 1, math.ceil(max(x0, x1, x2))))
        ya = int(max(0, math.floor(min(y0, y1, y2)))); yb = int(min(h - 1, math.ceil(max(y0, y1, y2))))
        for yy in range(ya, yb + 1):
            for xx in range(xa, xb + 1):
                px, py = xx + 0.5, yy + 0.5
                w0 = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) / area
                w1 = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) / area
                w2 = 1.0 - w0 - w1
                if w0 < -1e-6 or w1 < -1e-6 or w2 < -1e-6: continue
                z = w0 * z0 + w1 * z1 + w2 * z2
                if z > clip: continue
                if z > zbuf[yy, xx]:
                    zbuf[yy, xx] = z
                    img[yy, xx, 0] = col[i, 0]; img[yy, xx, 1] = col[i, 1]; img[yy, xx, 2] = col[i, 2]; img[yy, xx, 3] = 255


@njit(cache=True)
def _edges(S, zbuf, img, clip, eps, dark, wide):
    h, w = zbuf.shape
    for i in range(S.shape[0]):
        x0, y0, z0, x1, y1, z1 = S[i, 0], S[i, 1], S[i, 2], S[i, 3], S[i, 4], S[i, 5]
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for k in range(n + 1):
            t = k / n
            x = x0 + (x1 - x0) * t; y = y0 + (y1 - y0) * t; z = z0 + (z1 - z0) * t
            xi, yi = int(x), int(y)
            if xi < 0 or yi < 0 or xi >= w or yi >= h or z > clip: continue
            if z >= zbuf[yi, xi] - eps:
                for dx in range(0, wide):
                    for dy in range(0, wide):
                        xx, yy = xi + dx, yi + dy
                        if xx < w and yy < h:
                            img[yy, xx, 0] = dark; img[yy, xx, 1] = dark; img[yy, xx, 2] = dark; img[yy, xx, 3] = 255


def hexrgb(c):
    c = c.lstrip("#"); return np.array([int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)], float)


def render(parts, proj, bounds, ppmm, flt=None, clip=1e9, mono=None, light=(0.35, -0.5, 0.8), edge_dark=40, wide=1, ghost=None):
    """bounds = (u0, u1, v0, v1) in Modell-mm; ppmm = Pixel je Modell-mm.  -> RGBA (v nach oben = Zeile 0 oben)."""
    Pm = PROJ[proj] if isinstance(proj, str) else np.asarray(proj, float)
    u0, u1, v0, v1 = bounds
    w, h = int(math.ceil((u1 - u0) * ppmm)), int(math.ceil((v1 - v0) * ppmm))
    zbuf = np.full((h, w), -1e12); img = np.zeros((h, w, 4), np.uint8)
    L = np.asarray(light, float); L /= np.linalg.norm(L)
    todo = [p for p in parts if (flt is None or flt(p))]
    solid = [p for p in todo if p.get("alpha", 1.0) >= 0.99 and not (ghost and ghost(p))]
    outl = [p for p in todo if p not in solid]
    for p in solid:
        V, T, E = mesh(p)
        if len(T) == 0: continue
        Q = V @ Pm.T
        tri = Q[T]
        n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); nl = np.linalg.norm(n, axis=1); nl[nl == 0] = 1
        sh = 0.66 + 0.34 * np.abs((n / nl[:, None]) @ L)
        base = hexrgb(mono) if mono else hexrgb(p["col"])
        col = np.clip(base[None, :] * sh[:, None], 0, 255).astype(np.uint8)
        P = np.empty_like(tri)
        P[:, :, 0] = (tri[:, :, 0] - u0) * ppmm; P[:, :, 1] = (v1 - tri[:, :, 1]) * ppmm; P[:, :, 2] = tri[:, :, 2]
        _raster(P, col, zbuf, img, clip)
    for p in solid + outl:
        V, T, E = mesh(p)
        if len(E) == 0: continue
        Q = V @ Pm.T
        S = np.empty((len(E), 6))
        S[:, 0] = (Q[E[:, 0], 0] - u0) * ppmm; S[:, 1] = (v1 - Q[E[:, 0], 1]) * ppmm; S[:, 2] = Q[E[:, 0], 2]
        S[:, 3] = (Q[E[:, 1], 0] - u0) * ppmm; S[:, 4] = (v1 - Q[E[:, 1], 1]) * ppmm; S[:, 5] = Q[E[:, 1], 2]
        is_out = p in outl
        _edges(S, zbuf, img, clip, 1.2 if not is_out else 1e11 if False else 1.2, 120 if is_out else edge_dark, wide)
    return img


def save_png(img, fn):
    import matplotlib.image as mi
    bg = np.full(img.shape, 255, np.uint8); a = img[:, :, 3:4] / 255.0
    out = (img[:, :, :3] * a + 255 * (1 - a)).astype(np.uint8)
    mi.imsave(fn, out)
