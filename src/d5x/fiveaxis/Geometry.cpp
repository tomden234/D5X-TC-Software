// D5XSlicer (D5X-TC) - 5-axis module: small mesh and rotation helpers.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Geometry.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

double wrap360(double deg)
{
    double r = std::fmod(deg, 360.0);
    if (r < 0.0)
        r += 360.0;
    if (r >= 360.0)
        r -= 360.0;
    return r;
}

double angle_diff_deg(double a, double b)
{
    double d = std::fabs(wrap360(a) - wrap360(b));
    return d > 180.0 ? 360.0 - d : d;
}

Vec3d face_normal(const Mesh &m, size_t f)
{
    const auto &t = m.faces[f];
    Vec3d       n = (m.vertices[t[1]] - m.vertices[t[0]]).cross(m.vertices[t[2]] - m.vertices[t[0]]);
    double      l = n.norm();
    return l > 1e-15 ? Vec3d(n / l) : Vec3d::Zero();
}

double face_area(const Mesh &m, size_t f)
{
    const auto &t = m.faces[f];
    return 0.5 * (m.vertices[t[1]] - m.vertices[t[0]]).cross(m.vertices[t[2]] - m.vertices[t[0]]).norm();
}

Vec3d face_centroid(const Mesh &m, size_t f)
{
    const auto &t = m.faces[f];
    return (m.vertices[t[0]] + m.vertices[t[1]] + m.vertices[t[2]]) / 3.0;
}

void face_z_range(const Mesh &m, size_t f, double &zmin, double &zmax)
{
    const auto &t = m.faces[f];
    zmin = std::min({m.vertices[t[0]].z(), m.vertices[t[1]].z(), m.vertices[t[2]].z()});
    zmax = std::max({m.vertices[t[0]].z(), m.vertices[t[1]].z(), m.vertices[t[2]].z()});
}

BBox bbox(const Mesh &m)
{
    BBox b;
    for (const auto &f : m.faces)
        for (int i : f) {
            b.min = b.min.cwiseMin(m.vertices[i]);
            b.max = b.max.cwiseMax(m.vertices[i]);
        }
    return b;
}

double total_area(const Mesh &m)
{
    double a = 0.0;
    for (size_t f = 0; f < m.faces.size(); ++f)
        a += face_area(m, f);
    return a;
}

Mesh transformed(const Mesh &m, const Mat3d &R, const Vec3d &t)
{
    Mesh out;
    out.faces = m.faces;
    out.vertices.reserve(m.vertices.size());
    for (const auto &v : m.vertices)
        out.vertices.emplace_back(R * v + t);
    return out;
}

void translate(Mesh &m, const Vec3d &t)
{
    for (auto &v : m.vertices)
        v += t;
}

void drop_to_bed(Mesh &m)
{
    BBox b = bbox(m);
    if (b.valid())
        translate(m, Vec3d(0.0, 0.0, -b.min.z()));
}

void place_on_bed(Mesh &m, double x, double y)
{
    BBox b = bbox(m);
    if (!b.valid())
        return;
    Vec3d c = 0.5 * (b.min + b.max);
    translate(m, Vec3d(x - c.x(), y - c.y(), -b.min.z()));
}

Mesh merged(const Mesh &a, const Mesh &b)
{
    Mesh out  = a;
    int  base = int(a.vertices.size());
    out.vertices.insert(out.vertices.end(), b.vertices.begin(), b.vertices.end());
    for (auto f : b.faces)
        out.faces.push_back({f[0] + base, f[1] + base, f[2] + base});
    return out;
}

Mesh clip_below(const Mesh &m, const Vec3d &n_in, double offset)
{
    Vec3d n = n_in.normalized();
    Mesh  out;
    out.vertices = m.vertices;
    for (const auto &f : m.faces) {
        double s[3];
        int    below = 0;
        for (int i = 0; i < 3; ++i) {
            s[i] = n.dot(m.vertices[f[i]]) - offset;
            if (s[i] <= 0.0)
                ++below;
        }
        if (below == 3) {
            out.faces.push_back(f);
            continue;
        }
        if (below == 0)
            continue;
        // Sutherland-Hodgman against one plane, keeps the winding.
        std::vector<int> poly;
        for (int i = 0; i < 3; ++i) {
            int j = (i + 1) % 3;
            if (s[i] <= 0.0)
                poly.push_back(f[i]);
            if ((s[i] <= 0.0) != (s[j] <= 0.0)) {
                double t = s[i] / (s[i] - s[j]);
                out.vertices.emplace_back(m.vertices[f[i]] + t * (m.vertices[f[j]] - m.vertices[f[i]]));
                poly.push_back(int(out.vertices.size()) - 1);
            }
        }
        for (size_t k = 1; k + 1 < poly.size(); ++k)
            out.faces.push_back({poly[0], poly[k], poly[k + 1]});
    }
    // compact unused vertices
    std::vector<int> map(out.vertices.size(), -1);
    Mesh             c;
    for (auto &f : out.faces) {
        std::array<int, 3> g;
        for (int i = 0; i < 3; ++i) {
            if (map[f[i]] < 0) {
                map[f[i]] = int(c.vertices.size());
                c.vertices.push_back(out.vertices[f[i]]);
            }
            g[i] = map[f[i]];
        }
        c.faces.push_back(g);
    }
    return c;
}

Mesh near_faces(const Mesh &m, const Vec3d &centre, double radius)
{
    std::vector<int> map(m.vertices.size(), -1);
    Mesh             c;
    double           r2 = radius * radius;
    for (const auto &f : m.faces) {
        bool near = false;
        for (int i : f)
            near = near || (m.vertices[i] - centre).squaredNorm() < r2;
        if (!near)
            continue;
        std::array<int, 3> g;
        for (int i = 0; i < 3; ++i) {
            if (map[f[i]] < 0) {
                map[f[i]] = int(c.vertices.size());
                c.vertices.push_back(m.vertices[f[i]]);
            }
            g[i] = map[f[i]];
        }
        c.faces.push_back(g);
    }
    return c;
}

std::vector<Vec3d> section_points(const Mesh &m, const Vec3d &n_in, double offset)
{
    Vec3d              n = n_in.normalized();
    std::vector<Vec3d> pts;
    for (const auto &f : m.faces) {
        for (int i = 0; i < 3; ++i) {
            const Vec3d &a  = m.vertices[f[i]];
            const Vec3d &b  = m.vertices[f[(i + 1) % 3]];
            double       sa = n.dot(a) - offset, sb = n.dot(b) - offset;
            if ((sa < 0.0 && sb >= 0.0) || (sa >= 0.0 && sb < 0.0)) {
                double t = sa / (sa - sb);
                pts.emplace_back(a + t * (b - a));
            }
        }
    }
    return pts;
}

std::vector<std::array<int, 3>> face_neighbours(const Mesh &m)
{
    std::map<std::pair<int, int>, std::vector<int>> edges;
    for (size_t f = 0; f < m.faces.size(); ++f)
        for (int i = 0; i < 3; ++i) {
            int a = m.faces[f][i], b = m.faces[f][(i + 1) % 3];
            edges[{std::min(a, b), std::max(a, b)}].push_back(int(f));
        }
    std::vector<std::array<int, 3>> nb(m.faces.size(), {-1, -1, -1});
    for (size_t f = 0; f < m.faces.size(); ++f)
        for (int i = 0; i < 3; ++i) {
            int         a = m.faces[f][i], b = m.faces[f][(i + 1) % 3];
            const auto &l = edges[{std::min(a, b), std::max(a, b)}];
            for (int g : l)
                if (g != int(f)) {
                    nb[f][i] = g;
                    break;
                }
        }
    return nb;
}

// ---------------------------------------------------------------- STL
namespace {
struct VertexKey
{
    float x, y, z;
    bool  operator<(const VertexKey &o) const
    {
        if (x != o.x)
            return x < o.x;
        if (y != o.y)
            return y < o.y;
        return z < o.z;
    }
};

int add_vertex(Mesh &m, std::map<VertexKey, int> &idx, float x, float y, float z)
{
    VertexKey k{x, y, z};
    auto      it = idx.find(k);
    if (it != idx.end())
        return it->second;
    int i = int(m.vertices.size());
    m.vertices.emplace_back(double(x), double(y), double(z));
    idx.emplace(k, i);
    return i;
}
} // namespace

bool load_stl(const std::string &path, Mesh &out, std::string &error)
{
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        error = "cannot open " + path;
        return false;
    }
    std::string data((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    out = Mesh();
    std::map<VertexKey, int> idx;
    bool                     binary = false;
    if (data.size() >= 84) {
        uint32_t n = 0;
        std::memcpy(&n, data.data() + 80, 4);
        binary = (84ull + 50ull * n == data.size());
    }
    if (binary) {
        uint32_t n = 0;
        std::memcpy(&n, data.data() + 80, 4);
        for (uint32_t t = 0; t < n; ++t) {
            const char *p = data.data() + 84 + 50ull * t + 12;
            float       v[9];
            std::memcpy(v, p, sizeof(v));
            std::array<int, 3> f;
            for (int i = 0; i < 3; ++i)
                f[i] = add_vertex(out, idx, v[3 * i], v[3 * i + 1], v[3 * i + 2]);
            if (f[0] != f[1] && f[1] != f[2] && f[0] != f[2])
                out.faces.push_back(f);
        }
        return true;
    }
    std::istringstream ss(data);
    std::string        tok;
    std::vector<int>   cur;
    while (ss >> tok) {
        if (tok == "vertex") {
            float x, y, z;
            ss >> x >> y >> z;
            cur.push_back(add_vertex(out, idx, x, y, z));
        } else if (tok == "endfacet") {
            if (cur.size() == 3 && cur[0] != cur[1] && cur[1] != cur[2] && cur[0] != cur[2])
                out.faces.push_back({cur[0], cur[1], cur[2]});
            cur.clear();
        }
    }
    if (out.faces.empty()) {
        error = "no triangles in " + path;
        return false;
    }
    return true;
}

bool save_stl(const std::string &path, const Mesh &m, std::string &error)
{
    std::ofstream o(path, std::ios::binary);
    if (!o) {
        error = "cannot write " + path;
        return false;
    }
    char header[80] = {0};
    std::snprintf(header, sizeof(header), "D5XSlicer five-axis sample");
    o.write(header, 80);
    uint32_t n = uint32_t(m.faces.size());
    o.write(reinterpret_cast<const char *>(&n), 4);
    for (size_t f = 0; f < m.faces.size(); ++f) {
        Vec3d nn = face_normal(m, f);
        float buf[12];
        for (int i = 0; i < 3; ++i)
            buf[i] = float(nn[i]);
        for (int k = 0; k < 3; ++k)
            for (int i = 0; i < 3; ++i)
                buf[3 + 3 * k + i] = float(m.vertices[m.faces[f][k]][i]);
        o.write(reinterpret_cast<const char *>(buf), sizeof(buf));
        uint16_t attr = 0;
        o.write(reinterpret_cast<const char *>(&attr), 2);
    }
    return bool(o);
}

// ---------------------------------------------------------------- rotations
Mat3d rot_tilt(double az_deg, double tilt_deg)
{
    double a = deg2rad(tilt_deg), az = deg2rad(az_deg);
    Vec3d  k(-std::sin(az), std::cos(az), 0.0);
    return Eigen::AngleAxisd(a, k).toRotationMatrix();
}

Mat3d rot_x(double deg) { return Eigen::AngleAxisd(deg2rad(deg), Vec3d::UnitX()).toRotationMatrix(); }
Mat3d rot_y(double deg) { return Eigen::AngleAxisd(deg2rad(deg), Vec3d::UnitY()).toRotationMatrix(); }
Mat3d rot_z(double deg) { return Eigen::AngleAxisd(deg2rad(deg), Vec3d::UnitZ()).toRotationMatrix(); }

Vec3d direction(double theta_deg, double phi_deg)
{
    double t = deg2rad(theta_deg), p = deg2rad(phi_deg);
    return Vec3d(std::sin(t) * std::cos(p), std::sin(t) * std::sin(p), std::cos(t));
}

void to_theta_phi(const Vec3d &d_in, double &theta_deg, double &phi_deg)
{
    Vec3d d   = d_in.normalized();
    theta_deg = rad2deg(std::acos(std::clamp(d.z(), -1.0, 1.0)));
    phi_deg   = (std::hypot(d.x(), d.y()) > 1e-12) ? wrap360(rad2deg(std::atan2(d.y(), d.x()))) : 0.0;
}

Vec3d bed_normal(double a_deg, double b_deg) { return rot_y(b_deg) * rot_x(a_deg) * Vec3d::UnitZ(); }

void normal_to_ab(const Vec3d &n_in, double &a_deg, double &b_deg)
{
    Vec3d n = n_in.normalized();
    a_deg   = -rad2deg(std::asin(std::clamp(n.y(), -1.0, 1.0)));
    b_deg   = rad2deg(std::atan2(n.x(), n.z()));
}

Mat3d rotation_from_to(const Vec3d &from, const Vec3d &to)
{
    return Eigen::Quaterniond::FromTwoVectors(from.normalized(), to.normalized()).toRotationMatrix();
}

// ---------------------------------------------------------------- sample parts
namespace {
// Orients every face of a convex closed piece outwards (centroid test).
void orient_convex(Mesh &m)
{
    Vec3d c = Vec3d::Zero();
    for (const auto &v : m.vertices)
        c += v;
    c /= double(std::max<size_t>(1, m.vertices.size()));
    for (size_t f = 0; f < m.faces.size(); ++f)
        if (face_normal(m, f).dot(face_centroid(m, f) - c) < 0.0)
            std::swap(m.faces[f][1], m.faces[f][2]);
}

double cross2(const Eigen::Vector2d &a, const Eigen::Vector2d &b, const Eigen::Vector2d &c)
{
    return (b - a).x() * (c - a).y() - (b - a).y() * (c - a).x();
}

// Ear clipping of a simple polygon given counter-clockwise; returns index triples.
std::vector<std::array<int, 3>> triangulate(const std::vector<Eigen::Vector2d> &p)
{
    std::vector<int>                idx(p.size());
    std::vector<std::array<int, 3>> out;
    for (size_t i = 0; i < p.size(); ++i)
        idx[i] = int(i);
    int guard = 0;
    while (idx.size() > 3 && guard++ < 10000) {
        bool cut = false;
        for (size_t i = 0; i < idx.size(); ++i) {
            int a = idx[(i + idx.size() - 1) % idx.size()], b = idx[i], c = idx[(i + 1) % idx.size()];
            if (cross2(p[a], p[b], p[c]) <= 1e-12)
                continue; // reflex
            bool inside = false;
            for (int k : idx) {
                if (k == a || k == b || k == c)
                    continue;
                if (cross2(p[a], p[b], p[k]) >= 0 && cross2(p[b], p[c], p[k]) >= 0 && cross2(p[c], p[a], p[k]) >= 0) {
                    inside = true;
                    break;
                }
            }
            if (inside)
                continue;
            out.push_back({a, b, c});
            idx.erase(idx.begin() + long(i));
            cut = true;
            break;
        }
        if (!cut)
            break;
    }
    if (idx.size() == 3)
        out.push_back({idx[0], idx[1], idx[2]});
    return out;
}

// Solid of revolution around z from a profile (r, z); first and last point must lie on the axis (r = 0).
Mesh make_revolved(const std::vector<Eigen::Vector2d> &prof, int seg)
{
    Mesh             m;
    std::vector<int> ring_start(prof.size(), -1);
    for (size_t i = 0; i < prof.size(); ++i) {
        if (prof[i].x() <= 1e-12) {
            ring_start[i] = int(m.vertices.size());
            m.vertices.emplace_back(0.0, 0.0, prof[i].y());
        } else {
            ring_start[i] = int(m.vertices.size());
            for (int k = 0; k < seg; ++k) {
                double a = 2.0 * kPi * k / seg;
                m.vertices.emplace_back(prof[i].x() * std::cos(a), prof[i].x() * std::sin(a), prof[i].y());
            }
        }
    }
    auto vid = [&](size_t i, int k) { return prof[i].x() <= 1e-12 ? ring_start[i] : ring_start[i] + (k % seg); };
    for (size_t i = 0; i + 1 < prof.size(); ++i) {
        for (int k = 0; k < seg; ++k) {
            int a = vid(i, k), b = vid(i, k + 1), c = vid(i + 1, k + 1), d = vid(i + 1, k);
            // outward for a profile running from the bottom axis point outwards and up
            if (a != b)
                m.faces.push_back({a, b, c});
            if (c != d)
                m.faces.push_back({a, c, d});
        }
    }
    // drop degenerate faces
    std::vector<std::array<int, 3>> f2;
    for (auto f : m.faces)
        if (f[0] != f[1] && f[1] != f[2] && f[0] != f[2])
            f2.push_back(f);
    m.faces = f2;
    // orient outwards: the solid is star-shaped w.r.t. the axis; use the radial / axial test per face
    for (size_t f = 0; f < m.faces.size(); ++f) {
        Vec3d c = face_centroid(m, f);
        Vec3d n = face_normal(m, f);
        Vec3d radial(c.x(), c.y(), 0.0);
        // caps (on the axis ends) are horizontal: compare with the profile end they belong to
        if (std::abs(n.z()) > 0.999) {
            bool top = std::abs(c.z() - prof.back().y()) < 1e-9;
            if ((top && n.z() < 0) || (!top && n.z() > 0))
                std::swap(m.faces[f][1], m.faces[f][2]);
        } else if (n.dot(radial) < 0.0) {
            std::swap(m.faces[f][1], m.faces[f][2]);
        }
    }
    return m;
}
} // namespace

Mesh make_box(const Vec3d &a, const Vec3d &b)
{
    Mesh m;
    for (int i = 0; i < 8; ++i)
        m.vertices.emplace_back((i & 1) ? b.x() : a.x(), (i & 2) ? b.y() : a.y(), (i & 4) ? b.z() : a.z());
    const int q[6][4] = {{0, 2, 3, 1}, {4, 5, 7, 6}, {0, 1, 5, 4}, {2, 6, 7, 3}, {0, 4, 6, 2}, {1, 3, 7, 5}};
    for (const auto &f : q) {
        m.faces.push_back({f[0], f[1], f[2]});
        m.faces.push_back({f[0], f[2], f[3]});
    }
    orient_convex(m);
    return m;
}

Mesh make_prism_xz(const std::vector<Eigen::Vector2d> &poly_in, double y0, double y1)
{
    std::vector<Eigen::Vector2d> poly = poly_in;
    double                       area = 0.0;
    for (size_t i = 0; i < poly.size(); ++i) {
        const auto &a = poly[i], &b = poly[(i + 1) % poly.size()];
        area += a.x() * b.y() - b.x() * a.y();
    }
    if (area < 0.0)
        std::reverse(poly.begin(), poly.end());
    const int n = int(poly.size());
    Mesh      m;
    for (const auto &p : poly)
        m.vertices.emplace_back(p.x(), y0, p.y());
    for (const auto &p : poly)
        m.vertices.emplace_back(p.x(), y1, p.y());
    // In (x, z) counter-clockwise, (p1-p0) x (p2-p0) has a negative y component -> outward for the y0 cap.
    for (auto t : triangulate(poly)) {
        m.faces.push_back({t[0], t[1], t[2]});
        m.faces.push_back({n + t[0], n + t[2], n + t[1]});
    }
    for (int i = 0; i < n; ++i) {
        int j = (i + 1) % n;
        // side quad, outward for a counter-clockwise outline
        m.faces.push_back({i, n + i, n + j});
        m.faces.push_back({i, n + j, j});
    }
    // fix the side winding if needed (outward = away from the outline, test with the 2D edge normal)
    for (int i = 0; i < n; ++i) {
        int             j = (i + 1) % n;
        Eigen::Vector2d e = poly[j] - poly[i];
        Vec3d           out2d(e.y(), 0.0, -e.x()); // right-hand normal of a CCW edge in (x, z) points outwards
        for (int k = 0; k < 2; ++k) {
            size_t f = m.faces.size() - 2 * n + 2 * i + k;
            if (face_normal(m, f).dot(out2d) < 0.0)
                std::swap(m.faces[f][1], m.faces[f][2]);
        }
    }
    return m;
}

Mesh make_frustum(double r0, double r1, double z0, double z1, int segments)
{
    return make_revolved({{0.0, z0}, {r0, z0}, {r1, z1}, {0.0, z1}}, segments);
}

std::vector<std::string> sample_names() { return {"box", "wedge55", "ledge", "yfork", "mushroom", "ledge_edge"}; }

Mesh make_sample(const std::string &name)
{
    using V2 = Eigen::Vector2d;
    Mesh m;
    if (name == "box") {
        m = make_box(Vec3d(-15, -15, 0), Vec3d(15, 15, 30));
    } else if (name == "wedge55") {
        // block 10 mm, then one face overhangs 55 deg from the vertical towards +x (z 10..30)
        const double t = std::tan(deg2rad(55.0));
        m              = make_prism_xz({V2(-15, 0), V2(0, 0), V2(0, 10), V2(20.0 * t, 30), V2(-15, 30)}, -10, 10);
    } else if (name == "ledge" || name == "ledge_edge") {
        // column 20 x 20 x 40 with a cantilever of 30 mm towards +x on top (horizontal overhang, 90 deg)
        m = make_prism_xz({V2(-10, 0), V2(10, 0), V2(10, 40), V2(40, 40), V2(40, 46), V2(-10, 46)}, -10, 10);
        if (name == "ledge_edge")
            place_on_bed(m, 165.0, 0.0);
    } else if (name == "yfork") {
        // Y: two faces overhang 60 deg in opposite directions (+x and -x) - one tilt cannot solve both
        const double t = std::tan(deg2rad(60.0));
        m = make_prism_xz({V2(-5, 0), V2(5, 0), V2(5, 15), V2(5 + 15 * t, 30), V2(-5 - 15 * t, 30), V2(-5, 15)}, -10, 10);
    } else if (name == "mushroom") {
        // stem with a cap that overhangs 60 deg all around (axisymmetric)
        const double t = std::tan(deg2rad(60.0));
        m              = make_revolved({V2(0, 0), V2(6, 0), V2(6, 20), V2(6 + 15 * t, 35), V2(0, 35)}, 48);
    }
    return m;
}

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
