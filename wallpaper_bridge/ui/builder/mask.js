// Mask computation and the finished image.
"use strict";

// ─────────────────────────────────────────────────────────────────────────────
// Mask computation
//
// Walks every pixel once per click (color: per-pixel distance check;
// region: bounding-box bool). Optional feather adds two soft rims around
// transparent areas to avoid pixelated edges under the page's CSS blur.
// ─────────────────────────────────────────────────────────────────────────────

function applyMask() {
  if (!originalData) return;
  const w = els.canvas.width, h = els.canvas.height;
  const out = new ImageData(new Uint8ClampedArray(originalData.data), w, h);
  const data = out.data;
  const orig = originalData.data;
  const N = clicks.length;

  if (N > 0) {
    // Per-pixel sequential through clicks. We need order-sensitive
    // application (not bucketed) so the restore-brush can correctly
    // override removals that came before it AND in turn be overridden
    // by removals that come after it.
    //
    // Pre-compile what we can: color → t2; restore → stroke bbox.
    const compiled = new Array(N);
    for (let i = 0; i < N; i++) {
      const c = clicks[i];
      if (c.kind === "color") {
        compiled[i] = { kind: "color", r: c.r, g: c.g, b: c.b,
                        t2: c.threshold * c.threshold,
                        region: c.region || null };
      } else if (c.kind === "restore" || c.kind === "erase" || c.kind === "pattern") {
        let xMin = Infinity, yMin = Infinity, xMax = -Infinity, yMax = -Infinity;
        for (let s = 0; s < c.strokes.length; s++) {
          const st = c.strokes[s];
          if (st.x - st.r < xMin) xMin = st.x - st.r;
          if (st.y - st.r < yMin) yMin = st.y - st.r;
          if (st.x + st.r > xMax) xMax = st.x + st.r;
          if (st.y + st.r > yMax) yMax = st.y + st.r;
        }
        compiled[i] = { kind: c.kind, strokes: c.strokes,
                        bbox: { xMin, yMin, xMax, yMax },
                        // Pattern entries carry an extra config blob the
                        // hot loop reads to compute per-pixel clearance.
                        pattern: c.pattern, scale: c.scale,
                        density: c.density, angle: c.angle };
      } else if (c.kind === "aimask") {
        // Pre-compute the canvas-to-mask scale factor so the hot loop
        // only does a Math.floor + Uint8Array read per pixel. Bilinear
        // sampling skipped — even at 320×320 the mask up-samples
        // reasonably well via nearest-neighbour for a thresholded cut.
        compiled[i] = {
          kind: "aimask",
          mask: c.mask, maskW: c.maskW, maskH: c.maskH,
          invert: !!c.invert,
          sx: c.maskW / w,
          sy: c.maskH / h,
        };
      } else {
        compiled[i] = c;
      }
    }

    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const p = (y * w + x) * 4;
        let alpha = orig[p + 3];
        for (let k = 0; k < N; k++) {
          const c = compiled[k];
          if (c.kind === "color") {
            if (c.region &&
                (x < c.region.x0 || x > c.region.x1 ||
                 y < c.region.y0 || y > c.region.y1)) continue;
            const dr = data[p]     - c.r;
            const dg = data[p + 1] - c.g;
            const db = data[p + 2] - c.b;
            if (dr * dr + dg * dg + db * db <= c.t2) alpha = 0;
          } else if (c.kind === "region") {
            if (x >= c.x0 && x <= c.x1 && y >= c.y0 && y <= c.y1) alpha = 0;
          } else if (c.kind === "polygon") {
            if (pointInPolygon(x, y, c.points)) alpha = 0;
          } else if (c.kind === "ellipse") {
            if (c.rx > 0 && c.ry > 0) {
              const dx = (x - c.cx) / c.rx;
              const dy = (y - c.cy) / c.ry;
              if (dx * dx + dy * dy <= 1) alpha = 0;
            }
          } else if (c.kind === "aimask") {
            // Nearest-neighbour upsample from mask resolution to canvas
            // resolution. Mask byte is the predicted "cut me" intensity
            // (0..255). v2.0.2: multiplicative blend instead of a hard
            // threshold so smooth ramps from luminance + ONNX modes
            // carry their gradient straight into the canvas alpha
            // channel — that's what gives the ComfyUI-style "neon
            // glows through" look. Binary masks (saliency / otsu)
            // emit only 0 or 255, so the result is unchanged for them.
            const mx = (x * c.sx) | 0;
            const my = (y * c.sy) | 0;
            let v = c.mask[my * c.maskW + mx];
            if (c.invert) v = 255 - v;
            alpha = (alpha * (255 - v)) >>> 8;
          } else if (c.kind === "restore" || c.kind === "erase" || c.kind === "pattern") {
            if (x < c.bbox.xMin || x > c.bbox.xMax ||
                y < c.bbox.yMin || y > c.bbox.yMax) continue;
            // Find the maximum stamp factor across all stamps hitting
            // this pixel — overlapping soft stamps then act as ONE big
            // stamp at the strongest local factor, instead of each
            // partial stamp cancelling the others.
            let maxFactor = 0;
            const origA = orig[p + 3];
            for (let s = 0; s < c.strokes.length; s++) {
              const st = c.strokes[s];
              const dx = x - st.x, dy = y - st.y;
              const r = st.r;
              const hardness = (st.hardness == null) ? 100 : st.hardness;
              let dist;
              if (st.shape === "square") {
                const ax = Math.abs(dx), ay = Math.abs(dy);
                if (ax > r || ay > r) continue;
                dist = ax > ay ? ax : ay;
              } else {
                const d2 = dx * dx + dy * dy;
                if (d2 > r * r) continue;
                dist = Math.sqrt(d2);
              }
              const hardR = r * hardness / 100;
              let factor = 1;
              if (dist > hardR) factor = (r - dist) / Math.max(1e-3, r - hardR);
              if (factor > maxFactor) maxFactor = factor;
              if (maxFactor >= 1) break;
            }
            if (maxFactor <= 0) continue;
            if (c.kind === "restore") {
              const contrib = origA * maxFactor;
              if (contrib > alpha) alpha = contrib;
            } else if (c.kind === "pattern") {
              const mask = patternClearance(x, y, c.pattern, c.scale, c.density, c.angle);
              if (mask > 0) {
                const target = origA * (1 - maxFactor * mask);
                if (target < alpha) alpha = target;
              }
            } else {
              // Erase: drive alpha down toward origA*(1-factor). min-merge
              // so a hard center stays fully transparent even if later
              // overlapping soft stamps would ramp it back up.
              const target = origA * (1 - maxFactor);
              if (target < alpha) alpha = target;
            }
          }
        }
        data[p + 3] = alpha;
      }
    }
  }

  if (els.feather.checked && N > 0) featherEdges(out);
  ctx.putImageData(out, 0, 0);
}

// Place a circular brush stamp at (x, y) using the current brush-size
// slider. Records the stamp into the in-progress stroke and immediately
// paints the live preview back to the displayed canvas — restoring
// originalData's alpha for every pixel inside the circle. We only
// read/write the local bbox of the stamp so big images stay snappy
// even with rapid mouse moves.
function stampBrushAt(cx, cy) {
  if (!originalData || !brushStroke) return;
  const r = clampInt(parseInt(els.brushSize.value, 10), 1, 200);
  const hardness = clampInt(parseInt(els.brushHardness.value, 10), 0, 100);
  const shape = brushShape;
  brushStroke.push({ x: clampX(cx), y: clampY(cy), r, shape, hardness });

  const w = els.canvas.width, h = els.canvas.height;
  const xMin = Math.max(0, Math.floor(cx - r));
  const yMin = Math.max(0, Math.floor(cy - r));
  const xMax = Math.min(w - 1, Math.ceil(cx + r));
  const yMax = Math.min(h - 1, Math.ceil(cy + r));
  const bw = xMax - xMin + 1, bh = yMax - yMin + 1;
  if (bw <= 0 || bh <= 0) return;
  const img = ctx.getImageData(xMin, yMin, bw, bh);
  const buf = img.data;
  const orig = originalData.data;
  // Hard-core radius — alpha is 100 % up to here, then ramps linearly to
  // 0 at the outer radius. hardness=100 → hardR=r → no soft band (legacy
  // behaviour). hardness=0 → hardR=0 → soft gradient all the way through.
  const hardR = r * hardness / 100;
  const softBand = Math.max(1e-3, r - hardR);
  for (let yy = 0; yy < bh; yy++) {
    const py = yMin + yy;
    const dy = py - cy;
    for (let xx = 0; xx < bw; xx++) {
      const px = xMin + xx;
      const dx = px - cx;
      let inside, dist;
      if (shape === "square") {
        const ax = Math.abs(dx), ay = Math.abs(dy);
        inside = ax <= r && ay <= r;
        // Chebyshev distance for square — same falloff model
        dist = Math.max(ax, ay);
      } else {
        const d2 = dx * dx + dy * dy;
        inside = d2 <= r * r;
        dist = inside ? Math.sqrt(d2) : 0;
      }
      if (!inside) continue;
      let factor = 1;
      if (dist > hardR) factor = (r - dist) / softBand;
      if (factor <= 0) continue;
      const localIdx = (yy * bw + xx) * 4;
      const origIdx  = (py * w + px) * 4;
      const origA   = orig[origIdx + 3];
      if (currentTool === "erase") {
        // Erase mode: drive alpha DOWN towards (origA * (1 - factor)).
        // min-merge so a soft edge can't re-add opacity that a previous
        // hard stamp already removed.
        const target = origA * (1 - factor);
        if (target < buf[localIdx + 3]) buf[localIdx + 3] = target;
      } else if (currentTool === "pattern") {
        // Pattern mode: clear pixels where the deterministic pattern
        // says "transparent here", attenuated by the brush-stamp factor
        // at the rim. Pattern uses absolute canvas (px, py) so adjacent
        // strokes tile continuously instead of restarting at each stamp.
        const mask = patternClearance(
          px, py,
          els.patternType.value || "halftone",
          clampInt(parseInt(els.patternScale.value, 10), 2, 64),
          clampInt(parseInt(els.patternDensity.value, 10), 1, 99),
          clampInt(parseInt(els.patternAngle.value, 10), 0, 180),
        );
        if (mask > 0) {
          const target = origA * (1 - factor * mask);
          if (target < buf[localIdx + 3]) buf[localIdx + 3] = target;
        }
      } else {
        // Restore mode: bring alpha UP towards (origA * factor).
        // Max-merge so overlapping soft stamps don't punch holes in
        // each other's edges.
        const target = origA * factor;
        if (target > buf[localIdx + 3]) buf[localIdx + 3] = target;
      }
    }
  }
  ctx.putImageData(img, xMin, yMin);
}

function clampInt(v, lo, hi) { return Math.max(lo, Math.min(hi, isFinite(v) ? v : lo)); }

// ─────────────────────────────────────────────────────────────────────────────
// Pattern brush — returns the clearance factor in [0..1] for one canvas
// pixel given the current pattern config. 1 means "fully transparent
// here"; 0 means "leave alpha as-is". The brush stamp's soft-edge factor
// multiplies this externally, so the stroke fades cleanly at the rim.
//
// halftone: regular dot grid. Each cell is `scale` px wide; the dot
//   radius scales with density (50 % density ≈ dot fills √0.5 of the
//   cell). Pixel is inside a dot → clearance 1.
// dither: ordered Bayer 8×8. Each pixel's (x%8, y%8) yields a threshold
//   in [0, 63]; if density > threshold/64 → clearance 1.
// hatching: parallel lines at `angle` degrees. Pixel projects onto the
//   line normal; if (projected % scale) < line_width → clearance 1.
//   line_width = scale * density (density acts as line/gap ratio).
// ─────────────────────────────────────────────────────────────────────────────

const BAYER_8 = [
   0, 32,  8, 40,  2, 34, 10, 42,
  48, 16, 56, 24, 50, 18, 58, 26,
  12, 44,  4, 36, 14, 46,  6, 38,
  60, 28, 52, 20, 62, 30, 54, 22,
   3, 35, 11, 43,  1, 33,  9, 41,
  51, 19, 59, 27, 49, 17, 57, 25,
  15, 47,  7, 39, 13, 45,  5, 37,
  63, 31, 55, 23, 61, 29, 53, 21,
];

function patternClearance(px, py, pattern, scale, density, angle) {
  const d = density / 100;
  if (pattern === "dither") {
    const m = (((py & 7) << 3) | (px & 7));
    return d > (BAYER_8[m] / 64) ? 1 : 0;
  }
  if (pattern === "hatching") {
    const rad = (angle * Math.PI) / 180;
    const proj = px * Math.cos(rad) + py * Math.sin(rad);
    const phase = ((proj % scale) + scale) % scale;
    return phase < scale * d ? 1 : 0;
  }
  // halftone (default)
  const cellX = px % scale;
  const cellY = py % scale;
  const cx = scale / 2, cy = scale / 2;
  const dx = cellX - cx, dy = cellY - cy;
  const dist2 = dx * dx + dy * dy;
  const r2 = (scale / 2) * (scale / 2) * d;
  return dist2 < r2 ? 1 : 0;
}

// Standard even-odd ray-cast for point-in-polygon. O(n) per pixel where
// n is the polygon's corner count.
function pointInPolygon(px, py, points) {
  let inside = false;
  const n = points.length;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const xi = points[i].x, yi = points[i].y;
    const xj = points[j].x, yj = points[j].y;
    if (((yi > py) !== (yj > py)) &&
        (px < (xj - xi) * (py - yi) / (yj - yi) + xi)) {
      inside = !inside;
    }
  }
  return inside;
}

function featherEdges(img) {
  const w = img.width, h = img.height, d = img.data;
  const alphaAt = (x, y) => {
    if (x < 0 || y < 0 || x >= w || y >= h) return 255;
    return d[(y * w + x) * 4 + 3];
  };
  // Ring 1: fully-opaque pixels adjacent to transparent → alpha 150
  const ring1 = [];
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const p = (y * w + x) * 4;
      if (d[p + 3] !== 255) continue;
      if (alphaAt(x - 1, y) === 0 || alphaAt(x + 1, y) === 0 ||
          alphaAt(x, y - 1) === 0 || alphaAt(x, y + 1) === 0) {
        ring1.push(p);
      }
    }
  }
  for (let i = 0; i < ring1.length; i++) d[ring1[i] + 3] = 150;
  // Ring 2: still-opaque pixels adjacent to ring1 → alpha 215
  const ring2 = [];
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const p = (y * w + x) * 4;
      if (d[p + 3] !== 255) continue;
      if (alphaAt(x - 1, y) === 150 || alphaAt(x + 1, y) === 150 ||
          alphaAt(x, y - 1) === 150 || alphaAt(x, y + 1) === 150) {
        ring2.push(p);
      }
    }
  }
  for (let i = 0; i < ring2.length; i++) d[ring2[i] + 3] = 215;
}

// ─────────────────────────────────────────────────────────────────────────────
// Output: produce a Blob at the configured max size, optionally cropped
// to a sub-region (used by the multi-monitor split).
// ─────────────────────────────────────────────────────────────────────────────

function canvasToBlob(crop, type) {
  // crop: optional { sx, sy, sw, sh } in canvas pixel coords.
  // Returns a Promise<Blob>.
  return new Promise((resolve, reject) => {
    const cap = parseInt(els.maxSize.value, 10) || 0;
    const sw = crop ? crop.sw : els.canvas.width;
    const sh = crop ? crop.sh : els.canvas.height;
    const sx = crop ? crop.sx : 0;
    const sy = crop ? crop.sy : 0;
    let dw = sw, dh = sh;
    if (cap > 0 && Math.max(sw, sh) > cap) {
      const scale = cap / Math.max(sw, sh);
      dw = Math.round(sw * scale);
      dh = Math.round(sh * scale);
    }
    const tmp = document.createElement("canvas");
    tmp.width = dw; tmp.height = dh;
    const tctx = tmp.getContext("2d");
    tctx.imageSmoothingQuality = "high";
    tctx.drawImage(els.canvas, sx, sy, sw, sh, 0, 0, dw, dh);
    tmp.toBlob((blob) => {
      if (!blob) return reject(new Error("toBlob returned null"));
      resolve(blob);
    }, type || "image/png");
  });
}
