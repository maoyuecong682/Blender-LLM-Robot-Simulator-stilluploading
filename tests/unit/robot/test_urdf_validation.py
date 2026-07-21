"""Validation tests over generic legal and malformed URDF fixtures."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import textwrap
import unittest

from robot.generate_robot_description import build_description, validate
from robot.urdf_parser import parse_urdf


PROJECT_ROOT = Path(__file__).resolve().parents[3]
FIXTURES = PROJECT_ROOT / "tests/fixtures/robots"


class UrdfValidationTest(unittest.TestCase):
    def test_joint_prefix_and_infix_side_are_classified(self):
        from robot.generate_robot_description import semantics

        self.assertEqual(
            semantics("joint_arm_left_shoulder_pitch"),
            {"part": "arm", "side": "left", "role": "arm_shoulder_pitch"},
        )
        self.assertEqual(
            semantics("joint_waist_roll"),
            {"part": "waist", "side": "center", "role": "waist_roll"},
        )
        self.assertEqual(
            semantics("joint_ear_left"),
            {"part": "head", "side": "left", "role": "ear"},
        )

    def test_generic_legal_fixtures_build_descriptions(self):
        expected = {
            "minimal_revolute": (1, "revolute", True),
            "minimal_prismatic": (1, "prismatic", True),
            "minimal_continuous": (1, "continuous", False),
            "non_humanoid": (2, None, None),
        }
        for fixture, (count, joint_type, position_limited) in expected.items():
            with self.subTest(fixture=fixture):
                path = FIXTURES / fixture / "robot.urdf"
                parsed = parse_urdf(path)
                description = build_description(path)
                validate(description)
                self.assertEqual(description["joint_count"], count)
                self.assertEqual(len(parsed["root_links"]), 1)
                if joint_type:
                    joint = next(iter(description["joints"].values()))
                    self.assertEqual(joint["type"], joint_type)
                    self.assertEqual(joint["position_limited"], position_limited)

    def test_non_humanoid_names_fall_back_to_body_center(self):
        description = build_description(FIXTURES / "non_humanoid/robot.urdf")
        for joint in description["joints"].values():
            self.assertEqual(joint["part"], "body")
            self.assertEqual(joint["side"], "center")

    def parse_document(self, body: str):
        with TemporaryDirectory(dir=PROJECT_ROOT / "tests") as directory:
            path = Path(directory) / "invalid.urdf"
            path.write_text(textwrap.dedent(body), encoding="utf-8")
            return parse_urdf(path)

    def test_malformed_urdf_cases_fail_with_clear_errors(self):
        cases = {
            "duplicate link": ("""
                <robot name="x"><link name="a"/><link name="a"/></robot>
            """, "Duplicate URDF link"),
            "unknown child": ("""
                <robot name="x"><link name="a"/><joint name="j" type="fixed">
                <parent link="a"/><child link="missing"/></joint></robot>
            """, "unknown links"),
            "zero axis": ("""
                <robot name="x"><link name="a"/><link name="b"/><joint name="j" type="revolute">
                <parent link="a"/><child link="b"/><axis xyz="0 0 0"/>
                <limit lower="-1" upper="1"/></joint></robot>
            """, "axis cannot be zero"),
            "reversed limits": ("""
                <robot name="x"><link name="a"/><link name="b"/><joint name="j" type="prismatic">
                <parent link="a"/><child link="b"/><limit lower="2" upper="1"/></joint></robot>
            """, "lower limit exceeds"),
            "missing limits": ("""
                <robot name="x"><link name="a"/><link name="b"/><joint name="j" type="revolute">
                <parent link="a"/><child link="b"/></joint></robot>
            """, "requires lower and upper"),
            "bad vector": ("""
                <robot name="x"><link name="a"/><link name="b"/><joint name="j" type="fixed">
                <parent link="a"/><child link="b"/><origin xyz="0 1"/></joint></robot>
            """, "three finite numbers"),
            "multiple roots": ("""
                <robot name="x"><link name="a"/><link name="b"/></robot>
            """, "exactly one root"),
            "cycle": ("""
                <robot name="x"><link name="a"/><link name="b"/>
                <joint name="j1" type="fixed"><parent link="a"/><child link="b"/></joint>
                <joint name="j2" type="fixed"><parent link="b"/><child link="a"/></joint></robot>
            """, "exactly one root"),
            "missing mesh": ("""
                <robot name="x"><link name="a"><visual><geometry>
                <mesh filename="missing.stl"/></geometry></visual></link></robot>
            """, "Mesh file does not exist"),
            "unsupported type": ("""
                <robot name="x"><link name="a"/><link name="b"/><joint name="j" type="mystery">
                <parent link="a"/><child link="b"/></joint></robot>
            """, "Unsupported URDF joint type"),
        }
        for name, (document, message) in cases.items():
            with self.subTest(case=name), self.assertRaisesRegex(ValueError, message):
                self.parse_document(document)

    def test_failed_blender_build_preserves_existing_output_pair(self):
        with TemporaryDirectory(dir=PROJECT_ROOT / "tests") as directory:
            root = Path(directory)
            json_path, blend_path = root / "description.json", root / "scene.blend"
            json_path.write_bytes(b"old-json")
            blend_path.write_bytes(b"old-blend")
            environment = dict(os.environ, BLENDER_BIN="/bin/false")
            result = subprocess.run([
                sys.executable, str(PROJECT_ROOT / "robot/build_robot_assets.py"),
                str(FIXTURES / "minimal_revolute/robot.urdf"),
                "--output-json", str(json_path), "--output-blend", str(blend_path),
            ], cwd=PROJECT_ROOT, env=environment, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(json_path.read_bytes(), b"old-json")
            self.assertEqual(blend_path.read_bytes(), b"old-blend")
            self.assertEqual(list(root.glob(".*.tmp.*")), [])


if __name__ == "__main__":
    unittest.main()
