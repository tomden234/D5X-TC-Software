// D5XSlicer (D5X-TC) - see DetailOverlay.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "DetailOverlay.hpp"

#include "d5x/toolheads/Relief.hpp"

#include "libslic3r/Model.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "slic3r/GUI/Camera.hpp"
#include "slic3r/GUI/GLCanvas3D.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/ImGuiWrapper.hpp"
#include "slic3r/GUI/PartPlate.hpp"
#include "slic3r/GUI/Plater.hpp"

#include <imgui/imgui.h>

#include <algorithm>
#include <cmath>
#include <map>

namespace Slic3r { namespace D5X { namespace Toolheads {

namespace {

struct Cached
{
    size_t                     key = 0;
    std::vector<ReliefFeature> features; // world coordinates
};

size_t key_of(const ModelObject &o, size_t instance)
{
    size_t k = o.volumes.size() * 1000003u + instance;
    const auto mix = [&k](double v) { k = k * 1099511628211ull ^ size_t(std::llround(v * 100.)); };
    const Transform3d m = o.instances[instance]->get_matrix();
    for (int i = 0; i < 16; ++i)
        mix(m.data()[i]);
    for (const ModelVolume *v : o.volumes) {
        if (!v->is_model_part())
            continue;
        k = k * 31 + v->mesh().its.indices.size();
        const Transform3d vm = v->get_matrix();
        for (int i = 0; i < 16; ++i)
            mix(vm.data()[i]);
    }
    return k;
}

std::vector<ReliefFeature> detect(const ModelObject &o, size_t instance)
{
    std::vector<ReliefFeature> all;
    const Transform3d          im = o.instances[instance]->get_matrix();
    for (const ModelVolume *v : o.volumes) {
        if (!v->is_model_part())
            continue;
        indexed_triangle_set its = v->mesh().its;
        const Transform3f    m   = (im * v->get_matrix()).cast<float>();
        for (auto &p : its.vertices)
            p = m * p;
        auto f = find_reliefs_all(its);
        all.insert(all.end(), f.begin(), f.end());
    }
    return all;
}

struct Tool { int index; double nozzle; std::string colour; };

// the nozzle has to be at most half the narrowest stroke (two lines fit into it); of those the coarsest
int propose(const std::vector<Tool> &tools, double detail, bool &fits)
{
    int best = -1;
    for (const Tool &t : tools)
        if (t.nozzle <= detail * 0.5 + 1e-6 && (best < 0 || t.nozzle > tools[size_t(best)].nozzle))
            best = int(&t - tools.data());
    fits = best >= 0;
    if (best < 0)
        for (const Tool &t : tools)
            if (best < 0 || t.nozzle < tools[size_t(best)].nozzle)
                best = int(&t - tools.data());
    return best;
}

ImU32 colour_of(const std::string &hex)
{
    unsigned r = 128, g = 128, b = 128;
    if (hex.size() >= 7 && hex[0] == '#')
        std::sscanf(hex.c_str() + 1, "%2x%2x%2x", &r, &g, &b);
    return IM_COL32(r, g, b, 255);
}

// selection and the tool the user picked per detail (key: object name + rounded box)
int                         g_selected = -1;
std::map<std::string, int>  g_choice;
std::string choice_key(const std::string &obj, const ReliefFeature &f)
{
    char b[160];
    std::snprintf(b, sizeof b, "%s|%d|%.0f|%.0f|%.0f|%.0f|%.0f|%.0f", obj.c_str(), f.face, f.corner[0][0], f.corner[0][1], f.corner[0][2], f.corner[3][0], f.corner[3][1], f.corner[3][2]);
    return b;
}

std::vector<DetailInfo> g_info;
std::vector<DetailTool>   g_tools;
int                     g_rev = 0;

} // namespace

const std::vector<DetailInfo> &detail_infos() { return g_info; }
const std::vector<DetailTool> &  detail_tools() { return g_tools; }
int                            detail_revision() { return g_rev; }
void                           detail_select(int row) { if (row != g_selected) { g_selected = row; ++g_rev; } }
int                            detail_selected() { return g_selected; }
void                           detail_set_choice(int row, int tool)
{
    if (row < 0 || row >= int(g_info.size()))
        return;
    if (tool < 0) g_choice.erase(g_info[size_t(row)].key); else g_choice[g_info[size_t(row)].key] = tool;
    g_info[size_t(row)].chosen = tool;
    ++g_rev;
}

void render_detail_overlay(GUI::GLCanvas3D &canvas, const GUI::Camera &camera, float sc, float top_margin, float bottom_margin)
{
    using namespace GUI;
    const Model *model = canvas.get_model();
    auto *       bundle = wxGetApp().preset_bundle;
    if (!model || !bundle || model->objects.empty())
        return;
    const auto *nozzles = bundle->printers.get_edited_preset().config.option<ConfigOptionFloats>("nozzle_diameter");
    const auto *colours = bundle->project_config.option<ConfigOptionStrings>("filament_colour");
    if (!nozzles || nozzles->values.size() < 2) // not a multi tool printer
        return;
    std::vector<Tool> tools;
    for (size_t i = 0; i < nozzles->values.size(); ++i)
        tools.push_back({int(i), nozzles->values[i], colours && i < colours->values.size() ? colours->values[i] : "#808080"});

    static std::map<std::pair<ObjectID, size_t>, Cached> cache;
    PartPlate *plate = wxGetApp().plater()->get_partplate_list().get_curr_plate();

    struct Row { ReliefFeature f; std::string object; };
    std::vector<Row> rows;
    for (size_t oi = 0; oi < model->objects.size(); ++oi) {
        const ModelObject &o = *model->objects[oi];
        for (size_t ii = 0; ii < o.instances.size(); ++ii) {
            if (!plate->contain_instance(int(oi), int(ii)))
                continue;
            Cached &c = cache[{o.id(), ii}];
            const size_t k = key_of(o, ii);
            if (c.key != k) {
                c.features = detect(o, ii);
                c.key      = k;
            }
            for (const ReliefFeature &f : c.features)
                rows.push_back({f, o.name});
        }
    }
    {
        std::vector<DetailInfo> info;
        int                     nn = 0;
        for (const Row &r : rows) {
            ++nn;
            DetailInfo d;
            const char *kind = r.f.kind == ReliefKind::Text ? "Schrift" : "Logo";
            char        b[200];
            std::snprintf(b, sizeof b, "%d  %s%s, %.1f mm", nn, kind, r.f.engraved ? " (graviert)" : "", r.f.detail_mm);
            d.label     = b;
            d.kind      = r.f.kind == ReliefKind::Text ? 0 : 1;
            d.pw = r.f.pw; d.ph = r.f.ph; d.preview = r.f.preview;
            std::snprintf(b, sizeof b, "%s%s %.1f mm", kind, r.f.engraved ? " graviert" : "", r.f.detail_mm);
            d.title     = b;
            d.detail_mm = r.f.detail_mm;
            d.sure      = r.f.sure;
            bool fits   = false;
            d.suggested = propose(tools, r.f.detail_mm, fits);
            d.key       = choice_key(r.object, r.f);
            const auto it = g_choice.find(d.key);
            if (d.suggested >= 0) {
                std::snprintf(b, sizeof b, d.sure ? "Vorschlag: T%d, Düse %.1f mm" : "unsicher, Vorschlag T%d", d.suggested + 1, tools[size_t(d.suggested)].nozzle);
                d.sub = b;
            }
            d.chosen    = it != g_choice.end() && it->second < int(tools.size()) ? it->second : -1;
            info.push_back(d);
        }
        std::vector<DetailTool> ti;
        for (const Tool &t : tools)
            ti.push_back({t.index, t.nozzle, t.colour});
        bool same = info.size() == g_info.size() && ti.size() == g_tools.size();
        for (size_t i = 0; same && i < info.size(); ++i)
            same = info[i].key == g_info[i].key && info[i].chosen == g_info[i].chosen && info[i].suggested == g_info[i].suggested;
        if (!same) { g_info.swap(info); g_tools.swap(ti); ++g_rev; }
        if (g_selected >= int(g_info.size())) g_selected = -1;
    }
    if (rows.empty())
        return;

    ImGuiWrapper &imgui = *wxGetApp().imgui();
    const Transform3d world_to_screen = camera.get_projection_matrix() * camera.get_view_matrix();
    const auto        &vp             = camera.get_viewport();
    auto to_screen = [&](const Vec3d &p) {
        const Vec3d s = world_to_screen * p;
        const double k = camera.get_type() == Camera::EType::Perspective ? 0.001 : 1.0;
        return ImVec2(float((0.5 + k * 0.5 * s.x()) * vp[2]), float((0.5 - k * 0.5 * s.y()) * vp[3]));
    };

    // marks on the plate
    ImDrawList *dl = ImGui::GetBackgroundDrawList();
    int         n  = 0;
    const Vec3d fwd = camera.get_dir_forward();
    for (const Row &r : rows) {
        ++n;
        // the detail's rectangle in the model (it turns with the model), a little bigger than the detail
        Vec3d wc[4];
        for (int c = 0; c < 4; ++c)
            wc[c] = Vec3d(r.f.corner[c][0], r.f.corner[c][1], r.f.corner[c][2]);
        {
            const Vec3d e1 = (wc[1] - wc[0]).normalized(), e2 = (wc[2] - wc[0]).normalized();
            const double pm = 0.8;
            wc[0] += -e1 * pm - e2 * pm; wc[1] += e1 * pm - e2 * pm; wc[2] += -e1 * pm + e2 * pm; wc[3] += e1 * pm + e2 * pm;
        }
        const Vec3d normal = (wc[1] - wc[0]).cross(wc[2] - wc[0]);
        const bool  facing = normal.dot(fwd) < 0.; // else it is on the far side of the part
        ImVec2 q[4];
        for (int c = 0; c < 4; ++c)
            q[c] = to_screen(wc[c]);
        const ImVec2 quad[4] = {q[0], q[1], q[3], q[2]}; // in drawing order
        if (!facing)
            continue;
        { // preview: tint the detail with the colour of its tool (the chosen one, else the suggestion of a sure finding)
            int cur = -1;
            const auto cit = g_choice.find(choice_key(r.object, r.f));
            if (cit != g_choice.end() && cit->second < int(tools.size()))
                cur = cit->second;
            else if (r.f.sure) {
                bool fits_ = false;
                cur        = propose(tools, r.f.detail_mm, fits_);
            }
            if (cur >= 0) {
                const ImU32 col = colour_of(tools[size_t(cur)].colour);
                dl->AddConvexPolyFilled(quad, 4, (col & 0x00FFFFFF) | (150u << 24));
            }
        }
        const ImVec2 mp = ImGui::GetIO().MousePos;
        if (!ImGui::GetIO().WantCaptureMouse && ImGui::IsMouseClicked(0)) { // inside the (convex) quad?
            bool pos = false, neg = false;
            for (int i = 0; i < 4; ++i) {
                const ImVec2 &a_ = quad[i], &b_ = quad[(i + 1) % 4];
                const float   cr = (b_.x - a_.x) * (mp.y - a_.y) - (b_.y - a_.y) * (mp.x - a_.x);
                (cr >= 0 ? pos : neg) = true;
            }
            if (!(pos && neg))
                g_selected = n - 1;
        }
        const bool  sel  = g_selected == n - 1;
        const ImU32 gold = sel ? IM_COL32(80, 200, 255, 255) : r.f.sure ? IM_COL32(224, 176, 32, 255) : IM_COL32(150, 150, 150, 255); // not sure: grey
        const float dash = 7.f * sc;
        for (int i = 0; i < 4; ++i) { // dashed frame along the four edges
            const ImVec2 a_ = quad[i], b_ = quad[(i + 1) % 4];
            const float  len = std::hypot(b_.x - a_.x, b_.y - a_.y);
            if (len < 1.f)
                continue;
            const ImVec2 dir((b_.x - a_.x) / len, (b_.y - a_.y) / len);
            for (float t = 0.f; t < len; t += 2 * dash) {
                const float t2 = std::min(t + dash, len);
                dl->AddLine(ImVec2(a_.x + dir.x * t, a_.y + dir.y * t), ImVec2(a_.x + dir.x * t2, a_.y + dir.y * t2), gold, (sel ? 3.f : 2.f) * sc);
            }
        }
        const ImVec2 c(q[0].x, q[0].y - 10.f * sc);
        dl->AddCircleFilled(c, 10.f * sc, gold);
        const std::string num = std::to_string(n);
        dl->AddText(ImVec2(c.x - 3.5f * sc * float(num.size()), c.y - 7.f * sc), IM_COL32(17, 17, 17, 255), num.c_str());
    }

    // list, bottom right
    const float width = 330.f * sc;
    imgui.set_next_window_pos(float(vp[2]) - 12.f * sc, float(vp[3]) - bottom_margin, ImGuiCond_Always, 1.f, 1.f);
    imgui.set_next_window_size(width, 0.f, ImGuiCond_Always);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, 10.f * sc);
    ImGui::PushStyleColor(ImGuiCol_WindowBg, ImVec4(.12f, .15f, .16f, .93f));
    ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(.93f, .95f, .95f, 1.f));
    imgui.begin(std::string("##D5XDetails"), ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoResize | ImGuiWindowFlags_NoTitleBar | ImGuiWindowFlags_NoCollapse | ImGuiWindowFlags_NoSavedSettings);
    ImGui::TextColored(ImVec4(1.f, .85f, .3f, 1.f), "Details erkannt (%d)", int(rows.size()));
    ImGui::Separator();
    n = 0;
    for (const Row &r : rows) {
        ++n;
        bool       fits = false;
        int        t    = propose(tools, r.f.detail_mm, fits);
        const auto ch   = g_choice.find(choice_key(r.object, r.f));
        const bool mine = ch != g_choice.end() && ch->second < int(tools.size());
        if (mine) { t = ch->second; fits = tools[size_t(t)].nozzle <= r.f.detail_mm * 0.5 + 1e-6; }
        const char *kind = r.f.kind == ReliefKind::Text ? "Schrift" : "Logo";
        char label[256];
        std::snprintf(label, sizeof label, "%d  %s%s auf %s##d%d", n, kind, r.f.engraved ? " (graviert)" : "", r.object.c_str(), n);
        if (ImGui::Selectable(label, g_selected == n - 1))
            g_selected = n - 1;
        ImGui::TextColored(ImVec4(.65f, .72f, .72f, 1.f), "Strichbreite %.1f mm, Höhe %.1f mm", r.f.detail_mm, r.f.height);
        if (!r.f.sure) {
            ImGui::TextColored(ImVec4(.62f, .62f, .62f, 1.f), "unsicher, wird keinem Kopf zugewiesen");
            ImGui::Separator();
            continue;
        }
        ImGui::TextColored(ImVec4(.65f, .72f, .72f, 1.f), "Vorschlag:");
        ImGui::SameLine();
        if (t >= 0) {
            const ImVec2 p = ImGui::GetCursorScreenPos();
            ImGui::GetWindowDrawList()->AddCircleFilled(ImVec2(p.x + 8.f * sc, p.y + 9.f * sc), 7.f * sc, colour_of(tools[size_t(t)].colour));
            ImGui::Dummy(ImVec2(18.f * sc, 0.f));
            ImGui::SameLine();
            if (fits)
                ImGui::Text("T%d, Düse %.1f mm%s", t, tools[size_t(t)].nozzle, mine ? " (gewählt)" : "");
            else
                ImGui::TextColored(ImVec4(1.f, .75f, .45f, 1.f), "T%d (%.1f mm) ist zu grob für dieses Detail%s", t, tools[size_t(t)].nozzle, mine ? " (gewählt)" : "");
        }
        ImGui::Separator();
    }
    imgui.end();
    ImGui::PopStyleColor(2);
    ImGui::PopStyleVar();

}

}}} // namespace Slic3r::D5X::Toolheads
