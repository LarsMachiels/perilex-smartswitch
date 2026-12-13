"""Zet een 3MF-bestand (Fusion 360, Bambu Studio, PrusaSlicer) om naar een binaire STL.

Gebruik: python 3mf2stl.py invoer.3mf uitvoer.stl
Volgt componenten en transformaties, ook naar losse modelbestanden in het archief.
"""
import re
import struct
import sys
import zipfile
import xml.etree.ElementTree as ET

import numpy as np

NS3 = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
NSP = "{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}"


def mat(t):
    if not t:
        return np.eye(4)
    v = [float(x) for x in t.split()]
    m = np.eye(4)
    m[:3, :3] = np.array(v[:9]).reshape(4 - 1, 3)          # rijen: m00 m01 m02 / m10.. / m20..
    m[3, :3] = v[9:12]
    return m.T                                             # kolomvector-vorm: p' = M @ p


def load(z):
    models = {}
    for n in z.namelist():
        if n.endswith(".model"):
            models["/" + n] = ET.fromstring(z.read(n))
    return models


def objects(models):
    objs = {}
    for path, root in models.items():
        for o in root.iter(NS3 + "object"):
            objs[(path, o.get("id"))] = o
    return objs


def collect(objs, path, oid, m, out):
    o = objs[(path, oid)]
    mesh = o.find(NS3 + "mesh")
    if mesh is not None:
        v = np.array([[float(x.get("x")), float(x.get("y")), float(x.get("z"))]
                      for x in mesh.find(NS3 + "vertices")])
        t = np.array([[int(x.get("v1")), int(x.get("v2")), int(x.get("v3"))]
                      for x in mesh.find(NS3 + "triangles")])
        vh = np.c_[v, np.ones(len(v))] @ m.T
        out.append(vh[:, :3][t])
    comps = o.find(NS3 + "components")
    if comps is not None:
        for c in comps:
            p = c.get(NSP + "path") or path
            collect(objs, p, c.get("objectid"), m @ mat(c.get("transform")), out)


def convert(src, dst):
    z = zipfile.ZipFile(src)
    models = load(z)
    objs = objects(models)
    main = "/3D/3dmodel.model"
    out = []
    for it in models[main].find(NS3 + "build"):
        collect(objs, main, it.get("objectid"), mat(it.get("transform")), out)
    tri = np.concatenate(out)
    tri[:, :, :] -= tri.reshape(-1, 3).min(axis=0)        # op het printbed (0,0,0)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    with open(dst, "wb") as f:
        f.write(b"MoreSense SmartSwitch".ljust(80, b" "))
        f.write(struct.pack("<I", len(tri)))
        rec = np.zeros(len(tri), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
        rec["n"], rec["v"] = n, tri
        f.write(rec.tobytes())
    size = tri.reshape(-1, 3).max(axis=0)
    print(f"{dst}: {len(tri)} driehoeken, {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} mm")


if __name__ == "__main__":
    convert(sys.argv[1], sys.argv[2])
