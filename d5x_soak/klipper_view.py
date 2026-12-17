# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compatibility entry point for the manually started Moonraker viewer."""

import sys

from d5x_twin import klipper_view

if __name__ == "__main__":
    sys.exit(klipper_view.main())

sys.modules[__name__] = klipper_view
