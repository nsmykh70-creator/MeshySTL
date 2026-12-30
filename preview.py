"""Fast software preview (opaque point splat + z-buffer with lighting) of a triangle mesh."""
import numpy as np
from PIL import Image, ImageDraw

_BG = (244, 247, 251)
_BASE = (96, 138, 196)       # steel blue base color
_LIGHT = np.array([0.32, 0.52, 0.79])
_LIGHT /= np.linalg.norm(_LIGHT)


def rgb(color):
    """Hex string like '#608ac4' or (r, g, b) -> tuple of 3 floats 0..255."""
    if isinstance(color, str):
        c = color.lstrip("#")
        return (float(int(c[0:2], 16)), float(int(c[2:4], 16)), float(int(c[4:6], 16)))
    return tuple(float(v) for v in color)


class PreviewModel:
    """Prepared point cloud with normals for quick re-rendering at any yaw angle."""

    def __init__(self, tris, max_points=500000, seed=1):
        t = np.asarray(tris, dtype=np.float64)
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        ln = np.linalg.norm(n, axis=1)
        ok = ln > 1e-12
        t, n, ln = t[ok], n[ok], ln[ok]
        if len(t) == 0:
            raise ValueError("Пустая модель")
        # glTF Y-up -> Z-up (same as STL): (x, y, z) -> (x, -z, y)
        t = np.stack([t[:, :, 0], -t[:, :, 2], t[:, :, 1]], axis=2)
        n = np.stack([n[:, 0], -n[:, 2], n[:, 1]], axis=1)
        n = n / ln[:, None]
        # random samples on triangles, area weighted
        rng = np.random.default_rng(seed)
        cnt = max(12000, min(max_points, int(len(t) * 2)))
        tri_idx = rng.choice(len(t), size=cnt, p=ln / ln.sum())
        r1 = np.sqrt(rng.random(cnt))
        r2 = rng.random(cnt)
        w0 = 1.0 - r1
        w1 = r1 * (1.0 - r2)
        w2 = r1 * r2
        tv = t[tri_idx]
        pts = tv[:, 0] * w0[:, None] + tv[:, 1] * w1[:, None] + tv[:, 2] * w2[:, None]
        nrm = n[tri_idx]
        center = (pts.min(axis=0) + pts.max(axis=0)) / 2.0
        pts = pts - center
        radius = float(np.sqrt((pts ** 2).sum(axis=1)).max())
        self.pts = pts / radius
        self.nrm = nrm

    def render(self, yaw_deg=0.0, pitch_deg=64.0, size=(400, 320), bg=_BG, base=_BASE, splat=2,
               bed_size_mm=None, target_mm=230.0, bed_color=None,
               base_shape=None, base_size_mm=None, base_color=None):
        """Opaque image of the model turned by yaw_deg around vertical axis.

        splat=2 draws each point as a 2x2 block: solid surface, slower.
        splat=1 draws single pixels: faster, for frames while the model moves.
        """
        W, H = size
        bg = tuple(int(v) for v in rgb(bg))
        base = np.asarray(rgb(base), dtype=np.float64)
        p = self.pts
        n = self.nrm
        a = np.radians(yaw_deg)
        ca, sa = np.cos(a), np.sin(a)
        x1 = p[:, 0] * ca - p[:, 1] * sa
        y1 = p[:, 0] * sa + p[:, 1] * ca
        z1 = p[:, 2]
        nx1 = n[:, 0] * ca - n[:, 1] * sa
        ny1 = n[:, 0] * sa + n[:, 1] * ca
        nz1 = n[:, 2]
        pt = np.radians(pitch_deg)
        cp, sp = np.cos(pt), np.sin(pt)
        # viewer at -Y +Z side: right = x, up = y*sp + z*cp, toward viewer = -y*cp + z*sp
        u = x1
        v = y1 * sp + z1 * cp
        w = -y1 * cp + z1 * sp
        nu = nx1
        nv = ny1 * sp + nz1 * cp
        nw = -ny1 * cp + nz1 * sp
        lit = np.abs(nu * _LIGHT[0] + nv * _LIGHT[1] + nw * _LIGHT[2])
        shade = 0.24 + 0.76 * lit
        sc = 0.92 * (min(W, H) / 2.0)
        px = u * sc + W / 2.0
        py = H / 2.0 - v * sc
        ix0 = np.floor(px).astype(np.int32)
        iy0 = np.floor(py).astype(np.int32)
        zb = np.full((H, W), -1e30)
        for dy in range(splat):
            for dx in range(splat):
                ix = np.clip(ix0 + dx, 0, W - 1)
                iy = np.clip(iy0 + dy, 0, H - 1)
                np.maximum.at(zb, (iy, ix), w)
        mask = zb > -1e29
        if not mask.any():
            return Image.new("RGB", size, bg)
        col = np.zeros((H, W, 3), dtype=np.float64)
        for dy in range(splat):
            for dx in range(splat):
                ix = np.clip(ix0 + dx, 0, W - 1)
                iy = np.clip(iy0 + dy, 0, H - 1)
                hit = w >= zb[iy, ix]
                s = shade[hit]
                col[iy[hit], ix[hit], 0] = base[0] * s
                col[iy[hit], ix[hit], 1] = base[1] * s
                col[iy[hit], ix[hit], 2] = base[2] * s
        # fill single-pixel holes inside the silhouette
        m = mask.copy()
        m[1:-1, 1:-1] |= (mask[:-2, 1:-1] & mask[2:, 1:-1]) | (mask[1:-1, :-2] & mask[1:-1, 2:])
        # colors for filled pixels: average of 4 neighbors
        holes = m & ~mask
        if holes.any():
            acc = np.zeros((H, W, 3))
            cnt2 = np.zeros((H, W))
            for sy, sx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                sh = np.roll(np.roll(col, sy, axis=0), sx, axis=1)
                mk = np.roll(np.roll(mask, sy, axis=0), sx, axis=1)
                acc += sh * mk[:, :, None]
                cnt2 += mk
            sel = holes & (cnt2 > 0)
            col[sel] = acc[sel] / cnt2[sel, None]
            m = m | sel
        out = np.empty((H, W, 3), dtype=np.uint8)
        out[:, :] = bg
        out[m] = np.clip(col[m], 0, 255).astype(np.uint8)
        if bed_size_mm is not None and target_mm > 0 and mask.any():
            # find model's lowest projected point (smallest py = lowest in image)
            min_py = py.min() if len(py) > 0 else H / 2.0
            # bed is a horizontal rectangle under the model
            # wider than tall (ratio ~2:1) to look horizontal in perspective
            bed_w = int(0.6 * W)  # 60% of image width
            bed_h = int(bed_w / 2.5)  # proportionally shorter
            # position at model's lower edge, with some gap
            bed_y0 = max(0, int(min_py) + 10)
            bed_y0 = min(bed_y0, H - bed_h - 10)
            sx0 = max(0, (W - bed_w) // 2)
            # bed is a horizontal 3D plate under the model, projected with yaw/pitch
            ext = float((p.max(axis=0) - p.min(axis=0)).max())
            if ext > 0:
                half_bed_n = (bed_size_mm / 2.0) * (ext / target_mm)
                z_bed = float(p[:, 2].min()) - 0.05
                corners = np.array([[half_bed_n, half_bed_n, z_bed],
                                    [-half_bed_n, half_bed_n, z_bed],
                                    [-half_bed_n, -half_bed_n, z_bed],
                                    [half_bed_n, -half_bed_n, z_bed]])
                cx = corners[:, 0] * ca - corners[:, 1] * sa
                cy = corners[:, 0] * sa + corners[:, 1] * ca
                cz = corners[:, 2]
                cu = cx
                cv = cy * sp + cz * cp
                cpx = cu * sc + W / 2.0
                cpy = H / 2.0 - cv * sc
                poly_pts = list(zip(cpx.tolist(), cpy.tolist()))
                bed_mask = Image.new("1", (W, H), 0)
                ImageDraw.Draw(bed_mask).polygon(poly_pts, fill=1)
                bm = np.array(bed_mask, dtype=bool) & ~mask
                out[bm] = (180, 180, 180)
            # draw base plate under model (if base_size_mm > 0) as a 3D plate
            if base_size_mm and base_size_mm > 0 and ext > 0 and base_shape != "none":
                shape = base_shape or "round"
                nseg = 32
                if base_color is None:
                    base_color = (210, 170, 130)
                else:
                    base_color = tuple(int(v) for v in rgb(base_color))
                if shape == "round":
                    r = base_size_mm / 2.0
                    pts2d = [(r * np.cos(2 * np.pi * i / nseg),
                              r * np.sin(2 * np.pi * i / nseg)) for i in range(nseg)]
                elif shape == "square":
                    h = base_size_mm / 2.0
                    pts2d = [(h, h), (-h, h), (-h, -h), (h, -h)]
                elif shape == "oval":
                    a = base_size_mm / 2.0
                    b = base_size_mm / 3.0
                    pts2d = [(a * np.cos(2 * np.pi * i / nseg),
                              b * np.sin(2 * np.pi * i / nseg)) for i in range(nseg)]
                elif shape == "quad":
                    h = base_size_mm / 2.0
                    pts2d = [(0.0, h), (h, 0.0), (0.0, -h), (-h, 0.0)]
                else:
                    pts2d = []
                if pts2d:
                    pts2d = np.asarray(pts2d, dtype=np.float64)
                    # convert mm -> normalized units
                    pts2d_n = pts2d * (ext / target_mm)
                    z_base = float(p[:, 2].min())  # at model bottom
                    corners = np.column_stack([pts2d_n, np.full(len(pts2d_n), z_base)])
                    cx = corners[:, 0] * ca - corners[:, 1] * sa
                    cy = corners[:, 0] * sa + corners[:, 1] * ca
                    cz = corners[:, 2]
                    cu = cx
                    cv = cy * sp + cz * cp
                    cpx = cu * sc + W / 2.0
                    cpy = H / 2.0 - cv * sc
                    poly_pts = list(zip(cpx.tolist(), cpy.tolist()))
                    base_mask = Image.new("1", (W, H), 0)
                    ImageDraw.Draw(base_mask).polygon(poly_pts, fill=1)
                    bm = np.array(base_mask, dtype=bool) & ~mask
                    out[bm] = base_color
        return Image.fromarray(out)


def render_preview(tris, size=(400, 320)):
    """One static frame (used for tests)."""
    return PreviewModel(tris).render(35.0, size=size)
