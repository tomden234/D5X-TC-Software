// D5X: colour tools dialog (AP4): tool palette T0..T7 and mixed colours, colour reduction to the
// tools (CIEDE2000), slider "colour fidelity <-> fewer tool changes" with change/time/prime estimate,
// mixed colour recipes (OrcaSlicer mixed filament slots) and the tool map export for the printer (G9).
// Copyright (c) 2026 D5X-TC project. License: AGPL-3.0.
//
// Placeholder look (plain wxWidgets controls): the final design comes with AP3 (D2 selection).
#pragma once

#include "d5x/color/ColorPlan.hpp"
#include "d5x/color/ColorJson.hpp"
#include "d5x/color/PaintingBridge.hpp"

#include <wx/dialog.h>

#include <string>
#include <vector>

class wxButton;
class wxCheckBox;
class wxChoice;
class wxListCtrl;
class wxListEvent;
class wxSlider;
class wxSpinCtrl;
class wxSpinCtrlDouble;
class wxStaticText;
class wxImageList;

namespace Slic3r {
class ModelObject;
}

namespace Slic3r { namespace D5X { namespace Color {

class ChangesChart;

class ColorToolsDialog : public wxDialog
{
public:
    explicit ColorToolsDialog(wxWindow *parent);
    ~ColorToolsDialog() override;

    // Entry point (Edit menu): selected objects, or all objects when nothing is selected.
    static void show_dialog(wxWindow *parent);

    // Documentation/test aid: with the environment variable D5X_COLOR_TOOLS_SCREENSHOT=<prefix> the
    // dialog opens by itself once a project with objects is loaded (e.g. a 3MF given on the command
    // line), optionally sets the slider (D5X_COLOR_TOOLS_SLIDER=<0..100>), saves window captures
    // <prefix>_main.png and <prefix>_dialog.png and closes again. Does nothing without the variable.
    static void schedule_screenshot(wxWindow *main_frame);

private:
    struct Source
    {
        int    filament = 0;   // OrcaSlicer filament id (1-based)
        double area     = 0.;  // mm^2
        int    target   = 0;   // filament id it is printed with after "Apply"
    };

    void load_data();
    void build_ui();
    void fill_tools();
    void fill_sources();
    void recompute();
    void update_stats();

    void on_auto_map();
    void on_target_chosen();
    void on_apply();
    void on_add_mix();
    void on_export_tool_map();
    void take_screenshots(const std::string &prefix);

    Rgb8        filament_color(int id) const;
    std::string filament_label(int id) const; // "T3", "M1" or "F12"
    bool        is_tool(int id) const { return id >= 1 && id <= m_tool_count; }
    std::vector<int> target_ids() const;       // tools + mixed slots
    PlanSettings     plan_settings() const;
    void             store_recipes();

    // Model data
    std::vector<int>          m_object_idxs;
    std::vector<ModelObject *> m_objects;
    PaintedScene              m_scene;
    MeshTopology              m_topo;
    std::vector<Rgb8>         m_colors;         // index = filament id (0 unused)
    std::vector<std::string>  m_preset_names;   // index = filament id
    std::vector<std::string>  m_types;          // index = filament id
    std::vector<bool>         m_is_mixed;       // index = filament id
    int                       m_tool_count = 0; // physical filaments used as tools (<= 8)
    std::vector<MixRecipe>    m_mixes;          // OrcaSlicer mixed slots
    MixRecipeDocument         m_recipe_doc;     // D5X metadata (names, targets) from the 3MF
    std::vector<Source>       m_sources;
    double                    m_layer_height = 0.2, m_first_layer_height = 0.2;
    bool                      m_sublayers = false;
    bool                      m_base_every_layer = false;
    PlanResult                m_plan;

    // Widgets
    wxListCtrl       *m_tools_list   = nullptr;
    wxListCtrl       *m_sources_list = nullptr;
    wxImageList      *m_tool_images  = nullptr;
    wxImageList      *m_src_images   = nullptr;
    wxChoice         *m_target_choice = nullptr;
    wxSpinCtrl       *m_max_tools    = nullptr;
    wxCheckBox       *m_use_mixes    = nullptr;
    wxSlider         *m_slider       = nullptr;
    wxStaticText     *m_slider_value = nullptr;
    wxStaticText     *m_stats        = nullptr;
    wxStaticText     *m_info         = nullptr;
    wxSpinCtrlDouble *m_change_time  = nullptr;
    wxSpinCtrl       *m_prime_mg     = nullptr;
    ChangesChart     *m_chart        = nullptr;
};

}}} // namespace Slic3r::D5X::Color
