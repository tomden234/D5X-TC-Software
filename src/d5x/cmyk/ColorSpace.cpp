// D5XSlicer (D5X-TC) - AP12 colour spaces and CIEDE2000.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "ColorSpace.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>

namespace Slic3r { namespace D5X { namespace Cmyk {

namespace {

constexpr double PI = 3.14159265358979323846;

// D65 reference white of the sRGB matrix below (Y normalised to 1).
constexpr double XN = 0.95047;
constexpr double YN = 1.00000;
constexpr double ZN = 1.08883;

int hex_digit(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    if (c >= 'a' && c <= 'f') return 10 + c - 'a';
    return -1;
}

double lab_f(double t)
{
    constexpr double d = 6. / 29.;
    return t > d * d * d ? std::cbrt(t) : t / (3. * d * d) + 4. / 29.;
}

double lab_f_inv(double t)
{
    constexpr double d = 6. / 29.;
    return t > d ? t * t * t : 3. * d * d * (t - 4. / 29.);
}

double deg(double rad) { return rad * 180. / PI; }
double rad(double degree) { return degree * PI / 180.; }

// Linear sRGB -> XYZ (IEC 61966-2-1, D65). The inverse is computed from it, so that
// lab_to_linear(linear_to_lab(c)) == c to rounding precision.
constexpr double M[3][3] = {{0.4124564, 0.3575761, 0.1804375},
                            {0.2126729, 0.7151522, 0.0721750},
                            {0.0193339, 0.1191920, 0.9503041}};

struct Mat3
{
    double m[3][3];
};

Mat3 invert(const double a[3][3])
{
    const double det = a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1]) -
                       a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0]) +
                       a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]);
    Mat3 r;
    r.m[0][0] = (a[1][1] * a[2][2] - a[1][2] * a[2][1]) / det;
    r.m[0][1] = (a[0][2] * a[2][1] - a[0][1] * a[2][2]) / det;
    r.m[0][2] = (a[0][1] * a[1][2] - a[0][2] * a[1][1]) / det;
    r.m[1][0] = (a[1][2] * a[2][0] - a[1][0] * a[2][2]) / det;
    r.m[1][1] = (a[0][0] * a[2][2] - a[0][2] * a[2][0]) / det;
    r.m[1][2] = (a[0][2] * a[1][0] - a[0][0] * a[1][2]) / det;
    r.m[2][0] = (a[1][0] * a[2][1] - a[1][1] * a[2][0]) / det;
    r.m[2][1] = (a[0][1] * a[2][0] - a[0][0] * a[2][1]) / det;
    r.m[2][2] = (a[0][0] * a[1][1] - a[0][1] * a[1][0]) / det;
    return r;
}

const Mat3 &inverse_m()
{
    static const Mat3 inv = invert(M);
    return inv;
}

} // namespace

bool parse_hex(const std::string &hex, Rgb &srgb_out)
{
    std::string s = hex;
    if (!s.empty() && s[0] == '#')
        s = s.substr(1);
    // Orca writes some colours with an alpha byte ("#RRGGBBAA"); the alpha is ignored here.
    if (s.size() != 6 && s.size() != 8)
        return false;
    int v[6];
    for (int i = 0; i < 6; ++i) {
        v[i] = hex_digit(s[size_t(i)]);
        if (v[i] < 0)
            return false;
    }
    srgb_out.r = (v[0] * 16 + v[1]) / 255.;
    srgb_out.g = (v[2] * 16 + v[3]) / 255.;
    srgb_out.b = (v[4] * 16 + v[5]) / 255.;
    return true;
}

std::string to_hex(const Rgb &srgb)
{
    auto byte = [](double v) { return static_cast<int>(std::lround(std::clamp(v, 0., 1.) * 255.)); };
    char buf[8];
    std::snprintf(buf, sizeof(buf), "#%02X%02X%02X", byte(srgb.r), byte(srgb.g), byte(srgb.b));
    return std::string(buf);
}

double srgb_to_linear(double v)
{
    return v <= 0.04045 ? v / 12.92 : std::pow((v + 0.055) / 1.055, 2.4);
}

double linear_to_srgb(double v)
{
    if (v <= 0.)
        return v * 12.92;
    return v <= 0.0031308 ? v * 12.92 : 1.055 * std::pow(v, 1. / 2.4) - 0.055;
}

Rgb srgb_to_linear(const Rgb &c) { return {srgb_to_linear(c.r), srgb_to_linear(c.g), srgb_to_linear(c.b)}; }
Rgb linear_to_srgb(const Rgb &c) { return {linear_to_srgb(c.r), linear_to_srgb(c.g), linear_to_srgb(c.b)}; }

Lab linear_to_lab(const Rgb &c)
{
    const double X = M[0][0] * c.r + M[0][1] * c.g + M[0][2] * c.b;
    const double Y = M[1][0] * c.r + M[1][1] * c.g + M[1][2] * c.b;
    const double Z = M[2][0] * c.r + M[2][1] * c.g + M[2][2] * c.b;
    const double fx = lab_f(X / XN), fy = lab_f(Y / YN), fz = lab_f(Z / ZN);
    return {116. * fy - 16., 500. * (fx - fy), 200. * (fy - fz)};
}

Rgb lab_to_linear(const Lab &lab)
{
    const double fy = (lab.L + 16.) / 116.;
    const double fx = fy + lab.a / 500.;
    const double fz = fy - lab.b / 200.;
    const double X = XN * lab_f_inv(fx), Y = YN * lab_f_inv(fy), Z = ZN * lab_f_inv(fz);
    const Mat3 &I = inverse_m();
    return {I.m[0][0] * X + I.m[0][1] * Y + I.m[0][2] * Z,
            I.m[1][0] * X + I.m[1][1] * Y + I.m[1][2] * Z,
            I.m[2][0] * X + I.m[2][1] * Y + I.m[2][2] * Z};
}

Lab srgb_to_lab(const Rgb &srgb) { return linear_to_lab(srgb_to_linear(srgb)); }
Rgb lab_to_srgb(const Lab &lab) { return linear_to_srgb(lab_to_linear(lab)); }

bool in_unit_cube(const Rgb &c, double eps)
{
    auto ok = [eps](double v) { return v >= -eps && v <= 1. + eps; };
    return ok(c.r) && ok(c.g) && ok(c.b);
}

Rgb clamp01(const Rgb &c) { return {std::clamp(c.r, 0., 1.), std::clamp(c.g, 0., 1.), std::clamp(c.b, 0., 1.)}; }

double delta_e76(const Lab &x, const Lab &y)
{
    const double dL = x.L - y.L, da = x.a - y.a, db = x.b - y.b;
    return std::sqrt(dL * dL + da * da + db * db);
}

double delta_e2000(const Lab &x, const Lab &y)
{
    // Sharma, Wu, Dalal: "The CIEDE2000 color-difference formula: implementation notes,
    // supplementary test data, and mathematical observations", Color Res. Appl. 30 (2005).
    const double C1 = std::hypot(x.a, x.b), C2 = std::hypot(y.a, y.b);
    const double Cbar = 0.5 * (C1 + C2);
    const double Cbar7 = std::pow(Cbar, 7.);
    const double G = 0.5 * (1. - std::sqrt(Cbar7 / (Cbar7 + std::pow(25., 7.))));
    const double a1p = (1. + G) * x.a, a2p = (1. + G) * y.a;
    const double C1p = std::hypot(a1p, x.b), C2p = std::hypot(a2p, y.b);
    auto hue = [](double b, double ap) {
        if (b == 0. && ap == 0.)
            return 0.;
        double h = deg(std::atan2(b, ap));
        return h < 0. ? h + 360. : h;
    };
    const double h1p = hue(x.b, a1p), h2p = hue(y.b, a2p);

    const double dLp = y.L - x.L;
    const double dCp = C2p - C1p;
    double dhp = 0.;
    if (C1p * C2p != 0.) {
        dhp = h2p - h1p;
        if (dhp > 180.)
            dhp -= 360.;
        else if (dhp < -180.)
            dhp += 360.;
    }
    const double dHp = 2. * std::sqrt(C1p * C2p) * std::sin(rad(dhp) / 2.);

    const double Lbarp = 0.5 * (x.L + y.L);
    const double Cbarp = 0.5 * (C1p + C2p);
    double hbarp = h1p + h2p;
    if (C1p * C2p != 0.) {
        if (std::abs(h1p - h2p) <= 180.)
            hbarp = 0.5 * (h1p + h2p);
        else if (h1p + h2p < 360.)
            hbarp = 0.5 * (h1p + h2p + 360.);
        else
            hbarp = 0.5 * (h1p + h2p - 360.);
    }
    const double T = 1. - 0.17 * std::cos(rad(hbarp - 30.)) + 0.24 * std::cos(rad(2. * hbarp)) +
                     0.32 * std::cos(rad(3. * hbarp + 6.)) - 0.20 * std::cos(rad(4. * hbarp - 63.));
    const double dTheta = 30. * std::exp(-((hbarp - 275.) / 25.) * ((hbarp - 275.) / 25.));
    const double Cbarp7 = std::pow(Cbarp, 7.);
    const double RC = 2. * std::sqrt(Cbarp7 / (Cbarp7 + std::pow(25., 7.)));
    const double L50 = (Lbarp - 50.) * (Lbarp - 50.);
    const double SL = 1. + 0.015 * L50 / std::sqrt(20. + L50);
    const double SC = 1. + 0.045 * Cbarp;
    const double SH = 1. + 0.015 * Cbarp * T;
    const double RT = -std::sin(rad(2. * dTheta)) * RC;

    const double tL = dLp / SL, tC = dCp / SC, tH = dHp / SH;
    return std::sqrt(tL * tL + tC * tC + tH * tH + RT * tC * tH);
}

}}} // namespace Slic3r::D5X::Cmyk
