// D5XSlicer (DTC) - printer hub (AP2): anteach data (B13, R1-F3, R1-F8, D1-F8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Anteach.hpp"

#include <boost/filesystem.hpp>
#include <boost/nowide/fstream.hpp>

#include <cmath>
#include <ctime>
#include <iomanip>
#include <sstream>

namespace Slic3r {
namespace D5X {
namespace hub {

using nlohmann::json;

Vec3 operator+(const Vec3 &a, const Vec3 &b) { return {a[0] + b[0], a[1] + b[1], a[2] + b[2]}; }
Vec3 operator-(const Vec3 &a, const Vec3 &b) { return {a[0] - b[0], a[1] - b[1], a[2] - b[2]}; }
Vec3 operator*(const Vec3 &a, double s) { return {a[0] * s, a[1] * s, a[2] * s}; }
double norm(const Vec3 &a) { return std::sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]); }

std::string now_iso8601()
{
    std::time_t t = std::time(nullptr);
    std::tm     tm{};
#ifdef _WIN32
    localtime_s(&tm, &t);
#else
    localtime_r(&t, &tm);
#endif
    std::ostringstream ss;
    ss << std::put_time(&tm, "%Y-%m-%dT%H:%M:%S");
    return ss.str();
}

const char *point_kind_name(PointKind k)
{
    switch (k) {
    case PointKind::dock: return "dock";
    case PointKind::purge: return "purge";
    case PointKind::wiper_start: return "wiper_start";
    case PointKind::wiper_end: return "wiper_end";
    case PointKind::calibration: return "calibration";
    case PointKind::station: return "station";
    }
    return "?";
}

static bool kind_from_name(const std::string &s, PointKind &k)
{
    for (PointKind c : {PointKind::dock, PointKind::purge, PointKind::wiper_start, PointKind::wiper_end, PointKind::calibration, PointKind::station})
        if (s == point_kind_name(c)) {
            k = c;
            return true;
        }
    return false;
}

// ------------------------------------------------------------------------------------------------
MachineNominal MachineNominal::builtin()
{
    MachineNominal m;
    m.schema_version = "1.2.0";
    m.machine        = "DTC";
    m.cad_revision   = "v24 Fassung 4";
    m.source         = "built-in copy of I1 (CAD v24 Fassung 4)";
    for (int t = 0; t < dock_count; ++t) {
        constexpr double x[dock_count] = {-147, -105, -63, -21, 21, 63, 105, 147}; // CAD v24: T0..T7 from the left
        m.docks[t].tip    = {x[t], -271.0, 510.0};
        m.docks[t].source = "I1 tools[" + std::to_string(t) + "].dock (machine7)";
    }
    return m;
}

Result<MachineNominal> MachineNominal::from_json(const json &i1)
{
    using R = Result<MachineNominal>;
    try {
        MachineNominal m   = builtin();
        m.schema_version   = i1.value("schema_version", "");
        m.machine          = i1.value("machine", "");
        m.cad_revision     = i1.value("cad_revision", "");
        m.source           = "I1 d5x_machine.json";
        if (i1.contains("build_volume")) {
            const json &bv = i1["build_volume"];
            m.build_radius = bv.value("diameter", 420.0) / 2.0;
            m.build_height = bv.value("height", 500.0);
        }
        if (i1.contains("docks")) {
            const json &d  = i1["docks"];
            m.dock_pitch   = d.value("pitch", m.dock_pitch);
            m.dock_safe_dx = d.value("safe_dx", m.dock_safe_dx);
        }
        if (i1.contains("chamber") && i1["chamber"].contains("temperature_max"))
            m.chamber_temp_max = i1["chamber"]["temperature_max"].get<double>();
        if (!i1.contains("tools") || !i1["tools"].is_array())
            return R::failure(ErrorKind::protocol, "I1 has no tools[]");
        std::array<bool, dock_count> seen{};
        int found = 0;
        for (const auto &t : i1["tools"]) {
            const int idx = t.value("index", -1);
            if (idx < 0 || idx >= dock_count || seen[idx] || (is_nozzle_dock(idx) && !t.contains("dock")))
                return R::failure(ErrorKind::protocol, "Invalid or duplicate dock in I1");
            seen[idx] = true;
            if (!is_nozzle_dock(idx))
                continue;
            const json &d       = t["dock"];
            m.docks[idx].tip    = {d.value("x", 0.0), d.value("y", 0.0), d.value("z_tip", 0.0)};
            m.docks[idx].source = "I1 tools[" + std::to_string(idx) + "].dock" + (d.contains("source") ? " (" + d.value("source", "") + ")" : "");
            ++found;
        }
        if (found != static_cast<int>(nozzle_docks.size()))
            return R::failure(ErrorKind::protocol, "I1 lists " + std::to_string(found) + " of " + std::to_string(dock_count) + " docks");
        return R::success(std::move(m));
    } catch (const std::exception &e) {
        return R::failure(ErrorKind::protocol, std::string("I1 not readable: ") + e.what());
    }
}

Result<MachineNominal> MachineNominal::load(const std::string &path)
{
    try {
        boost::nowide::ifstream f(path);
        if (!f)
            return Result<MachineNominal>::failure(ErrorKind::bad_url, "cannot open " + path);
        json j = json::parse(f);
        return from_json(j);
    } catch (const std::exception &e) {
        return Result<MachineNominal>::failure(ErrorKind::protocol, std::string("cannot read ") + path + ": " + e.what());
    }
}

// ------------------------------------------------------------------------------------------------
AnteachData AnteachData::defaults(const MachineNominal &m)
{
    AnteachData d;
    d.machine           = m.machine;
    d.cad_revision      = m.cad_revision;
    d.i1_schema_version = m.schema_version;
    for (int t : nozzle_docks) {
        AnteachPoint p;
        p.id              = "dock_t" + std::to_string(t);
        p.kind            = PointKind::dock;
        p.tool            = t;
        p.nominal         = m.docks[t].tip;
        p.nominal_assumed = true; // CAD value, not measured (I1 marks the docks as design values)
        p.nominal_source  = m.docks[t].source;
        d.points.push_back(p);
    }
    // Cleaning station of CAD v20 (I1 cleaning_station, 10.12.2026 / anbau19): front left beside the bed, r 246, phi -136,
    // tangential; the nozzle comes from the right (2nd wiper u +26, 1st wiper u +2), then the lip (u -13) and the eject
    // opening (u -31, chute into the drawer below the frame). Wipe height 23 mm. Design values, not measured: every point
    // is anteached on the real printer.
    auto add = [&d](const char *id, PointKind k, Vec3 p, const char *src) {
        AnteachPoint a;
        a.id              = id;
        a.kind            = k;
        a.nominal         = p;
        a.nominal_assumed = true;
        a.nominal_source  = src;
        d.points.push_back(a);
    };
    add("purge", PointKind::purge, {-198.5, -148.6, 30.0}, "CAD v20: above the eject opening");
    add("wiper_start", PointKind::wiper_start, {-158.9, -189.6, 23.0}, "CAD v20: first wiper on the way (wiper 2)");
    add("wiper_end", PointKind::wiper_end, {-175.6, -172.3, 23.0}, "CAD v20: second wiper on the way (wiper 1)");
    add("cal_ref", PointKind::calibration, {0.0, 0.0, 10.0}, "placeholder: reference mark 10 mm above the bed centre (assumed)");
    // AP13: more points of the prime station (eject = "purge")
    add("prime_in", PointKind::station, {-198.5, -148.6, 40.0}, "CAD v20: above the eject position");
    add("bin_check", PointKind::station, {-198.5, -148.6, 35.0}, "CAD v20: for looking into the chute (assumed height)");
    add("brush_start", PointKind::station, {-186.0, -161.5, 23.0}, "CAD v20: lip");
    add("brush_end", PointKind::station, {-196.4, -150.8, 23.0}, "CAD v20: end of the lip stroke, over the opening");
    d.created = d.updated = now_iso8601();
    return d;
}

AnteachPoint *AnteachData::find(const std::string &id)
{
    for (auto &p : points)
        if (p.id == id)
            return &p;
    return nullptr;
}

const AnteachPoint *AnteachData::find(const std::string &id) const
{
    for (const auto &p : points)
        if (p.id == id)
            return &p;
    return nullptr;
}

bool AnteachData::set_nominal(const std::string &id, const Vec3 &v, const std::string &source)
{
    AnteachPoint *p = find(id);
    if (p == nullptr)
        return false;
    p->nominal         = v;
    p->nominal_assumed = false;
    p->nominal_source  = source;
    p->twin            = TwinCheckInfo();
    updated            = now_iso8601();
    return true;
}

bool AnteachData::teach(const std::string &id, const Vec3 &v, int tool, const std::string &when)
{
    AnteachPoint *p = find(id);
    if (p == nullptr || !is_nozzle_dock(tool))
        return false;
    p->taught           = true;
    p->position         = v;
    p->taught_with_tool = tool;
    p->taught_at        = when;
    updated             = when;
    return true;
}

void AnteachData::teach_tool(int tool, const Vec3 &v, const std::string &when)
{
    if (!is_nozzle_dock(tool))
        return;
    tool_offsets[tool].measured  = true;
    tool_offsets[tool].position  = v;
    tool_offsets[tool].taught_at = when;
    updated                      = when;
}

std::optional<Vec3> AnteachData::tool_offset(int tool) const
{
    if (!is_nozzle_dock(tool) || !is_nozzle_dock(reference_tool))
        return std::nullopt;
    if (!tool_offsets[tool].measured || !tool_offsets[reference_tool].measured)
        return std::nullopt;
    return tool_offsets[tool].position - tool_offsets[reference_tool].position;
}

size_t AnteachData::taught_count() const
{
    size_t n = 0;
    for (const auto &p : points)
        n += p.taught ? 1 : 0;
    return n;
}

static json vec(const Vec3 &v)
{
    auto r = [](double x) { return std::round(x * 1000.0) / 1000.0; };
    return json::array({r(v[0]), r(v[1]), r(v[2])});
}

static bool read_vec(const json &j, const char *key, Vec3 &out)
{
    if (!j.contains(key) || !j[key].is_array() || j[key].size() != 3)
        return false;
    for (size_t i = 0; i < 3; ++i) {
        if (!j[key][i].is_number())
            return false;
        out[i] = j[key][i].get<double>();
    }
    return true;
}

json AnteachData::to_json() const
{
    json j;
    j["schema"]  = SCHEMA;
    j["version"] = VERSION;
    j["license"] = "AGPL-3.0";
    j["created"] = created;
    j["updated"] = updated;
    j["machine"] = {{"name", machine}, {"cad_revision", cad_revision}, {"i1_schema_version", i1_schema_version}};
    j["printer"] = printer;
    j["frame"]   = "world (I3: X Y Z = TCP), bed in park pose A = B = 0, heave 0, head 0 deg; mm";
    j["safety"]  = safety;
    j["points"]  = json::array();
    for (const auto &p : points) {
        json q;
        q["id"]   = p.id;
        q["kind"] = point_kind_name(p.kind);
        if (p.tool >= 0)
            q["tool"] = p.tool;
        q["nominal"]         = vec(p.nominal);
        q["nominal_assumed"] = p.nominal_assumed;
        q["nominal_source"]  = p.nominal_source;
        q["taught"]          = p.taught;
        if (p.taught) {
            q["position"]         = vec(p.position);
            q["deviation"]        = vec(p.deviation());
            q["taught_with_tool"] = p.taught_with_tool;
            q["taught_at"]        = p.taught_at;
        }
        if (p.twin.checked) {
            json t;
            t["allowed"] = p.twin.allowed;
            t["twin_ok"] = p.twin.twin_ok;
            t["codes"]   = p.twin.codes;
            if (std::isfinite(p.twin.min_distance))
                t["min_distance"] = std::round(p.twin.min_distance * 100.0) / 100.0;
            t["at"]      = p.twin.at;
            q["twin_check"] = t;
        }
        j["points"].push_back(q);
    }
    j["reference_tool"] = reference_tool;
    j["tool_offsets"]   = json::array();
    for (int t : nozzle_docks) {
        json o;
        o["tool"]     = t;
        o["measured"] = tool_offsets[t].measured;
        if (tool_offsets[t].measured) {
            o["position"]  = vec(tool_offsets[t].position);
            o["taught_at"] = tool_offsets[t].taught_at;
        }
        if (auto off = tool_offset(t))
            o["offset"] = vec(*off);
        j["tool_offsets"].push_back(o);
    }
    json sv = json::object();
    for (const auto &kv : save_variables())
        sv[kv.first] = kv.second;
    j["save_variables"] = sv;
    return j;
}

namespace {
// The ten-dock layout (nozzles in T0-T3 and T6-T9) is recognised by its points for dock T8/T9.
bool is_ten_dock_file(const json &j)
{
    if (j.contains("points") && j["points"].is_array())
        for (const auto &q : j["points"]) {
            const std::string id = q.value("id", "");
            if (id == "dock_t8" || id == "dock_t9")
                return true;
        }
    return false;
}

// Same physical head, new number: T6..T9 become T4..T7. T4 and T5 had no nozzle and drop out (-1).
// Taught dock places belong to the old machine (Klipper drops them too); tool offsets stay with their head.
int from_ten_docks(int t) { return t >= 6 && t <= 9 ? t - 2 : (t == 4 || t == 5) ? -1 : t; }

json upgrade_dock_numbers(json j)
{
    json points = json::array();
    for (auto q : j["points"]) {
        if (q.value("kind", "") == "dock" || q.value("id", "").rfind("dock_t", 0) == 0) {
            const int t = from_ten_docks(q.value("tool", -1));
            if (t < 0)
                continue;
            q["tool"]   = t;
            q["taught"] = false;
            q["id"]   = "dock_t" + std::to_string(t);
        }
        if (q.contains("taught_with_tool"))
            q["taught_with_tool"] = from_ten_docks(q.value("taught_with_tool", -1));
        points.push_back(std::move(q));
    }
    j["points"] = std::move(points);
    if (j.contains("reference_tool"))
        j["reference_tool"] = from_ten_docks(j.value("reference_tool", 0));
    if (j.contains("tool_offsets") && j["tool_offsets"].is_array())
        for (auto &o : j["tool_offsets"])
            o["tool"] = from_ten_docks(o.value("tool", -1));
    return j;
}
} // namespace

Result<AnteachData> AnteachData::from_json(const json &file)
{
    using R = Result<AnteachData>;
    try {
        if (file.value("schema", "") != SCHEMA)
            return R::failure(ErrorKind::protocol, "not a d5x_anteach file");
        const json j      = is_ten_dock_file(file) ? upgrade_dock_numbers(file) : file;
        AnteachData d     = defaults(MachineNominal::builtin());
        d.created         = j.value("created", d.created);
        d.updated         = j.value("updated", d.updated);
        d.printer         = j.value("printer", "");
        if (j.contains("machine") && j["machine"].is_object()) {
            d.machine           = j["machine"].value("name", "");
            d.cad_revision      = j["machine"].value("cad_revision", "");
            d.i1_schema_version = j["machine"].value("i1_schema_version", "");
        }
        if (j.contains("safety"))
            d.safety = j["safety"];
        if (j.contains("points") && j["points"].is_array()) {
            for (const auto &q : j["points"]) {
                const std::string id = q.value("id", "");
                AnteachPoint     *p  = d.find(id);
                if (p == nullptr) {
                    PointKind k;
                    if (!kind_from_name(q.value("kind", ""), k) || k == PointKind::dock)
                        continue;
                    AnteachPoint np;
                    np.id   = id;
                    np.kind = k;
                    d.points.push_back(np);
                    p = &d.points.back();
                }
                if (p->kind == PointKind::dock && q.value("tool", p->tool) != p->tool)
                    continue;
                read_vec(q, "nominal", p->nominal);
                p->nominal_assumed = q.value("nominal_assumed", p->nominal_assumed);
                p->nominal_source  = q.value("nominal_source", p->nominal_source);
                p->taught          = q.value("taught", false) && read_vec(q, "position", p->position);
                p->taught_with_tool = q.value("taught_with_tool", -1);
                if (p->taught_with_tool >= 0 && !is_nozzle_dock(p->taught_with_tool))
                    p->taught = false;
                p->taught_at        = q.value("taught_at", "");
                if (q.contains("twin_check") && q["twin_check"].is_object()) {
                    const json &t   = q["twin_check"];
                    p->twin.checked = true;
                    p->twin.allowed = t.value("allowed", false);
                    p->twin.twin_ok = t.value("twin_ok", false);
                    if (t.contains("codes") && t["codes"].is_array())
                        for (const auto &c : t["codes"])
                            if (c.is_string())
                                p->twin.codes.push_back(c.get<std::string>());
                    if (t.contains("min_distance") && t["min_distance"].is_number())
                        p->twin.min_distance = t["min_distance"].get<double>();
                    p->twin.at = t.value("at", "");
                }
            }
        }
        d.reference_tool = j.value("reference_tool", 0);
        if (!is_nozzle_dock(d.reference_tool))
            d.reference_tool = 0;
        if (j.contains("tool_offsets") && j["tool_offsets"].is_array())
            for (const auto &o : j["tool_offsets"]) {
                const int t = o.value("tool", -1);
                if (!is_nozzle_dock(t))
                    continue;
                d.tool_offsets[t].measured  = o.value("measured", false) && read_vec(o, "position", d.tool_offsets[t].position);
                d.tool_offsets[t].taught_at = o.value("taught_at", "");
            }
        return R::success(std::move(d));
    } catch (const std::exception &e) {
        return R::failure(ErrorKind::protocol, std::string("d5x_anteach.json not readable: ") + e.what());
    }
}

Result<Empty> AnteachData::save(const std::string &path) const
{
    try {
        boost::filesystem::path p(path);
        if (p.has_parent_path())
            boost::filesystem::create_directories(p.parent_path());
        const std::string tmp = path + ".tmp";
        {
            boost::nowide::ofstream f(tmp, std::ios::binary | std::ios::trunc);
            if (!f)
                return Result<Empty>::failure(ErrorKind::bad_url, "cannot write " + tmp);
            f << to_json().dump(2) << "\n";
        }
        boost::filesystem::rename(tmp, path); // replaces an existing file
        return Result<Empty>::success({});
    } catch (const std::exception &e) {
        return Result<Empty>::failure(ErrorKind::protocol, std::string("cannot save ") + path + ": " + e.what());
    }
}

Result<AnteachData> AnteachData::load(const std::string &path)
{
    try {
        boost::nowide::ifstream f(path);
        if (!f)
            return Result<AnteachData>::failure(ErrorKind::bad_url, "cannot open " + path);
        const json j = json::parse(f);
        f.close();
        if (is_ten_dock_file(j)) // keep the old file once, the next save overwrites it
            boost::filesystem::copy_file(path, path + ".t0t9.bak", boost::filesystem::copy_options::skip_existing);
        return from_json(j);
    } catch (const std::exception &e) {
        return Result<AnteachData>::failure(ErrorKind::protocol, std::string("cannot read ") + path + ": " + e.what());
    }
}

std::vector<std::pair<std::string, double>> AnteachData::save_variables() const
{
    std::vector<std::pair<std::string, double>> out;
    auto r   = [](double x) { return std::round(x * 1000.0) / 1000.0; };
    auto add = [&](const std::string &prefix, const Vec3 &v, bool with_z = true) {
        out.emplace_back(prefix + "_x", r(v[0]));
        out.emplace_back(prefix + "_y", r(v[1]));
        if (with_z)
            out.emplace_back(prefix + "_z", r(v[2]));
    };
    for (const auto &p : points) {
        if (!p.taught)
            continue;
        switch (p.kind) {
        case PointKind::dock: add("d5x_dock_t" + std::to_string(p.tool), p.position); break; // read by AP9 _TOOLCHANGE
        case PointKind::purge: add("d5x_prime", p.position); break;                         // read by AP9 _PRIME_STATION
        case PointKind::wiper_start: add("d5x_wipe_start", p.position); break;              // new (Schnittstellenwunsch AP9)
        case PointKind::wiper_end: add("d5x_wipe_end", p.position); break;                  // new (Schnittstellenwunsch AP9)
        case PointKind::calibration: add("d5x_cal_ref", p.position); break;                 // informational
        case PointKind::station: add("d5x_" + p.id, p.position); break;                     // read by DX_PRIME_STATION (AP13)
        }
    }
    for (int t : nozzle_docks)
        if (auto off = tool_offset(t))
            add("d5x_tool_offset_t" + std::to_string(t), *off); // new (Schnittstellenwunsch AP9)
    return out;
}

std::string AnteachData::save_variables_script() const
{
    std::ostringstream ss;
    ss.setf(std::ios::fixed);
    ss << std::setprecision(3);
    for (const auto &kv : save_variables())
        ss << "SAVE_VARIABLE VARIABLE=" << kv.first << " VALUE=" << kv.second << "\n";
    return ss.str();
}

} // namespace hub
} // namespace D5X
} // namespace Slic3r
