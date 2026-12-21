// D5XSlicer (DTC) - see DetailOverlay.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "DetailOverlay.hpp"
#include "DetailSwitch.hpp"
#include "d5x/ToolDockIds.hpp"

#include "d5x/segmentation/SegmentPaint.hpp"
#include "d5x/toolheads/Relief.hpp"
#include "d5x/toolheads/Segmentation.hpp"

#include "libslic3r/AppConfig.hpp"
#include "libslic3r/Model.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "slic3r/GUI/3DScene.hpp"
#include "slic3r/GUI/Camera.hpp"
#include "slic3r/GUI/GLModel.hpp"
#include "slic3r/GUI/GLShader.hpp"
#include "slic3r/GUI/GLCanvas3D.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/GUI_ObjectList.hpp"
#include "slic3r/GUI/ImGuiWrapper.hpp"
#include "slic3r/GUI/PartPlate.hpp"
#include "slic3r/GUI/Plater.hpp"

#include <glad/gl.h>
#include <imgui/imgui.h>
#include <wx/glcanvas.h>

#include <algorithm>
#include <cmath>
#include <array>
#include <chrono>
#include <future>
#include <map>
#include <memory>

namespace Slic3r { namespace D5X { namespace Toolheads {

namespace {

// The detections run in a worker thread: on big parts they take seconds, and the 3D view must not
// freeze meanwhile (nor while a part is dragged). Until a result is there, the last one is shown.
struct Cached
{
    size_t                                  key = 0;
    std::vector<ReliefFeature>              features; // world coordinates
    size_t                                  job_key = 0;
    std::future<std::vector<ReliefFeature>> job;
};

bool ready(const std::future<std::vector<ReliefFeature>> &f) { return f.valid() && f.wait_for(std::chrono::seconds(0)) == std::future_status::ready; }

// repaint the 3D view once a worker has finished (from any thread)
void redraw_when_idle()
{
    GUI::wxGetApp().CallAfter([]() {
        if (GUI::Plater *p = GUI::wxGetApp().plater())
            if (GUI::GLCanvas3D *c = p->get_view3D_canvas3D()) {
                c->set_as_dirty();
                c->request_extra_frame();
                if (c->get_wxglcanvas())
                    c->get_wxglcanvas()->Refresh();
            }
    });
}

// the model parts of an object, in world coordinates of one instance (copied: the worker must not touch the model)
std::vector<indexed_triangle_set> world_meshes(const ModelObject &o, size_t instance, bool keep_slots)
{
    std::vector<indexed_triangle_set> out;
    const Transform3d                 im = o.instances[instance]->get_matrix();
    for (const ModelVolume *v : o.volumes) {
        if (!v->is_model_part()) {
            if (keep_slots)
                out.emplace_back();
            continue;
        }
        out.push_back(v->mesh().its);
        const Transform3f m = (im * v->get_matrix()).cast<float>();
        for (auto &p : out.back().vertices)
            p = m * p;
    }
    return out;
}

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

std::vector<ReliefFeature> detect(const std::vector<indexed_triangle_set> &meshes)
{
    std::vector<ReliefFeature> all;
    for (const indexed_triangle_set &its : meshes) {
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

// ---- purposes (Segmentation.hpp): one tool per purpose, applied as colour painting
// every triangle in the colour of its purpose (as in the test bench)
bool g_show_purposes = true;

// "farbig anzeigen" survives a restart (Tom 2026-12-20): "d5x_show_purposes" in the application settings.
bool g_show_purposes_read = false;

void read_show_purposes()
{
    if (g_show_purposes_read || GUI::wxGetApp().app_config == nullptr)
        return;
    g_show_purposes_read     = true;
    const std::string stored = GUI::wxGetApp().app_config->get("d5x_show_purposes");
    if (!stored.empty())
        g_show_purposes = stored != "0";
}

void store_show_purposes()
{
    if (GUI::wxGetApp().app_config != nullptr)
        GUI::wxGetApp().app_config->set("d5x_show_purposes", g_show_purposes ? "1" : "0");
}

// tool per purpose: -2 = the suggestion, -1 = no own tool (the part's filament), 0.. = T1..
int g_purpose_tool[PURPOSE_COUNT] = {-2, -2, -2, -2, -2, -2, -2};

// purposes offered for an own tool, in this order (flat faces are what the part is printed with)
const Purpose PURPOSES[] = {Purpose::Text, Purpose::Logo, Purpose::Fillet, Purpose::Hole, Purpose::Curved};

struct SegCached
{
    size_t                                 key = 0;
    std::vector<Segmentation>              volumes; // one per volume of the object (empty for modifiers etc.)
    size_t                                 job_key = 0;
    std::future<std::vector<Segmentation>> job;
};
std::map<ObjectID, SegCached> g_seg;

// The result only depends on the size of the part, not on where it stands or how it is turned:
// moving a part does not run the detection again.
size_t seg_key(const ModelObject &o, size_t instance)
{
    size_t     k   = o.volumes.size() * 1000003u;
    const auto mix = [&k](double v) { k = k * 1099511628211ull ^ size_t(std::llround(v * 1000.)); };
    const Vec3d s  = o.instances[instance]->get_scaling_factor();
    mix(s.x()); mix(s.y()); mix(s.z());
    for (const ModelVolume *v : o.volumes) {
        k = k * 31 + v->mesh().its.indices.size() + (v->is_model_part() ? 7 : 0);
        const Transform3d vm = v->get_matrix();
        for (int i = 0; i < 16; ++i)
            mix(vm.data()[i]);
    }
    return k;
}

// wait = true: compute now if needed (when painting); else start a worker and return what is there
const SegCached &segmentation_of(const ModelObject &o, size_t instance, bool wait = false)
{
    SegCached   &c = g_seg[o.id()];
    const size_t k = seg_key(o, instance);
    if (c.job.valid() && (wait || c.job.wait_for(std::chrono::seconds(0)) == std::future_status::ready)) {
        c.volumes = c.job.get();
        c.key     = c.job_key;
    }
    if (c.key == k && c.volumes.size() == o.volumes.size())
        return c;
    if (c.volumes.size() != o.volumes.size()) // never show a result of another set of volumes
        c.volumes.assign(o.volumes.size(), Segmentation());
    if (!c.job.valid()) {
        c.job_key = k;
        c.job     = std::async(std::launch::async, [meshes = world_meshes(o, instance, true)]() {
            std::vector<Segmentation> out(meshes.size());
            for (size_t i = 0; i < meshes.size(); ++i)
                if (!meshes[i].indices.empty())
                    out[i] = segment(meshes[i]);
            redraw_when_idle();
            return out;
        });
        if (wait) {
            c.volumes = c.job.get();
            c.key     = c.job_key;
        }
    }
    return c;
}

// the tool a purpose gets: the user's choice, else for text and logos the coarsest nozzle that
// still fits the narrowest stroke, else none (the part's own filament)
int purpose_tool(Purpose p, const std::vector<Tool> &tools, double finest_stroke)
{
    const int c = g_purpose_tool[int(p)];
    if (c >= -1)
        return c < int(tools.size()) ? c : -1;
    if ((p == Purpose::Text || p == Purpose::Logo) && finest_stroke > 0.) {
        bool fits = false;
        const int t = propose(tools, finest_stroke, fits);
        return fits ? t : -1;
    }
    return -1;
}

// one detected detail to paint: its rectangle on the part (world coordinates) and the tool
struct DetailPaint
{
    size_t object = 0;
    Vec3d  origin, e1, e2; // corner (min,min) and the two edges of the rectangle
    bool   engraved = false;
    double height   = 0.;
    int    tool     = -1;
};

// the triangles of a detail: inside its rectangle, and between its floor (engraved) or foot (raised)
// and its top, not lying on the surface around it
bool in_detail(const DetailPaint &d, const Vec3d (&p)[3])
{
    const double l1 = d.e1.norm(), l2 = d.e2.norm();
    if (l1 < 1e-6 || l2 < 1e-6)
        return false;
    const Vec3d  u = d.e1 / l1, v = d.e2 / l2, n = d.e1.cross(d.e2).normalized();
    const Vec3d  c = (p[0] + p[1] + p[2]) / 3.;
    const double margin = 0.3;
    const double cu = (c - d.origin).dot(u), cv = (c - d.origin).dot(v);
    if (cu < -margin || cu > l1 + margin || cv < -margin || cv > l2 + margin)
        return false;
    // heights relative to the detail's face: engraved: floor 0, surface +height; raised: top 0, foot -height
    const double lo = d.engraved ? 0. : -d.height, hi = d.engraved ? d.height : 0., surface = d.engraved ? hi : lo, tol = 0.05;
    bool off_surface = false;
    for (const Vec3d &q : p) {
        const double h = (q - d.origin).dot(n);
        if (h < lo - tol || h > hi + tol)
            return false;
        off_surface |= std::abs(h - surface) > tol;
    }
    return off_surface;
}

// paint the triangles of every purpose that has an own tool on all parts of the current plate,
// then the detected details with their tool (they win over the purposes)
int apply_purposes(const std::vector<Tool> &tools, double finest_stroke, const std::vector<DetailPaint> &details = {})
{
    if (!detail_detection_on()) // segmentation would run here (wait = true)
        return 0;
    using namespace GUI;
    Plater    *plater = wxGetApp().plater();
    Model     &model  = plater->model();
    PartPlate *plate  = plater->get_partplate_list().get_curr_plate();
    int        painted = 0;
    Plater::TakeSnapshot snapshot(plater, "DTC (5X): Zwecke einfärben");
    for (size_t oi = 0; oi < model.objects.size(); ++oi) {
        ModelObject &o  = *model.objects[oi];
        int          ii = -1;
        for (size_t i = 0; i < o.instances.size() && ii < 0; ++i)
            if (plate->contain_instance(int(oi), int(i)))
                ii = int(i);
        if (ii < 0)
            continue;
        const SegCached &c       = segmentation_of(o, size_t(ii), true);
        bool             changed = false;
        for (size_t vi = 0; vi < o.volumes.size(); ++vi) {
            if (!o.volumes[vi]->is_model_part())
                continue;
            const indexed_triangle_set &its = o.volumes[vi]->mesh().its;
            const Segmentation         &s   = c.volumes[vi];
            std::vector<int> states(its.indices.size(), -1); // -1: leave the triangle as it is
            int              n = 0;
            if (s.purpose.size() == its.indices.size())
                for (size_t f = 0; f < s.purpose.size(); ++f) {
                    const Purpose p = s.purpose[f];
                    if (p == Purpose::Flat || p == Purpose::Unknown)
                        continue;
                    const int t = purpose_tool(p, tools, finest_stroke);
                    if (t >= 0 && t + 1 <= SEGMENT_MAX_STATE) {
                        states[f] = t + 1;
                        ++n;
                    }
                }
            const Transform3d world = o.instances[size_t(ii)]->get_matrix() * o.volumes[vi]->get_matrix();
            for (const DetailPaint &d : details) {
                if (d.object != oi || d.tool < 0 || d.tool + 1 > SEGMENT_MAX_STATE)
                    continue;
                for (size_t f = 0; f < its.indices.size(); ++f) {
                    const Vec3d p[3] = {world * its.vertices[size_t(its.indices[f][0])].cast<double>(), world * its.vertices[size_t(its.indices[f][1])].cast<double>(),
                                        world * its.vertices[size_t(its.indices[f][2])].cast<double>()};
                    if (in_detail(d, p)) {
                        n += states[f] < 0;
                        states[f] = d.tool + 1;
                    }
                }
            }
            if (n == 0)
                continue;
            apply_facet_states(*o.volumes[vi], states, true);
            painted += n;
            changed = true;
        }
        if (changed) {
            if (ObjectList *list = wxGetApp().obj_list())
                list->update_info_items(oi);
            plater->changed_object(int(oi));
        }
    }
    return painted;
}

ColorRGBA rgba_of(const char *hex)
{
    unsigned r = 128, g = 128, b = 128;
    std::sscanf(hex + 1, "%2x%2x%2x", &r, &g, &b);
    return ColorRGBA(float(r) / 255.f, float(g) / 255.f, float(b) / 255.f, 1.f);
}

// one model per purpose and volume, in the volume's own coordinates (it moves with the part)
struct PurposeModels
{
    size_t                                              key = 0;
    std::array<std::unique_ptr<GUI::GLModel>, PURPOSE_COUNT> models;
};
std::map<std::pair<ObjectID, size_t>, PurposeModels> g_purpose_models;

void build(PurposeModels &pm, const indexed_triangle_set &its, const std::vector<Purpose> &purpose)
{
    for (int k = 0; k < PURPOSE_COUNT; ++k) {
        // flat/unknown faces keep the part's own filament colour; only the special purposes are painted over
        if (Purpose(k) == Purpose::Flat || Purpose(k) == Purpose::Unknown) {
            pm.models[size_t(k)].reset();
            continue;
        }
        GUI::GLModel::Geometry g;
        g.format = {GUI::GLModel::Geometry::EPrimitiveType::Triangles, GUI::GLModel::Geometry::EVertexLayout::P3N3};
        unsigned int n = 0;
        for (size_t f = 0; f < purpose.size(); ++f) {
            if (int(purpose[f]) != k)
                continue;
            const Vec3f &a = its.vertices[size_t(its.indices[f][0])], &b = its.vertices[size_t(its.indices[f][1])],
                        &c = its.vertices[size_t(its.indices[f][2])];
            const Vec3f nrm = (b - a).cross(c - a).normalized();
            g.add_vertex(a, nrm); g.add_vertex(b, nrm); g.add_vertex(c, nrm);
            g.add_triangle(n, n + 1, n + 2);
            n += 3;
        }
        pm.models[size_t(k)].reset();
        if (n == 0)
            continue;
        g.color = rgba_of(purpose_colour(Purpose(k)));
        pm.models[size_t(k)] = std::make_unique<GUI::GLModel>();
        pm.models[size_t(k)]->init_from(std::move(g));
    }
}

} // namespace

// Detail detection switched off (Tom 2026-12-21): nothing is computed, not only hidden.
// Both switches count: d5x_auto_detail=0 (Tom's PC) and the central switch d5x_detail_on (missing = off).
static bool detail_off()
{
    if (GUI::wxGetApp().app_config != nullptr && GUI::wxGetApp().app_config->get("d5x_auto_detail") == "0")
        return true;
    return !detail_detection_on();
}

void render_purpose_colours(const GUI::GLCanvas3D &canvas)
{
    using namespace GUI;
    if (detail_off()) // no segmentation worker, no mesh copy (DetailSwitch.hpp)
        return;
    read_show_purposes();
    if (!g_show_purposes)
        return;
    const Model *model  = canvas.get_model();
    auto        *bundle = wxGetApp().preset_bundle;
    if (!model || !bundle || model->objects.empty())
        return;
    // only where the overlay with the purpose list is shown (printer with more than one tool)
    const auto *nozzles = bundle->printers.get_edited_preset().config.option<ConfigOptionFloats>("nozzle_diameter");
    if (!nozzles || nozzles->values.size() < 2)
        return;
    GLShaderProgram *shader = wxGetApp().get_shader("gouraud_light");
    if (shader == nullptr)
        return;
    const Camera      &camera = wxGetApp().plater()->get_camera();
    const Transform3d &view   = camera.get_view_matrix();
    PartPlate         *plate  = wxGetApp().plater()->get_partplate_list().get_curr_plate();

    shader->start_using();
    shader->set_uniform("projection_matrix", camera.get_projection_matrix());
    shader->set_uniform("emission_factor", 0.15f);
    glsafe(::glEnable(GL_DEPTH_TEST));
    glsafe(::glEnable(GL_POLYGON_OFFSET_FILL));
    glsafe(::glPolygonOffset(-1.f, -1.f)); // in front of the part's own surface
    for (size_t oi = 0; oi < model->objects.size(); ++oi) {
        const ModelObject &o = *model->objects[oi];
        for (size_t ii = 0; ii < o.instances.size(); ++ii) {
            if (!plate->contain_instance(int(oi), int(ii)))
                continue;
            const SegCached &c = segmentation_of(o, ii);
            for (size_t vi = 0; vi < o.volumes.size() && vi < c.volumes.size(); ++vi) {
                const ModelVolume          *v   = o.volumes[vi];
                const indexed_triangle_set &its = v->mesh().its;
                const Segmentation         &s   = c.volumes[vi];
                if (s.purpose.empty() || s.purpose.size() != its.indices.size())
                    continue;
                PurposeModels &pm = g_purpose_models[{o.id(), vi}];
                if (pm.key != c.key + vi) {
                    build(pm, its, s.purpose);
                    pm.key = c.key + vi;
                }
                const Transform3d world = o.instances[ii]->get_matrix() * v->get_matrix();
                shader->set_uniform("view_model_matrix", view * world);
                const Matrix3d nm = view.matrix().block(0, 0, 3, 3) * world.matrix().block(0, 0, 3, 3).inverse().transpose();
                shader->set_uniform("view_normal_matrix", nm);
                for (const auto &m : pm.models)
                    if (m)
                        m->render();
            }
        }
    }
    glsafe(::glPolygonOffset(0.f, 0.f));
    glsafe(::glDisable(GL_POLYGON_OFFSET_FILL));
    shader->stop_using();
}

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
    if (detail_off()) { // no relief worker, no mesh copy, no list (DetailSwitch.hpp)
        if (!g_info.empty() || !g_tools.empty()) { // the sidebar list goes away too
            g_info.clear();
            g_tools.clear();
            ++g_rev;
        }
        return;
    }
    read_show_purposes();
    const Model *model = canvas.get_model();
    auto *       bundle = wxGetApp().preset_bundle;
    if (!model || !bundle || model->objects.empty())
        return;
    const auto *nozzles = bundle->printers.get_edited_preset().config.option<ConfigOptionFloats>("nozzle_diameter");
    const auto *colours = bundle->project_config.option<ConfigOptionStrings>("filament_colour");
    const auto* model_name = bundle->printers.get_edited_preset().config.option<ConfigOptionString>("printer_model");
    const auto tool_number = [model_name](int slot) {
        const int dock = D5X::dock_for_slot(slot);
        return model_name && model_name->value == D5X::printer_model && dock >= 0 ? dock : slot + 1;
    };
    if (!nozzles || nozzles->values.size() < 2) // not a multi tool printer
        return;
    std::vector<Tool> tools;
    for (size_t i = 0; i < nozzles->values.size(); ++i)
        tools.push_back({int(i), nozzles->values[i], colours && i < colours->values.size() ? colours->values[i] : "#808080"});

    static std::map<std::pair<ObjectID, size_t>, Cached> cache;
    PartPlate *plate = wxGetApp().plater()->get_partplate_list().get_curr_plate();

    struct Row { ReliefFeature f; std::string object; size_t oi = 0; };
    std::vector<Row> rows;
    for (size_t oi = 0; oi < model->objects.size(); ++oi) {
        const ModelObject &o = *model->objects[oi];
        for (size_t ii = 0; ii < o.instances.size(); ++ii) {
            if (!plate->contain_instance(int(oi), int(ii)))
                continue;
            Cached &c = cache[{o.id(), ii}];
            const size_t k = key_of(o, ii);
            if (ready(c.job)) {
                c.features = c.job.get();
                c.key      = c.job_key;
            }
            if (c.key != k && !c.job.valid()) {
                c.job_key = k;
                c.job     = std::async(std::launch::async, [meshes = world_meshes(o, ii, false)]() {
                    auto f = detect(meshes);
                    redraw_when_idle();
                    return f;
                });
            }
            for (const ReliefFeature &f : c.features) {
                // a step much higher than its stroke is wide is a thin wall or rib, not lettering
                if (f.height > 3. * f.detail_mm)
                    continue;
                // the same finding twice (e.g. from both sides of a wall)
                const auto same = [&f](const Row &r) {
                    double d = 0.;
                    for (int i = 0; i < 3; ++i)
                        d = std::max({d, std::abs(r.f.corner[0][i] - f.corner[0][i]), std::abs(r.f.corner[3][i] - f.corner[3][i])});
                    return r.f.kind == f.kind && d < 1.;
                };
                if (std::none_of(rows.begin(), rows.end(), same))
                    rows.push_back({f, o.name, oi});
            }
        }
    }
    // Findings of the same make on one face (the labels of a Gridfinity bin: "M2", "M2.5", ... in a row)
    // are one detail: one line, one tool. A row of three or more alike labels is lettering for sure,
    // even near the edge of the part.
    struct Group { std::vector<size_t> members; double detail = 1e30, height = 0.; bool sure = false; std::string key; };
    std::vector<Group> groups;
    {
        const auto alike = [](const ReliefFeature &a, const ReliefFeature &b) {
            return a.kind == b.kind && a.engraved == b.engraved && a.face == b.face && std::abs(a.height - b.height) <= 0.15 &&
                   std::abs(a.z - b.z) <= 0.3 && std::max(a.detail_mm, b.detail_mm) <= 1.35 * std::min(a.detail_mm, b.detail_mm);
        };
        std::vector<int> group_of(rows.size(), -1);
        for (size_t i = 0; i < rows.size(); ++i) {
            if (group_of[i] >= 0)
                continue;
            group_of[i] = int(groups.size());
            groups.push_back(Group());
            groups.back().members.push_back(i);
            for (size_t j = i + 1; j < rows.size(); ++j)
                if (group_of[j] < 0 && rows[j].oi == rows[i].oi && alike(rows[i].f, rows[j].f)) {
                    group_of[j] = group_of[i];
                    groups.back().members.push_back(j);
                }
        }
        for (Group &g : groups) {
            // left to right along the face (the reading order of a row of labels)
            const auto along = [&rows](size_t m) { return rows[m].f.corner[0][0] + rows[m].f.corner[0][1] - rows[m].f.corner[0][2]; };
            std::sort(g.members.begin(), g.members.end(), [&](size_t a, size_t b) { return along(a) < along(b); });
            for (size_t m : g.members) {
                g.detail = std::min(g.detail, rows[m].f.detail_mm);
                g.height += rows[m].f.height / double(g.members.size());
                g.sure |= rows[m].f.sure;
            }
            g.sure |= g.members.size() >= 3;
            g.key = choice_key(rows[g.members.front()].object, rows[g.members.front()].f);
        }
    }
    // the tool of a group: the user's choice, else the suggestion if the finding is sure and the nozzle fits
    const auto tool_of = [&tools](const Group &g, bool *mine = nullptr) {
        const auto it = g_choice.find(g.key);
        if (mine)
            *mine = it != g_choice.end() && it->second < int(tools.size());
        if (it != g_choice.end() && it->second < int(tools.size()))
            return it->second;
        bool      fits = false;
        const int t    = propose(tools, g.detail, fits);
        return g.sure && fits ? t : -1;
    };
    {
        std::vector<DetailInfo> info;
        for (const Group &g : groups) {
            const ReliefFeature &h = rows[g.members.front()].f;
            DetailInfo d;
            const char *kind = h.kind == ReliefKind::Text ? "Schrift" : "Logo";
            const int   cnt  = int(g.members.size());
            char        b[200];
            if (cnt > 1)
                std::snprintf(b, sizeof b, "%s%s, %d Stellen", kind, h.engraved ? " graviert" : " erhaben", cnt);
            else
                std::snprintf(b, sizeof b, "%s%s", kind, h.engraved ? " graviert" : " erhaben");
            d.title = b;
            d.label = d.title;
            d.kind  = h.kind == ReliefKind::Text ? 0 : 1;
            // preview: the labels side by side (at most six), each scaled to the same height
            {
                const int    H = 48, gap = 6;
                const size_t shown = std::min<size_t>(g.members.size(), 6);
                int          W = 0;
                for (size_t m = 0; m < shown; ++m) {
                    const ReliefFeature &f = rows[g.members[m]].f;
                    if (f.pw > 0 && f.ph > 0)
                        W += (W ? gap : 0) + std::max(1, f.pw * H / f.ph);
                }
                if (W > 0) {
                    d.pw = W; d.ph = H;
                    d.preview.assign(size_t(W) * size_t(H), 0);
                    int x0 = 0;
                    for (size_t m = 0; m < shown; ++m) {
                        const ReliefFeature &f = rows[g.members[m]].f;
                        if (f.pw <= 0 || f.ph <= 0 || f.preview.size() != size_t(f.pw) * size_t(f.ph))
                            continue;
                        const int w = std::max(1, f.pw * H / f.ph);
                        for (int y = 0; y < H; ++y)
                            for (int x = 0; x < w; ++x)
                                d.preview[size_t(y) * size_t(W) + size_t(x0 + x)] = f.preview[size_t(y * f.ph / H) * size_t(f.pw) + size_t(x * f.pw / w)];
                        x0 += w + gap;
                    }
                }
            }
            d.detail_mm = g.detail;
            d.sure      = g.sure;
            bool fits   = false;
            d.suggested = propose(tools, g.detail, fits);
            d.key       = g.key;
            bool mine   = false;
            const int cur = tool_of(g, &mine);
            d.chosen    = mine ? cur : -1;
            if (cur >= 0)
                std::snprintf(b, sizeof b, "Strich %.1f mm \xC2\xB7 %s T%d", g.detail, mine ? "gew\xC3\xA4hlt" : "Vorschlag", tool_number(cur));
            else if (d.suggested >= 0 && !g.sure)
                std::snprintf(b, sizeof b, "Strich %.1f mm \xC2\xB7 unsicher, bitte w\xC3\xA4hlen", g.detail);
            else
                std::snprintf(b, sizeof b, "Strich %.1f mm \xC2\xB7 keine D\xC3\xBCse fein genug", g.detail);
            d.sub = b;
            info.push_back(d);
        }
        std::vector<DetailTool> ti;
        for (const Tool &t : tools)
            ti.push_back({t.index, t.nozzle, t.colour});
        bool same = info.size() == g_info.size() && ti.size() == g_tools.size();
        for (size_t i = 0; same && i < info.size(); ++i)
            same = info[i].key == g_info[i].key && info[i].chosen == g_info[i].chosen && info[i].suggested == g_info[i].suggested && info[i].sub == g_info[i].sub &&
                   info[i].preview == g_info[i].preview;
        for (size_t i = 0; same && i < ti.size(); ++i)
            same = ti[i].nozzle == g_tools[i].nozzle && ti[i].colour == g_tools[i].colour;
        if (!same) { g_info.swap(info); g_tools.swap(ti); ++g_rev; }
        if (g_selected >= int(g_info.size())) g_selected = -1;
    }
    // what "Werkzeuge zuweisen" paints for the details
    std::vector<DetailPaint> paints;
    for (const Group &g : groups) {
        const int t = tool_of(g);
        if (t < 0)
            continue;
        for (size_t m : g.members) {
            const ReliefFeature &f = rows[m].f;
            DetailPaint d;
            d.object   = rows[m].oi;
            d.origin   = Vec3d(f.corner[0][0], f.corner[0][1], f.corner[0][2]);
            d.e1       = Vec3d(f.corner[1][0], f.corner[1][1], f.corner[1][2]) - d.origin;
            d.e2       = Vec3d(f.corner[2][0], f.corner[2][1], f.corner[2][2]) - d.origin;
            d.engraved = f.engraved;
            d.height   = f.height;
            d.tool     = t;
            paints.push_back(d);
        }
    }
    // purposes of all parts on the plate
    double area[PURPOSE_COUNT] = {};
    int    counts[PURPOSE_COUNT] = {};
    double finest = 0.;
    for (size_t oi = 0; oi < model->objects.size(); ++oi) {
        const ModelObject &o  = *model->objects[oi];
        int                ii = -1;
        for (size_t i = 0; i < o.instances.size() && ii < 0; ++i)
            if (plate->contain_instance(int(oi), int(i)))
                ii = int(i);
        if (ii < 0)
            continue;
        for (const Segmentation &s : segmentation_of(o, size_t(ii)).volumes) {
            for (int k = 0; k < PURPOSE_COUNT; ++k)
                area[k] += s.area[k];
            counts[int(Purpose::Text)] += int(s.texts.size());
            counts[int(Purpose::Logo)] += int(s.logos.size());
            counts[int(Purpose::Hole)] += int(s.holes.size());
            counts[int(Purpose::Fillet)] += int(s.fillets.size());
            const double f = s.finest_stroke();
            if (f > 0. && (finest == 0. || f < finest))
                finest = f;
        }
    }
    bool any_purpose = false;
    for (Purpose p : PURPOSES)
        any_purpose |= area[int(p)] > 0.;
    if (groups.empty() && !any_purpose)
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
    for (const Group &g : groups) {
      ++n;
      const int cur = tool_of(g);
      for (size_t m : g.members) {
        const Row &r = rows[m];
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
        const ImU32 gold = sel ? IM_COL32(80, 200, 255, 255) : g.sure ? IM_COL32(224, 176, 32, 255) : IM_COL32(150, 150, 150, 255); // not sure: grey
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
    }

    // list, bottom right
    const float width = 330.f * sc;
    imgui.set_next_window_pos(float(vp[2]) - 12.f * sc, float(vp[3]) - bottom_margin, ImGuiCond_Always, 1.f, 1.f);
    imgui.set_next_window_size(width, 0.f, ImGuiCond_Always);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, 10.f * sc);
    ImGui::PushStyleColor(ImGuiCol_WindowBg, ImVec4(.12f, .15f, .16f, .93f));
    ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(.93f, .95f, .95f, 1.f));
    imgui.begin(std::string("##D5XDetails"), ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoResize | ImGuiWindowFlags_NoTitleBar | ImGuiWindowFlags_NoCollapse | ImGuiWindowFlags_NoSavedSettings);
    if (any_purpose) {
        // one row per purpose: its colour, what was found, and the tool (nozzle) it is printed with
        ImGui::TextColored(ImVec4(1.f, .85f, .3f, 1.f), "Zwecke");
        ImGui::SameLine(width * 0.47f);
        if (ImGui::Checkbox("farbig anzeigen##zweckfarben", &g_show_purposes)) {
            store_show_purposes();
            canvas.set_as_dirty();
        }
        if (ImGui::IsItemHovered())
            ImGui::SetTooltip("Jedes Dreieck in der Farbe seines Zwecks, wie im Prüfstand.");
        ImGui::Separator();
        for (Purpose p : PURPOSES) {
            const int k = int(p);
            if (area[k] <= 0.)
                continue;
            const ImVec2 pos = ImGui::GetCursorScreenPos();
            ImGui::GetWindowDrawList()->AddRectFilled(ImVec2(pos.x, pos.y + 3.f * sc), ImVec2(pos.x + 14.f * sc, pos.y + 17.f * sc), colour_of(purpose_colour(p)), 3.f * sc);
            ImGui::Dummy(ImVec2(18.f * sc, 0.f));
            ImGui::SameLine();
            if (counts[k] > 0)
                ImGui::Text("%s  %d×, %.0f mm²", purpose_name(p), counts[k], area[k]);
            else
                ImGui::Text("%s  %.0f mm²", purpose_name(p), area[k]);
            const int  cur  = purpose_tool(p, tools, finest);
            const bool auto_ = g_purpose_tool[k] == -2;
            char       preview[96];
            if (cur >= 0)
                std::snprintf(preview, sizeof preview, "T%d  Düse %.2g mm%s", tool_number(cur), tools[size_t(cur)].nozzle, auto_ ? "  (Vorschlag)" : "");
            else
                std::snprintf(preview, sizeof preview, "Filament des Teils%s", auto_ ? "  (Vorschlag)" : "");
            ImGui::SameLine(width * 0.47f);
            ImGui::SetNextItemWidth(width * 0.5f);
            char id[32];
            std::snprintf(id, sizeof id, "##zweck%d", k);
            if (ImGui::BeginCombo(id, preview)) {
                if (ImGui::Selectable("Vorschlag", auto_))
                    g_purpose_tool[k] = -2;
                if (ImGui::Selectable("Filament des Teils", g_purpose_tool[k] == -1))
                    g_purpose_tool[k] = -1;
                for (size_t t = 0; t < tools.size(); ++t) {
                    char item[64];
                    const bool coarse = (p == Purpose::Text || p == Purpose::Logo) && finest > 0. && tools[t].nozzle > finest * 0.5 + 1e-6;
                    std::snprintf(item, sizeof item, "T%d  Düse %.2g mm%s", tool_number(int(t)), tools[t].nozzle, coarse ? "  (zu grob)" : "");
                    const ImVec2 ip = ImGui::GetCursorScreenPos();
                    ImGui::GetWindowDrawList()->AddCircleFilled(ImVec2(ip.x + 6.f * sc, ip.y + 9.f * sc), 5.f * sc, colour_of(tools[t].colour));
                    ImGui::Dummy(ImVec2(14.f * sc, 0.f));
                    ImGui::SameLine();
                    if (ImGui::Selectable(item, g_purpose_tool[k] == int(t)))
                        g_purpose_tool[k] = int(t);
                }
                ImGui::EndCombo();
            }
        }
        if (finest > 0.)
            ImGui::TextColored(ImVec4(.65f, .72f, .72f, 1.f), "feinste Strichbreite %.2f mm", finest);
        ImGui::Spacing();
    }
    // A row selects the matching numbered marker. Tool choices stay pending until applied below.
    static bool assistant_open = false;
    if (g_info.empty())
        assistant_open = false;
    else {
        ImGui::TextColored(ImVec4(1.f, .85f, .3f, 1.f), "Düsenvorschläge (%d)", int(g_info.size()));
        if (ImGui::Button(assistant_open ? "Assistent schließen" : "Assistent öffnen")) {
            assistant_open = !assistant_open;
            if (assistant_open && g_selected < 0)
                detail_select(0);
            canvas.set_as_dirty();
        }

        if (assistant_open) {
            if (g_selected < 0)
                detail_select(0);
            const int row = g_selected;
            const auto& detail = g_info[static_cast<size_t>(row)];
            ImGui::Text("Detail %d von %d", row + 1, int(g_info.size()));
            ImGui::TextWrapped("%s", detail.title.c_str());
            const int suggested = detail.suggested;
            const bool fits = suggested >= 0 && suggested < int(tools.size()) &&
                              tools[static_cast<size_t>(suggested)].nozzle <= detail.detail_mm * .5 + 1e-6;
            if (fits) {
                const std::string accept = "T" + std::to_string(tool_number(suggested)) + " übernehmen";
                if (ImGui::Button(accept.c_str())) {
                    detail_set_choice(row, suggested);
                    if (row + 1 < int(g_info.size()))
                        detail_select(row + 1);
                    else
                        assistant_open = false;
                    canvas.set_as_dirty();
                }
                ImGui::SameLine();
            } else {
                ImGui::TextUnformatted("Keine passende Düse gefunden");
            }
            if (ImGui::Button(row + 1 < int(g_info.size()) ? "Weiter" : "Beenden")) {
                if (row + 1 < int(g_info.size()))
                    detail_select(row + 1);
                else
                    assistant_open = false;
                canvas.set_as_dirty();
            }
        }

        const float list_height = std::min(float(g_info.size()), 4.f) * (ImGui::GetFrameHeightWithSpacing() + 2.f);
        if (ImGui::BeginChild("##D5XNozzleSuggestions", ImVec2(0.f, list_height), false)) {
            for (int row = 0; row < int(g_info.size()); ++row) {
                const auto& detail = g_info[static_cast<size_t>(row)];
                const int slot = detail.chosen >= 0 ? detail.chosen : detail.suggested;
                const bool valid = slot >= 0 && slot < int(tools.size());
                const std::string choice = valid ? "T" + std::to_string(tool_number(slot)) : "Wählen";
                ImGui::PushID(row);
                const std::string label = std::to_string(row + 1) + "  " + detail.title;
                if (ImGui::Selectable(label.c_str(), g_selected == row, 0, ImVec2(width * .62f, 0.f))) {
                    detail_select(row);
                    canvas.set_as_dirty();
                }
                if (ImGui::IsItemHovered())
                    ImGui::SetTooltip("%s", detail.sub.c_str());
                ImGui::SameLine(width * .66f);
                ImGui::SetNextItemWidth(width * .26f);
                if (ImGui::BeginCombo("##Tool", choice.c_str())) {
                    if (ImGui::Selectable("Automatischer Vorschlag", detail.chosen < 0)) {
                        detail_set_choice(row, -1);
                        detail_select(row);
                        canvas.set_as_dirty();
                    }
                    for (int i = 0; i < int(tools.size()); ++i) {
                        const double nozzle = tools[static_cast<size_t>(i)].nozzle;
                        const bool fits = nozzle <= detail.detail_mm * .5 + 1e-6;
                        char name[80];
                        std::snprintf(name, sizeof(name), "T%d  %.2g mm%s", tool_number(i), nozzle, fits ? "" : " (zu grob)");
                        if (ImGui::Selectable(name, detail.chosen == i)) {
                            detail_set_choice(row, i);
                            detail_select(row);
                            canvas.set_as_dirty();
                        }
                    }
                    ImGui::EndCombo();
                }
                ImGui::PopID();
            }
        }
        ImGui::EndChild();
    }
    if (ImGui::Button("Werkzeuge zuweisen (einf\xC3\xA4rben)"))
        wxGetApp().CallAfter([tools, finest, paints]() { apply_purposes(tools, finest, paints); });
    if (ImGui::IsItemHovered())
        ImGui::SetTooltip("Bemalt die Dreiecke jedes Zwecks und jedes Details mit seinem Werkzeug.\nOhne eigenes Werkzeug bleibt alles, wie es ist.");
    imgui.end();
    ImGui::PopStyleColor(2);
    ImGui::PopStyleVar();

}

}}} // namespace Slic3r::D5X::Toolheads
