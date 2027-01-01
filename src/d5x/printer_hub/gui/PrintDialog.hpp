// D5X print dialog (Tom 22.12., choice B): tool row T0-T7 with colour and nozzle, time-lapse and calibration
// switches, "Upload only" / "Print". While the printer prints, "Print" queues the job.
#pragma once

#include "PrinterHubPanel.hpp"
#include "slic3r/GUI/PrintHostDialogs.hpp"

class CheckBox;

namespace Slic3r {
namespace D5X {
namespace hub {
namespace gui {

class PrintDialog : public Slic3r::GUI::PrintHostSendDialog
{
public:
    PrintDialog(const boost::filesystem::path &path, Slic3r::PrintHostPostUploadActions post_actions,
                const wxArrayString &storage_paths, const wxArrayString &storage_names, bool switch_to_device_tab,
                int plate_idx, PrinterNow now);
    void init() override;

    // after ShowModal: write the two switches to the printer (only when printing was chosen)
    void apply_options(const std::string &host, const std::string &api_key) const;
    // "Queue" was chosen: upload without starting, then put the file into Moonraker's queue
    bool queues() const { return m_now.busy && post_upload_action == Slic3r::PrintHostPostUploadAction::StartPrint; }

private:
    int              m_plate_idx;
    PrinterNow       m_now;
    std::vector<int> m_docks; // docks this plate uses
    ::CheckBox      *m_lapse{nullptr};
    ::CheckBox      *m_calibrate{nullptr};
};

} // namespace gui
} // namespace hub
} // namespace D5X
} // namespace Slic3r
