"""Motion blur (180 degree shutter) from known camera moves plus optical flow, then the house finish."""
import os, sys
from concurrent.futures import ThreadPoolExecutor
import cv2, numpy as np
src = open("kit.py").read(); ns = {}
exec(src[src.index("def finish("):], ns)
W = os.path.expanduser("~/fin"); os.makedirs(W, exist_ok=True)
N = 120
V = lambda *a: np.array(a, float)
bell, slot = V(-.82, -1.42, 1.17), V(.68, .22, 2.11)
P = [V(-1.36, -2.36, 1.27), V(-.80, -2.55, 1.36), V(.25, -2.35, 1.90), V(.56, -1.45, 2.04)]
def ease(a, b, x):
    x = min(max((x - a) / (b - a), 0), 1); return x * x * (3 - 2 * x)
def hom(f):
    x = min(f / (N - 1) / .95, 1)
    u = .35 * (x**3 - 2 * x * x + x) + 3 * x * x - 2 * x**3; a = 1 - u
    C = P[0] * a**3 + P[1] * 3 * a * a * u + P[2] * 3 * a * u * u + P[3] * u**3
    T = bell + (slot - bell) * ease(.16, .86, u)
    fw = (T - C) / np.linalg.norm(T - C); r = np.cross(fw, V(0, 0, 1)); r /= np.linalg.norm(r); dn = -np.cross(r, fw)
    F = 42 / 36 * 1920; K = np.array([[F, 0, 960], [0, F, 540], [0, 0, 1.]])
    R = np.stack([r, dn, fw])
    return K @ np.column_stack([R[:, 0], R[:, 2], -R @ C])      # wall plane y=0
gx, gy = np.meshgrid(np.arange(1920, dtype=np.float32), np.arange(1080, dtype=np.float32))
def flow(f, g):
    H = hom(g) @ np.linalg.inv(hom(f))
    pts = cv2.perspectiveTransform(np.dstack([gx, gy]).reshape(1, -1, 2), H).reshape(1080, 1920, 2)
    init = (pts - np.dstack([gx, gy])).astype(np.float32)
    A, B = (cv2.imread(f"frames/f{i:04d}.png", 0) for i in (f, g))
    small = cv2.resize(init, (960, 540)) / 2
    d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    fl = d.calc(cv2.resize(A, (960, 540)), cv2.resize(B, (960, 540)), small.copy())
    err = np.linalg.norm(fl - small, axis=2)
    if f >= 48: fl = np.where((err > 6)[..., None], small, fl)   # wall only: distrust wild matches
    return cv2.resize(cv2.GaussianBlur(fl, (0, 0), 3), (1920, 1080)) * 2, float(np.median(err))
def one(f):
    img = cv2.imread(f"frames/f{f:04d}.png"); g = f + 1 if f < N - 1 else f - 1
    fl, e = flow(f, g); mag = float(np.percentile(np.linalg.norm(fl, axis=2), 90))
    if mag > 1:
        n = int(min(max(mag / 2 / 1.5, 5), 25)) | 1
        acc = np.zeros(img.shape, np.float32)
        for s in np.linspace(-.25, .25, n):
            cv2.accumulate(cv2.remap(img, gx - fl[..., 0] * np.float32(s), gy - fl[..., 1] * np.float32(s), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), acc)
        img = cv2.convertScaleAbs(acc, alpha=1 / n)
    t = f"{W}/b{f:04d}.png"; cv2.imwrite(t, img)
    ns["finish"](t, f"{W}/f{f:04d}.png", glow_amount=.25, seed=f)
    return f, round(mag, 1), round(e, 2)
lo, hi = int(sys.argv[1]), int(sys.argv[2])
cv2.setNumThreads(2)
with ThreadPoolExecutor(4) as ex:
    r = list(ex.map(one, range(lo, hi)))
print("frame, px/frame, flow vs camera:", r[::10])
