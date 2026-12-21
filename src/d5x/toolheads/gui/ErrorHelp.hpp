// D5XSlicer (DTC) - slicing errors in plain words, with cause and a button that applies the fix
// (Tom, issue 17, 2026-12-21: "jede Slicer-Fehlermeldung in Klartext, mit Ursache und konkretem Lösungsvorschlag").
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// NotificationManager::push_validate_error_notification() asks explain() first. An error it does not know keeps
// Orca's own text and its "Jump to" link. Errors are recognised by their message id and option key, never by
// their translated words alone.
#pragma once

#include "libslic3r/PrintBase.hpp"

#include <functional>
#include <string>

class wxEvtHandler;

namespace Slic3r { namespace D5X { namespace Toolheads {

struct ErrorHelp
{
    std::string text;                           // plain words: what, why, what to do (translated, several lines)
    std::string link;                           // the button, e.g. "Apply: outer wall line width 0.32 mm"
    std::function<bool(wxEvtHandler *)> action; // applies the fix
};

// false: not one of the known errors, Orca's text stays
bool explain(const StringObjectException &error, ErrorHelp &out);

}}} // namespace Slic3r::D5X::Toolheads
