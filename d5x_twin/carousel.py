"""Offline V22 design study using the Twin's Bau 7 meshes. No motion commands."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import trimesh as tm
import fcl
from .geometry import _bvh

from .kinematics import Kinematics
from .machine import load_machine
from .geometry import body_transforms, reference_state


def meshes(cache):
    parts = json.loads((cache / "parts.json").read_text(encoding="utf8"))
    for body in ("static", "shell", "head"):
        with np.load(cache / "bodies" / (body + ".npz")) as data:
            vertices, faces = data["full_v"], data["full_f"]
            start = 0
            for part in parts:
                if part["body"] != body:
                    continue
                end = start + part["triangles"]
                idx, local = np.unique(faces[start:end], return_inverse=True)
                yield part, tm.Trimesh(vertices[idx], local.reshape(-1, 3), process=False)
                start = end
            assert start == len(faces), body


def pose(angle, xyz):
    transform = tm.transformations.rotation_matrix(math.radians(angle), [0, 0, 1])
    transform[:3, 3] = xyz
    return transform


def ring(radius, angle):
    return pose(angle, [0, -390, 520]) @ pose(0, [0, radius, 0])


class Obstacles:
    def __init__(self):
        self.items = {}

    def add_object(self, name, mesh, transform=None):
        pose_matrix = np.eye(4) if transform is None else transform
        self.items[name] = fcl.CollisionObject(shape(mesh), fcl.Transform(pose_matrix[:3,:3], pose_matrix[:3,3]))


def shape(mesh):
    if not hasattr(mesh, "_collision"):
        mesh._collision = _bvh(mesh.vertices, mesh.faces)
    return mesh._collision


def inspect(cache):
    kin = Kinematics(load_machine())
    ref = reference_state(kin)
    docks = [[t["dock"][k] for k in ("x", "y", "z_tip")] for t in kin.m.raw["tools"] if "dock" in t]
    groups = {}
    for part, mesh in meshes(cache):
        name = part["name"]
        if part["body"] == "head":
            key = "Kopf"
        elif part["group"] == "Docks":
            if not name.endswith("_T0"):
                continue
            key = "Werkzeug" if name == "Werkzeug_T0" else "Halter"
            mesh.apply_translation(-np.array(docks[0]))
        elif part["group"] in ("Filamentweg", "Filament"):
            continue
        else:
            key = part["group"]
        groups.setdefault(key, []).append(mesh)
    models = {k: tm.util.concatenate(v) for k, v in groups.items()}
    head = models.pop("Kopf")
    tool = models.pop("Werkzeug")
    holder = models.pop("Halter")
    fixed = Obstacles()
    for name, mesh in models.items():
        fixed.add_object(name, mesh)
    slot = tm.util.concatenate([tool, holder])
    print(slot.bounds, flush=True)
    results = []
    for radius in (0, 90, 115, 135, 160):
        linear = radius == 0
        def location(i):
            return pose(0, docks[i]) if linear else ring(radius, i * 36)
        contacts = set()
        def check(manager, mesh, matrix, label, ignore=()):
            obj = fcl.CollisionObject(shape(mesh), fcl.Transform(matrix[:3,:3], matrix[:3,3]))
            for name, obstacle in manager.items.items():
                tag = label + " / " + name
                if name in ignore or tag in contacts:
                    continue
                if fcl.collide(obj, obstacle, fcl.CollisionRequest(), fcl.CollisionResult()):
                    contacts.add(tag)
        if not linear:
            adjacent = Obstacles()
            adjacent.add_object("Nachbar", slot, transform=location(1))
            check(adjacent, slot, location(0), "Dock")
            for angle in range(0, 360, 2):
                check(fixed, slot, ring(radius, angle), "Drehung")
            rotor = tm.creation.cylinder(radius=radius-35, height=8, sections=96)
            check(fixed, rotor, pose(0, [0, -390, 573]), "Träger")
        for index in (range(10) if linear else [0]):
            if linear and index == 4:
                continue
            others = Obstacles()
            for j in range(10):
                if j != index and not (linear and j == 4):
                    others.add_object("T%d" % j, slot, transform=location(j))
            others.add_object("Eigenes Dock", holder, transform=location(index))
            for distance in range(0, 126, 5):
                point = location(index)[:3, 3] + [0, distance, 0]
                state = kin.state(point, tool=index)
                rotation, offset = body_transforms(ref, state, kin.m.arm_names)["head"]
                matrix = np.eye(4)
                matrix[:3, :3], matrix[:3, 3] = rotation, offset
                check(fixed, head, matrix, "Kopf")
                check(others, head, matrix, "Anfahrt", ["Eigenes Dock"] if distance == 0 else [])
                for arm, (a, b) in enumerate(zip(state.head.Bw, state.head.top)):
                    rod = tm.creation.cylinder(radius=5, segment=[a, b], sections=12)
                    check(others, rod, np.eye(4), "Arm")
        lengths, gaps, bends = [], [], []
        for angle in ([0] if linear else range(-180, 181, 6)):
            paths = []
            for i in range(10):
                if linear and i in (4, 5):
                    continue
                start = np.array([(-206.5 + 15*i) if i < 5 else (146.5 + 15*(i-5)), -263, 1140])
                end = (location(i) if linear else ring(radius, angle + i*36))[:3, 3] + [0, 0, 205]
                t = np.linspace(0, 1, 81)[:, None]
                path = start + (end-start)*(3*t*t-2*t**3)
                path[:, 2] = np.linspace(start[2], end[2], len(t))
                paths.append(path)
                lengths.append(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
                v = np.gradient(path, axis=0)
                curvature = np.linalg.norm(np.cross(v, np.gradient(v, axis=0)), axis=1) / np.linalg.norm(v, axis=1)**3
                bends.append(1/max(curvature.max(), 1e-10))
            for i, path in enumerate(paths):
                for other in paths[:i]:
                    gaps.append(np.linalg.norm(path-other, axis=1).min())
        results.append(dict(radius=radius, hits=sorted(contacts), gap=round(min(gaps), 2),
                            bend=round(min(bends), 1), length=[round(min(lengths)), round(max(lengths))]))
        print(results[-1], flush=True)
    return dict(results=results, docks=docks, bounds=slot.bounds.tolist())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = inspect(args.cache)
    template = Path(__file__).with_name("carousel.html").read_text(encoding="utf8")
    args.output.write_text(template.replace("/*DATA*/", json.dumps(data)), encoding="utf8")
