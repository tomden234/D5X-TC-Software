// D5XSlicer (DTC) - tab "Zeichnen": what Moonraker says about the drawing that was sent. No wxWidgets, so it is
// tested in tests/test_printer_hub.cpp. License: GNU Affero General Public License v3 (AGPL-3.0), see LICENSE.txt.
#pragma once

#include <nlohmann/json.hpp>
#include <string>

namespace Slic3r {
namespace D5X {
namespace hub {

// Reply to POST /server/files/upload with print=true. While something else runs, Moonraker only puts the file into the
// queue (print_queued): nothing of the drawing moves, and pause or stop would hit the other job.
struct DrawUpload
{
    enum class Result { started, queued, not_started };
    Result      result = Result::started;
    std::string path; // the drawing's name in print_stats.filename
};

inline DrawUpload draw_upload(const std::string &body, const std::string &file)
{
    DrawUpload out;
    out.path = file;
    try {
        const nlohmann::json reply = nlohmann::json::parse(body);
        if (reply.value("print_queued", false))
            out.result = DrawUpload::Result::queued;
        else if (!reply.value("print_started", true))
            out.result = DrawUpload::Result::not_started;
        if (reply.contains("item"))
            out.path = reply.at("item").value("path", file);
    } catch (const std::exception &) {
        // an answer that cannot be read: the printer accepted the upload, as before
    }
    return out;
}

// Reply to GET /printer/objects/query?print_stats&virtual_sdcard&display_status -> state of the drawing for the page.
// "fremd": the printer's job is not this drawing; then no state is reported and nothing of it may be paused or stopped.
inline nlohmann::json draw_status(const std::string &body, const std::string &drawing)
{
    try {
        const nlohmann::json st    = nlohmann::json::parse(body).at("result").at("status");
        const nlohmann::json stats = st.value("print_stats", nlohmann::json::object());
        if (drawing.empty() || stats.value("filename", "") != drawing)
            return {{"state", ""}, {"fremd", true}};
        const nlohmann::json card  = st.value("virtual_sdcard", nlohmann::json::object());
        const nlohmann::json shown = st.value("display_status", nlohmann::json::object());
        const std::string    state = stats.value("state", "");
        // the message of the display names the pen to put in (M117), after an error the printer's message counts
        const auto &msg = state == "error" || !shown.contains("message") || !shown["message"].is_string() ? stats : shown;
        return {{"state", state},
                {"progress", card.value("progress", 0.0)},
                {"position", card.value("file_position", 0.0)},
                {"message", msg.value("message", "")}};
    } catch (const std::exception &) {
        return {{"fehler", "Die Antwort des Druckers ist nicht lesbar."}};
    }
}

} // namespace hub
} // namespace D5X
} // namespace Slic3r
