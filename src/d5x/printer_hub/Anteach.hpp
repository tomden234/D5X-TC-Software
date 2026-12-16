// D5XSlicer (DTC) - printer hub (AP2): anteach data (B13, R1-F3, R1-F8, D1-F8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Points taught with the anteach assistant: the eight INDX dock positions (T0..T3, T6..T9), the purge
// (waste) position of the prime station, start and end of the silicone wiper, a reference point for
// the tool offsets, plus the measured position of every tool at that reference point.
// All coordinates are world coordinates (I3: X Y Z = TCP) with the bed in its park pose
// (A = B = 0, heave 0) and the head at 0 deg - then world and bed coordinates are the same.
// Stored as d5x_anteach.json and sent to Klipper as SAVE_VARIABLE (variable names read by the
// AP9 macros: d5x_dock_t<N>_x/_y/_z, d5x_prime_x/_y/_z; new: wiper and tool offsets, see ERGEBNIS AP2).
#pragma once

#include "HubCore.hpp"

#include <nlohmann/json.hpp>

#include <array>
#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace hub {

using Vec3 = std::array<double, 3>;

Vec3   operator+(const Vec3 &a, const Vec3 &b);
Vec3   operator-(const Vec3 &a, const Vec3 &b);
Vec3   operator*(const Vec3 &a, double s);
double norm(const Vec3 &a);

// Nominal machine data from interface I1 (d5x_machine.json), only what the anteach needs.
struct MachineNominal
{
    std::string schema_version, machine, cad_revision, source;
    double      build_radius{210.0};
    double      build_height{500.0};
    struct Dock
    {
        Vec3        tip{0, 0, 0}; // nozzle tip with the tool in the dock (I1 tools[i].dock: x, y, z_tip)
        std::string source;
    };
    std::array<Dock, dock_count> docks{};
    double              dock_pitch{42.0};
    double              dock_safe_dx{125.0}; // approach distance in +Y (I1 docks.safe_dx, CAD v15)
    double              chamber_temp_max{55.0};

    // Values of I1 1.0.0/1.1.0 (CAD v12 Stand 0112) for when the file cannot be read.
    static MachineNominal builtin();
    static Result<MachineNominal> from_json(const nlohmann::json &i1);
    static Result<MachineNominal> load(const std::string &path);
};

enum class PointKind { dock, purge, wiper_start, wiper_end, calibration, station };
const char *point_kind_name(PointKind k);

struct TwinCheckInfo
{
    bool                     checked{false};
    bool                     allowed{false}; // accepted by the D5X rules (see SafeMotion.hpp)
    bool                     twin_ok{false}; // the twin itself said ok
    std::vector<std::string> codes;
    double                   min_distance{std::nan("")};
    std::string              at;             // ISO time
};

struct AnteachPoint
{
    std::string id; // dock_t0..dock_t3, dock_t6..dock_t9, purge, wiper_start, wiper_end, cal_ref
    PointKind   kind{PointKind::dock};
    int         tool{-1}; // dock: tool number
    Vec3        nominal{0, 0, 0};
    bool        nominal_assumed{true};
    std::string nominal_source;
    bool        taught{false};
    Vec3        position{0, 0, 0};
    int         taught_with_tool{-1};
    std::string taught_at;
    TwinCheckInfo twin;

    // Taught position if there is one, else nominal.
    const Vec3 &target() const { return taught ? position : nominal; }
    Vec3        deviation() const { return position - nominal; }
};

struct ToolOffset
{
    bool        measured{false};
    Vec3        position{0, 0, 0}; // commanded TCP with this tool on the reference mark
    std::string taught_at;
};

class AnteachData
{
public:
    static constexpr const char *SCHEMA  = "d5x_anteach";
    static constexpr const char *VERSION = "0.1.0";

    static AnteachData defaults(const MachineNominal &m);

    std::vector<AnteachPoint> points;
    std::array<ToolOffset, dock_count> tool_offsets{};
    int                       reference_tool{0}; // offsets are relative to this tool (AP2-F7)
    std::string               created, updated;
    std::string               machine, cad_revision, i1_schema_version;
    std::string               printer;           // printer address the points were taught on (informational)
    nlohmann::json            safety = nlohmann::json::object(); // limits used while teaching

    AnteachPoint       *find(const std::string &id);
    const AnteachPoint *find(const std::string &id) const;

    // "Koordinaten eingeben" (D1-F8: mix of coordinates and anteach)
    bool set_nominal(const std::string &id, const Vec3 &p, const std::string &source);
    bool teach(const std::string &id, const Vec3 &p, int tool, const std::string &when);
    void teach_tool(int tool, const Vec3 &p, const std::string &when);
    // offset of `tool` relative to the reference tool (both measured), else nullopt
    std::optional<Vec3> tool_offset(int tool) const;

    size_t taught_count() const;

    nlohmann::json            to_json() const;
    static Result<AnteachData> from_json(const nlohmann::json &j);
    Result<Empty>             save(const std::string &path) const;
    static Result<AnteachData> load(const std::string &path);

    // Klipper save_variables for every taught value (rounded to 0.001 mm), in a fixed order.
    std::vector<std::pair<std::string, double>> save_variables() const;
    // One SAVE_VARIABLE line per value.
    std::string save_variables_script() const;
};

std::string now_iso8601();

} // namespace hub
} // namespace D5X
} // namespace Slic3r
