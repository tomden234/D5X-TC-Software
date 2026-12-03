// D5XSlicer (D5X-TC) - AP3: theme of OrcaSlicer's embedded web pages (start page, guide, project page).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <string>

class wxWebView;

namespace Slic3r { namespace D5X { namespace Theme {

// Adds resources/d5x/web/d5x.js as a document start script. It only acts on local (file:) pages.
void add_web_theme(wxWebView *view);

// Commands of the start page cards ("d5x_open_tab:<page name>"). Returns true when the command was handled.
bool handle_web_command(const std::string &command);

}}} // namespace Slic3r::D5X::Theme
