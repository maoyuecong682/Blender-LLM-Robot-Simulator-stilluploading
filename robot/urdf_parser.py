"""Small, dependency-free URDF parser shared by project build tools."""

from __future__ import annotations

from pathlib import Path
import xml.etree.ElementTree as ET


def vector(element: ET.Element | None, attribute: str, default: str) -> list[float]:
    value = default if element is None else element.get(attribute, default)
    return [float(part) for part in value.split()]


def origin(element: ET.Element | None) -> dict[str, list[float]]:
    return {
        "xyz": vector(element, "xyz", "0 0 0"),
        "rpy": vector(element, "rpy", "0 0 0"),
    }


##urdf解析入口
def parse_urdf(urdf_path: Path) -> dict:
    """Return the links and joints needed by Blender and description generation."""
    robot = ET.parse(urdf_path).getroot()
    links = []
    for link_xml in robot.findall("link"):
        visuals = []
        for visual_xml in link_xml.findall("visual"):
            mesh_xml = visual_xml.find("geometry/mesh")
            if mesh_xml is None or not mesh_xml.get("filename"):
                continue
            visuals.append(
                {
                    "mesh": mesh_xml.get("filename"),
                    "scale": vector(mesh_xml, "scale", "1 1 1"),
                    "origin": origin(visual_xml.find("origin")),
                }
            )
        links.append({"name": link_xml.get("name"), "visuals": visuals})

    joints = []
    for joint_xml in robot.findall("joint"):
        limit_xml = joint_xml.find("limit")
        limits = None
        if limit_xml is not None:
            limits = {
                key: float(limit_xml.get(key))
                for key in ("lower", "upper", "effort", "velocity")
                if limit_xml.get(key) is not None
            }
        joints.append(
            {
                "name": joint_xml.get("name"),
                "type": joint_xml.get("type"),
                "parent": joint_xml.find("parent").get("link"),
                "child": joint_xml.find("child").get("link"),
                "origin": origin(joint_xml.find("origin")),
                "axis": vector(joint_xml.find("axis"), "xyz", "1 0 0"),
                "limits": limits,
            }
        )

    child_links = {joint["child"] for joint in joints}
    return {
        "name": robot.get("name"),
        "root_links": [link["name"] for link in links if link["name"] not in child_links],
        "links": links,
        "joints": joints,
    }
