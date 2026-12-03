// D5X: procedural test models for the colour tools (AP4). License: AGPL-3.0.
#include "TestModels.hpp"

#include <algorithm>
#include <cmath>
#include <functional>
#include <map>
#include <random>
#include <tuple>

namespace Slic3r { namespace D5X { namespace Color { namespace TestModels {

namespace {

constexpr double kPi = 3.14159265358979323846;

using LabelFn = std::function<int(const Vec3 &center, const Vec3 &normal)>;

Vec3 add(const Vec3 &a, const Vec3 &b) { return { a[0] + b[0], a[1] + b[1], a[2] + b[2] }; }
Vec3 mul(const Vec3 &a, float s) { return { a[0] * s, a[1] * s, a[2] * s }; }

struct Builder
{
    LabeledMesh mesh;
    // Speck post-processing works on quads: remember quad faces (pairs).
    std::vector<std::pair<int, int>> quads;

    int vertex(const Vec3 &p)
    {
        mesh.vertices.push_back(p);
        return int(mesh.vertices.size()) - 1;
    }

    void quad(int a, int b, int c, int d, int label)
    {
        const int f = int(mesh.faces.size());
        mesh.faces.push_back({ a, b, c });
        mesh.faces.push_back({ a, c, d });
        mesh.labels.push_back(label);
        mesh.labels.push_back(label);
        quads.emplace_back(f, f + 1);
    }

    void tri(int a, int b, int c, int label)
    {
        mesh.faces.push_back({ a, b, c });
        mesh.labels.push_back(label);
    }

    // Grid on a rectangle: origin o, edge vectors u, v (u x v = outward normal).
    void grid(const Vec3 &o, const Vec3 &u, const Vec3 &v, const Vec3 &n, float cell, const LabelFn &fn)
    {
        const float lu = std::sqrt(u[0] * u[0] + u[1] * u[1] + u[2] * u[2]);
        const float lv = std::sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);
        const int   nu = std::max(1, int(std::ceil(lu / cell - 1e-4f)));
        const int   nv = std::max(1, int(std::ceil(lv / cell - 1e-4f)));
        std::vector<int> idx(size_t((nu + 1) * (nv + 1)));
        for (int j = 0; j <= nv; ++j)
            for (int i = 0; i <= nu; ++i)
                idx[size_t(j * (nu + 1) + i)] = vertex(add(o, add(mul(u, float(i) / nu), mul(v, float(j) / nv))));
        for (int j = 0; j < nv; ++j)
            for (int i = 0; i < nu; ++i) {
                const Vec3 c = add(o, add(mul(u, (i + 0.5f) / nu), mul(v, (j + 0.5f) / nv)));
                quad(idx[size_t(j * (nu + 1) + i)], idx[size_t(j * (nu + 1) + i + 1)], idx[size_t((j + 1) * (nu + 1) + i + 1)],
                     idx[size_t((j + 1) * (nu + 1) + i)], fn(c, n));
            }
    }

    void box(float x0, float x1, float y0, float y1, float z0, float z1, float cell, const LabelFn &fn)
    {
        const float dx = x1 - x0, dy = y1 - y0, dz = z1 - z0;
        grid({ x0, y0, z0 }, { dx, 0, 0 }, { 0, 0, dz }, { 0, -1, 0 }, cell, fn);  // front -Y
        grid({ x1, y1, z0 }, { -dx, 0, 0 }, { 0, 0, dz }, { 0, 1, 0 }, cell, fn);  // back +Y
        grid({ x1, y0, z0 }, { 0, dy, 0 }, { 0, 0, dz }, { 1, 0, 0 }, cell, fn);   // +X
        grid({ x0, y1, z0 }, { 0, -dy, 0 }, { 0, 0, dz }, { -1, 0, 0 }, cell, fn); // -X
        grid({ x0, y0, z1 }, { dx, 0, 0 }, { 0, dy, 0 }, { 0, 0, 1 }, cell, fn);   // top
        grid({ x0, y1, z0 }, { dx, 0, 0 }, { 0, -dy, 0 }, { 0, 0, -1 }, cell, fn); // bottom
    }

    void cylinder(float cx, float cy, float r, float z0, float z1, int nseg, float ring_h, const LabelFn &fn,
                  bool cap_top = true, bool cap_bottom = true)
    {
        const int nr = std::max(1, int(std::ceil((z1 - z0) / ring_h - 1e-4f)));
        std::vector<int> idx(size_t(nseg * (nr + 1)));
        for (int k = 0; k <= nr; ++k)
            for (int s = 0; s < nseg; ++s) {
                const double a = 2. * kPi * s / nseg;
                idx[size_t(k * nseg + s)] = vertex({ cx + float(r * std::cos(a)), cy + float(r * std::sin(a)), z0 + (z1 - z0) * k / nr });
            }
        for (int k = 0; k < nr; ++k)
            for (int s = 0; s < nseg; ++s) {
                const int    s1 = (s + 1) % nseg;
                const double a  = 2. * kPi * (s + 0.5) / nseg;
                const Vec3   n{ float(std::cos(a)), float(std::sin(a)), 0.f };
                const Vec3   c{ cx + float(r * std::cos(a)), cy + float(r * std::sin(a)), z0 + (z1 - z0) * (k + 0.5f) / nr };
                quad(idx[size_t(k * nseg + s)], idx[size_t(k * nseg + s1)], idx[size_t((k + 1) * nseg + s1)], idx[size_t((k + 1) * nseg + s)], fn(c, n));
            }
        if (cap_top) {
            const int c = vertex({ cx, cy, z1 });
            const int l = fn({ cx, cy, z1 }, { 0, 0, 1 });
            for (int s = 0; s < nseg; ++s) tri(c, idx[size_t(nr * nseg + s)], idx[size_t(nr * nseg + (s + 1) % nseg)], l);
        }
        if (cap_bottom) {
            const int c = vertex({ cx, cy, z0 });
            const int l = fn({ cx, cy, z0 }, { 0, 0, -1 });
            for (int s = 0; s < nseg; ++s) tri(c, idx[size_t((s + 1) % nseg)], idx[size_t(s)], l);
        }
    }
};

Rgb8 hex(const char *h)
{
    Rgb8 c;
    parse_hex(h, c);
    return c;
}

} // namespace

void weld(LabeledMesh &mesh, float eps)
{
    std::map<std::tuple<long long, long long, long long>, int> index;
    std::vector<int>  remap(mesh.vertices.size());
    std::vector<Vec3> verts;
    const double inv = 1. / double(eps);
    for (size_t i = 0; i < mesh.vertices.size(); ++i) {
        const Vec3 &p = mesh.vertices[i];
        const auto key = std::make_tuple(std::llround(p[0] * inv), std::llround(p[1] * inv), std::llround(p[2] * inv));
        auto it = index.find(key);
        if (it == index.end()) {
            index.emplace(key, int(verts.size()));
            remap[i] = int(verts.size());
            verts.push_back(p);
        } else
            remap[i] = it->second;
    }
    std::vector<std::array<int, 3>> faces;
    std::vector<int>                labels;
    for (size_t f = 0; f < mesh.faces.size(); ++f) {
        const std::array<int, 3> t{ remap[size_t(mesh.faces[f][0])], remap[size_t(mesh.faces[f][1])], remap[size_t(mesh.faces[f][2])] };
        if (t[0] == t[1] || t[1] == t[2] || t[0] == t[2]) continue;
        faces.push_back(t);
        labels.push_back(mesh.labels[f]);
    }
    mesh.vertices = std::move(verts);
    mesh.faces    = std::move(faces);
    mesh.labels   = std::move(labels);
}

std::vector<Rgb8> default_tool_palette()
{
    return { hex("#F4F4F2"), hex("#1B1B1B"), hex("#C62B2B"), hex("#F2C230"),
             hex("#1F4E9C"), hex("#2E8540"), hex("#7A4B2A"), hex("#8C9096") };
}

std::vector<std::string> default_tool_names()
{
    return { "PLA Basic Weiss", "PLA Basic Schwarz", "PLA Basic Rot", "PLA Matt Gelb",
             "PLA Basic Blau", "PLA Basic Gruen", "PLA Holz Braun", "PLA Basic Grau" };
}

ColoredModel minifigure(double speck_fraction, float cell, unsigned seed)
{
    ColoredModel m;
    m.name = "minifigure";
    // label 0 unused (OrcaSlicer filament ids are 1-based).
    const std::vector<std::pair<const char *, const char *>> cols = {
        { "-", "#000000" },
        { "Weiss", "#F4F4F2" },  { "Schwarz", "#1B1B1B" },     { "Rot", "#C62B2B" },      { "Gelb", "#F2C230" },
        { "Blau", "#1F4E9C" },   { "Gruen", "#2E8540" },       { "Braun", "#6E4424" },    { "Grau", "#8C9096" },
        { "Dunkelrot (Falten)", "#8E1C1C" }, { "Hellgelb (Glanz)", "#F8DE7E" }, { "Marine (Schuhe)", "#162E5C" },
        { "Hautton (Hals)", "#EFC79A" },     { "Orange (Logo)", "#E8731E" },
        { "Rot hell (Sprenkel)", "#D94A44" }, { "Blau hell (Sprenkel)", "#3366B8" },
        { "Gelb dunkel (Sprenkel)", "#DDAA22" }, { "Grau hell (Sprenkel)", "#A3A7AC" },
    };
    for (const auto &c : cols) {
        m.label_names.push_back(c.first);
        m.label_colors.push_back(hex(c.second));
    }
    enum { W = 1, K, R, Y, B, G, BR, GR, DR, LY, NV, SK, OR, RS, BS, YS, GS };

    std::mt19937 rng(seed);
    std::uniform_real_distribution<double> u01(0., 1.);
    // Every primitive is built, specked and welded on its own, then appended (parts stay separate shells).
    auto part = [&](const std::function<void(Builder &)> &build) {
        Builder bld;
        build(bld);
        // Specks: a quad gets the near shade of its colour (texture-import noise).
        for (const auto &[f0, f1] : bld.quads) {
            if (u01(rng) >= speck_fraction) continue;
            int &l0 = bld.mesh.labels[size_t(f0)];
            int  s  = -1;
            if (u01(rng) < 0.5) {
                // Near shade (survives only until the reduction).
                switch (l0) {
                case R: s = RS; break;
                case B: s = BS; break;
                case Y: s = YS; break;
                case GR: s = GS; break;
                default: break;
                }
            } else {
                // Foreign speck (dark or light dot), survives the reduction: work for the island merge.
                s = (l0 == K || l0 == B || l0 == NV || l0 == BR || l0 == G) ? int(W) : int(K);
            }
            if (s < 0) continue;
            l0 = s;
            bld.mesh.labels[size_t(f1)] = s;
        }
        weld(bld.mesh);
        m.mesh.append(bld.mesh);
    };
    // Base plate (green).
    part([&](Builder &b) { b.cylinder(0, 0, 16.f, 0.f, 2.f, 72, 1.0f, [](const Vec3 &, const Vec3 &) { return int(G); }); });
    // Legs (blue, navy shoes below z = 5).
    auto legs = [](const Vec3 &c, const Vec3 &) { return c[2] < 5.f ? int(NV) : int(B); };
    part([&](Builder &b) { b.box(-8.f, -0.5f, -4.f, 4.f, 2.f, 22.f, cell, legs); });
    part([&](Builder &b) { b.box(0.5f, 8.f, -4.f, 4.f, 2.f, 22.f, cell, legs); });
    // Hip (grey).
    part([&](Builder &b) { b.box(-8.f, 8.f, -4.f, 4.f, 22.f, 25.f, cell, [](const Vec3 &, const Vec3 &) { return int(GR); }); });
    // Torso (red, white emblem with orange logo on the front, dark red folds on the sides).
    part([&](Builder &b) {
        b.box(-9.f, 9.f, -4.5f, 4.5f, 25.f, 41.f, cell, [](const Vec3 &c, const Vec3 &n) {
            if (n[1] < -0.5f) {
                if (std::abs(c[0]) < 1.5f && c[2] > 33.f && c[2] < 35.f) return int(OR);
                if (std::abs(c[0]) < 3.f && c[2] > 31.f && c[2] < 37.f) return int(W);
            }
            if (std::abs(n[0]) > 0.5f && ((c[2] > 28.f && c[2] < 29.f) || (c[2] > 35.f && c[2] < 36.f))) return int(DR);
            return int(R);
        });
    });
    // Arms (red, dark red stripe outside).
    auto arm = [](const Vec3 &c, const Vec3 &n) {
        if (std::abs(n[0]) > 0.5f && std::abs(c[0]) > 12.9f && c[2] > 32.f && c[2] < 34.f) return int(DR);
        return int(R);
    };
    part([&](Builder &b) { b.box(-13.f, -9.f, -3.f, 3.f, 28.f, 40.f, cell, arm); });
    part([&](Builder &b) { b.box(9.f, 13.f, -3.f, 3.f, 28.f, 40.f, cell, arm); });
    // Hands (yellow).
    auto yellow = [](const Vec3 &, const Vec3 &) { return int(Y); };
    part([&](Builder &b) { b.cylinder(-11.f, 0.f, 2.2f, 24.f, 28.f, 24, cell, yellow); });
    part([&](Builder &b) { b.cylinder(11.f, 0.f, 2.2f, 24.f, 28.f, 24, cell, yellow); });
    // Neck (skin tone).
    part([&](Builder &b) { b.cylinder(0.f, 0.f, 3.f, 41.f, 43.f, 32, cell, [](const Vec3 &, const Vec3 &) { return int(SK); }); });
    // Head (yellow, black eyes and mouth, light yellow highlight).
    part([&](Builder &b) {
        b.cylinder(0.f, 0.f, 6.5f, 43.f, 55.f, 48, 0.5f * cell, [](const Vec3 &c, const Vec3 &n) {
            if (n[1] < -0.3f) {
                if (c[2] > 49.f && c[2] < 51.f && (std::abs(c[0] - 2.3f) < 0.9f || std::abs(c[0] + 2.3f) < 0.9f)) return int(K);
                if (c[2] > 46.f && c[2] < 47.f && std::abs(c[0]) < 2.5f) return int(K);
                if (c[2] > 51.f && c[2] < 53.f && c[0] > 3.f && c[0] < 5.f) return int(LY);
            }
            return int(Y);
        });
    });
    // Hair (brown).
    part([&](Builder &b) { b.box(-7.f, 7.f, -7.f, 7.f, 55.f, 59.f, cell, [](const Vec3 &, const Vec3 &) { return int(BR); }); });
    m.base_label = R;
    return m;
}

ColoredModel gradient_vase(int steps, int segments, float ring_height)
{
    ColoredModel m;
    m.name = "gradient_vase";
    m.label_names.push_back("-");
    m.label_colors.push_back(Rgb8());
    // Key colours (yellow -> red -> blue), interpolated in CIELAB.
    const Lab k0 = to_lab(hex("#F2C230")), k1 = to_lab(hex("#C62B2B")), k2 = to_lab(hex("#1F4E9C"));
    steps = std::max(2, steps);
    for (int i = 0; i < steps; ++i) {
        const double t = double(i) / double(steps - 1);
        Lab l;
        if (t < 0.5) {
            const double u = t / 0.5;
            l = { k0.L + (k1.L - k0.L) * u, k0.a + (k1.a - k0.a) * u, k0.b + (k1.b - k0.b) * u };
        } else {
            const double u = (t - 0.5) / 0.5;
            l = { k1.L + (k2.L - k1.L) * u, k1.a + (k2.a - k1.a) * u, k1.b + (k2.b - k1.b) * u };
        }
        m.label_colors.push_back(lab_to_rgb(l));
        m.label_names.push_back("Verlauf " + std::to_string(i + 1));
    }
    const float h = 80.f;
    Builder bld;
    bld.cylinder(0.f, 0.f, 30.f, 0.f, h, segments, ring_height, [steps, h](const Vec3 &c, const Vec3 &) {
        const int k = std::clamp(int(c[2] / h * float(steps)), 0, steps - 1);
        return 1 + k;
    }, /*cap_top*/ false, /*cap_bottom*/ true);
    m.mesh = std::move(bld.mesh);
    weld(m.mesh);
    m.base_label = 1;
    return m;
}

ColoredModel cube_with_patch(float size, float patch, float cell, float patch_z)
{
    ColoredModel m;
    m.name = "cube_with_patch";
    m.label_names = { "-", "Grundfarbe", "Fleck" };
    m.label_colors = { Rgb8(), hex("#C62B2B"), hex("#F4F4F2") };
    Builder bld;
    const float hs = 0.5f * size, hp = 0.5f * patch;
    bld.box(-hs, hs, -hs, hs, 0.f, size, cell, [hp, patch_z](const Vec3 &c, const Vec3 &n) {
        if (n[1] < -0.5f && std::abs(c[0]) < hp && std::abs(c[2] - patch_z) < hp) return 2;
        return 1;
    });
    m.mesh = std::move(bld.mesh);
    weld(m.mesh);
    m.base_label = 1;
    return m;
}

}}}} // namespace Slic3r::D5X::Color::TestModels
