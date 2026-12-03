// D5XSlicer (D5X-TC) - AP3 web theme, see WebTheme.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "WebTheme.hpp"

#include "d5x/MachineFeatures.hpp"

#include "libslic3r/Utils.hpp"
#include "slic3r/GUI/GUI.hpp"
#include "slic3r/GUI/GUI_App.hpp"
#include "slic3r/GUI/MainFrame.hpp"
#include "slic3r/GUI/Notebook.hpp"

#include <boost/filesystem/path.hpp>
#include <boost/log/trivial.hpp>
#include <boost/nowide/fstream.hpp>
#include <nlohmann/json.hpp>

#include <wx/webview.h>

#include <iterator>

namespace Slic3r { namespace D5X { namespace Theme {

namespace {

std::string read_file(const std::string &path)
{
    boost::nowide::ifstream f(path, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>());
}

bool replace_once(std::string &text, const std::string &from, const std::string &to)
{
    const size_t pos = text.find(from);
    if (pos == std::string::npos)
        return false;
    text.replace(pos, from.size(), to);
    return true;
}

// Empty when a file is missing or broken; the pages then keep Orca's colours.
std::string build_script()
{
    std::string          js     = read_file(resources_dir() + "/d5x/web/d5x.js");
    const nlohmann::json tokens = nlohmann::json::parse(read_file(resources_dir() + "/d5x/themes/d5x_theme.json"), nullptr, false);
    if (js.empty() || tokens.is_discarded() || !tokens.is_object() || !tokens.contains("color")) {
        BOOST_LOG_TRIVIAL(warning) << "D5X: web theme not loaded";
        return {};
    }
    const std::string fonts = GUI::into_u8(GUI::file_url_from_path(boost::filesystem::path(resources_dir()) / "d5x/fonts"));
    if (!replace_once(js, "/*D5X_COLORS*/{}", tokens["color"].dump()) || !replace_once(js, "/*D5X_FONTS*/\"\"", nlohmann::json(fonts).dump()) ||
        !replace_once(js, "/*D5X_TILTING*/false", MachineFeatures::current().tilting() ? "true" : "false"))
        return {};
    return js;
}

} // namespace

void add_web_theme(wxWebView *view)
{
    static const wxString script = wxString::FromUTF8(build_script());
    if (view && !script.empty())
        view->AddUserScript(script, wxWEBVIEW_INJECT_AT_DOCUMENT_START);
}

bool handle_web_command(const std::string &command)
{
    static const std::string prefix = "d5x_open_tab:";
    if (command.compare(0, prefix.size(), prefix) != 0)
        return false;
    const wxString page = wxString::FromUTF8(command.substr(prefix.size()));
    GUI::wxGetApp().CallAfter([page] {
        GUI::MainFrame *frame = GUI::wxGetApp().mainframe;
        if (frame && frame->m_tabpanel && frame->m_tabpanel->FindPageByName(page) != wxNOT_FOUND)
            frame->select_tab(page);
    });
    return true;
}

}}} // namespace Slic3r::D5X::Theme
