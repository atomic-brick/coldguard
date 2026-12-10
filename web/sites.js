// The 3D view of the two sites (three.js, MIT, copied into vendor/three by tools/build_web.py).
// It only draws: what happens and every number shown comes from app.js, which gets them from the graph in this tab
// or from the Python core's recordings in data/bundle.json. Room sizes, racking, the forklift, the bench and every
// pallet except B06 are illustration; they are not in the graph.

import * as THREE from "./vendor/three/three.module.js";

const M = (c, o = {}) => new THREE.MeshLambertMaterial({ color: c, ...o });
const DARK = 0x2c2c2a;

function box(p, w, h, d, mat, x, y, z, o = {}) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y + h / 2, z);
  m.castShadow = !mat.transparent;
  m.receiveShadow = true;
  if (o.tag) m.userData.tag = o.tag;
  p.add(m);
  if (o.edge !== undefined) {
    const e = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry), new THREE.LineBasicMaterial({ color: o.edge }));
    e.position.copy(m.position);
    p.add(e);
  }
  return m;
}

function plate(text, w) {
  const c = document.createElement("canvas");
  c.width = 200; c.height = 70;
  const x = c.getContext("2d");
  x.fillStyle = "#ffffff"; x.fillRect(0, 0, 200, 70);
  x.strokeStyle = "#378add"; x.lineWidth = 5; x.strokeRect(3, 3, 194, 64);
  x.fillStyle = "#2c2c2a"; x.font = `bold ${text.length > 5 ? 26 : 36}px system-ui, sans-serif`;
  x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(text, 100, 37);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return new THREE.Mesh(new THREE.PlaneGeometry(w, w * 0.35), new THREE.MeshBasicMaterial({ map: tex }));
}

function inst(p, geo, mat, list, tag) {
  const im = new THREE.InstancedMesh(geo, mat, list.length);
  const o = new THREE.Object3D(), c = new THREE.Color();
  list.forEach((q, i) => {
    o.position.set(q[0], q[1], q[2]);
    o.updateMatrix();
    im.setMatrixAt(i, o.matrix);
    if (q[3] !== undefined) im.setColorAt(i, c.setHex(q[3]));
  });
  im.castShadow = im.receiveShadow = true;
  if (tag) im.userData.tag = tag;
  p.add(im);
  return im;
}

function seams(group, pts) {
  group.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts),
    new THREE.LineBasicMaterial({ color: 0xcfcfcb })));
}

function rotor(parent, x, y, z, axis, r, fans) {
  // three blades that turn (decoration: the speed means nothing)
  const g = new THREE.Group();
  g.position.set(x, y, z);
  const mat = M(0xd3d1c7);
  for (let b = 0; b < 3; b++) {
    const blade = new THREE.Mesh(axis === "x" ? new THREE.BoxGeometry(0.015, r * 1.7, r * 0.3)
                                              : new THREE.BoxGeometry(r * 1.7, r * 0.3, 0.015), mat);
    blade.rotation[axis] = b * Math.PI / 3;
    g.add(blade);
  }
  parent.add(g);
  fans.push({ g, axis });
}

function lights(scene, span) {
  scene.add(new THREE.HemisphereLight(0xffffff, 0xb4b2a9, 2.4));
  const dl = new THREE.DirectionalLight(0xffffff, 1.7);
  dl.position.set(span * 0.5, span * 1.1, span * 0.7);
  dl.castShadow = true;
  dl.shadow.mapSize.set(2048, 2048);
  Object.assign(dl.shadow.camera, { left: -span, right: span, top: span, bottom: -span, near: 1, far: span * 4 });
  scene.add(dl);
}

function controller(scene, x, y, z, faceX) {
  // the unit's controller on the wall, with a status light
  const mat = M(0x888780);
  box(scene, faceX ? 0.1 : 0.22, 0.4, faceX ? 0.3 : 0.1, mat, x, y, z, { edge: DARK, tag: "CTL" });
  const led = new THREE.Mesh(new THREE.CircleGeometry(0.045, 16), new THREE.MeshBasicMaterial({ color: 0x888780 }));
  if (faceX) { led.rotation.y = Math.PI / 2; led.position.set(x + 0.06, y + 0.32, z); }
  else led.position.set(x, y + 0.32, z + 0.055);
  scene.add(led);
  return { mat, led };
}

function gatewayBox(scene, x, y, z, faceX) {
  // stands for the ColdGuard gateway in front of the site's controllers (placement is illustration)
  const mat = M(0x378add);
  const g = new THREE.Group();
  g.userData.tag = "GW";
  scene.add(g);
  box(g, faceX ? 0.14 : 0.7, 0.45, faceX ? 0.7 : 0.14, mat, x, y, z, { edge: DARK });
  const p = plate("ColdGuard", 0.62);
  if (faceX) { p.rotation.y = Math.PI / 2; p.position.set(x + 0.08, y + 0.22, z); }
  else p.position.set(x, y + 0.22, z + 0.08);
  g.add(p);
  return { mat, group: g };
}

function attackLine(scene, pts) {
  const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts.map((p) => new THREE.Vector3(...p))),
    new THREE.LineDashedMaterial({ color: 0xe24b4a, dashSize: 0.45, gapSize: 0.3 }));
  l.computeLineDistances();
  l.userData.pts = pts.map((p) => new THREE.Vector3(...p));
  l.visible = false;
  scene.add(l);
  return l;
}

// --- Rennes blood bank, H1: U07 and U08 (blood fridges, rack R5), U09 (plasma freezer, rack R6) ---------------
function buildH1() {
  const scene = new THREE.Scene();
  lights(scene, 9);
  const wallM = M(0xf2f2ef), steel = M(0xc5c9cd), steelD = M(0x8d9297), shelfM = M(0xe0e3e6);
  const inner = new THREE.MeshBasicMaterial({ color: 0xe6f2fc });
  const glass = M(0xcfe6f7, { transparent: true, opacity: 0.2, depthWrite: false });
  const frost = M(0xf1f6fa, { transparent: true, opacity: 0.55, depthWrite: false });
  const floorM = M(0xdcdcd9);
  box(scene, 10.4, 0.3, 7.4, floorM, 0, -0.3, 0, { edge: DARK, tag: "H1" });
  const back = new THREE.Group(), left = new THREE.Group();
  scene.add(back, left);
  box(back, 10.15, 3.1, 0.15, wallM, 0.075, 0, -3.575, { edge: DARK });
  box(left, 0.15, 3.1, 7, wallM, -5.075, 0, 0, { edge: DARK });
  const sb = [], sl = [];
  for (let k = 1; k < 8; k++) sb.push(new THREE.Vector3(-5 + k * 1.25, 0, -3.49), new THREE.Vector3(-5 + k * 1.25, 3.1, -3.49));
  for (let k = 1; k < 6; k++) sl.push(new THREE.Vector3(-4.99, 0, -3.5 + k * 1.25), new THREE.Vector3(-4.99, 3.1, -3.5 + k * 1.25));
  seams(back, sb); seams(left, sl);
  const doorM = M(0x7d8794), winM = M(0xcfe6f7);
  for (const dx of [-0.41, 0.41]) {
    box(back, 0.8, 2.15, 0.06, doorM, 3.3 + dx, 0, -3.47, { edge: DARK });
    box(back, 0.4, 0.45, 0.02, winM, 3.3 + dx, 1.45, -3.43);
    box(back, 0.6, 0.05, 0.05, steel, 3.3 + dx, 1.05, -3.41);
  }
  const fridges = {};
  const fridge = (id, x, n, cols, rows, col, geo, fr) => {
    const g = new THREE.Group();
    g.position.set(x, 0, -2.9);
    g.userData.tag = id;
    scene.add(g);
    const w = 1.4, h = 2.5, d = 0.9;
    box(g, w - 0.1, h - 0.45, 0.02, inner, 0, 0.2, -d / 2 + 0.04);
    box(g, 0.07, h, d, steel, -w / 2 + 0.035, 0, 0, { edge: 0x5f5e5a });
    box(g, 0.07, h, d, steel, w / 2 - 0.035, 0, 0, { edge: 0x5f5e5a });
    box(g, w, 0.3, d, steel, 0, h - 0.3, 0, { edge: 0x5f5e5a });
    box(g, w, 0.2, d, steelD, 0, 0, 0);
    const sp = (h - 0.75) / rows, pts = [];
    for (let r = 0; r < rows; r++) {
      const y = 0.22 + r * sp;
      box(g, w - 0.14, 0.03, d - 0.12, shelfM, 0, y, 0);
      for (let c = 0; c < cols; c++)
        if (pts.length < n) pts.push([-w / 2 + 0.2 + c * ((w - 0.4) / (cols - 1)), y + 0.03 + geo.parameters.height / 2, 0.05, col]);
    }
    const im = inst(g, geo, M(0xffffff), pts);
    const door = box(g, w - 0.04, h - 0.5, 0.03, fr ? frost : glass, 0, 0.2, d / 2);
    const de = new THREE.LineSegments(new THREE.EdgesGeometry(door.geometry), new THREE.LineBasicMaterial({ color: 0x5f5e5a }));
    de.position.copy(door.position);
    g.add(de);
    box(g, 0.04, 0.6, 0.05, steelD, w / 2 - 0.16, 0.9, d / 2 + 0.04);
    const p = plate(id, 0.46);
    p.position.set(0, h - 0.15, d / 2 + 0.002);
    g.add(p);
    fridges[id] = { im, base: col };
  };
  // one drawn item per bag or unit the graph lists: U07 42 bags, U08 36 bags, U09 80 units (app.js checks the counts)
  fridge("U07", -3.2, 42, 7, 6, 0xa32d2d, new THREE.BoxGeometry(0.13, 0.2, 0.06));
  fridge("U08", -1.3, 36, 6, 6, 0xa32d2d, new THREE.BoxGeometry(0.15, 0.2, 0.06));
  fridge("U09", 0.6, 80, 10, 8, 0xefd9a0, new THREE.BoxGeometry(0.09, 0.14, 0.16), true);
  const ctl = controller(scene, -2.25, 1.3, -3.42, false);
  const gw = gatewayBox(scene, 1.9, 1.75, -3.43, false);
  const fans = [];
  const cooler = (id, z) => {
    const g = new THREE.Group();
    g.position.set(-4.72, 2.05, z);
    g.userData.tag = id;
    left.add(g);
    box(g, 0.5, 0.62, 1.3, M(0xf7f7f5), 0, 0, 0, { edge: 0x5f5e5a });
    for (const dz of [-0.32, 0.32]) {
      const f = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.02, 28), M(0x5f5e5a));
      f.rotation.z = Math.PI / 2; f.position.set(0.26, 0.31, dz); g.add(f);
      rotor(g, 0.28, 0.31, dz, "x", 0.2, fans);
    }
    const p = plate(id, 0.36);
    p.rotation.y = Math.PI / 2; p.position.set(0.255, 0.72, 0); g.add(p);
  };
  cooler("R5", -1.6); cooler("R6", 0.6);
  // pipes follow the graph's Rack -[:COOLS]-> Unit edges: R5 to U07 and U08, R6 to U09
  const pp = [];
  const pipe = (z, fx) => {
    const a = [[-4.47, 2.4, z], [-4.3, 2.85, z], [-4.3, 2.85, -2.9], [fx, 2.85, -2.9], [fx, 2.5, -2.9]].map((v) => new THREE.Vector3(...v));
    for (let i = 0; i < a.length - 1; i++) pp.push(a[i], a[i + 1]);
  };
  pipe(-1.6, -3.2); pipe(-1.6, -1.3); pipe(0.6, 0.6);
  scene.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pp), new THREE.LineBasicMaterial({ color: 0x378add })));
  const bench = new THREE.Group(); bench.userData.tag = "DECOR"; scene.add(bench);
  box(bench, 2.4, 0.05, 0.8, steel, 3.0, 0.92, 1.4, { edge: 0x5f5e5a });
  for (const [dx, dz] of [[-1.1, -0.35], [1.1, -0.35], [-1.1, 0.35], [1.1, 0.35]]) box(bench, 0.05, 0.92, 0.05, steelD, 3.0 + dx, 0, 1.4 + dz);
  box(bench, 0.5, 0.35, 0.45, M(0xf1efe8), 2.4, 0.97, 1.4, { edge: 0x5f5e5a });
  const via = attackLine(scene, [[7, 6, 5], [1.9, 1.98, -3.35]]);
  const through = attackLine(scene, [[7, 6, 5], [1.9, 1.98, -3.35], [-2.25, 1.5, -3.35]]);
  const stock = {
    set(state) {   // ok | warm | out | harmed : U07's red cells only
      const f = fridges.U07, c = new THREE.Color(
        state === "harmed" ? 0x6b6a65 : state === "out" ? 0xd85a30 : state === "warm" ? 0xc0503a : f.base);
      for (let i = 0; i < f.im.count; i++) f.im.setColorAt(i, c);
      f.im.instanceColor.needsUpdate = true;
      floorM.color.setHex(state === "out" || state === "harmed" ? 0xf2d3c8 : 0xdcdcd9);
    },
  };
  return {
    scene, target: new THREE.Vector3(-0.6, 1.0, -0.6), half: 6.2, walls: { back, left, z: -3.5, x: -5 },
    ctl, gw, stock, fans, lines: { blocked: via, through }, counts: { U07: fridges.U07.im.count, U08: fridges.U08.im.count, U09: fridges.U09.im.count },
    hud: [-3.2, 2.9, -2.9],
    attacked: "U07",
    pins: { U07: [-3.2, 1.75, -2.42], U08: [-1.3, 1.25, -2.42], U09: [0.6, 0.75, -2.42] },
    presets: {
      iso: { label: "Whole room", th: 0.785, ph: 0.955, zoom: 1, tgt: [-0.6, 1.0, -0.6] },
      U07: { label: "U07 blood fridge", th: 0.45, ph: 1.15, zoom: 2.6, tgt: [-3.2, 1.3, -2.9] },
      R5: { label: "R5 cooling units", th: 1.25, ph: 1.05, zoom: 2.4, tgt: [-4.6, 2.2, -0.6] },
      CTL: { label: "Controller and gateway", th: 0.35, ph: 1.15, zoom: 2.4, tgt: [0, 1.5, -3.4] },
      top: { label: "From above", th: 0.01, ph: 0.25, zoom: 1, tgt: [0, 0, 0] },
    },
    callouts: [
      { a: [-3.2, 1.5, -2.45], look: [-3.2, 1.35, -2.9], from: [-1.9, 1.9, 0.7], label: "U07 blood fridge", view: "U07", tag: "U07" },
      { a: [-4.47, 2.36, -1.6], look: [-4.7, 2.35, -1.6], from: [-2.4, 2.9, 0.6], label: "R5 cools U07, U08", view: "R5", tag: "R5" },
      { a: [-2.25, 1.6, -3.37], look: [-2.25, 1.5, -3.4], from: [-1.3, 1.9, -1.6], label: "U07's controller", view: "CTL", tag: "CTL" },
    ],
  };
}

// --- Leeds supermarket, S2: cold room U05 holding batch B06 (rack R3) ----------------------------------------
function buildS2() {
  const scene = new THREE.Scene();
  lights(scene, 18);
  const wallM = M(0xf2f2ef), floorM = M(0xdcdcd9), steel = M(0xc5c9cd), blk = M(0x2c2c2a);
  box(scene, 24.4, 0.4, 17.4, floorM, 0, -0.4, 0, { edge: DARK, tag: "U05" });
  const back = new THREE.Group(), left = new THREE.Group();
  scene.add(back, left);
  box(back, 24.15, 8, 0.15, wallM, 0.075, 0, -8.575, { edge: DARK });
  box(left, 0.15, 8, 17, wallM, -12.075, 0, 0, { edge: DARK });
  const sb = [], sl = [];
  for (let k = 1; k < 12; k++) sb.push(new THREE.Vector3(-12 + k * 2, 0, -8.49), new THREE.Vector3(-12 + k * 2, 8, -8.49));
  for (let k = 1; k < 9; k++) sl.push(new THREE.Vector3(-11.99, 0, -8.5 + k * 2), new THREE.Vector3(-11.99, 8, -8.5 + k * 2));
  seams(back, sb); seams(left, sl);
  const doorM = M(0x7d8794), winM = M(0xcfe6f7);
  // glass partition: cold room U05 on the left, the shop floor (U10, U06) on the right; its doors open to the shop
  const part = new THREE.Group(); part.userData.tag = "U05"; scene.add(part);
  box(part, 0.08, 8, 17, M(0xb5d4f4, { transparent: true, opacity: 0.12, depthWrite: false }), 8.1, 0, 0, { edge: 0x5f5e5a });
  for (const dz of [-0.62, 0.62]) {
    box(part, 0.1, 2.9, 1.2, doorM, 8.12, 0, 6.3 + dz, { edge: DARK });
    box(part, 0.03, 0.6, 0.55, winM, 8.18, 1.9, 6.3 + dz);
    box(part, 0.06, 0.07, 0.9, steel, 8.2, 1.3, 6.3 + dz);
  }
  box(scene, 4.0, 0.03, 17, M(0xe6e1d3), 10.15, 0, 0, { tag: "SHOP" });
  const counts = {};
  // U10: walk-in drinks cooler with glass doors (graph: chiller, 900 cans, rack R3). One can drawn per can.
  {
    const g = new THREE.Group(); g.position.set(10.3, 0.03, -0.6); g.userData.tag = "U10"; scene.add(g);
    const wh = M(0xf4f4f2), L = 4.6, Dp = 1.7, Ht = 2.7;
    box(g, Dp, 0.25, L, wh, 0, Ht - 0.25, 0, { edge: 0x5f5e5a });
    box(g, Dp, 0.2, L, M(0x8d9297), 0, 0, 0);
    box(g, 0.08, Ht, L, wh, -Dp / 2, 0, 0, { edge: 0x5f5e5a });
    box(g, Dp, Ht, 0.08, wh, 0, 0, -L / 2, { edge: 0x5f5e5a });
    box(g, Dp, Ht, 0.08, wh, 0, 0, L / 2, { edge: 0x5f5e5a });
    box(g, 0.02, Ht - 0.5, L - 0.2, new THREE.MeshBasicMaterial({ color: 0xe6f2fc }), -Dp / 2 + 0.06, 0.2, 0);
    const shelves = 6, per = 150, cols = 25, deep = 6, pts = [], tones = [0xe24b4a, 0x378add, 0x639922];
    for (let sh = 0; sh < shelves; sh++) {
      const y = 0.25 + sh * 0.37;
      box(g, Dp - 0.2, 0.025, L - 0.2, M(0xe0e3e6), -0.05, y, 0);
      for (let i = 0; i < per; i++) {
        const c = i % cols, d = Math.floor(i / cols);
        pts.push([-Dp / 2 + 0.2 + d * 0.2, y + 0.09, -L / 2 + 0.25 + c * ((L - 0.5) / (cols - 1)), tones[Math.floor(c / 2) % 3]]);
      }
    }
    counts.U10 = inst(g, new THREE.CylinderGeometry(0.055, 0.055, 0.13, 10), M(0xffffff), pts).count;
    const glassD = M(0xcfe6f7, { transparent: true, opacity: 0.18, depthWrite: false });
    for (let k = 0; k < 4; k++) {
      const z = -L / 2 + 0.04 + (k + 0.5) * ((L - 0.08) / 4);
      const d = box(g, 0.04, Ht - 0.5, (L - 0.08) / 4 - 0.06, glassD, Dp / 2, 0.2, z);
      const e = new THREE.LineSegments(new THREE.EdgesGeometry(d.geometry), new THREE.LineBasicMaterial({ color: 0x8d9297 }));
      e.position.copy(d.position); g.add(e);
      box(g, 0.05, 0.7, 0.04, M(0x8d9297), Dp / 2 + 0.04, 0.9, z + (L / 8) - 0.15);
    }
    const p = plate("U10", 0.55); p.rotation.y = Math.PI / 2; p.position.set(Dp / 2 + 0.01, Ht - 0.13, 0); g.add(p);
  }
  // U06: island freezer with a glass lid (graph: freezer, 220 bags of chips, rack R4). One bag drawn per bag.
  {
    const g = new THREE.Group(); g.position.set(10.1, 0.03, 6.4); g.userData.tag = "U06"; scene.add(g);
    const X = 1.5, Z = 3.2, Hh = 0.9;
    box(g, X, 0.15, Z, M(0x8d9297), 0, 0, 0);
    box(g, 0.08, Hh, Z, M(0xf4f4f2), -X / 2, 0, 0, { edge: 0x5f5e5a });
    box(g, 0.08, Hh, Z, M(0xf4f4f2), X / 2, 0, 0, { edge: 0x5f5e5a });
    box(g, X, Hh, 0.08, M(0xf4f4f2), 0, 0, -Z / 2, { edge: 0x5f5e5a });
    box(g, X, Hh, 0.08, M(0xf4f4f2), 0, 0, Z / 2, { edge: 0x5f5e5a });
    const pts = [];
    for (let l = 0; l < 4; l++) for (let i = 0; i < 5; i++) for (let j = 0; j < 11; j++)
      pts.push([-X / 2 + 0.2 + i * 0.27, 0.22 + l * 0.12, -Z / 2 + 0.25 + j * 0.27, 0xefc24a]);
    counts.U06 = inst(g, new THREE.BoxGeometry(0.22, 0.08, 0.24), M(0xffffff), pts).count;
    box(g, X - 0.08, 0.03, Z - 0.08, M(0xcfe6f7, { transparent: true, opacity: 0.25, depthWrite: false }), 0, Hh - 0.03, 0);
    const p = plate("U06", 0.5); p.rotation.y = Math.PI / 2; p.position.set(X / 2 + 0.05, Hh * 0.55, 0); g.add(p);
  }
  const fans = [];
  for (const x of [-8, -2, 4, 10.2]) {
    const id = x > 8 ? "R4" : "R3";
    const g = new THREE.Group();
    g.position.set(x, 6.2, -8.15);
    g.userData.tag = id;
    back.add(g);
    box(g, 2.2, 0.85, 0.7, M(0xf7f7f5), 0, 0, 0, { edge: 0x5f5e5a });
    for (const dx of [-0.55, 0.55]) {
      const f = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.3, 0.02, 28), M(0x5f5e5a));
      f.rotation.x = Math.PI / 2; f.position.set(dx, 0.42, 0.36); g.add(f);
      rotor(g, dx, 0.42, 0.38, "z", 0.27, fans);
    }
    const p = plate(id, 0.5);
    p.position.set(0, 1.05, 0.36);
    g.add(p);
  }
  const rows = [-6.6, -3.9, -1.2, 1.5, 4.2], bays = 12, bw = 1.5, x0 = -10.6, lv = 5, lh = 1.3;
  const up = [], beam = [], pal = [], load = [], br = [];
  const B = { r: 4, b: 1, l: 0 };
  rows.forEach((z, ri) => {
    for (let b = 0; b <= bays; b++) {
      const x = x0 + b * bw;
      for (const dz of [-0.5, 0.5]) up.push([x, 3.4, z + dz]);
      for (let k = 0; k < 5; k++) br.push(new THREE.Vector3(x, 0.2 + k * 1.3, z - 0.5), new THREE.Vector3(x, 1.5 + k * 1.3, z + 0.5));
    }
    for (let b = 0; b < bays; b++) for (let l = 0; l < lv; l++) {
      const x = x0 + b * bw + bw / 2, y = 0.25 + l * lh;
      for (const dz of [-0.5, 0.5]) beam.push([x, y, z + dz]);
      if (ri === B.r && b === B.b && l === B.l) continue;
      pal.push([x, y + 0.11, z]);
      const v = (b * 7 + l * 3 + ri * 5) % 6;
      load.push([x, y + 0.545, z, v < 3 ? 0xf4f4f2 : v < 5 ? 0xe6e6e1 : 0xdcc8a4]);
    }
  });
  inst(scene, new THREE.BoxGeometry(0.09, 6.8, 0.09), M(0x3b62c9), up, "PAL");
  inst(scene, new THREE.BoxGeometry(bw - 0.08, 0.1, 0.07), M(0xef9f27), beam, "PAL");
  inst(scene, new THREE.BoxGeometry(1.25, 0.12, 0.95), M(0xc9a36b), pal, "PAL");
  const loads = inst(scene, new THREE.BoxGeometry(1.2, 0.75, 0.9), M(0xffffff), load, "PAL");
  const base = load.map((q) => q[3]);
  scene.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(br), new THREE.LineBasicMaterial({ color: 0x3b62c9 })));
  // B06, the batch the graph says U05 holds: one pallet of milk crates
  const bx = x0 + B.b * bw + bw / 2, bz = rows[B.r];
  const g6 = new THREE.Group(); g6.userData.tag = "B06"; scene.add(g6);
  box(g6, 1.25, 0.12, 0.95, M(0xc9a36b), bx, 0.3, bz);
  const crateM = M(0x85b7eb);
  for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) for (let k = 0; k < 3; k++)
    box(g6, 0.38, 0.24, 0.42, crateM, bx - 0.4 + i * 0.4, 0.42 + k * 0.25, bz - 0.22 + j * 0.44, { edge: 0x185fa5 });
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.85, 1.0, 40),
    new THREE.MeshBasicMaterial({ color: 0x378add, side: THREE.DoubleSide, transparent: true, opacity: 0.7 }));
  ring.rotation.x = -Math.PI / 2;
  ring.position.set(bx, 0.02, bz);
  scene.add(ring);
  const p6 = plate("B06", 0.5);
  p6.position.set(bx, 0.68, bz + 0.47);
  g6.add(p6);
  const fl = new THREE.Group(); fl.userData.tag = "DECOR"; scene.add(fl);
  const yel = M(0xf2d22e);
  box(fl, 1.6, 0.8, 1.0, yel, -3, 0.25, 6.9, { edge: DARK });
  box(fl, 0.4, 0.75, 1.0, blk, -3.95, 0.25, 6.9);
  for (const [x, dz] of [[-3.5, -0.45], [-3.5, 0.45], [-2.4, -0.45], [-2.4, 0.45]]) box(fl, 0.06, 1.2, 0.06, blk, x, 1.05, 6.9 + dz);
  box(fl, 1.2, 0.06, 1.0, blk, -2.95, 2.25, 6.9);
  for (const dz of [-0.3, 0.3]) { box(fl, 0.08, 2.4, 0.08, blk, -2.1, 0.1, 6.9 + dz); box(fl, 1.1, 0.05, 0.12, M(0x888780), -1.5, 0.12, 6.9 + dz); }
  for (const [x, dz] of [[-3.6, -0.52], [-3.6, 0.52], [-2.4, -0.52], [-2.4, 0.52]]) {
    const w = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.26, 0.18, 20), blk);
    w.rotation.x = Math.PI / 2; w.position.set(x, 0.26, 6.9 + dz); fl.add(w);
  }
  for (const [[x, z], i] of [[[2, 6.6], 0], [[3.6, 6.6], 1], [[2.8, 7.7], 2]]) for (let s = 0; s < (i === 2 ? 1 : 2); s++) {
    box(scene, 1.25, 0.12, 0.95, M(0xc9a36b), x, s * 0.9, z, { tag: "PAL" });
    box(scene, 1.2, 0.75, 0.9, M(0xf4f4f2), x, 0.12 + s * 0.9, z, { edge: 0xb4b2a9, tag: "PAL" });
  }
  const pp = [];
  const pipe = (a) => { const v = a.map((q) => new THREE.Vector3(...q)); for (let i = 0; i < v.length - 1; i++) pp.push(v[i], v[i + 1]); };
  pipe([[4, 6.2, -7.8], [4, 7.6, -7.8], [10.3, 7.6, -7.8], [10.3, 7.6, -0.6], [10.3, 2.73, -0.6]]);
  pipe([[10.2, 6.2, -7.8], [10.6, 6.0, -7.8], [10.6, 6.0, 6.4], [10.6, 0.93, 6.4]]);
  scene.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pp), new THREE.LineBasicMaterial({ color: 0x378add })));
  const ctl = controller(scene, -11.95, 1.4, 6.1, true);
  const gw = gatewayBox(scene, -11.93, 1.6, 3.6, true);
  box(scene, 0.12, 0.14, 0.34, blk, -11.94, 1.55, 6.75, { tag: "MODEM" });
  box(scene, 0.03, 0.35, 0.03, blk, -11.94, 1.69, 6.88, { tag: "MODEM" });
  const route = attackLine(scene, [[-17, 5, 11], [-11.94, 1.7, 6.75], [-11.9, 1.7, 6.1]]);
  const stock = {
    set(state) {   // ok | warm | out | harmed : the room warms; B06 is the stock the graph knows about
      const warm = state !== "ok", c = new THREE.Color();
      for (let i = 0; i < base.length; i++) loads.setColorAt(i, c.setHex(warm ? 0xf5d9a8 : base[i]));
      loads.instanceColor.needsUpdate = true;
      crateM.color.setHex(state === "harmed" ? 0x6b6a65 : state === "out" ? 0xef9f27 : state === "warm" ? 0xb5c9e0 : 0x85b7eb);
      ring.material.color.setHex(state === "harmed" ? 0xe24b4a : state === "out" ? 0xef9f27 : 0x378add);
      floorM.color.setHex(state === "out" || state === "harmed" ? 0xf2d3c8 : 0xdcdcd9);
    },
  };
  return {
    scene, target: new THREE.Vector3(-0.5, 2.0, -0.5), half: 12.5, walls: { back, left, z: -8.5, x: -12 },
    ctl, gw, stock, fans, lines: { blocked: route, through: route }, counts,
    hud: [-0.5, 8.8, -1],
    attacked: "U05",
    pins: { U05: [bx, 1.25, bz + 0.48], U10: [11.2, 1.6, -0.6], U06: [10.1, 1.0, 6.4] },
    presets: {
      iso: { label: "Whole room", th: 0.785, ph: 0.955, zoom: 1, tgt: [-0.5, 2.0, -0.5] },
      B06: { label: "B06, the milk", th: 0.55, ph: 1.05, zoom: 2.6, tgt: [bx, 0.9, bz] },
      CTL: { label: "Controller + 4G modem", th: 1.1, ph: 1.12, zoom: 2.8, tgt: [-11.5, 1.7, 5.8] },
      R3: { label: "R3 cooling units", th: 0.25, ph: 1.12, zoom: 2.1, tgt: [-2, 6.2, -7.8] },
      SHOP: { label: "Shop floor: U10, U06", th: 1.0, ph: 1.05, zoom: 2.0, tgt: [10.2, 1.3, 2.8] },
      top: { label: "From above", th: 0.01, ph: 0.25, zoom: 0.95, tgt: [0, 0, 0] },
    },
    callouts: [
      { a: [-11.9, 1.65, 6.4], look: [-11.95, 1.6, 6.4], from: [-8.6, 2.9, 9.4], label: "Controller + 4G modem", view: "CTL", tag: "MODEM" },
      { a: [-2, 6.6, -7.8], look: [-2, 6.55, -8.1], from: [-0.6, 8.6, -4.6], label: "R3 cooling units", view: "R3", tag: "R3" },
      { a: [bx, 1.1, bz + 0.5], look: [bx, 0.8, bz], from: [bx + 2.0, 2.4, bz + 3.8], label: "B06, the milk", view: "B06", tag: "B06" },
    ],
  };
}

const CTL = { idle: [0x888780, 0x888780], ok: [0x639922, 0x97c459], bad: [0xa32d2d, 0xe24b4a], safe: [0xba7517, 0xef9f27] };

export function createSites(el, { onPick } = {}) {
  let W = el.clientWidth, H = el.clientHeight;
  const bg = new THREE.Color(getComputedStyle(document.documentElement).getPropertyValue("--card").trim() || "#ffffff");
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 400);
  // One WebGL renderer for everything: the close-up circles are drawn by it into a corner, then copied to small
  // 2D canvases. Browsers allow only a few WebGL contexts per page (Safari the fewest).
  const ren = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  ren.setPixelRatio(Math.min(2, devicePixelRatio));
  ren.shadowMap.enabled = true;
  ren.shadowMap.type = THREE.PCFSoftShadowMap;
  ren.setClearColor(bg);
  ren.domElement.className = "main";
  el.append(ren.domElement);
  const over = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  over.classList.add("leaders");
  el.append(over);
  const hud = document.createElement("div");
  hud.className = "hud";
  el.append(hud);
  const pinLayer = document.createElement("div");
  pinLayer.className = "pins";
  el.append(pinLayer);
  const pinData = {};            // site -> { unit: {text, title, tone} }, filled by app code from the graph
  let pinEls = [];
  function drawPins() {
    pinLayer.innerHTML = "";
    pinEls = Object.entries(cur.pins).filter(([u]) => pinData[cur.id]?.[u]).map(([u, at]) => {
      const d = pinData[cur.id][u], b = document.createElement("button");
      b.type = "button";
      b.className = "pin";
      b.dataset.tone = d.tone || "";
      b.title = d.title || "";
      b.innerHTML = d.html;
      b.addEventListener("pointerdown", (e) => e.stopPropagation());
      b.addEventListener("click", () => onPick?.(u));
      pinLayer.append(b);
      return { b, at };
    });
  }

  const sites = { H1: buildH1(), S2: buildS2() };
  for (const [id, s] of Object.entries(sites)) {
    s.id = id;
    s.scene.background = bg;
    s.pulse = new THREE.Mesh(new THREE.SphereGeometry(s.half * 0.014, 16, 12), new THREE.MeshBasicMaterial({ color: 0xe24b4a }));
    s.pulse.visible = false;
    s.scene.add(s.pulse);
  }
  let cur = sites.H1, dirty = true, frameNo = 0, pulseT = 0;
  const view = { th: 0.785, ph: 0.955, zoom: 1, tgt: new THREE.Vector3() };
  const aim = { th: 0.785, ph: 0.955, zoom: 1, tgt: new THREE.Vector3() };
  let presetCb = null;

  const insets = [0, 1, 2].map((i) => {
    const cv = document.createElement("canvas");
    const wrap = document.createElement("div");
    wrap.className = "inset";
    const lb = document.createElement("span");
    wrap.append(cv, lb);
    el.append(wrap);
    cv.addEventListener("pointerdown", (e) => e.stopPropagation());
    cv.addEventListener("click", (e) => {
      e.stopPropagation();
      const c = cur.callouts[i];
      preset(c.view);
      onPick?.(c.tag);
    });
    return { cv, ctx: cv.getContext("2d"), wrap, lb, cam: new THREE.PerspectiveCamera(30, 1, 0.1, 80) };
  });

  function layout() {
    W = el.clientWidth; H = el.clientHeight;
    ren.setSize(W, H);
    const REF = 1.0;                                   // width/height the scenes were framed for
    const half = cur.half * Math.max(1, REF / (W / H)); // narrower box: zoom out so the room's width still fits
    cam.left = -half * W / H; cam.right = half * W / H; cam.top = half; cam.bottom = -half;
    cam.updateProjectionMatrix();
    const R = W < 560 ? 34 : 54, pr = ren.getPixelRatio();
    const pos = [[10, 10], [W - 2 * R - 12, 10], [10, H - 2 * R - 34]];
    insets.forEach((s, i) => {
      s.cv.width = s.cv.height = Math.round(2 * R * pr);
      s.cv.style.width = s.cv.style.height = 2 * R + "px";
      s.cv.title = `Show ${cur.callouts[i]?.label ?? ""}`;
      Object.assign(s.wrap.style, { left: pos[i][0] + "px", top: pos[i][1] + "px", width: 2 * R + "px" });
      s.wrap.classList.toggle("right", i === 1);
      s.R = R; s.cx = pos[i][0] + R; s.cy = pos[i][1] + R;
    });
    dirty = true;
  }

  function preset(key, instant = false) {
    const p = cur.presets[key];
    if (!p) return;
    Object.assign(aim, { th: p.th, ph: p.ph, zoom: p.zoom });
    aim.tgt.set(...p.tgt);
    if (instant) { Object.assign(view, { th: p.th, ph: p.ph, zoom: p.zoom }); view.tgt.set(...p.tgt); }
    presetCb?.(key);
  }

  function show(id) {
    cur = sites[id];
    cur.callouts.forEach((c, i) => {
      const s = insets[i];
      s.cam.position.set(...c.from);
      s.cam.lookAt(...c.look);
      s.lb.textContent = c.label;
    });
    layout();
    preset("iso", true);
    drawPins();
  }

  // the camera moves only when the person drags, zooms or picks a view
  let drag = false, moved = 0, px = 0, py = 0;
  const ray = new THREE.Raycaster(), mv = new THREE.Vector2();
  el.addEventListener("pointerdown", (e) => {
    drag = true; moved = 0; px = e.clientX; py = e.clientY;
    el.setPointerCapture(e.pointerId);
  });
  el.addEventListener("pointermove", (e) => {
    if (!drag) return;
    moved += Math.abs(e.clientX - px) + Math.abs(e.clientY - py);
    aim.th = view.th = view.th - (e.clientX - px) * 0.008;
    aim.ph = view.ph = Math.max(0.2, Math.min(1.4, view.ph - (e.clientY - py) * 0.008));
    px = e.clientX; py = e.clientY;
  });
  el.addEventListener("pointerup", (e) => {
    if (!drag) return;
    drag = false;
    if (moved > 4) return presetCb?.(null);
    const r = el.getBoundingClientRect();
    mv.set((e.clientX - r.left) / W * 2 - 1, -((e.clientY - r.top) / H) * 2 + 1);
    ray.setFromCamera(mv, cam);
    for (const h of ray.intersectObjects(cur.scene.children, true)) {
      let o = h.object, hidden = false;
      for (let q = o; q; q = q.parent) if (q.visible === false) hidden = true;
      if (hidden || o.type === "Line" || o.type === "LineSegments" || o === cur.pulse || o.material?.transparent) continue;
      while (o && !o.userData.tag) o = o.parent;
      if (o) { onPick?.(o.userData.tag); break; }
    }
  });
  el.addEventListener("pointercancel", () => (drag = false));
  el.addEventListener("wheel", (e) => {          // zoom only with Ctrl or a pinch, so the page still scrolls
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    setZoom(aim.zoom * (1 - e.deltaY * 0.002));
  }, { passive: false });
  function setZoom(z) { aim.zoom = Math.max(0.7, Math.min(4, z)); presetCb?.(null); }
  new ResizeObserver(layout).observe(el);

  const scr = (v) => {
    const p = new THREE.Vector3(...v).project(cam);
    return [(p.x + 1) / 2 * W, (1 - p.y) / 2 * H];
  };

  function drawInsets() {
    const { back, left } = cur.walls;
    const was = [back.visible, left.visible];
    back.visible = left.visible = true;
    const R = insets[0].R, side = 2 * R, px = Math.round(side * ren.getPixelRatio());
    ren.setScissorTest(true);
    ren.setViewport(0, 0, side, side);
    ren.setScissor(0, 0, side, side);
    cur.callouts.forEach((c, i) => {
      const k = insets[i];
      ren.render(cur.scene, k.cam);
      k.ctx.drawImage(ren.domElement, 0, ren.domElement.height - px, px, px, 0, 0, k.cv.width, k.cv.height);
    });
    ren.setScissorTest(false);
    ren.setViewport(0, 0, W, H);
    [back.visible, left.visible] = was;
  }

  let hudText = "", hudTone = "";
  function paintHud() {
    if (hud.textContent !== hudText) hud.textContent = hudText;
    hud.dataset.tone = hudTone;
    hud.hidden = !hudText;
  }
  function frame() {
    frameNo++;
    const k = 0.12;
    view.th += (aim.th - view.th) * k;
    view.ph += (aim.ph - view.ph) * k;
    view.zoom += (aim.zoom - view.zoom) * k;
    view.tgt.lerp(aim.tgt, k);
    if (Math.abs(cam.zoom - view.zoom) > 1e-4) { cam.zoom = view.zoom; cam.updateProjectionMatrix(); }
    for (const f of cur.fans) f.g.rotation[f.axis] -= 0.12;
    const line = [cur.lines.through, cur.lines.blocked].find((l) => l.visible);
    cur.pulse.visible = !!line;
    if (line) {                                  // a dot travels along the attack's path
      const pts = line.userData.pts, n = pts.length - 1;
      pulseT = (pulseT + 0.012) % 1;
      const seg = Math.min(n - 1, Math.floor(pulseT * n)), f = pulseT * n - seg;
      cur.pulse.position.lerpVectors(pts[seg], pts[seg + 1], f);
    }
    if (dirty || frameNo % 6 === 0) { drawInsets(); dirty = false; }
    const t = view.tgt, d = cur.half * 4;
    cam.position.set(t.x + d * Math.sin(view.th) * Math.sin(view.ph), t.y + d * Math.cos(view.ph),
                     t.z + d * Math.cos(view.th) * Math.sin(view.ph));
    cam.lookAt(t);
    cur.walls.back.visible = cam.position.z > cur.walls.z;
    cur.walls.left.visible = cam.position.x > cur.walls.x;
    ren.render(cur.scene, cam);
    let s = "";
    cur.callouts.forEach((c, i) => {
      const k2 = insets[i];
      const [ax, ay] = scr(c.a), sx = ax > k2.cx ? k2.cx + k2.R : k2.cx - k2.R;
      s += `<path d="M${sx} ${k2.cy} H${ax} V${ay}"/><circle cx="${ax}" cy="${ay}" r="3"/>`;
    });
    over.innerHTML = s;
    for (const { b, at } of pinEls) {
      const [x, y] = scr(at);
      b.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px) translate(-50%, -100%)`;
    }
    paintHud();
    requestAnimationFrame(frame);
  }

  show("H1");
  frame();

  const api = {
    show,
    preset,
    presets: (id) => Object.entries(sites[id].presets).map(([key, p]) => ({ key, label: p.label })),
    onPreset: (cb) => (presetCb = cb),
    zoom: (f) => setZoom(aim.zoom * f),
    counts: (id) => sites[id].counts,
    set(id, { stock, ctl, line, gw, hud, tone } = {}) {
      const s = sites[id];
      dirty = true;
      if (stock) {
        s.stock.set(stock);
        api.pinTone(id, s.attacked, { ok: "", warm: "warn", out: "bad", harmed: "bad" }[stock]);
      }
      if (ctl) { const [a, b] = CTL[ctl]; s.ctl.mat.color.setHex(a); s.ctl.led.material.color.setHex(b); }
      if (line !== undefined) {
        s.lines.blocked.visible = line === "blocked";
        s.lines.through.visible = line === "through" || (s.lines.blocked === s.lines.through && line === "blocked");
      }
      if (gw) s.gw.mat.color.setHex(gw === "off" ? 0xb4b2a9 : gw === "block" ? 0x639922 : 0x378add);
      if (hud !== undefined && s === cur) { hudText = hud; hudTone = tone || ""; paintHud(); }
      if (hud !== undefined) s.hudText = hud, s.hudTone = tone || "";
    },
    pins(id, data) { pinData[id] = data; if (sites[id] === cur) drawPins(); },
    pinTone(id, unit, tone) {
      const d = pinData[id]?.[unit];
      if (!d || d.tone === tone) return;
      d.tone = tone;
      if (sites[id] === cur) drawPins();
    },
    restoreHud(id) { const s = sites[id]; hudText = s.hudText || ""; hudTone = s.hudTone || ""; },
  };
  return api;
}
