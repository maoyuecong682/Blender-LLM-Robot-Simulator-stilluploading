"""Register the Robot Control panel in the current Blender session."""

from __future__ import annotations

from pathlib import Path
import importlib
import sys

import bpy


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ui import robot_control_panel


def main() -> None:
    global robot_control_panel
    # Text Editor > Run Script reuses sys.modules in the current Blender process.
    # Remove any registered older panel before reloading this source file.
    if hasattr(bpy.types.Scene, "robot_control"):
        robot_control_panel.unregister()
    robot_control_panel = importlib.reload(robot_control_panel)
    robot_control_panel.register()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.show_region_ui = True
                # Solid shading renders image-screen planes as plain gray.
                # Material Preview displays the PNG textures and emission.
                area.spaces.active.shading.type = "MATERIAL"
    print("Robot Control ready: 3D Viewport > sidebar (N) > Robot")


if __name__ == "__main__":
    main()
