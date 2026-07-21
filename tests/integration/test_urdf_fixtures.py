"""End-to-end Blender acceptance for structurally different URDF fixtures."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = PROJECT_ROOT / "tests/fixtures/robots"
BLENDER = os.environ.get("BLENDER_BIN") or shutil.which("blender")


@unittest.skipUnless(BLENDER, "Blender executable is unavailable")
class UrdfFixtureBlenderTest(unittest.TestCase):
    def test_generic_fixture_builds_and_moves(self):
        fixtures = ("minimal_revolute", "minimal_prismatic", "minimal_continuous", "non_humanoid")
        for fixture in fixtures:
            with self.subTest(fixture=fixture), TemporaryDirectory(dir=PROJECT_ROOT / "tests") as directory:
                output = Path(directory)
                description, scene = output / "description.json", output / "scene.blend"
                subprocess.run([
                    "python3", "robot/build_robot_assets.py", str(FIXTURES / fixture / "robot.urdf"),
                    "--output-json", str(description), "--output-blend", str(scene),
                ], cwd=PROJECT_ROOT, check=True, capture_output=True, text=True)
                subprocess.run([
                    BLENDER, "--background", "--python-exit-code", "1", str(scene),
                    "--python", "tests/integration/blender/validate_fixture_robot.py", "--",
                    "--description", str(description),
                ], cwd=PROJECT_ROOT, check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
