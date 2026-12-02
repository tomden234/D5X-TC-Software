// D5XSlicer (D5X-TC) - 5-axis module: one call for the whole analysis (used by the tab and the CLI).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "FiveAxis.hpp"

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

void reverify(Analysis &a, const AnalysisSettings &s, const MachineLimits &limits, ITwinTransport *twin)
{
    VerifySettings vs = s.verify_auto ? verify_settings_for_quality(a.plan.settings.quality) : s.verify_settings;
    precheck(a.plan, limits, a.verdict);
    if (s.verify && twin)
        verify_with_twin(a.mesh, a.plan, *twin, vs, a.verdict);
    else {
        a.verdict.verify = vs;
        for (size_t i = 0; i < a.verdict.segments.size(); ++i) {
            Reason r;
            r.code     = "twin_unavailable";
            r.severity = reason_severity(r.code);
            r.text     = reason_text(r.code);
            r.detail   = s.verify ? "kein Twin-Dienst angegeben" : "Pruefung abgeschaltet";
            r.source   = "slicer";
            r.segment  = int(i);
            a.verdict.segments[i].reasons.push_back(r);
        }
        nominal_keyframes(a.mesh, a.plan, vs, a.verdict);
        finalize_verdict(a.verdict);
    }
}

Analysis run_analysis(const Mesh &part, const AnalysisSettings &s, const MachineLimits &limits, ITwinTransport *twin)
{
    Analysis a;
    a.mesh = part;
    if (s.orient) {
        OrientSettings os = s.orient_settings;
        os.threshold_deg  = s.planner.threshold_deg;
        os.tilt_enabled   = s.planner.tilt_enabled;
        a.orient          = auto_orient(part, s.orient_mode, os, limits);
        if (a.orient.improved) {
            a.mesh                = apply_orientation(part, a.orient.best.R);
            a.orientation_applied = true;
        }
    }
    OverhangSettings os;
    os.threshold_deg = s.planner.threshold_deg;
    a.overhang       = analyse_overhangs(a.mesh, os);
    a.plan           = plan_tilts(a.mesh, s.planner, limits);
    reverify(a, s, limits, twin);
    return a;
}

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
