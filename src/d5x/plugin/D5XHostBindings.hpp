// D5X: Python plugin host extension `orca.host.d5x` (AP5 KI-Teileerkennung).
// License: AGPL-3.0, same as OrcaSlicer (see LICENSE.txt).
//
// OrcaSlicer's plugin host API (orca.host.*) is read-only. The D5X plugin "Teile erkennen"
// needs exactly one write operation: put the detected parts into the colour painting of a
// model volume. This submodule provides it, registered from PluginHost::RegisterBindings()
// (one marked hook, see docs/d5x/UPSTREAM.md). Compiled only with D5X_ENABLE=ON.
#pragma once

#include <pybind11/pybind11.h>

namespace Slic3r {
namespace D5X {

// Version of the orca.host.d5x API; the plugin checks it before calling.
constexpr int HOST_API_VERSION = 1;

void register_host_bindings(pybind11::module_& host);

} // namespace D5X
} // namespace Slic3r
