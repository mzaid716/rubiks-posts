"""Layered heading: put the roofline in front of the heading letters when the sky allows it.
layer(with_mast.png, without_mast.png, out.jpg) -> dict(used, coverage, hidden_share, reason)
Rule (Zaid): only when a roofline crosses the letters with clear sky above it. Otherwise keep the heading in front.
"""
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

TOP = 330  # heading area, px from the top of a 1080x1350 cover

def sky_mask(rgb):
    img = Image.fromarray(rgb)
    hsv = np.asarray(img.convert("HSV")).astype(float)
    h, s, v = hsv[..., 0] * 360 / 255, hsv[..., 1], hsv[..., 2]
    g = np.asarray(img.convert("L").filter(ImageFilter.FIND_EDGES)).astype(float)
    g = ndimage.uniform_filter(g, 5)
    blue = (h >= 185) & (h <= 350) & (s > 35) & (v > 90)
    pale = (s < 45) & (v > 175)
    sky = (blue | pale) & (g < 30)
    lab, _ = ndimage.label(sky)
    keep = set(np.unique(lab[3:8])) - {0}  # FIND_EDGES marks the image border, so seed a few rows down
    sky = np.isin(lab, list(keep))
    sky[:3] = sky[3]
    sky = ndimage.binary_closing(sky, iterations=2)
    sky = ndimage.binary_opening(sky, iterations=1)
    return sky

def layer(with_mast, without_mast, out):
    A = np.asarray(Image.open(with_mast).convert("RGB")).astype(float)
    B = np.asarray(Image.open(without_mast).convert("RGB")).astype(float)
    a, b = A[:TOP], B[:TOP]
    letters = (np.abs(a - b).sum(axis=2) > 90)
    letters = ndimage.binary_opening(letters, iterations=1)
    n = letters.sum()
    if n < 2000:
        Image.fromarray(A.astype(np.uint8)).save(out, quality=93)
        return {"used": False, "reason": "no heading found"}
    sky = sky_mask(b.astype(np.uint8))
    coverage = float((letters & sky).sum() / n)          # share of letter pixels over sky
    hidden = 1 - coverage                                 # share the roof/house would hide
    if coverage < 0.75 or hidden < 0.03:
        Image.fromarray(A.astype(np.uint8)).save(out, quality=93)
        why = "letters mostly over the house, not sky" if coverage < 0.75 else "no roofline crosses the letters"
        return {"used": False, "coverage": round(coverage, 3), "hidden_share": round(hidden, 3), "reason": why}
    m = Image.fromarray((sky * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    m = (np.asarray(m).astype(float) / 255)[..., None]
    C = A.copy()
    C[:TOP] = a * m + b * (1 - m)
    Image.fromarray(C.astype(np.uint8)).save(out, quality=93)
    return {"used": True, "coverage": round(coverage, 3), "hidden_share": round(hidden, 3)}
