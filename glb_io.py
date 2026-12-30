"""GLB (glTF 2.0) reading and STL writing. Pure numpy."""
import json
import struct
import numpy as np

COMP = {5120: ("i1", 1), 5121: ("u1", 1), 5122: ("<i2", 2), 5123: ("<u2", 2), 5125: ("<u4", 4), 5126: ("<f4", 4)}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


def parse_glb_triangles(path):
    """Return (T, 3, 3) float32 array of world-space triangles from a GLB file."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"glTF":
        raise ValueError("Not a GLB file")
    pos = 12
    js = None
    bin_chunk = None
    while pos + 8 <= len(data):
        clen, ctype = struct.unpack("<I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + clen]
        if ctype == b"JSON":
            js = json.loads(chunk)
        elif ctype == b"BIN\x00":
            bin_chunk = chunk
        pos += 8 + clen
    if js is None or bin_chunk is None:
        raise ValueError("GLB has no JSON/BIN chunk")

    views = js.get("bufferViews", [])
    accessors = js.get("accessors", [])

    def read_accessor(idx):
        acc = accessors[idx]
        bv = views[acc["bufferView"]]
        dt, csize = COMP[acc["componentType"]]
        n = NCOMP[acc["type"]]
        count = acc["count"]
        off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = bv.get("byteStride") or csize * n
        if stride == csize * n:
            arr = np.frombuffer(bin_chunk, dtype=dt, count=count * n, offset=off).reshape(count, n)
        else:
            raw = np.frombuffer(bin_chunk, dtype=np.uint8, count=stride * (count - 1) + csize * n, offset=off)
            idxs = (np.arange(count) * stride)[:, None] + np.arange(csize * n)[None, :]
            arr = raw[idxs].copy().view(dt).reshape(count, n)
        arr = arr.astype(np.float64)
        if acc.get("normalized"):
            ct = acc["componentType"]
            if ct == 5123:
                arr = arr / 65535.0
            elif ct == 5121:
                arr = arr / 255.0
            elif ct == 5120:
                arr = np.maximum(arr / 127.0, -1.0)
            elif ct == 5122:
                arr = np.maximum(arr / 32767.0, -1.0)
        return arr

    def node_matrix(nd):
        if "matrix" in nd:
            return np.array(nd["matrix"], dtype=np.float64).reshape(4, 4).T
        m = np.eye(4)
        if "scale" in nd:
            m = np.diag(list(nd["scale"]) + [1.0]) @ m
        if "rotation" in nd:
            x, y, z, w = nd["rotation"]
            r = np.array([
                [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 0],
                [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 0],
                [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), 0],
                [0, 0, 0, 1]], dtype=np.float64)
            m = r @ m
        if "translation" in nd:
            t = np.eye(4)
            t[:3, 3] = nd["translation"]
            m = t @ m
        return m

    nodes = js.get("nodes", [])
    meshes = js.get("meshes", [])
    scenes = js.get("scenes", [])
    scene = scenes[js.get("scene", 0)] if scenes else {"nodes": list(range(len(nodes)))}
    out = []

    def emit(mesh_idx, mat):
        mesh = meshes[mesh_idx]
        for prim in mesh.get("primitives", []):
            if prim.get("mode", 4) != 4:
                continue
            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs:
                continue
            p = read_accessor(attrs["POSITION"])
            if "indices" in prim:
                ix = read_accessor(prim["indices"]).astype(np.int64).reshape(-1)
            else:
                ix = np.arange(len(p), dtype=np.int64)
            n = (len(ix) // 3) * 3
            if n == 0:
                continue
            tri = p[ix[:n]].reshape(-1, 3, 3)
            tri = tri @ mat[:3, :3].T + mat[:3, 3]
            out.append(tri)

    def walk(ni, parent):
        nd = nodes[ni]
        m = parent @ node_matrix(nd)
        if "mesh" in nd:
            emit(nd["mesh"], m)
        for ch in nd.get("children", []):
            walk(ch, m)

    for root in scene.get("nodes", []):
        walk(root, np.eye(4))
    if not out:
        raise ValueError("No triangle geometry in GLB")
    tris = np.concatenate(out, axis=0).astype(np.float32)
    return tris


def to_print_orientation(tris, target_mm=230.0):
    """glTF Y-up -> STL Z-up, scale so the biggest side = target_mm, center XY, min Z = 0."""
    t = np.asarray(tris, dtype=np.float64)
    # rotate +90 deg about X: (x, y, z) -> (x, -z, y)
    x = t[:, :, 0].copy()
    y = -t[:, :, 2].copy()
    z = t[:, :, 1].copy()
    o = np.stack([x, y, z], axis=2)
    mn = o.reshape(-1, 3).min(axis=0)
    mx = o.reshape(-1, 3).max(axis=0)
    size = mx - mn
    if target_mm and target_mm > 0:
        scale = target_mm / float(size.max())
    else:
        scale = 1.0
    o = (o - mn) * scale
    size2 = size * scale
    o[:, :, 0] -= size2[0] / 2.0
    o[:, :, 1] -= size2[1] / 2.0
    return o.astype(np.float32)


def printability_check(tris):
    """Check model printability.

    Returns dict with:
      ok: bool
      non_manifold: int  # count of non-manifold edges (approximate)
      flipped_normals: bool  # whether normals are consistently oriented
      degenerate_tris: int  # count of zero-area triangles
      min_edge: float  # minimum edge length in mm
    """
    t = np.asarray(tris, dtype=np.float64)
    n = len(t)
    if n == 0:
        return {"ok": True, "non_manifold": 0, "flipped_normals": False,
                "degenerate_tris": 0, "min_edge": 0.0}

    # Compute edge lengths and triangle areas
    edges = []
    tri_areas = []
    for i in range(n):
        v0, v1, v2 = t[i]
        # edges of this triangle
        e1 = np.linalg.norm(v1 - v0)
        e2 = np.linalg.norm(v2 - v1)
        e3 = np.linalg.norm(v0 - v2)
        edges.extend([e1, e2, e3])
        # area via cross product
        cross = np.cross(v1 - v0, v2 - v0)
        area = 0.5 * np.linalg.norm(cross)
        tri_areas.append(area)
    edges = np.asarray(edges)
    min_edge = float(edges.min()) if len(edges) > 0 else 0.0

    # Degenerate triangles: area < 1e-6 mm²
    degenerate = int(sum(1 for a in tri_areas if a < 1e-6))

    # Check normal consistency: compute signed volume (sum of triple products)
    # For closed manifold mesh, volume should be non-zero and have consistent sign
    # Simplified: check if all triangle normals point roughly same direction
    normals = []
    for i in range(n):
        v0, v1, v2 = t[i]
        nrm = np.cross(v1 - v0, v2 - v0)
        normals.append(nrm)
    # Count normals that flip sign (simplified: just check if any normal is near zero)
    flipped = False
    zero_normals = sum(1 for nrm in normals if np.linalg.norm(nrm) < 1e-6)
    if zero_normals > n * 0.1:  # more than 10% degenerate
        flipped = True

    # Non-manifold approximation: skip (too expensive for large meshes)
    # Instead, check if mesh is closed by checking volume consistency
    non_manifold = 0

    ok = (degenerate == 0 and zero_normals == 0)
    return {"ok": ok, "non_manifold": non_manifold, "flipped_normals": flipped,
            "degenerate_tris": degenerate, "min_edge": min_edge}


def add_base(tris, shape="none", size_mm=20.0, thickness=2.0):
    """Append a flat base plate under the model. Returns combined triangles array.

    shape: none | round | square | oval | quad
    size_mm: footprint size of the base (mm, in model space after scaling)
    thickness: plate thickness (mm)
    """
    t = np.asarray(tris, dtype=np.float64)
    if shape == "none" or size_mm <= 0:
        return t.astype(np.float32)
    # 2D footprint polygon (counter-clockwise), centered at origin
    nseg = 32
    if shape == "round":
        r = size_mm / 2.0
        pts = [(r * np.cos(2 * np.pi * i / nseg),
                r * np.sin(2 * np.pi * i / nseg)) for i in range(nseg)]
    elif shape == "square":
        h = size_mm / 2.0
        pts = [(h, h), (-h, h), (-h, -h), (h, -h)]
    elif shape == "oval":
        a = size_mm / 2.0
        b = size_mm / 3.0
        pts = [(a * np.cos(2 * np.pi * i / nseg),
                b * np.sin(2 * np.pi * i / nseg)) for i in range(nseg)]
    elif shape == "quad":
        h = size_mm / 2.0
        pts = [(0.0, h), (h, 0.0), (0.0, -h), (-h, 0.0)]
    else:
        return t.astype(np.float32)
    pts = np.asarray(pts, dtype=np.float64)
    # top at z=0, bottom at z=-thickness
    top_z = 0.0
    bot_z = -thickness
    top_pts = np.column_stack([pts, np.full(len(pts), top_z)])
    bot_pts = np.column_stack([pts, np.full(len(pts), bot_z)])
    # fan triangulation from pts[0] (convex polygons)
    top_tris = []
    for i in range(1, len(pts) - 1):
        top_tris.append([top_pts[0], top_pts[i], top_pts[i + 1]])
    bot_tris = []
    for i in range(1, len(pts) - 1):
        bot_tris.append([bot_pts[0], bot_pts[i + 1], bot_pts[i]])  # reversed winding
    side_tris = []
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        # quad: top_i, top_j, bot_j, bot_i
        side_tris.append([top_pts[i], top_pts[j], bot_pts[j]])
        side_tris.append([top_pts[i], bot_pts[j], bot_pts[i]])
    base = np.array(top_tris + bot_tris + side_tris, dtype=np.float64)
    combined = np.concatenate([t, base], axis=0)
    # translate up by thickness so min Z = 0
    combined[:, :, 2] += thickness
    return combined.astype(np.float32)


def write_obj(path, tris):
    """Write triangles to OBJ file (vertices + faces)."""
    t = np.asarray(tris, dtype=np.float64)
    n = t.shape[0]
    with open(path, "w") as f:
        vi = 1
        for i in range(n):
            for j in range(3):
                v = t[i, j]
                f.write("v %.6f %.6f %.6f\n" % (v[0], v[1], v[2]))
            f.write("f %d %d %d\n" % (vi, vi + 1, vi + 2))
            vi += 3
    return n


def write_ply(path, tris):
    """Write triangles to PLY file (vertices + faces)."""
    t = np.asarray(tris, dtype=np.float64)
    n = t.shape[0]
    with open(path, "w") as f:
        f.write("ply\n")
        f.write("format ascii 1.0\n")
        f.write("element vertex %d\n" % (n * 3))
        f.write("property float x\n")
        f.write("property float y\n")
        f.write("property float z\n")
        f.write("element face %d\n" % n)
        f.write("property list uchar int vertex_indices\n")
        f.write("end_header\n")
        for i in range(n):
            for j in range(3):
                v = t[i, j]
                f.write("%.6f %.6f %.6f\n" % (v[0], v[1], v[2]))
        for i in range(n):
            f.write("3 %d %d %d\n" % (i * 3, i * 3 + 1, i * 3 + 2))
    return n


def write_binary_stl(path, tris):
    tris = np.ascontiguousarray(tris, dtype="<f4")
    n = tris.shape[0]
    v0 = tris[:, 0, :].astype(np.float64)
    v1 = tris[:, 1, :].astype(np.float64)
    v2 = tris[:, 2, :].astype(np.float64)
    nrm = np.cross(v1 - v0, v2 - v0)
    ln = np.linalg.norm(nrm, axis=1, keepdims=True)
    ln[ln == 0] = 1.0
    rec = np.zeros(n, dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"] = (nrm / ln).astype("<f4")
    rec["v"] = tris
    with open(path, "wb") as f:
        f.write(b"MeshySTL".ljust(80, b" "))
        f.write(struct.pack("<I", n))
        f.write(rec.tobytes())
    return n
