// Geostationary projection and a light orbit propagator (Kepler + J2 drift).
// Good enough to draw with; the finished app should use full SGP4.
(function (root) {
  const D = Math.PI / 180, A = 6378.137, B = 6356.7523, H = 42164.0, MU = 398600.4418, J2 = 1.08262668e-3;
  const SAT_LON = 140.7, K = 20466275 / 65536 / D / 5500, E2 = 1 - (B / A) ** 2;

  // lat/lon (and altitude in km) -> fraction of the full disk, plus whether the satellite can see it
  function project(lat, lon, alt = 0) {
    const p = lat * D, l = (lon - SAT_LON) * D, n = A / Math.sqrt(1 - E2 * Math.sin(p) ** 2);
    const x = (n + alt) * Math.cos(p) * Math.cos(l), y = (n + alt) * Math.cos(p) * Math.sin(l);
    const z = (n * (1 - E2) + alt) * Math.sin(p), dx = H - x, d = Math.hypot(dx, y, z);
    // The line of sight is blocked only when it passes through Earth in front of the point.
    const t = (H * dx) / (d * d), miss = Math.hypot(H - t * dx, t * y, t * z);
    const visible = t >= 1 || miss > A;
    return { u: .5 + Math.atan(y / dx) * K, v: .5 - Math.asin(z / d) * K, visible };
  }

  function unproject(u, v) {
    const x = (u - .5) / K, y = (.5 - v) / K, q = (A / B) ** 2;
    const cx = Math.cos(x), cy = Math.cos(y), sy = Math.sin(y), m = cy * cy + q * sy * sy;
    const disc = (H * cx * cy) ** 2 - m * (H * H - A * A);
    if (disc < 0) return null;
    const s = (H * cx * cy - Math.sqrt(disc)) / m;
    const X = H - s * cx * cy, Y = s * Math.sin(x) * cy, Z = s * sy;
    return { lat: Math.atan(q * Z / Math.hypot(X, Y)) / D, lon: ((Math.atan2(Y, X) / D + SAT_LON + 540) % 360) - 180 };
  }

  function gmst(ms) {
    const d = ms / 86400000 + 2440587.5 - 2451545;
    return ((280.46061837 + 360.98564736629 * d) % 360) * D;
  }

  function locate(s, ms) {
    if (!s.k) {
      const n0 = s.n * 2 * Math.PI / 86400, i = s.i * D, a = Math.cbrt(MU / (n0 * n0)), p = a * (1 - s.e * s.e);
      const f = 1.5 * J2 * (A / p) ** 2 * n0;
      s.k = { n0, i, a, raanDot: -f * Math.cos(i), argpDot: f * (2 - 2.5 * Math.sin(i) ** 2), t0: Date.parse(s.epoch) };
    }
    const k = s.k, dt = (ms - k.t0) / 1000, M = s.m * D + k.n0 * dt;
    let E = M;
    for (let j = 0; j < 6; j++) E -= (E - s.e * Math.sin(E) - M) / (1 - s.e * Math.cos(E));
    const nu = Math.atan2(Math.sqrt(1 - s.e * s.e) * Math.sin(E), Math.cos(E) - s.e), r = k.a * (1 - s.e * Math.cos(E));
    const w = s.argp * D + k.argpDot * dt + nu, O = s.raan * D + k.raanDot * dt - gmst(ms);
    const cw = Math.cos(w), sw = Math.sin(w), ci = Math.cos(k.i);
    const x = r * (Math.cos(O) * cw - Math.sin(O) * sw * ci), y = r * (Math.sin(O) * cw + Math.cos(O) * sw * ci), z = r * sw * Math.sin(k.i);
    const h = Math.hypot(x, y);
    let lat = Math.atan2(z, h), n = A;
    for (let j = 0; j < 4; j++) { n = A / Math.sqrt(1 - E2 * Math.sin(lat) ** 2); lat = Math.atan2(z + E2 * n * Math.sin(lat), h); }
    const alt = Math.abs(lat) < 1.4 ? h / Math.cos(lat) - n : Math.abs(z) / Math.abs(Math.sin(lat)) - n * (1 - E2);
    return { lat: lat / D, lon: Math.atan2(y, x) / D, alt, speed: Math.sqrt(MU * (2 / r - 1 / k.a)) };
  }

  function distance(a, b, c, d) {
    const s = Math.sin((c - a) * D / 2) ** 2 + Math.cos(a * D) * Math.cos(c * D) * Math.sin((d - b) * D / 2) ** 2;
    return 2 * 6371 * Math.asin(Math.min(1, Math.sqrt(s)));
  }

  const api = { project, unproject, locate, distance };
  if (typeof module !== "undefined") module.exports = api; else root.Orbit = api;
})(this);
