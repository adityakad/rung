/* The board: 150 squares, 4 ladders, 4 snakes, 3,000 tiny people. It only draws when something moves. */
const COLS = 10, ROWS = 15, LEFT = 0.72, EDGE = 0.18, INK = "#1d0f3c", BIG = '"Rozha One", Georgia, serif';
const BANDS = [["Street", "#f26430", "#ff8a52"], ["Verandah", "#ffc324", "#ffd968"], ["Rooftop", "#a877ea", "#c6a3f7"], ["Treetop", "#1fb36b", "#58cd93"], ["Kite", "#35b6f0", "#7fd4fa"]];
const SKINS = [["#ec1163", "#fff"], ["#1d0f3c", "#ffc324"], ["#0d8f7e", "#ffc324"], ["#d8261c", "#58cd93"]];
const CLOTHES = ["#fff", "#ec1163", "#1d0f3c", "#0d6fb8", "#d8261c", "#0c7a4a", "#fff3c4", "#6a2bb8"], FACES = ["#6b3f24", "#8d5a36", "#a9714a", "#4f2d1a"];
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const lerp = (a, b, t) => a + (b - a) * t, clamp = (v) => Math.min(1, Math.max(0, v)), ease = (t) => t * t * (3 - 2 * t);
const noise = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

/* middle of a square, in squares from the bottom left */
const middle = (s) => { const row = Math.floor(s / COLS), i = s % COLS; return [(row % 2 ? COLS - 1 - i : i) + 0.5, row + 0.5]; };
/* where each person stands inside a square, so twenty can share one */
const spot = (p) => [((p * 7) % 5 - 2) * 0.17 + (noise(p) - 0.5) * 0.1, (Math.floor(p / 5) % 4 - 1.5) * 0.19 + (noise(p + 0.5) - 0.5) * 0.08];
const place = (p, s) => { const [x, y] = middle(s), [a, b] = spot(p); return [x + a, y + b]; };

/* ladders and snakes, mirrored every other league so each starts where that league's row ends */
const flip = (league, x) => league % 2 ? COLS - x : x;
const LADDERS = [0, 1, 2, 3].map((l) => ({ from: [flip(l, 5.9), l * 3 + 2.35], to: [flip(l, 3.6), l * 3 + 5.0] }));
const SNAKES = [1, 2, 3, 4].map((l) => {
  const f = (x) => flip(l - 1, x), base = (l - 1) * 3, pts = [[8.1, 3.55], [9.25, 2.85], [8.3, 1.75], [6.6, 1.62], [5.6, 0.72], [4.1, 0.62], [3.1, 1.5], [1.7, 1.35]].map(([x, y]) => [f(x), base + y]);
  const line = [];
  for (let i = 0; i < pts.length - 1; i++) for (let k = 0; k < 12; k++) {
    const p = [pts[Math.max(0, i - 1)], pts[i], pts[i + 1], pts[Math.min(pts.length - 1, i + 2)]], t = k / 12;
    line.push([0, 1].map((d) => 0.5 * (2 * p[1][d] + (p[2][d] - p[0][d]) * t + (2 * p[0][d] - 5 * p[1][d] + 4 * p[2][d] - p[3][d]) * t * t + (3 * p[1][d] - p[0][d] - 3 * p[2][d] + p[3][d]) * t * t * t)));
  }
  line.push(pts[pts.length - 1]);
  return { line, skin: SKINS[l - 1], food: new Float32Array(line.length), gape: 0, tongue: 0 };
});

export class Board {
  constructor(canvas) {
    this.canvas = canvas; this.g = canvas.getContext("2d"); this.now = []; this.pos = new Float32Array(0); this.hidden = new Uint8Array(0); this.running = 0;
    new ResizeObserver(() => this.size()).observe(canvas);
    document.fonts?.load(`20px ${BIG}`).then(() => this.size());
    if (!calm) this.idle();
  }
  size() {
    const box = this.canvas.getBoundingClientRect(), dpr = Math.min(2, devicePixelRatio || 1); if (!box.width) return;
    this.canvas.width = Math.round(box.width * dpr); this.canvas.height = Math.round(box.height * dpr);
    this.c = this.canvas.width / (COLS + LEFT + EDGE); this.H = this.canvas.height; this.bottom = this.H - this.c * 0.2;
    this.paint(); this.dress(); this.draw();
  }
  x(v) { return (v + LEFT) * this.c; } y(v) { return this.bottom - v * this.c; }

  /* everything that never moves, painted once */
  paint() {
    const b = this.base = document.createElement("canvas"), c = this.c; b.width = this.canvas.width; b.height = this.H; const g = b.getContext("2d");
    g.fillStyle = INK; g.beginPath(); g.roundRect(0, this.y(ROWS) - c * 0.18, b.width, ROWS * c + c * 0.37, c * 0.24); g.fill();
    for (let s = 0; s < COLS * ROWS; s++) {
      const [mx, my] = middle(s), league = Math.floor(s / 30), i = s % 30, [, a, z] = BANDS[league], x = this.x(mx - 0.5), y = this.y(my + 0.5);
      g.fillStyle = (Math.floor(mx) + Math.floor(my)) % 2 ? a : z; g.fillRect(x, y, c + 0.7, c + 0.7);
      const up = i >= 25 && league < 4, down = i < 5 && league > 0;
      if (up || down) { g.strokeStyle = up ? "#fff" : INK; g.lineWidth = c * 0.045; g.setLineDash([c * 0.1, c * 0.08]); g.strokeRect(x + c * 0.06, y + c * 0.06, c * 0.88, c * 0.88); g.setLineDash([]); }
      g.fillStyle = INK; g.globalAlpha = 0.72; g.font = `${c * 0.25}px ${BIG}`; g.textBaseline = "top"; g.fillText(s + 1, x + c * 0.1, y + c * 0.09); g.globalAlpha = 1;
    }
    BANDS.forEach(([name, colour], l) => {
      g.save(); g.translate(this.x(-0.36), this.y(l * 3 + 1.5)); g.rotate(-Math.PI / 2); g.fillStyle = colour; g.textAlign = "center"; g.textBaseline = "middle"; g.font = `${c * 0.46}px ${BIG}`; g.fillText(name, 0, c * 0.03); g.restore();
    });
  }
  ladders(g) {
    const c = this.c; g.lineCap = "round";
    for (const { from, to } of LADDERS) {
      const [x1, y1, x2, y2] = [this.x(from[0]), this.y(from[1]), this.x(to[0]), this.y(to[1])], len = Math.hypot(x2 - x1, y2 - y1), nx = -(y2 - y1) / len * c * 0.27, ny = (x2 - x1) / len * c * 0.27, n = Math.round(len / (c * 0.4));
      const bars = (w, rail, rung) => {
        g.lineWidth = w; g.strokeStyle = rung; g.beginPath();
        for (let i = 1; i < n; i++) { const x = lerp(x1, x2, i / n), y = lerp(y1, y2, i / n); g.moveTo(x - nx, y - ny); g.lineTo(x + nx, y + ny); } g.stroke();
        g.strokeStyle = rail; g.beginPath(); g.moveTo(x1 - nx, y1 - ny); g.lineTo(x2 - nx, y2 - ny); g.moveTo(x1 + nx, y1 + ny); g.lineTo(x2 + nx, y2 + ny); g.stroke();
      };
      bars(c * 0.24, INK, INK); bars(c * 0.12, "#fff", "#ffc324");
    }
  }
  snakes(g) {
    const c = this.c;
    for (const s of SNAKES) {
      const n = s.line.length, L = [], R = [], P = s.line.map(([x, y]) => [this.x(x), this.y(y)]);
      const wide = (i) => c * ((i < n * 0.86 ? 0.2 : 0.2 * (n - 1 - i) / (n * 0.14)) + 0.035 + Math.min(0.26, s.food[i] * 0.085));
      for (let i = 0; i < n; i++) { const a = P[Math.max(0, i - 1)], b = P[Math.min(n - 1, i + 1)], d = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, w = wide(i), nx = -(b[1] - a[1]) / d, ny = (b[0] - a[0]) / d; L.push([P[i][0] + nx * w, P[i][1] + ny * w]); R.push([P[i][0] - nx * w, P[i][1] - ny * w]); }
      const body = new Path2D(); L.forEach(([x, y], i) => i ? body.lineTo(x, y) : body.moveTo(x, y)); R.reverse().forEach(([x, y]) => body.lineTo(x, y)); body.closePath(); R.reverse();
      g.lineJoin = "round"; g.lineWidth = c * 0.12; g.strokeStyle = INK; g.stroke(body); g.fillStyle = s.skin[0]; g.fill(body);
      g.fillStyle = s.skin[1];
      for (let i = 5; i < n - 7; i += 5) { const p = P[i], k = wide(i) * 0.6; g.save(); g.translate(p[0], p[1]); g.rotate(Math.atan2(P[i + 1][1] - P[i - 1][1], P[i + 1][0] - P[i - 1][0])); g.beginPath(); g.moveTo(-c * 0.1, 0); g.lineTo(0, -k); g.lineTo(c * 0.1, 0); g.lineTo(0, k); g.fill(); g.restore(); }
      /* the head looks back along the body's first step */
      const [hx, hy] = P[0], turn = Math.atan2(P[0][1] - P[3][1], P[0][0] - P[3][0]); g.save(); g.translate(hx, hy); g.rotate(turn); if (Math.cos(turn) < 0) g.scale(1, -1); g.scale(c, c);
      if (s.tongue > 0) { g.strokeStyle = "#d8261c"; g.lineWidth = 0.06; g.beginPath(); g.moveTo(0.3, 0.03); g.lineTo(0.3 + 0.32 * s.tongue, 0.03); g.lineTo(0.42 + 0.34 * s.tongue, -0.06); g.moveTo(0.3 + 0.32 * s.tongue, 0.03); g.lineTo(0.42 + 0.34 * s.tongue, 0.12); g.stroke(); }
      const gape = s.gape * 0.42; g.lineWidth = 0.075; g.strokeStyle = INK;
      if (gape > 0.02) { g.fillStyle = "#7a0030"; g.beginPath(); g.arc(0.12, 0.02, 0.3, -gape * 1.4, gape * 1.4); g.lineTo(-0.1, 0); g.fill(); }
      for (const [way, a] of [[1, gape], [-1, -gape]]) { g.save(); g.rotate(a); g.fillStyle = s.skin[0]; g.beginPath(); g.moveTo(-0.22, 0); g.bezierCurveTo(-0.22, 0.42 * way, 0.5, 0.36 * way, 0.52, 0.03 * way); g.lineTo(-0.1, 0); g.closePath(); g.stroke(); g.fill(); g.restore(); }
      g.save(); g.rotate(-gape); g.fillStyle = "#fff"; g.lineWidth = 0.05; g.beginPath(); g.ellipse(0.1, -0.2, 0.15, 0.17, 0, 0, 7); g.stroke(); g.fill(); g.fillStyle = INK; g.beginPath(); g.arc(0.14, -0.18, 0.075, 0, 7); g.fill(); g.restore(); g.restore();
    }
  }
  /* tiny people, drawn once each and then stamped */
  dress() {
    const h = this.h = Math.max(9, this.c * 0.255), make = (cloth, face, size) => { const t = document.createElement("canvas"); t.width = Math.ceil(size * 0.8); t.height = Math.ceil(size * 1.1); const g = t.getContext("2d"), w = t.width; g.scale(w, t.height); g.fillStyle = INK; g.beginPath(); g.ellipse(0.5, 0.29, 0.31, 0.26, 0, 0, 7); g.roundRect(0.06, 0.42, 0.88, 0.58, 0.28); g.fill(); g.fillStyle = cloth; g.beginPath(); g.roundRect(0.17, 0.51, 0.66, 0.41, 0.2); g.fill(); g.fillStyle = face; g.beginPath(); g.ellipse(0.5, 0.29, 0.2, 0.17, 0, 0, 7); g.fill(); return t; };
    this.people = CLOTHES.flatMap((k) => FACES.map((f) => make(k, f, h))); this.me = make("#ec1163", FACES[1], h * 2.4);
  }

  set(squares) { this.now = squares; const n = squares.length; this.pos = new Float32Array(n * 2); this.hidden = new Uint8Array(n); squares.forEach((s, p) => { const [x, y] = place(p, s); this.pos[p * 2] = x; this.pos[p * 2 + 1] = y; }); this.draw(); }
  person(p) {
    const s = this.people[Math.floor(noise(p + 9) * this.people.length)]; this.g.drawImage(s, this.x(this.pos[p * 2]) - s.width / 2, this.y(this.pos[p * 2 + 1]) - s.height * 0.6);
  }
  draw(above) {
    const g = this.g, n = this.now.length; if (!this.base) return; g.clearRect(0, 0, this.canvas.width, this.H); g.drawImage(this.base, 0, 0);
    for (let p = 1; p < n; p++) if (!this.hidden[p] && !above?.[p]) this.person(p);
    this.ladders(g); this.snakes(g);
    if (above) for (let p = 1; p < n; p++) if (above[p] && !this.hidden[p]) this.person(p);
    if (n && !this.hidden[0]) {
      const x = this.x(this.pos[0]), y = this.y(this.pos[1]), c = Math.max(this.c, 40), m = this.me; g.drawImage(m, x - m.width / 2, y - m.height * 0.7);
      g.font = `${c * 0.36}px ${BIG}`; const w = g.measureText("You").width + c * 0.3, top = y - m.height * 0.7 - c * 0.56, left = Math.min(this.canvas.width - w - 3, Math.max(3, x - w / 2));
      g.fillStyle = "#fff"; g.strokeStyle = INK; g.lineWidth = c * 0.07; g.beginPath(); g.roundRect(left, top, w, c * 0.46, c * 0.12); g.stroke(); g.fill(); g.beginPath(); g.moveTo(x - c * 0.1, top + c * 0.44); g.lineTo(x, top + c * 0.6); g.lineTo(x + c * 0.1, top + c * 0.44); g.fill(); g.fillStyle = INK; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText("You", left + w / 2, top + c * 0.25);
    }
  }
  run(ms, frame) {
    if (calm || document.hidden) { frame(1); this.draw(); return Promise.resolve(); }
    this.running++;
    return new Promise((done) => { const t0 = performance.now(); const tick = (t) => { const k = clamp((t - t0) / ms), above = frame(k); this.draw(above); if (k < 1) requestAnimationFrame(tick); else { this.running--; done(); } }; requestAnimationFrame(tick); });
  }

  /* a night: everyone hops to their new square */
  step(squares, ms = 900) {
    const n = squares.length, from = this.pos.slice(), to = new Float32Array(n * 2); squares.forEach((s, p) => { [to[p * 2], to[p * 2 + 1]] = place(p, s); }); this.now = squares;
    return this.run(ms, (k) => { for (let p = 0; p < n; p++) { const t = ease(clamp(k * 1.5 - noise(p) * 0.5)), i = p * 2; this.pos[i] = lerp(from[i], to[i], t); this.pos[i + 1] = lerp(from[i + 1], to[i + 1], t) + Math.sin(t * Math.PI) * 0.25; } });
  }
  /* Sunday night: ladders up, snakes down */
  async week(went, league, squares) {
    const n = squares.length, from = this.pos.slice(), above = new Uint8Array(n), LONG = 5200, start = new Float32Array(n), end = squares.map((s, p) => place(p, s));
    for (let p = 0; p < n; p++) start[p] = p ? noise(p + 3) * 0.55 : 0.12;
    this.now = squares;
    await this.run(LONG, (k) => {
      for (const s of SNAKES) { s.food.fill(0); s.gape = 0; }
      for (let p = 0; p < n; p++) {
        if (!went[p]) continue; const t = clamp((k - start[p]) / 0.45), i = p * 2, l = league(p); above[p] = went[p] > 0; this.hidden[p] = 0; let x, y;
        if (went[p] > 0) {
          const { from: a, to: b } = LADDERS[l];
          if (t < 0.25) { const e = t / 0.25; x = lerp(from[i], a[0], e); y = lerp(from[i + 1], a[1], e); } else if (t < 0.75) { const e = (t - 0.25) / 0.5; x = lerp(a[0], b[0], e); y = lerp(a[1], b[1], e) + Math.abs(Math.sin(e * 22)) * 0.06; } else { const e = ease((t - 0.75) / 0.25); x = lerp(b[0], end[p][0], e); y = lerp(b[1], end[p][1], e); }
        } else {
          const s = SNAKES[l - 1], a = s.line[0], b = s.line[s.line.length - 1];
          if (t < 0.25) { const e = t / 0.25; x = lerp(from[i], a[0], e); y = lerp(from[i + 1], a[1], e); if (t > 0.13) s.gape = 1; }
          else if (t < 0.8) { const at = (t - 0.25) / 0.55 * (s.line.length - 1), j = Math.round(at); this.hidden[p] = 1; for (let d = -3; d <= 3; d++) if (s.food[j + d] !== undefined) s.food[j + d] += (p ? 0.45 : 2) * (1 - Math.abs(d) / 4); [x, y] = s.line[j]; }
          else { const e = ease((t - 0.8) / 0.2); x = lerp(b[0], end[p][0], e); y = lerp(b[1], end[p][1], e); }
        }
        this.pos[i] = x; this.pos[i + 1] = y;
      }
      return above;
    });
    for (const s of SNAKES) { s.food.fill(0); s.gape = 0; } this.hidden.fill(0);
    await this.step(squares, 1000);
  }
  /* now and then a snake flicks its tongue */
  idle() {
    setTimeout(async () => { const box = this.canvas.getBoundingClientRect(); if (!this.running && !document.hidden && box.bottom > 0 && box.top < innerHeight && this.base) { const s = SNAKES[Math.floor(Math.random() * 4)]; await this.run(520, (k) => { s.tongue = Math.sin(k * Math.PI); }); s.tongue = 0; if (!this.running) this.draw(); } this.idle(); }, 2600 + Math.random() * 3000);
  }
}
export const LEAGUES = BANDS.map((b) => b[0]);
