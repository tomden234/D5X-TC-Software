#include "PrintDialog.hpp"
#include "HubText.hpp"

#include "d5x/ToolDockIds.hpp"
#include "d5x/toolheads/gui/SpoolBooking.hpp"

#include "libslic3r/GCode/GCodeProcessor.hpp"
#include "libslic3r/PresetBundle.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/I18N.hpp"
#include "slic3r/GUI/PartPlate.hpp"
#include "slic3r/GUI/Plater.hpp"
#include "slic3r/GUI/Widgets/Button.hpp"
#include "slic3r/GUI/Widgets/CheckBox.hpp"
#include "slic3r/GUI/Widgets/Label.hpp"
#include "slic3r/GUI/Widgets/StateColor.hpp"
#include "slic3r/GUI/wxExtensions.hpp"

#include <wx/dcbuffer.h>
#include <wx/image.h>
#include <wx/sizer.h>
#include <wx/statbmp.h>
#include <wx/stattext.h>
#include <wx/textctrl.h>
#include <wx/combobox.h>

#include <algorithm>

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

namespace {

constexpr int PEN_DOCK   = 5; // T5 carries the pen, T4 stays empty (Tom's occupancy)
constexpr int DOCK_COUNT = 10;

struct Card
{
    int      dock;
    wxString nozzle;
    wxColour colour; // invalid: nothing to show
    bool     used;
};

wxWindow *tool_card(wxWindow *parent, const Card &card)
{
    auto *w = new wxWindow(parent, wxID_ANY);
    w->SetMinSize(parent->FromDIP(wxSize(76, 66)));
    w->SetBackgroundStyle(wxBG_STYLE_PAINT);
    w->Bind(wxEVT_PAINT, [w, card](wxPaintEvent &) {
        wxAutoBufferedPaintDC dc(w);
        const wxRect          r = w->GetClientRect();
        dc.SetBackground(wxBrush(StateColor::darkModeColorFor(*wxWHITE)));
        dc.Clear();
        // the tools of this plate have a green frame
        dc.SetPen(wxPen(card.used ? wxColour("#008236") : StateColor::darkModeColorFor(wxColour("#CECECE")), w->FromDIP(card.used ? 2 : 1)));
        dc.SetBrush(*wxTRANSPARENT_BRUSH);
        dc.DrawRoundedRectangle(wxRect(r).Deflate(1), w->FromDIP(6));
        dc.SetTextForeground(StateColor::darkModeColorFor(wxColour("#262E30")));
        auto centred = [&](const wxString &text, int y) {
            dc.DrawText(text, r.x + (r.width - dc.GetTextExtent(text).x) / 2, y);
        };
        dc.SetFont(::Label::Head_13);
        centred(wxString::Format("T%d", card.dock), w->FromDIP(5));
        const wxRect bar(w->FromDIP(8), w->FromDIP(26), r.width - w->FromDIP(16), w->FromDIP(15));
        dc.SetPen(wxPen(StateColor::darkModeColorFor(wxColour("#CECECE"))));
        dc.SetBrush(card.colour.IsOk() ? wxBrush(card.colour) : wxBrush(wxColour("#CECECE"), wxBRUSHSTYLE_BDIAGONAL_HATCH));
        dc.DrawRoundedRectangle(bar, w->FromDIP(3));
        dc.SetFont(::Label::Body_12);
        centred(card.nozzle, w->FromDIP(45));
    });
    return w;
}

wxBitmap thumbnail_bitmap(const ThumbnailData &data, int side)
{
    wxImage image(data.width, data.height);
    image.InitAlpha();
    for (unsigned int r = 0; r < data.height; ++r) {
        const unsigned int row = (data.height - 1 - r) * data.width; // read back from OpenGL: bottom row first
        for (unsigned int c = 0; c < data.width; ++c) {
            const unsigned char *px = data.pixels.data() + 4 * (row + c);
            image.SetRGB(int(c), int(r), px[0], px[1], px[2]);
            image.SetAlpha(int(c), int(r), px[3]);
        }
    }
    return wxBitmap(image.Scale(side, side, wxIMAGE_QUALITY_HIGH));
}

} // namespace

PrintDialog::PrintDialog(const boost::filesystem::path &path, Slic3r::PrintHostPostUploadActions post_actions,
                         const wxArrayString &storage_paths, const wxArrayString &storage_names, bool switch_to_device_tab,
                         int plate_idx, PrinterNow now)
    : PrintHostSendDialog(path, post_actions, wxArrayString(), storage_paths, storage_names, switch_to_device_tab)
    , m_plate_idx(plate_idx)
    , m_now(std::move(now))
{}

void PrintDialog::init()
{
    using Slic3r::GUI::wxGetApp;
    SetTitle(tr("Print") + wxString::FromUTF8(" \xC2\xB7 ") + wxString::FromUTF8(m_path.stem().string()));
    // the file keeps the slicer's name: no name field in this dialog
    txt_filename->SetValue(wxString(m_path.filename().wstring()));
    txt_filename->Hide();
    if (combo_storage != nullptr)
        combo_storage->Hide();
    if (!m_paths.empty())
        m_preselected_storage = m_paths.front();

    auto *plate = wxGetApp().plater()->get_partplate_list().get_plate(m_plate_idx);
    std::vector<int> used; // filament slots of this plate, 0-based
    if (plate != nullptr)
        for (int id : plate->get_extruders(true)) // true: also the tools of colour changes in height
            used.push_back(id - 1);

    auto *columns = new wxBoxSizer(wxHORIZONTAL);

    // left: picture, time, weight, colours
    auto *left = new wxBoxSizer(wxVERTICAL);
    if (plate != nullptr && plate->thumbnail_data.is_valid())
        left->Add(new wxStaticBitmap(this, wxID_ANY, thumbnail_bitmap(plate->thumbnail_data, FromDIP(200))));
    else
        left->AddSpacer(FromDIP(200));
    double grams = 0.;
    for (const auto &[id, g] : Slic3r::D5X::Toolheads::plate_grams(m_plate_idx))
        grams += g;
    double seconds = 0.;
    if (plate != nullptr && plate->is_slice_result_valid() && plate->get_slice_result() != nullptr)
        seconds = plate->get_slice_result()->print_statistics.modes[size_t(PrintEstimatedStatistics::ETimeMode::Normal)].time;
    const int minutes = int(seconds / 60. + 0.5);
    left->Add(new wxStaticText(this, wxID_ANY,
                               wxString::Format(wxString::FromUTF8("%d h %02d min \xC2\xB7 %.0f g \xC2\xB7 %d "), minutes / 60, minutes % 60, grams, int(used.size())) +
                                   tr("colours")),
              0, wxTOP, FromDIP(8));
    columns->Add(left, 0, wxRIGHT, FromDIP(16));

    // right: the ten docks
    auto *right = new wxBoxSizer(wxVERTICAL);
    auto *head  = new wxStaticText(this, wxID_ANY, tr("Tools"));
    head->SetFont(::Label::Head_13);
    right->Add(head, 0, wxBOTTOM, FromDIP(6));
    auto *grid = new wxGridSizer(2, 5, FromDIP(8), FromDIP(8));
    const auto *nozzles = wxGetApp().preset_bundle->printers.get_edited_preset().config.option<ConfigOptionFloats>("nozzle_diameter");
    const auto *colours = wxGetApp().preset_bundle->project_config.option<ConfigOptionStrings>("filament_colour");
    m_docks.clear();
    for (int dock = 0; dock < DOCK_COUNT; ++dock) {
        const int slot = D5X::slot_for_dock(dock);
        Card      card{dock, tr(dock == PEN_DOCK ? "pen" : "empty"), dock == PEN_DOCK ? wxColour("#222222") : wxColour(), false};
        if (slot >= 0) {
            if (nozzles != nullptr && slot < int(nozzles->values.size()))
                card.nozzle = wxString::Format("%g", nozzles->values[slot]);
            if (colours != nullptr && slot < int(colours->values.size()))
                card.colour = wxColour(wxString::FromUTF8(colours->values[slot].substr(0, 7)));
            card.used = std::find(used.begin(), used.end(), slot) != used.end();
            if (card.used)
                m_docks.push_back(dock);
        }
        grid->Add(tool_card(this, card));
    }
    right->Add(grid);

    auto add_switch = [this, right](const wxString &label, bool on, const wxString &hint) {
        auto *row = new wxBoxSizer(wxHORIZONTAL);
        auto *box = new ::CheckBox(this);
        box->SetValue(on);
        row->Add(box, 0, wxALIGN_CENTER_VERTICAL | wxRIGHT, FromDIP(8));
        auto *texts = new wxBoxSizer(wxVERTICAL);
        texts->Add(new wxStaticText(this, wxID_ANY, label));
        if (!hint.empty()) {
            auto *small_text = new wxStaticText(this, wxID_ANY, hint);
            small_text->SetFont(::Label::Body_11);
            texts->Add(small_text);
        }
        row->Add(texts, 1, wxALIGN_CENTER_VERTICAL);
        right->Add(row, 0, wxTOP, FromDIP(12));
        return box;
    };
    if (!m_now.busy) // the switch would change the running print
        m_lapse = add_switch(tr("Time-lapse"), m_now.lapse, {});
    m_calibrate = add_switch(tr("Calibrate for this print"), false, tr("otherwise automatically every 7 days"));
    if (m_now.busy) {
        auto *note = new wxStaticText(this, wxID_ANY,
                                      m_now.unknown ? tr("The printer does not answer. This print is queued and waits until you start it.") :
                                                      tr("The printer is printing. This print is queued and waits until you start it."));
        note->Wrap(FromDIP(400));
        right->Add(note, 0, wxTOP, FromDIP(12));
    }
    columns->Add(right);
    content_sizer->Add(columns);

    auto *upload = add_button(wxID_OK, false, tr("Upload only"));
    upload->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) {
        post_upload_action = Slic3r::PrintHostPostUploadAction::None;
        EndDialog(wxID_OK);
    });
    add_button(wxID_CANCEL, true, _L("Cancel")); // Enter must not start a print
    if (m_post_actions.has(Slic3r::PrintHostPostUploadAction::StartPrint)) {
        auto *print = add_button(wxID_YES, false, m_now.busy ? tr("Queue") : tr("Print"));
        print->Bind(wxEVT_BUTTON, [this](wxCommandEvent &) {
            post_upload_action = Slic3r::PrintHostPostUploadAction::StartPrint;
            EndDialog(wxID_OK);
        });
    }
    finalize();
}

void PrintDialog::apply_options(const std::string &host, const std::string &api_key) const
{
    if (post_upload_action != Slic3r::PrintHostPostUploadAction::StartPrint || m_calibrate == nullptr)
        return;
    set_print_options(host, api_key, m_lapse == nullptr || m_lapse->GetValue() == m_now.lapse ? -1 : int(m_lapse->GetValue()),
                      m_calibrate->GetValue() ? m_docks : std::vector<int>());
}

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
