// D5X: colour space conversions and CIEDE2000 (AP4). License: AGPL-3.0.
#include "ColorSpace.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>

namespace Slic3r { namespace D5X { namespace Color {

namespace {

constexpr double kPi = 3.14159265358979323846;

// D65 reference white (2 degree observer), Y normalised to 1.
constexpr double kXn = 0.95047;
constexpr double kYn = 1.00000;
constexpr double kZn = 1.08883;

int hex_digit(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    c = char(std::tolower(static_cast<unsigned char>(c)));
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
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

double deg2rad(double d) { return d * kPi / 180.; }
double rad2deg(double r) { return r * 180. / kPi; }

} // namespace

bool parse_hex(const std::string &text, Rgb8 &out)
{
    std::string s = text;
    // Trim spaces.
    while (!s.empty() && std::isspace(static_cast<unsigned char>(s.front()))) s.erase(s.begin());
    while (!s.empty() && std::isspace(static_cast<unsigned char>(s.back()))) s.pop_back();
    if (!s.empty() && s.front() == '#') s.erase(s.begin());
    if (s.size() == 3) {
        int v[3];
        for (int i = 0; i < 3; ++i)
            if ((v[i] = hex_digit(s[i])) < 0) return false;
        out = Rgb8(std::uint8_t(v[0] * 17), std::uint8_t(v[1] * 17), std::uint8_t(v[2] * 17));
        return true;
    }
    if (s.size() != 6 && s.size() != 8) return false;
    int v[8];
    for (size_t i = 0; i < s.size(); ++i)
        if ((v[i] = hex_digit(s[i])) < 0) return false;
    out = Rgb8(std::uint8_t(v[0] * 16 + v[1]), std::uint8_t(v[2] * 16 + v[3]), std::uint8_t(v[4] * 16 + v[5]));
    return true;
}

std::string to_hex(const Rgb8 &c)
{
    char buf[8];
    std::snprintf(buf, sizeof(buf), "#%02X%02X%02X", unsigned(c.r), unsigned(c.g), unsigned(c.b));
    return std::string(buf);
}

double srgb_to_linear(double c)
{
    return c <= 0.04045 ? c / 12.92 : std::pow((c + 0.055) / 1.055, 2.4);
}

double linear_to_srgb(double c)
{
    return c <= 0.0031308 ? 12.92 * c : 1.055 * std::pow(c, 1. / 2.4) - 0.055;
}

LinearRgb to_linear(const Rgb8 &c)
{
    return { srgb_to_linear(c.r / 255.), srgb_to_linear(c.g / 255.), srgb_to_linear(c.b / 255.) };
}

Rgb8 from_linear(const LinearRgb &c)
{
    auto conv = [](double v) {
        v = std::clamp(v, 0., 1.);
        return std::uint8_t(std::lround(std::clamp(linear_to_srgb(v), 0., 1.) * 255.));
    };
    return Rgb8(conv(c[0]), conv(c[1]), conv(c[2]));
}

Lab linear_to_lab(const LinearRgb &c)
{
    const double X = 0.4124564 * c[0] + 0.3575761 * c[1] + 0.1804375 * c[2];
    const double Y = 0.2126729 * c[0] + 0.7151522 * c[1] + 0.0721750 * c[2];
    const double Z = 0.0193339 * c[0] + 0.1191920 * c[1] + 0.9503041 * c[2];
    const double fx = lab_f(X / kXn), fy = lab_f(Y / kYn), fz = lab_f(Z / kZn);
    return Lab{ 116. * fy - 16., 500. * (fx - fy), 200. * (fy - fz) };
}

Lab to_lab(const Rgb8 &c) { return linear_to_lab(to_linear(c)); }

Rgb8 lab_to_rgb(const Lab &lab)
{
    const double fy = (lab.L + 16.) / 116.;
    const double fx = fy + lab.a / 500.;
    const double fz = fy - lab.b / 200.;
    const double X = kXn * lab_f_inv(fx), Y = kYn * lab_f_inv(fy), Z = kZn * lab_f_inv(fz);
    const LinearRgb rgb{  3.2404542 * X - 1.5371385 * Y - 0.4985314 * Z,
                         -0.9692660 * X + 1.8760108 * Y + 0.0415560 * Z,
                          0.0556434 * X - 0.2040259 * Y + 1.0572252 * Z };
    return from_linear(rgb);
}

double delta_e76(const Lab &x, const Lab &y)
{
    const double dL = x.L - y.L, da = x.a - y.a, db = x.b - y.b;
    return std::sqrt(dL * dL + da * da + db * db);
}

double ciede2000(const Lab &x, const Lab &y, double kL, double kC, double kH)
{
    constexpr double pow25_7 = 6103515625.; // 25^7
    const double C1 = std::hypot(x.a, x.b), C2 = std::hypot(y.a, y.b);
    const double Cbar  = 0.5 * (C1 + C2);
    const double Cbar7 = std::pow(Cbar, 7.);
    const double G     = 0.5 * (1. - std::sqrt(Cbar7 / (Cbar7 + pow25_7)));
    const double a1p = (1. + G) * x.a, a2p = (1. + G) * y.a;
    const double C1p = std::hypot(a1p, x.b), C2p = std::hypot(a2p, y.b);

    auto hue = [](double b, double ap) {
        if (b == 0. && ap == 0.) return 0.;
        double h = rad2deg(std::atan2(b, ap));
        return h < 0. ? h + 360. : h;
    };
    const double h1p = hue(x.b, a1p), h2p = hue(y.b, a2p);

    const double dLp = y.L - x.L;
    const double dCp = C2p - C1p;
    double dhp = 0.;
    const double CpProd = C1p * C2p;
    if (CpProd != 0.) {
        dhp = h2p - h1p;
        if (dhp > 180.) dhp -= 360.;
        else if (dhp < -180.) dhp += 360.;
    }
    const double dHp = 2. * std::sqrt(CpProd) * std::sin(deg2rad(dhp) / 2.);

    const double Lbarp = 0.5 * (x.L + y.L);
    const double Cbarp = 0.5 * (C1p + C2p);
    double hbarp;
    if (CpProd == 0.)
        hbarp = h1p + h2p;
    else if (std::abs(h1p - h2p) <= 180.)
        hbarp = 0.5 * (h1p + h2p);
    else if (h1p + h2p < 360.)
        hbarp = 0.5 * (h1p + h2p + 360.);
    else
        hbarp = 0.5 * (h1p + h2p - 360.);

    const double T = 1. - 0.17 * std::cos(deg2rad(hbarp - 30.)) + 0.24 * std::cos(deg2rad(2. * hbarp))
                   + 0.32 * std::cos(deg2rad(3. * hbarp + 6.)) - 0.20 * std::cos(deg2rad(4. * hbarp - 63.));
    const double dTheta = 30. * std::exp(-((hbarp - 275.) / 25.) * ((hbarp - 275.) / 25.));
    const double Cbarp7 = std::pow(Cbarp, 7.);
    const double RC = 2. * std::sqrt(Cbarp7 / (Cbarp7 + pow25_7));
    const double Lm50 = (Lbarp - 50.) * (Lbarp - 50.);
    const double SL = 1. + 0.015 * Lm50 / std::sqrt(20. + Lm50);
    const double SC = 1. + 0.045 * Cbarp;
    const double SH = 1. + 0.015 * Cbarp * T;
    const double RT = -std::sin(deg2rad(2. * dTheta)) * RC;

    const double tL = dLp / (kL * SL), tC = dCp / (kC * SC), tH = dHp / (kH * SH);
    return std::sqrt(std::max(0., tL * tL + tC * tC + tH * tH + RT * tC * tH));
}

double ciede2000(const Rgb8 &x, const Rgb8 &y) { return ciede2000(to_lab(x), to_lab(y)); }

}}} // namespace Slic3r::D5X::Color
