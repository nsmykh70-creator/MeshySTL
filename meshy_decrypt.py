"""Decrypt .meshy container to GLB using Meshy's own mesh_loader.wasm via Node.js."""
import os
import shutil
import subprocess
import sys
import tempfile

MAGIC = b"MESHY.AI"


def vendor_dir():
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        d = os.path.join(sys._MEIPASS, "vendor")
        if os.path.isdir(d):
            return d
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")


def find_node():
    v = vendor_dir()
    for name in ("node.exe", "node"):
        p = os.path.join(v, name)
        if os.path.isfile(p):
            return p
    p = shutil.which("node")
    if p:
        return p
    for p in (r"C:\Program Files\nodejs\node.exe", r"C:\Program Files (x86)\nodejs\node.exe"):
        if os.path.isfile(p):
            return p
    raise RuntimeError("Node.js не найден (нужен node.exe рядом с программой или в системе)")


def decrypt_meshy(meshy_path, glb_path, timeout=180):
    """Decrypt a .meshy file into a .glb file. Raises RuntimeError on failure."""
    v = vendor_dir()
    js = os.path.join(v, "mesh_loader.js")
    wasm = os.path.join(v, "mesh_loader.wasm")
    script = os.path.join(v, "decrypt.mjs")
    node = find_node()
    with open(meshy_path, "rb") as f:
        head = f.read(8)
    if head != MAGIC:
        raise RuntimeError("Файл не является моделью Meshy (нет сигнатуры MESHY.AI)")
    if os.path.exists(glb_path):
        try:
            os.remove(glb_path)
        except OSError:
            pass
    res = subprocess.run(
        [node, script, os.path.abspath(meshy_path), os.path.abspath(glb_path),
         "--js", "./mesh_loader.js", "--wasm", "mesh_loader.wasm"],
        cwd=v, capture_output=True, text=True, timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if res.returncode != 0 or not os.path.isfile(glb_path):
        err = (res.stderr or res.stdout or "").strip().splitlines()
        msg = err[-1] if err else "неизвестная ошибка"
        raise RuntimeError("Не удалось расшифровать модель: " + msg)
    return glb_path


def convert_meshy_to_stl(meshy_path, stl_path, target_mm=230.0, preview_size=None,
                         base_shape="none", base_size=20.0, base_thickness=2.0, fmt="stl"):
    """Decrypt .meshy and write STL. Returns info dict with tris count, size_mm, preview image."""
    from glb_io import parse_glb_triangles, to_print_orientation, write_binary_stl, add_base
    import preview as preview_mod

    tmp_dir = tempfile.mkdtemp(prefix="meshy_")
    try:
        glb = os.path.join(tmp_dir, "model.glb")
        decrypt_meshy(meshy_path, glb)
        tris = parse_glb_triangles(glb)
        out = to_print_orientation(tris, target_mm)
        out = add_base(out, base_shape, float(base_size) if base_size else 20.0,
                       thickness=float(base_thickness) if base_thickness else 2.0)
        if fmt.lower() == "obj":
            from glb_io import write_obj
            n = write_obj(stl_path, out)
        elif fmt.lower() == "ply":
            from glb_io import write_ply
            n = write_ply(stl_path, out)
        else:
            n = write_binary_stl(stl_path, out)
        pts = out.reshape(-1, 3)
        size = pts.max(axis=0) - pts.min(axis=0)
        img = preview_mod.render_preview(tris, preview_size or (400, 320))
        return {"triangles": n, "size_mm": (float(size[0]), float(size[1]), float(size[2])),
                "preview": img, "model": preview_mod.PreviewModel(tris)}
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def load_preview_model(meshy_path):
    """Decrypt the model and return PreviewModel for the rotating preview."""
    from glb_io import parse_glb_triangles
    import preview as preview_mod

    tmp_dir = tempfile.mkdtemp(prefix="meshy_")
    try:
        glb = os.path.join(tmp_dir, "model.glb")
        decrypt_meshy(meshy_path, glb)
        tris = parse_glb_triangles(glb)
        return preview_mod.PreviewModel(tris)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def preview_from_meshy(meshy_path, size=(400, 320)):
    """Decrypt and render one preview frame. Returns PIL image."""
    return load_preview_model(meshy_path).render(35.0, size=size)
