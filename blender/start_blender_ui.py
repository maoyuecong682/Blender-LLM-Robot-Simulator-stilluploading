"""Register the Robot Control panel in the current Blender session."""

from __future__ import annotations

from pathlib import Path
import importlib
import sys

import bpy


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ui import motion_authoring_operators, motion_authoring_panel, robot_control_panel
from behavior.blender_runtime import create_blender_closed_loop_node


_CLOSED_LOOP_NODE = None


def main() -> None:
    global motion_authoring_operators, motion_authoring_panel, robot_control_panel
    global _CLOSED_LOOP_NODE
    # Text Editor > Run Script reuses sys.modules in the current Blender process.
    # Remove any registered older panel before reloading this source file.
    if hasattr(bpy.types.Scene, "motion_authoring"):
        motion_authoring_panel.unregister()
        motion_authoring_operators.unregister()
    if hasattr(bpy.types.Scene, "robot_control"):
        robot_control_panel.unregister()
    robot_control_panel = importlib.reload(robot_control_panel)
    motion_authoring_operators = importlib.reload(motion_authoring_operators)
    motion_authoring_panel = importlib.reload(motion_authoring_panel)
    robot_control_panel.register()
    motion_authoring_operators.register()
    motion_authoring_panel.register()
    _CLOSED_LOOP_NODE = create_blender_closed_loop_node(
        robot_control_panel.session().joint_controller
    )
    _CLOSED_LOOP_NODE.register_timer(bpy.app.timers.register)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.show_region_ui = True
                # Solid shading renders image-screen planes as plain gray.
                # Material Preview displays the PNG textures and emission.
                area.spaces.active.shading.type = "MATERIAL"
    print(
        "Robot Control ready: 3D Viewport > sidebar (N) > Robot / Motion Authoring; "
        "closed-loop node ready: runtime/node_command.json -> runtime/node_status.json"
    )


if __name__ == "__main__":
    main()
