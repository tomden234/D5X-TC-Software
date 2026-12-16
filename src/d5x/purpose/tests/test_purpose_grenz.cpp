// D5XSlicer (DTC) - Aufgabe 4 JETZT2: Grenzfaelle, Zufallstest (10 000 Belegungen) und Golden-File fuer
// Purpose/ToolEvents. Aufruf: d5x_purpose_grenz <ordner mit golden/>   License: AGPL-3.0, see LICENSE.txt.
#include "d5x/purpose/Purpose.hpp"
#include "d5x/purpose/ToolEvents.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <limits>
#include <random>
#include <set>
#include <sstream>
#include <string>

using namespace Slic3r::D5X::Purpose;

static int g_fail = 0, g_ok = 0;
#define CHECK(c)                                                                                                                                     \
    do {                                                                                                                                             \
        if (c)                                                                                                                                       \
            ++g_ok;                                                                                                                                  \
        else {                                                                                                                                       \
            ++g_fail;                                                                                                                                \
            std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c);                                                                                \
        }                                                                                                                                            \
    } while (0)

static std::string g_dir = "tests";

static std::string read_file(const std::string &p)
{
    std::ifstream in(p, std::ios::binary);
    std::stringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

static int count(const std::vector<ToolEvent> &ev, EventKind k)
{
    return int(std::count_if(ev.begin(), ev.end(), [&](const ToolEvent &e) { return e.kind == k; }));
}

// ------------------------------------------------------------------ Grenzfaelle Duesenwahl
static void grenz_keine_duese()
{
    std::vector<Head> h = default_heads();
    for (auto &x : h) x.fitted = false;
    auto a = propose(h, {{Kind::OuterWall, 0.5, "PLA", "", 1.0}});
    CHECK(a.size() == 1 && a[0].tool == -1 && !a[0].warning.empty());
    CHECK(to_options(a).empty());
}

static void grenz_doppelt_bestueckt()
{   // zwei gleiche 0,5er: immer derselbe (der erste), egal wie oft
    std::vector<Head> h = {{3, 0.5, "PLA", "#FF0000", true}, {5, 0.5, "PLA", "#FF0000", true}};
    for (int i = 0; i < 5; ++i) {
        auto t = nearest_head(h, 0.5, "PLA", "#ff0000");
        CHECK(t && *t == 3);
    }
}

static void grenz_nur_ein_kopf()
{
    std::vector<Head> h = {{0, 0.4, "PETG", "#000000", true}};
    auto a = propose(h, {{Kind::OuterWall, 0.5, "PETG", "", 1.0}, {Kind::SmallDetail, 0.25, "PETG", "", 0.9}, {Kind::Infill, 1.0, "", "", 1.0}});
    CHECK(a.size() == 3);
    for (auto &x : a) CHECK(x.tool == 0 && !x.exact && !x.warning.empty());
}

static void grenz_acht_gleiche()
{
    std::vector<Head> h;
    for (int t = 0; t < 8; ++t) h.push_back({t, 0.5, "PLA", "#FFFFFF", true});
    auto a = propose(h, {{Kind::OuterWall, 0.5, "PLA", "", 1.0}, {Kind::Infill, 1.0, "PLA", "", 1.0}, {Kind::SmallDetail, 0.25, "PLA", "", 1.0}});
    CHECK(a[0].tool == 0 && a[0].exact);
    CHECK(a[1].tool == 0 && !a[1].exact); // 1,0 fehlt: naechstpassend 0,5, Warnung
    CHECK(a[2].tool == 0 && !a[2].exact);
}

static void grenz_ohne_zwecke()
{
    auto a = propose(default_heads(), {});
    CHECK(a.empty() && to_options(a).empty());
    CHECK(layer_order({}, 0, -1, -1).empty());
    CHECK(changes_in({}, 0) == 0);
}

static void grenz_13s()
{
    CHECK(!change_in_layer(13.0, false)); // genau 13 s: kein Gewinn -> kein Wechsel (">" laut A4)
    CHECK(change_in_layer(13.0001, false));
    CHECK(change_in_layer(0.0, true));    // Farbzwang schlaegt Zeitgewinn
    CHECK(!change_in_layer(-5.0, false));
}

static void grenz_konfidenz_nan()
{   // Schwaeche: NaN aus der Detailerkennung darf keinen Vorschlag ausloesen
    const double nan = std::numeric_limits<double>::quiet_NaN();
    auto a = propose(default_heads(), {{Kind::SmallDetail, 0.25, "PLA", "", nan}});
    CHECK(a.size() == 1 && a[0].state == State::Neutral && a[0].tool == -1);
}

static void grenz_klick_andere_duese()
{   // Schwaeche: Klick auf einen Kopf mit anderer Duese muss die A6-Warnung behalten
    auto h = default_heads();
    auto a = propose(h, {{Kind::OuterWall, 0.5, "PLA", "", 1.0}});
    CHECK(apply_click(a, Kind::OuterWall, h, 0)); // T0 hat 0,25
    CHECK(a[0].state == State::Changed && !a[0].exact && !a[0].warning.empty());
}

#ifndef VORHER // alter Stand kennt default_heads_10() nicht
static void grenz_zehn_koepfe()
{
    auto h = default_heads_10();
    CHECK(h.size() == 10);
    CHECK(!h[4].fitted && !h[5].fitted && h[5].material == "PEN");
    CHECK(h[0].nozzle == 0.25 && h[8].nozzle == 0.5 && h[9].nozzle == 1.0);
    for (int t = 0; t < 10; ++t) {
        Assignment item;
        item.kind = Kind::Infill;
        item.state = State::Confirmed;
        item.tool = t;
        auto options = to_options({item});
        if (t == 4 || t == 5)
            CHECK(options.empty());
        else
            CHECK(options.size() == 1 && options.front().second == std::to_string(t < 4 ? t + 1 : t - 1));
    }
    auto a = propose(h, {{Kind::Infill, 1.0, "PLA", "", 1.0}, {Kind::SmallDetail, 0.25, "PLA", "", 1.0}});
    CHECK(a[0].tool == 9 && a[1].tool == 0);
}
#endif

// ------------------------------------------------------------------ Grenzfaelle Ereignisse
static void grenz_null_schichten()
{
    const std::string g = "PRINT_START TOOL=0\nT1\nPRINT_END\n";
    auto ev = parse_events(g);
    CHECK(count(ev, EventKind::ToolChange) == 1);
    for (auto &e : ev) CHECK(e.layer == 0);
    auto s = summarize(ev, print_time_s(g));
    CHECK(s.print_s == 0.0 && s.tool_time_share() == 0.0); // keine Zeitangabe: Anteil 0, keine Division durch 0
}

static void grenz_viele_wechsel()
{
    std::string g = "; estimated printing time (normal mode) = 100h\nPRINT_START TOOL=0\n";
    const int n = 100000;
    for (int i = 0; i < n; ++i) g += (i % 2 ? "T0\n" : "T1\n");
    auto ev = parse_events(g);
    CHECK(count(ev, EventKind::ToolChange) == n);
    CHECK(count(ev, EventKind::NozzleXY) == 1 + n / 10); // Start + alle 10 Wechsel (F2)
    auto s = summarize(ev, print_time_s(g));
    CHECK(std::abs(s.seconds[0] - 13.0 * n) < 1e-6);
}

static void grenz_t8_t9()
{   // Schwaeche: 10 Docks, T8/T9 muessen als Wechsel zaehlen
    auto ev = parse_events("PRINT_START TOOL=0\nT8\nT9\nT10\n");
    CHECK(count(ev, EventKind::ToolChange) == 2);
}

static void grenz_t_vor_start()
{   // Schwaeche: "T1" vor PRINT_START ist kein Wechsel (der Kopf nimmt T1 im Start-Ablauf)
    auto ev = parse_events("T1\nPRINT_START TOOL=1\nT1\n");
    CHECK(count(ev, EventKind::ToolChange) == 0);
}

static void grenz_parameter_wortgrenze()
{   // Schwaeche: HEAT=1 darf nicht als T=1 gelesen werden
    auto ev = parse_events("PRINT_START TOOL=0\nD5X_TOOL HEAT=1 T=3\n");
    CHECK(count(ev, EventKind::ToolChange) == 1 && !ev.empty() && ev.back().to == 3);
}

static void grenz_prime_tower()
{   // Schwaeche: ";TYPE:Prime tower" wurde nie erkannt (Kommentarzeile vor der Pruefung verworfen)
    auto ev = parse_events("PRINT_START TOOL=0\n;LAYER_CHANGE\nT1\n;TYPE:Prime tower\nG1 X1\n;LAYER_CHANGE\n;TYPE:Prime tower\nG1 X2\n");
    CHECK(count(ev, EventKind::WipePurge) == 1); // nur nach dem Wechsel, nicht die duenne Turmschicht danach
}

// ------------------------------------------------------------------ Zufallstest
static void zufall_10000()
{
    std::mt19937 rng(20261210);
    const double nozzles[] = {0.25, 0.4, 0.5, 0.6, 0.8, 1.0};
    const char  *mats[]    = {"PLA", "PETG", "ABS", "PLA-CF", ""};
    const char  *cols[]    = {"#FFFFFF", "#000000", "#FF0000", ""};
    int bad = 0;
    for (int it = 0; it < 10000; ++it) {
        std::uniform_int_distribution<int> nh(1, 10), nn(0, 6), pick6(0, 5), pick5(0, 4), pick4(0, 3), coin(0, 4);
        std::uniform_real_distribution<double> conf(0.0, 1.0);
        std::vector<Head> heads;
        const int H = nh(rng);
        for (int t = 0; t < H; ++t)
            heads.push_back({t, nozzles[pick6(rng)], mats[pick5(rng) % 4], cols[pick4(rng) % 3], coin(rng) != 0});
        std::vector<Need> needs;
        const int N = nn(rng);
        for (int i = 0; i < N; ++i)
            needs.push_back({Kind(i % int(Kind::Count)), nozzles[pick6(rng)], mats[pick5(rng)], cols[pick4(rng)], conf(rng)});
        auto a = propose(heads, needs), b = propose(heads, needs);
        bool ok = a.size() == needs.size() && a.size() == b.size();
        for (std::size_t i = 0; ok && i < a.size(); ++i) {
            ok = a[i].tool == b[i].tool && a[i].state == b[i].state && a[i].warning == b[i].warning; // deterministisch
            if (needs[i].confidence < kShowFrom) ok = ok && a[i].tool == -1 && a[i].state == State::Neutral;
            if (a[i].tool >= 0) {
                auto it2 = std::find_if(heads.begin(), heads.end(), [&](const Head &h) { return h.tool == a[i].tool; });
                ok = ok && it2 != heads.end() && it2->fitted && it2->tool != 4 && it2->tool != 5;
            }
        }
        for (auto &o : to_options(a)) {
            const int id = std::atoi(o.second.c_str());
            ok = ok && id >= 1 && id <= 8 && (id <= 4 ? id : id + 2) <= H;
        }
        // Schichtreihenfolge: Permutation der eindeutigen Koepfe, beginnt mit dem Kopf auf dem Kopf
        std::vector<int> tools;
        for (int i = 0, m = nn(rng) + 1; i < m; ++i) tools.push_back(nh(rng) - 1);
        const int on = nh(rng) - 1, sup = coin(rng) ? tools[0] : -1, itf = coin(rng) ? tools.back() : -1;
        auto lo = layer_order(tools, on, sup, itf);
        std::set<int> u(tools.begin(), tools.end()), v(lo.begin(), lo.end());
        ok = ok && u == v && lo.size() == u.size();
        if (u.count(on)) ok = ok && lo.front() == on;
        // Wechselzeit-Summe: G-Code aus den Schichten erzeugen, Ereignisse zaehlen
        std::string g = "PRINT_START TOOL=" + std::to_string(on) + "\n";
        std::vector<std::vector<int>> layers;
        for (int l = 0, L = nn(rng); l < L; ++l) {
            layers.push_back(lo);
            g += ";LAYER_CHANGE\n";
            for (int t : lo) g += "T" + std::to_string(t) + "\n";
        }
        auto ev = parse_events(g);
        const int ch = changes_in(layers, on);
        auto s = summarize(ev, 0.0);
        ok = ok && count(ev, EventKind::ToolChange) == ch && std::abs(s.seconds[0] - 13.0 * ch) < 1e-6;
        if (!ok && ++bad <= 3) std::printf("zufall: Abweichung bei Lauf %d\n", it);
    }
    CHECK(bad == 0);
}

// ------------------------------------------------------------------ Golden-File
static void golden()
{
    const std::string g = read_file(g_dir + "/golden/beispiel_2farben.gcode");
    const std::string want = read_file(g_dir + "/golden/beispiel_2farben.events.json");
    CHECK(!g.empty() && !want.empty());
    auto ev = parse_events(g);
    const std::string got = to_json(ev, summarize(ev, print_time_s(g)));
    std::string w = want;
    while (!w.empty() && (w.back() == '\n' || w.back() == '\r')) w.pop_back();
    if (got != w) {
        std::ofstream(g_dir + "/golden/beispiel_2farben.events.ist.json", std::ios::binary) << got;
        std::printf("golden: Abweichung, Ist in golden/beispiel_2farben.events.ist.json\n");
    }
    CHECK(got == w);
    // jede Ereignisart wird im Beispiel getroffen
    for (int k = 0; k < int(EventKind::Count); ++k) CHECK(count(ev, EventKind(k)) > 0);
}

int main(int argc, char **argv)
{
    if (argc > 1) g_dir = argv[1];
    grenz_keine_duese();
    grenz_doppelt_bestueckt();
    grenz_nur_ein_kopf();
    grenz_acht_gleiche();
    grenz_ohne_zwecke();
    grenz_13s();
    grenz_konfidenz_nan();
    grenz_klick_andere_duese();
#ifndef VORHER
    grenz_zehn_koepfe();
#endif
    grenz_null_schichten();
    grenz_viele_wechsel();
    grenz_t8_t9();
    grenz_t_vor_start();
    grenz_parameter_wortgrenze();
    grenz_prime_tower();
    zufall_10000();
    golden();
    std::printf("d5x_purpose_grenz: %d ok, %d failed\n", g_ok, g_fail);
    return g_fail ? 1 : 0;
}
