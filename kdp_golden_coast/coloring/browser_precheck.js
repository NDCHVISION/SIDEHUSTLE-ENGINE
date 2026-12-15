// In-browser pre-screen for a coloring page still on chatgpt.com (before it is downloaded).
// Mirrors coloring_check.py's HOLD rules: loose gray (gray pixels more than 2 px from black, share of ink,
// limit 2%), art inside the margin band (limit 0.05% of pixels), resolution at the placed width, and
// tiny white pockets (4-connected, between 0.3 mm2 and the profile's pocket size at the placed width).
// It is a pre-screen only: the page still goes through coloring_check.py on the real file, then the
// eye audit. Paste into the page console, then: _cc(imgElement, 7.5, {mm2:12, max:15}).
// _pad(img, 0.04) adds a white border (the same as zooming the art out a little) before checking.
window._cc = function (im, placed = 7.5, prof = { mm2: 12, max: 15 }, margin = 0.06) {
  const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight;
  const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(im._c || im, 0, 0);
  const W = c.width, H = c.height, N = W * H, d = x.getImageData(0, 0, W, H).data, a = new Uint8Array(N);
  for (let i = 0; i < N; i++) a[i] = (0.299 * d[i * 4] + 0.587 * d[i * 4 + 1] + 0.114 * d[i * 4 + 2]) | 0;
  let ink = 0; let nb = new Uint8Array(N);
  for (let i = 0; i < N; i++) { if (a[i] < 215) ink++; if (a[i] < 40) nb[i] = 1; }
  for (let it = 0; it < 2; it++) { const n2 = new Uint8Array(N); for (let i = 0; i < N; i++) { if (nb[i]) { n2[i] = 1; continue; } const xx = i % W;
    if ((xx > 0 && nb[i - 1]) || (xx < W - 1 && nb[i + 1]) || (i >= W && nb[i - W]) || (i < N - W && nb[i + W])) n2[i] = 1; } nb = n2; }
  let loose = 0; for (let i = 0; i < N; i++) if (a[i] >= 40 && a[i] < 215 && !nb[i]) loose++;
  const ppi = W / placed, mm2 = (25.4 / ppi) ** 2, b = new Uint8Array(N);
  for (let i = 0; i < N; i++) b[i] = a[i] < 128 ? 1 : 0;
  const my = (H * margin) | 0, mx = (W * margin) | 0; let edge = 0;
  for (let y = 0; y < H; y++) for (let xx = 0; xx < W; xx++) if ((y < my || y >= H - my || xx < mx || xx >= W - mx) && b[y * W + xx]) edge++;
  const seen = new Uint8Array(N), st = new Int32Array(N); let pockets = 0; const where = [];
  for (let s = 0; s < N; s++) { if (b[s] || seen[s]) continue; let sp = 0, n = 0, sx = 0, sy = 0; st[sp++] = s; seen[s] = 1;
    while (sp) { const p = st[--sp]; n++; const px = p % W; sx += px; sy += (p / W) | 0;
      for (const q of [px > 0 ? p - 1 : -1, px < W - 1 ? p + 1 : -1, p >= W ? p - W : -1, p < N - W ? p + W : -1])
        if (q >= 0 && !b[q] && !seen[q]) { seen[q] = 1; st[sp++] = q; } }
    const ar = n * mm2; if (ar < prof.mm2 && ar > 0.3) { pockets++; where.push([Math.round(sx / n / W * 100), Math.round(sy / n / H * 100), +ar.toFixed(1)]); } }
  const holds = [], lg = loose / Math.max(ink, 1);
  if (lg > 0.02) holds.push('gray ' + (lg * 100).toFixed(1) + '%');
  if (edge > 0.0005 * N) holds.push('margin (' + edge + ' px)');
  if (ppi < 200) holds.push('ppi ' + ppi.toFixed(0) + ' (upscale before layout)');
  if (pockets > prof.max) holds.push(pockets + ' pockets');
  return { size: [W, H], ppi: Math.round(ppi), loose_gray_pct: +(lg * 100).toFixed(2), edge, pockets, holds, where: where.sort((p, q) => q[2] - p[2]) };
};
window._pad = function (im, f = 0.04) {
  const W = im.naturalWidth, H = im.naturalHeight, pw = Math.round(W * f), ph = Math.round(H * f);
  const c = document.createElement('canvas'); c.width = W + 2 * pw; c.height = H + 2 * ph;
  const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(im._c || im, pw, ph);
  return { naturalWidth: c.width, naturalHeight: c.height, _c: c };
};
