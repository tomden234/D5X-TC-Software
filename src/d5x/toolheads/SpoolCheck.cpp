// D5XSlicer (D5X-TC) - spool check before a print, see SpoolCheck.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "SpoolCheck.hpp"

#include <nlohmann/json.hpp>

#include <cstdlib>
#include <sstream>

namespace Slic3r { namespace D5X { namespace Toolheads {

using nlohmann::json;

namespace {

constexpr double UNUSED_G = 0.05; // less than this: the tool is not really used

const json *member(const json &j, const char *key)
{
    if (!j.is_object())
        return nullptr;
    const auto it = j.find(key);
    return it == j.end() ? nullptr : &*it;
}

bool number_of(const json &j, const char *key, double &out)
{
    const json *v = member(j, key);
    if (v == nullptr || !v->is_number())
        return false;
    out = v->get<double>();
    return true;
}

// "7" -> 7, anything else -> -1
int tool_index(const std::string &text)
{
    if (text.empty() || text.size() > 2 || text.find_first_not_of("0123456789") != std::string::npos)
        return -1;
    const int t = std::atoi(text.c_str());
    return t < SpoolStore::MAX_TOOLS ? t : -1;
}

} // namespace

SpoolMap spools_from_store(const SpoolStore &store, const std::map<int, double> &need_g)
{
    SpoolMap out;
    for (const auto &[tool, g] : need_g)
        if (const Spool s = store.spool(tool); s.known())
            out[tool] = {s.remaining_g, "slicer"};
    return out;
}

void merge_spool_file(SpoolMap &spools, const std::string &json_text)
{
    const json  root  = json::parse(json_text, nullptr, false);
    const json *tools = member(root, "tools");
    if (tools == nullptr || !tools->is_object())
        return;
    for (const auto &[key, value] : tools->items()) {
        const int tool = tool_index(key);
        double    g    = -1.;
        if (tool >= 0 && number_of(value, "remaining_g", g) && g >= 0.)
            spools[tool] = {g, "file"};
    }
}

std::map<int, int> parse_tool_spool_ids(const std::string &json_text)
{
    std::map<int, int> out;
    const json         root   = json::parse(json_text, nullptr, false);
    const json        *result = member(root, "result");
    const json        *status = result == nullptr ? nullptr : member(*result, "status");
    if (status == nullptr || !status->is_object())
        return out;
    const std::string prefix = "gcode_macro T";
    for (const auto &[key, value] : status->items()) {
        if (key.rfind(prefix, 0) != 0)
            continue;
        const int tool = tool_index(key.substr(prefix.size()));
        double    id   = 0.;
        if (tool >= 0 && number_of(value, "spool_id", id) && id >= 1.)
            out[tool] = int(id);
    }
    return out;
}

double parse_spoolman_remaining(const std::string &json_text)
{
    const json  root  = json::parse(json_text, nullptr, false);
    const json *spool = member(root, "result");
    if (spool == nullptr)
        return -1.;
    // Moonraker with use_v2_response: {"result": {"response": {...}, "error": null}}
    if (const json *response = member(*spool, "response"))
        spool = response;
    double g = -1.;
    return number_of(*spool, "remaining_weight", g) && g >= 0. ? g : -1.;
}

std::map<int, double> parse_used_grams(const std::string &gcode_text)
{
    std::map<int, double> out;
    const std::string     key = "; filament used [g] = ";
    size_t                at  = gcode_text.rfind(key);
    if (at == std::string::npos)
        return out;
    at += key.size();
    const size_t       end = gcode_text.find('\n', at);
    std::istringstream line(gcode_text.substr(at, end == std::string::npos ? std::string::npos : end - at));
    std::string        part;
    for (int tool = 0; tool < SpoolStore::MAX_TOOLS && std::getline(line, part, ','); ++tool) {
        std::istringstream number(part);
        number.imbue(std::locale::classic()); // the file always has a decimal point
        double g = 0.;
        if (number >> g && g > 0.)
            out[tool] = g;
    }
    return out;
}

std::vector<SpoolVerdict> check_spools(const std::map<int, double> &need_g, const SpoolMap &spools, double reserve_g)
{
    std::vector<SpoolVerdict> out;
    for (const auto &[tool, need] : need_g) {
        if (need < UNUSED_G)
            continue;
        SpoolVerdict v;
        v.tool   = tool;
        v.need_g = need;
        if (const auto it = spools.find(tool); it != spools.end() && it->second.remaining_g >= 0.) {
            v.remaining_g = it->second.remaining_g;
            v.source      = it->second.source;
            v.state       = v.remaining_g < need               ? SpoolVerdict::State::too_little :
                            v.remaining_g < need + reserve_g   ? SpoolVerdict::State::tight :
                                                                 SpoolVerdict::State::enough;
        }
        out.push_back(v);
    }
    return out;
}

bool spools_need_warning(const std::vector<SpoolVerdict> &verdicts)
{
    for (const SpoolVerdict &v : verdicts)
        if (v.state == SpoolVerdict::State::too_little || v.state == SpoolVerdict::State::tight)
            return true;
    return false;
}

}}} // namespace Slic3r::D5X::Toolheads
