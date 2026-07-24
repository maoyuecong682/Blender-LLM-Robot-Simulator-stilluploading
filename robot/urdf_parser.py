"""Small, dependency-free URDF parser with structural validation."""

from __future__ import annotations

import math
from pathlib import Path
import xml.etree.ElementTree as ET


SCALAR_JOINT_TYPES = {"revolute", "continuous", "prismatic"}
KNOWN_JOINT_TYPES = SCALAR_JOINT_TYPES | {"fixed", "planar", "floating"}


def vector(element: ET.Element | None, attribute: str, default: str) -> list[float]:
    raw = default if element is None else element.get(attribute, default)
    try:
        values = [float(part) for part in raw.split()]
    except (AttributeError, ValueError) as error:
        raise ValueError(f"Invalid {attribute} vector: {raw!r}") from error
    if len(values) != 3 or not all(math.isfinite(value) for value in values):
        raise ValueError(f"{attribute} must contain three finite numbers: {raw!r}")
    return values


def origin(element: ET.Element | None) -> dict[str, list[float]]:
    return {"xyz": vector(element, "xyz", "0 0 0"), "rpy": vector(element, "rpy", "0 0 0")}


def _required_name(element: ET.Element, kind: str) -> str:
    name = element.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"URDF {kind} is missing a non-empty name")
    return name


def _unique(elements: list[ET.Element], kind: str) -> list[tuple[str, ET.Element]]:
    result, seen = [], set()
    for element in elements:
        name = _required_name(element, kind)
        if name in seen:
            raise ValueError(f"Duplicate URDF {kind} name: {name}")
        seen.add(name)
        result.append((name, element))
    return result


def _link_reference(joint: ET.Element, field: str, joint_name: str) -> str:
    element = joint.find(field)
    value = None if element is None else element.get("link")
    if not isinstance(value, str) or not value:
        raise ValueError(f"Joint {joint_name} is missing {field} link")
    return value


def _validate_tree(link_names: set[str], joints: list[dict]) -> list[str]:
    children = [joint["child"] for joint in joints]
    if len(children) != len(set(children)):
        raise ValueError("A URDF link cannot be the child of multiple joints")
    roots = sorted(link_names - set(children))
    if len(roots) != 1:
        raise ValueError(f"URDF must contain exactly one root link; found {roots}")
    adjacency = {name: [] for name in link_names}
    for joint in joints:
        adjacency[joint["parent"]].append(joint["child"])
    visited, active = set(), set()

    def visit(name: str) -> None:
        if name in active:
            raise ValueError(f"URDF joint hierarchy contains a cycle at {name}")
        if name in visited:
            return
        active.add(name)
        for child in adjacency[name]:
            visit(child)
        active.remove(name)
        visited.add(name)

    visit(roots[0])
    if visited != link_names:
        raise ValueError(f"URDF contains disconnected links: {sorted(link_names - visited)}")
    return roots


def _mimic(element: ET.Element | None, joint_name: str) -> dict | None:
    if element is None:
        return None
    source = element.get("joint")
    if not isinstance(source, str) or not source:
        raise ValueError(f"Joint {joint_name} mimic is missing source joint")
    result = {"joint": source}
    for key, default in (("multiplier", 1.0), ("offset", 0.0)):
        raw = element.get(key)
        try:
            value = default if raw is None else float(raw)
        except ValueError as error:
            raise ValueError(
                f"Joint {joint_name} has invalid mimic {key}: {raw!r}"
            ) from error
        if not math.isfinite(value):
            raise ValueError(f"Joint {joint_name} mimic {key} must be finite")
        result[key] = value
    return result


def _validate_mimics(joints: list[dict]) -> None:
    by_name = {joint["name"]: joint for joint in joints}
    for joint in joints:
        mimic = joint["mimic"]
        if mimic is None:
            continue
        source = mimic["joint"]
        if source not in by_name:
            raise ValueError(
                f"Joint {joint['name']} mimics unknown joint: {source}"
            )
        if source == joint["name"]:
            raise ValueError(f"Joint {joint['name']} cannot mimic itself")
        if joint["type"] not in SCALAR_JOINT_TYPES:
            raise ValueError(f"Non-scalar joint {joint['name']} cannot mimic another joint")
        if by_name[source]["type"] not in SCALAR_JOINT_TYPES:
            raise ValueError(
                f"Joint {joint['name']} cannot mimic non-scalar joint {source}"
            )

    for name in by_name:
        seen = set()
        current = name
        while by_name[current]["mimic"] is not None:
            if current in seen:
                raise ValueError(f"URDF mimic relationship contains a cycle at {current}")
            seen.add(current)
            current = by_name[current]["mimic"]["joint"]


def parse_urdf(urdf_path: Path) -> dict:
    """Return validated links and joints needed by build and control tools."""
    urdf_path = Path(urdf_path).resolve()
    root = ET.parse(urdf_path).getroot()
    if root.tag != "robot":
        raise ValueError(f"URDF root element must be <robot>, got <{root.tag}>")
    robot_name = _required_name(root, "robot")
    link_elements = _unique(root.findall("link"), "link")
    if not link_elements:
        raise ValueError("URDF must contain at least one link")
    link_names = {name for name, _ in link_elements}

    links = []
    for name, link_xml in link_elements:
        visuals = []
        for visual_xml in link_xml.findall("visual"):
            mesh_xml = visual_xml.find("geometry/mesh")
            if mesh_xml is None:
                continue
            filename = mesh_xml.get("filename")
            if not filename:
                raise ValueError(f"Link {name} visual mesh is missing filename")
            if filename.startswith("package://"):
                raise ValueError(f"package:// mesh paths are not supported: {filename}")
            mesh_path = (urdf_path.parent / filename).resolve()
            if not mesh_path.is_file():
                raise ValueError(f"Mesh file does not exist: {filename}")
            visuals.append({
                "mesh": filename,
                "scale": vector(mesh_xml, "scale", "1 1 1"),
                "origin": origin(visual_xml.find("origin")),
            })
        links.append({"name": name, "visuals": visuals})

    joints = []
    for name, joint_xml in _unique(root.findall("joint"), "joint"):
        joint_type = joint_xml.get("type")
        if joint_type not in KNOWN_JOINT_TYPES:
            raise ValueError(f"Unsupported URDF joint type: {joint_type!r}")
        parent = _link_reference(joint_xml, "parent", name)
        child = _link_reference(joint_xml, "child", name)
        if parent not in link_names or child not in link_names:
            raise ValueError(f"Joint {name} references unknown links: parent={parent}, child={child}")
        if parent == child:
            raise ValueError(f"Joint {name} cannot connect a link to itself")
        axis = vector(joint_xml.find("axis"), "xyz", "1 0 0")
        if joint_type in SCALAR_JOINT_TYPES and not any(axis):
            raise ValueError(f"Joint {name} axis cannot be zero")
        limit_xml = joint_xml.find("limit")
        limits = None
        if limit_xml is not None:
            limits = {}
            for key in ("lower", "upper", "effort", "velocity"):
                value = limit_xml.get(key)
                if value is not None:
                    try:
                        number = float(value)
                    except ValueError as error:
                        raise ValueError(f"Joint {name} has invalid {key} limit: {value!r}") from error
                    if not math.isfinite(number):
                        raise ValueError(f"Joint {name} {key} limit must be finite")
                    limits[key] = number
        if joint_type in {"revolute", "prismatic"}:
            if not limits or not {"lower", "upper"} <= limits.keys():
                raise ValueError(f"Joint {name} requires lower and upper limits")
            if limits["lower"] > limits["upper"]:
                raise ValueError(f"Joint {name} lower limit exceeds upper limit")
        joints.append({
            "name": name, "type": joint_type, "parent": parent, "child": child,
            "origin": origin(joint_xml.find("origin")), "axis": axis, "limits": limits,
            "mimic": _mimic(joint_xml.find("mimic"), name),
        })

    _validate_mimics(joints)
    roots = _validate_tree(link_names, joints)
    return {"name": robot_name, "root_links": roots, "links": links, "joints": joints}
