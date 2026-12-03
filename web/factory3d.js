// The factory as a living architectural model: white forms, ink outlines, blueprint floor.
// Colour appears only as state: orange = rejected by a guard, green = pass / correct, red = wrong.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { CSS2DRenderer, CSS2DObject } from "three/addons/renderers/CSS2DRenderer.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

const C = {
  paper: 0xf7f3ea, paper2: 0xeee8dc, white: 0xfdfbf6, ink: 0x252d45, ink3: 0x8a90a3,
  grid: 0xd5deec, gridMajor: 0xb9c8e0, orange: 0xe37b2f, green: 0x3f9b67, red: 0xd2453b, blue: 0x3a5fb0,
};
export const STATION_X = [-24, -16, -8, 0, 8, 16, 26];
// one colour per station (strong accent + pastel body), mirrored in the CSS --s1..--s7 tokens
export const STATION_COLORS = [
  [0x4f7fd0, 0xdce6f7], [0x8a6bd1, 0xe7e0f6], [0xe8893a, 0xf8e4d0], [0xd6588a, 0xf6dce7],
  [0x3fa46c, 0xd9efe2], [0x2fa3b0, 0xd5eef1], [0xd9a52c, 0xf5eac8],
];
const BELT = { x0: -27, x1: 19.5, y: 0.62, w: 2.6 };
const SPEED = 3.0;
const ease = (t) => 1 - Math.pow(1 - t, 4);

export function createFactory(container, { stations, onStation, reducedMotion }) {
  // ------------------------------------------------------------------ renderer, camera
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  container.appendChild(renderer.domElement);
  const labels = new CSS2DRenderer();
  labels.domElement.style.cssText = "position:absolute;inset:0;pointer-events:none";
  container.appendChild(labels.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xf1ece2);
  const FR = 30;
  const camera = new THREE.OrthographicCamera(-FR, FR, FR, -FR, -200, 400);
  const home = { target: new THREE.Vector3(2.5, 1.5, 1.5), zoom: 1 };
  camera.position.set(12, 30, 44).add(home.target);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.copy(home.target);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  // free movement: look from almost straight above down to nearly floor level, all the way round
  controls.minPolarAngle = 0.12; controls.maxPolarAngle = 1.45;
  controls.minZoom = 0.3; controls.maxZoom = 6;
  controls.screenSpacePanning = true;
  controls.zoomToCursor = true;
  controls.touches = { ONE: THREE.TOUCH.ROTATE, TWO: THREE.TOUCH.DOLLY_PAN };
  controls.addEventListener("start", () => { tween = null; });

  // ------------------------------------------------------------------ light
  scene.add(new THREE.HemisphereLight(0xffffff, 0xd9d0bd, 1.25));
  const sun = new THREE.DirectionalLight(0xfff8ee, 1.9);
  sun.position.set(-18, 40, 26);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -45, right: 45, top: 30, bottom: -30, near: 1, far: 120 });
  sun.shadow.bias = -0.0008; sun.shadow.radius = 4;
  scene.add(sun);

  // ------------------------------------------------------------------ materials + helpers
  const M = {
    white: new THREE.MeshStandardMaterial({ color: C.white, roughness: 0.92 }),
    paper2: new THREE.MeshStandardMaterial({ color: C.paper2, roughness: 0.95 }),
    ink: new THREE.MeshStandardMaterial({ color: C.ink, roughness: 0.7 }),
    edge: new THREE.LineBasicMaterial({ color: C.ink }),
    edgeSoft: new THREE.LineBasicMaterial({ color: C.ink3 }),
  };
  const led = (c) => new THREE.MeshStandardMaterial({ color: c, emissive: c, emissiveIntensity: 0.0, roughness: 0.4 });

  function box(w, h, d, mat = M.white, r = 0.08) {
    const g = r ? new RoundedBoxGeometry(w, h, d, 2, r) : new THREE.BoxGeometry(w, h, d);
    const m = new THREE.Mesh(g, mat);
    m.castShadow = m.receiveShadow = true;
    m.add(new THREE.LineSegments(new THREE.EdgesGeometry(g, 35), M.edge));
    return m;
  }
  function at(obj, x, y, z) { obj.position.set(x, y, z); return obj; }
  function label(html, cls, pos, parent = scene) {
    const el = document.createElement("div");
    el.className = cls; el.innerHTML = html;
    const o = new CSS2DObject(el);
    o.position.copy(pos);
    parent.add(o);
    return o;
  }
  function canvasTex(w, h, draw) {
    const cv = document.createElement("canvas");
    cv.width = w; cv.height = h;
    draw(cv.getContext("2d"), w, h);
    const t = new THREE.CanvasTexture(cv);
    t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
    return t;
  }

  // ------------------------------------------------------------------ floor
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(160, 100), new THREE.MeshStandardMaterial({ color: 0xece6d8, roughness: 1 }));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  const g1 = new THREE.GridHelper(160, 160, C.grid, C.grid); g1.position.y = 0.01; g1.material.transparent = true; g1.material.opacity = 0.55; scene.add(g1);
  const g2 = new THREE.GridHelper(160, 32, C.gridMajor, C.gridMajor); g2.position.y = 0.012; scene.add(g2);

  // ------------------------------------------------------------------ conveyor
  const beltTex = canvasTex(256, 64, (c, w, h) => {
    c.fillStyle = "#e9e3d6"; c.fillRect(0, 0, w, h);
    c.strokeStyle = "#c9c1b0"; c.lineWidth = 3;
    for (let x = 0; x < w; x += 32) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x, h); c.stroke(); }
  });
  beltTex.wrapS = THREE.RepeatWrapping; beltTex.repeat.set((BELT.x1 - BELT.x0) / 2, 1);
  const beltLen = BELT.x1 - BELT.x0;
  const belt = box(beltLen, 0.5, BELT.w, M.white, 0.12);
  at(belt, (BELT.x0 + BELT.x1) / 2, BELT.y - 0.3, 0); scene.add(belt);
  const beltTop = new THREE.Mesh(new THREE.PlaneGeometry(beltLen - 0.3, BELT.w - 0.5), new THREE.MeshStandardMaterial({ map: beltTex, roughness: 1 }));
  beltTop.rotation.x = -Math.PI / 2; at(beltTop, (BELT.x0 + BELT.x1) / 2, BELT.y - 0.04, 0); beltTop.receiveShadow = true; scene.add(beltTop);
  for (let x = BELT.x0 + 2; x < BELT.x1; x += 4.5) { // legs
    scene.add(at(box(0.3, BELT.y - 0.5, 0.3, M.white, 0), x, (BELT.y - 0.5) / 2, BELT.w / 2 - 0.3));
    scene.add(at(box(0.3, BELT.y - 0.5, 0.3, M.white, 0), x, (BELT.y - 0.5) / 2, -BELT.w / 2 + 0.3));
  }

  // ------------------------------------------------------------------ stations
  const pick = [];      // meshes that are clickable
  const S = {};         // handles for animated parts
  const stationGroups = STATION_X.map((x, i) => { const g = new THREE.Group(); g.position.x = x; g.userData.station = i; scene.add(g); return g; });
  function clickable(mesh, i) { mesh.userData.station = i; pick.push(mesh); return mesh; }
  function arch(group, i, w = 2.2, h = 3.0, depth = 1.0, top = 0.7) {
    const zs = BELT.w / 2 + 0.45;
    group.add(clickable(at(box(depth, h, 0.5), 0, h / 2, zs), i));
    group.add(clickable(at(box(depth, h, 0.5), 0, h / 2, -zs), i));
    const beam = clickable(at(box(depth + 0.2, top, zs * 2 + 0.5), 0, h + top / 2, 0), i);
    group.add(beam);
    return beam;
  }

  // 01 spec printer
  {
    const g = stationGroups[0];
    const desk = clickable(at(box(3.4, 1.8, 3.0), -0.6, 0.9, -3.6), 0); g.add(desk);
    const sheetTex = specTexture(0);
    const board = new THREE.Mesh(new THREE.PlaneGeometry(2.9, 2.2), new THREE.MeshStandardMaterial({ map: sheetTex, roughness: 1 }));
    board.rotation.set(-Math.PI / 2 + 0.55, 0, 0); at(board, -0.6, 2.25, -3.7); board.castShadow = true; g.add(board);
    board.add(new THREE.LineSegments(new THREE.EdgesGeometry(board.geometry), M.edge));
    for (let k = 0; k < 6; k++) g.add(at(box(1.7, 0.06, 1.3, M.white, 0.02), 1.2, 1.85 + k * 0.07, -3.4 + (k % 2) * 0.05));
    const chute = clickable(at(box(2.2, 0.3, 1.6), 0.2, 1.0, -1.4), 0); chute.rotation.x = 0.35; g.add(chute);
  }
  // 02 answer key vault + stamp
  {
    const g = stationGroups[1];
    const beam = arch(g, 1, 2.2, 3.2, 1.3, 1.6);
    const dial = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.14, 40), M.white);
    dial.rotation.x = Math.PI / 2; at(dial, 0, 4.0, BELT.w / 2 + 0.98); dial.castShadow = true; g.add(dial);
    dial.add(new THREE.LineSegments(new THREE.EdgesGeometry(dial.geometry, 30), M.edge));
    const notch = at(box(0.08, 0.32, 0.06, M.ink, 0), 0, 0.12, 0); dial.add(notch); notch.rotation.x = -Math.PI / 2; notch.position.set(0, 0.08, 0.16);
    S.dial = dial;
    const piston = at(box(0.7, 1.2, 0.7, M.white, 0.06), 0, 2.6, 0); g.add(piston); S.piston = piston; S.pistonY = 2.6;
    const keyMark = at(box(0.5, 0.06, 0.5, M.ink, 0.02), 0, -0.63, 0); piston.add(keyMark);
  }
  // 03 ambiguity gate + reject bin
  {
    const g = stationGroups[2];
    arch(g, 2, 2.2, 3.4, 0.9, 0.6);
    const scanMat = new THREE.MeshStandardMaterial({ color: C.orange, emissive: C.orange, emissiveIntensity: 0.9, transparent: true, opacity: 0.55, side: THREE.DoubleSide });
    const scan = new THREE.Mesh(new THREE.PlaneGeometry(0.06, BELT.w + 0.6), scanMat);
    scan.rotation.x = -Math.PI / 2; at(scan, 0, 3.38, 0); g.add(scan); S.scan = scan;
    const curtain = new THREE.Mesh(new THREE.PlaneGeometry(BELT.w + 0.4, 2.6), new THREE.MeshBasicMaterial({ color: C.orange, transparent: true, opacity: 0.0, side: THREE.DoubleSide }));
    curtain.rotation.y = Math.PI / 2; at(curtain, 0, BELT.y + 1.4, 0); g.add(curtain); S.curtain = curtain;
    // bin
    const bin = new THREE.Group(); at(bin, 0.4, 0, 5.4); g.add(bin);
    const wall = (w, d, x, z) => bin.add(clickable(at(box(w, 1.3, d, M.white, 0.05), x, 0.65, z), 2));
    wall(3.6, 0.2, 0, -1.4); wall(3.6, 0.2, 0, 1.4); wall(0.2, 2.8, -1.8, 0); wall(0.2, 2.8, 1.8, 0);
    bin.add(at(box(3.6, 0.12, 2.8, M.paper2, 0.02), 0, 0.06, 0));
    const ramp = at(box(1.0, 0.12, 3.2, M.white, 0.03), 0, 1.15, 2.6); ramp.rotation.x = 0.42; g.add(ramp);
    S.binPos = new THREE.Vector3(STATION_X[2] + 0.4, 0, 5.4);
    S.binTag = label("rejected", "tag3d", new THREE.Vector3(0.4, 2.3, 5.4), g);
  }
  // 04 renderer tunnel with four looks
  {
    const g = stationGroups[3];
    const zs = BELT.w / 2 + 0.55;
    g.add(clickable(at(box(3.4, 3.2, 0.7), 0, 1.6, zs), 3));
    g.add(clickable(at(box(3.4, 3.2, 0.7), 0, 1.6, -zs), 3));
    g.add(clickable(at(box(3.6, 1.1, zs * 2 + 0.7), 0, 3.75, 0), 3));
    const looks = ["clean", "sketch", "camera", "scan"];
    looks.forEach((lk, k) => {
      const tray = at(box(0.95, 0.08, 0.75, M.white, 0.02), -1.2 + k * 0.8, 4.35, -0.2);
      g.add(tray);
      const sw = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 0.6), new THREE.MeshStandardMaterial({ map: lookTexture(lk), roughness: 1 }));
      sw.rotation.x = -Math.PI / 2; at(sw, 0, 0.05, 0); tray.add(sw);
    });
    S.printLight = new THREE.PointLight(0xffffff, 0, 6); at(S.printLight, 0, 2.2, 0); g.add(S.printLight);
  }
  // 05 three validators
  {
    const g = stationGroups[4];
    S.leds = [];
    [-1.6, 0, 1.6].forEach((dx, k) => {
      const sub = new THREE.Group(); sub.position.x = dx; g.add(sub);
      arch(sub, 4, 2.2, 2.6 + k * 0.25, 0.55, 0.45);
      const l = new THREE.Mesh(new THREE.SphereGeometry(0.22, 20, 14), led(C.green));
      at(l, 0, 3.1 + k * 0.25, 0); sub.add(l); S.leds.push(l);
    });
  }
  // 06 exam hall: pods per model
  {
    const g = stationGroups[5];
    arch(g, 5, 2.2, 3.0, 1.2, 0.8);
    S.pods = [];
  }
  // 07 scoreboard plinth
  {
    const g = stationGroups[6];
    g.add(clickable(at(box(7.6, 0.35, 8.4, M.paper2, 0.1), 0, 0.18, 0), 6));
    S.bars = new THREE.Group(); g.add(S.bars);
  }

  // tint every station: pastel body, saturated accent on the tallest piece
  stationGroups.forEach((g, i) => {
    const [strong, soft] = STATION_COLORS[i];
    const body = new THREE.MeshStandardMaterial({ color: soft, roughness: 0.85 });
    const accent = new THREE.MeshStandardMaterial({ color: strong, roughness: 0.6 });
    const edge = new THREE.LineBasicMaterial({ color: new THREE.Color(strong).multiplyScalar(0.55) });
    let top = null;
    g.traverse((o) => {
      if (o.isMesh && o.material === M.white) { o.material = body; if (!top || o.position.y > top.position.y) top = o; }
      if (o.isLineSegments && o.material === M.edge) o.material = edge;
    });
    if (top && i !== 6) top.material = accent;
  });

  // station name labels
  const stationLabels = stations.map((s, i) => {
    const o = label(`<b>${String(i + 1).padStart(2, "0")}</b><span class="nm">${s.short}</span>`, `label3d s${i + 1}`, new THREE.Vector3(i === 6 ? 2.6 : 0, i === 6 ? 0.9 : 5.4, i === 6 ? 4.6 : 0), stationGroups[i]);
    o.element.addEventListener("click", () => onStation(i));
    return o;
  });

  // ------------------------------------------------------------------ textures for tiles
  function specTexture(seed) {
    return canvasTex(256, 192, (c, w, h) => {
      c.fillStyle = "#f4f0e6"; c.fillRect(0, 0, w, h);
      c.strokeStyle = "#cdd8ea"; c.lineWidth = 1;
      for (let x = 0; x < w; x += 16) { c.beginPath(); c.moveTo(x, 0); c.lineTo(x, h); c.stroke(); }
      for (let y = 0; y < h; y += 16) { c.beginPath(); c.moveTo(0, y); c.lineTo(w, y); c.stroke(); }
      c.fillStyle = "#252d45"; c.font = "600 17px JetBrains Mono, monospace";
      const lines = [["{ spec", ""], ["shelves:", " 4"], ["slots:", " 7"], ["R2:", " 40 Ω"], ["answer:", " ?"]];
      lines.forEach(([k, v], j) => { c.fillText(k + v, 18, 34 + j * 30); });
    });
  }
  function lookTexture(kind) {
    return canvasTex(128, 96, (c, w, h) => {
      c.fillStyle = kind === "sketch" ? "#f3efe1" : kind === "scan" ? "#ece6d4" : kind === "camera" ? "#5f6066" : "#ffffff";
      c.fillRect(0, 0, w, h);
      c.strokeStyle = kind === "camera" ? "#e8e4da" : "#252d45"; c.lineWidth = kind === "sketch" ? 3 : 2.5;
      c.beginPath();
      for (let x = 12; x < w - 12; x += 4) {
        const y = h / 2 + (kind === "sketch" ? Math.sin(x * 0.3) * 2 : 0) + Math.sin(x * 0.15) * 14;
        x === 12 ? c.moveTo(x, y) : c.lineTo(x, y);
      }
      c.stroke();
    });
  }
  const specTex = specTexture(1);
  const loader = new THREE.TextureLoader();
  let imageTex = [];           // [{tex, task}]
  function loadImages(items) {
    imageTex = items.map((t) => {
      const tex = loader.load(t.image); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
      return { tex, task: t };
    });
  }

  // ------------------------------------------------------------------ tiles
  const tiles = [];
  const tileGeo = new RoundedBoxGeometry(2.0, 0.16, 1.5, 2, 0.05);
  const tileEdges = new THREE.EdgesGeometry(tileGeo, 35);
  const faceGeo = new THREE.PlaneGeometry(1.84, 1.36);
  const reject = new THREE.MeshStandardMaterial({ color: C.orange, roughness: 0.6 });
  let models = [];             // [{key,label,acc}]

  function spawn(opts = {}) {
    const g = new THREE.Group();
    const body = new THREE.Mesh(tileGeo, M.white); body.castShadow = true; g.add(body);
    const edges = new THREE.LineSegments(tileEdges, opts.live ? new THREE.LineBasicMaterial({ color: C.blue }) : M.edge); g.add(edges);
    const face = new THREE.Mesh(faceGeo, new THREE.MeshStandardMaterial({ map: specTex, roughness: 1 }));
    face.rotation.x = -Math.PI / 2; face.position.y = 0.085; g.add(face);
    g.position.set(BELT.x0 + 1.2, BELT.y + 0.1, 0);
    scene.add(g);
    const src = opts.task ? null : imageTex.length ? imageTex[Math.floor(Math.random() * imageTex.length)] : null;
    const t = {
      g, body, face, edges, x: g.position.x, stage: 0, state: "belt", vy: 0, live: !!opts.live,
      rejectAt: opts.reject ?? (!opts.live && Math.random() < 0.34), src, task: opts.task || src?.task,
      liveTex: opts.tex, onStep: opts.onStep, done: opts.done, keyed: false,
    };
    if (t.live) { const ring = new THREE.Mesh(new THREE.RingGeometry(1.25, 1.42, 48), new THREE.MeshBasicMaterial({ color: C.blue, transparent: true, opacity: 0.85 })); ring.rotation.x = -Math.PI / 2; ring.position.y = -0.06; g.add(ring); t.ring = ring; }
    tiles.push(t);
    return t;
  }

  const flashes = [];
  function flash(mesh, color, dur = 0.6) {
    if (mesh.material.emissive) { mesh.material.emissive.setHex(color); mesh.material.color.setHex(color); }
    flashes.push({ mesh, t: 0, dur });
  }

  function crossing(t, i) {
    t.stage = i + 1;
    if (t.onStep) t.onStep(i);
    if (i === 1) { S.stampT = 0; t.keyed = true; const k = at(box(0.42, 0.05, 0.42, M.ink, 0.02), 0.62, 0.11, -0.42); t.g.add(k); }
    if (i === 2) {
      S.curtainT = 0;
      if (t.rejectAt) { t.state = "reject"; t.body.material = reject; t.face.visible = false; t.vy = 0; t.rz = 0; }   // animation only: the bin counter shows real numbers
      else S.scanOk = 0;
    }
    if (i === 3) {
      S.printT = 0;
      const tex = t.liveTex || t.src?.tex;
      if (tex) { t.face.material = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.9 }); }
    }
    if (i === 4) S.ledT = 0;
    if (i === 5) gradeAtExam(t);
  }

  function gradeAtExam(t) {
    S.pods.forEach((p) => {
      let c = null;
      const rec = t.task?.models?.[p.key];
      if (rec) c = rec.correct;
      else if (!t.live && p.acc != null) c = Math.random() < p.acc;
      if (c === null) return;
      flash(p.lamp, c ? C.green : C.red, 0.9);
    });
    if (t.live && t.done) t.done();
  }

  // ------------------------------------------------------------------ models -> pods + scoreboard
  function setModels(list) {
    models = list;
    S.pods.forEach((p) => { stationGroups[5].remove(p.g); });
    S.pods = [];
    const n = list.length;
    list.forEach((m, k) => {
      const g = new THREE.Group();
      const dx = (k - (n - 1) / 2) * 3.3;
      at(g, dx, 0, 4.6); stationGroups[5].add(g);
      g.add(clickable(at(box(1.6, 1.4, 1.6, M.white, 0.2), 0, 0.7, 0), 5));
      const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.42, 28, 18), led(C.ink3));
      lamp.material.color.setHex(C.white); at(lamp, 0, 1.75, 0); lamp.castShadow = true; g.add(lamp);
      label(m.short, "pod3d", new THREE.Vector3(0, k % 2 ? 2.75 : 0.05, k % 2 ? 0 : 1.3), g);  // staggered so names never collide
      S.pods.push({ g, lamp, key: m.key, acc: m.acc });
    });
    // scoreboard bars
    while (S.bars.children.length) S.bars.remove(S.bars.children[0]);
    list.forEach((m, k) => {
      const z = (k - (n - 1) / 2) * 2.2;
      const h = Math.max(0.15, (m.acc ?? 0) * 7);
      const barMat = new THREE.MeshStandardMaterial({ color: m.color ?? 0xcfc8b8, roughness: 0.55 });
      const bar = at(box(1.3, h, 1.3, barMat, 0.06), -1.2, 0.35 + h / 2, z);
      bar.scale.y = 0.001; bar.userData.grow = { t: 0, h }; S.bars.add(bar);
      if (m.accNo != null) {
        const h2 = Math.max(0.12, m.accNo * 7);
        const ghost = at(box(0.6, h2, 0.6, M.paper2, 0.04), 0.4, 0.35 + h2 / 2, z);
        ghost.scale.y = 0.001; ghost.userData.grow = { t: 0, h: h2 }; S.bars.add(ghost);
      }
      label(`<strong>${m.acc == null ? "n/a" : Math.round(m.acc * 100) + "%"}</strong>${m.short}`, "score3d", new THREE.Vector3(2.4, 0.6, z), S.bars);  // names sit beside the bars
    });
  }

  function updateBin() {
    S.binTag.element.textContent = `${(S.rejectedBase + S.rejected).toLocaleString()} rejected`;
  }
  S.rejected = 0; S.rejectedBase = 0;

  // ------------------------------------------------------------------ camera focus
  let tween = null;
  function focus(i) {
    const x = STATION_X[i];
    const z = i === 2 ? 2.5 : i === 5 ? 2.4 : 0;
    tweenTo(new THREE.Vector3(x, 1.5, z), i === 6 ? 1.9 : 2.3);
    stationLabels.forEach((l, k) => l.element.classList.toggle("on", k === i));
  }
  function overview() {
    tweenTo(home.target.clone(), fitZoom());
    stationLabels.forEach((l) => l.element.classList.remove("on"));
  }
  function tweenTo(target, zoom) {
    tween = { t: 0, from: controls.target.clone(), to: target, z0: camera.zoom, z1: zoom, cam0: camera.position.clone() };
  }


  // ------------------------------------------------------------------ simple navigation (buttons + keyboard)
  const LIMIT = 46;  // keep the target over the factory floor
  function clampTarget() {
    controls.target.x = Math.max(-LIMIT, Math.min(LIMIT, controls.target.x));
    controls.target.z = Math.max(-LIMIT / 2, Math.min(LIMIT / 2, controls.target.z));
  }
  function pan(right, forward) {      // in screen terms: right / forward along the floor
    tween = null;
    const dir = new THREE.Vector3(); camera.getWorldDirection(dir); dir.y = 0; dir.normalize();
    const side = new THREE.Vector3().crossVectors(dir, new THREE.Vector3(0, 1, 0)).normalize();
    const k = 4 / camera.zoom;
    const move = side.multiplyScalar(right * k).add(dir.multiplyScalar(forward * k));
    const before = controls.target.clone();
    controls.target.add(move); clampTarget();
    camera.position.add(controls.target.clone().sub(before));
  }
  function rotate(deg) {
    tween = null;
    const off = camera.position.clone().sub(controls.target);
    off.applyAxisAngle(new THREE.Vector3(0, 1, 0), THREE.MathUtils.degToRad(deg));
    camera.position.copy(controls.target).add(off);
  }
  function tilt(deg) {
    tween = null;
    const off = camera.position.clone().sub(controls.target);
    const sph = new THREE.Spherical().setFromVector3(off);
    sph.phi = Math.max(controls.minPolarAngle, Math.min(controls.maxPolarAngle, sph.phi + THREE.MathUtils.degToRad(deg)));
    camera.position.copy(controls.target).add(new THREE.Vector3().setFromSpherical(sph));
  }
  function zoomBy(f) {
    tween = null;
    camera.zoom = Math.max(controls.minZoom, Math.min(controls.maxZoom, camera.zoom * f));
    camera.updateProjectionMatrix();
  }
  function resetView() {
    const dist = camera.position.distanceTo(controls.target) || 55;
    camera.position.copy(controls.target).add(new THREE.Vector3(12, 30, 44).setLength(dist));
    overview();
  }
  window.addEventListener("keydown", (e) => {
    if (e.target.closest?.("input, select, textarea, [contenteditable]") || e.ctrlKey || e.metaKey || e.altKey) return;
    if (container.offsetParent === null) return;        // factory view hidden
    const k = e.key.toLowerCase();
    const act = { arrowleft: () => pan(-1, 0), a: () => pan(-1, 0), arrowright: () => pan(1, 0), d: () => pan(1, 0),
      arrowup: () => pan(0, 1), w: () => pan(0, 1), arrowdown: () => pan(0, -1), s: () => pan(0, -1),
      q: () => rotate(-15), e: () => rotate(15), "+": () => zoomBy(1.2), "=": () => zoomBy(1.2), "-": () => zoomBy(1 / 1.2),
      r: () => resetView(), pageup: () => tilt(-8), pagedown: () => tilt(8) }[k];
    if (act) { act(); e.preventDefault(); }
  });

  // ------------------------------------------------------------------ input
  const ray = new THREE.Raycaster(); const ndc = new THREE.Vector2(); let downAt = null;
  renderer.domElement.addEventListener("pointerdown", (e) => { downAt = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener("pointerup", (e) => {
    if (!downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 5) return;
    const r = renderer.domElement.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const hit = ray.intersectObjects(pick, false)[0];
    if (hit) onStation(hit.object.userData.station);
  });
  renderer.domElement.style.cursor = "grab";

  // ------------------------------------------------------------------ sizing (panel-aware)
  // the explainer panel covers the left side (desktop) or the bottom (phone): keep the scene in the free area
  let inset = { left: 0, bottom: 0 };
  function fitZoom() {
    const W = container.clientWidth, H = container.clientHeight;
    const fw = (W - inset.left) / W, fh = (H - inset.bottom) / H;
    const byWidth = (2 * FR * (W / H) * fw) / (W < 720 ? 74 : 64);        // the line + scoreboard is ~64 units on screen
    const byHeight = (2 * FR * fh) / 30;                 // and ~30 units tall
    return Math.max(0.3, Math.min(2.2, Math.min(byWidth, byHeight)));
  }
  function resize() {
    const w = container.clientWidth, h = container.clientHeight;
    renderer.setSize(w, h); labels.setSize(w, h);
    const a = w / h;
    camera.left = -FR * a; camera.right = FR * a; camera.top = FR; camera.bottom = -FR;
    if (inset.left || inset.bottom) camera.setViewOffset(w, h, -inset.left / 2, inset.bottom / 2, w, h); else camera.clearViewOffset();
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(container);
  function setPanelInset(v) { inset = v; resize(); camera.zoom = fitZoom(); camera.updateProjectionMatrix(); }

  // ------------------------------------------------------------------ loop
  let paused = !!reducedMotion, spawnT = 0, last = performance.now();
  const clock = { t: 0 };
  function frame(now) {
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    if (!paused) step(dt);
    if (tween) {
      tween.t = Math.min(1, tween.t + dt / 0.75);
      const k = ease(tween.t);
      const off = tween.cam0.clone().sub(tween.from);
      controls.target.lerpVectors(tween.from, tween.to, k);
      camera.position.copy(controls.target).add(off);
      camera.zoom = tween.z0 + (tween.z1 - tween.z0) * k; camera.updateProjectionMatrix();
      if (tween.t >= 1) tween = null;
    }
    controls.update();
    renderer.render(scene, camera); labels.render(scene, camera);
    requestAnimationFrame(frame);
  }

  function step(dt) {
    clock.t += dt;
    beltTex.offset.x -= dt * SPEED / 2;
    spawnT -= dt;
    if (spawnT <= 0 && !liveBusy) { spawn(); spawnT = 1.35; }
    if (S.dial) S.dial.rotation.y += dt * 0.6;
    S.scan.position.x = Math.sin(clock.t * 4) * 0.35;

    // stamp piston, curtain, printer, leds
    if (S.stampT != null) { S.stampT += dt; const k = Math.sin(Math.min(1, S.stampT / 0.35) * Math.PI); S.piston.position.y = S.pistonY - k * 1.15; if (S.stampT > 0.35) S.stampT = null; }
    if (S.curtainT != null) { S.curtainT += dt; S.curtain.material.opacity = 0.22 * (1 - S.curtainT / 0.5); if (S.curtainT > 0.5) { S.curtainT = null; S.curtain.material.opacity = 0; } }
    if (S.printT != null) { S.printT += dt; S.printLight.intensity = 30 * Math.max(0, 1 - S.printT / 0.4); if (S.printT > 0.4) S.printT = null; }
    if (S.ledT != null) {
      S.ledT += dt;
      S.leds.forEach((l, k) => { const on = S.ledT > k * 0.18 && S.ledT < k * 0.18 + 0.45; l.material.emissiveIntensity = on ? 1.4 : 0; l.material.color.setHex(on ? C.green : C.white); });
      if (S.ledT > 1) S.ledT = null;
    }
    for (let i = flashes.length - 1; i >= 0; i--) {
      const f = flashes[i]; f.t += dt;
      f.mesh.material.emissiveIntensity = 1.6 * Math.max(0, 1 - f.t / f.dur);
      if (f.t > f.dur) { f.mesh.material.color.setHex(C.white); f.mesh.material.emissiveIntensity = 0; flashes.splice(i, 1); }
    }
    S.bars.children.forEach((b) => { const g = b.userData.grow; if (g && g.t < 1) { g.t = Math.min(1, g.t + dt / 1.2); b.scale.y = Math.max(0.001, ease(g.t)); } });

    // tiles
    for (let i = tiles.length - 1; i >= 0; i--) {
      const t = tiles[i];
      if (t.state === "belt") {
        const v = SPEED * (t.live ? 0.8 : 1);
        t.x += v * dt; t.g.position.x = t.x;
        while (t.stage < 6 && t.x >= STATION_X[t.stage] - 0.2 && t.stage <= 5) {
          if (t.stage === 0) { t.stage = 1; if (t.onStep) t.onStep(0); continue; }
          crossing(t, t.stage);
          if (t.state !== "belt") break;
        }
        if (t.ring) t.ring.material.opacity = 0.55 + 0.35 * Math.sin(clock.t * 6);
        if (t.x > BELT.x1 + 0.4) { t.state = "off"; t.vy = 0; }
      } else if (t.state === "reject") {
        // slide sideways down the ramp into the bin
        t.g.position.z += dt * 6;
        t.vy -= 22 * dt;
        if (t.g.position.z > 1.6) t.g.position.y = Math.max(0.35 + (t.pile ?? (t.pile = Math.random() * 0.5)), t.g.position.y + t.vy * dt);
        t.g.rotation.x += dt * 1.5; t.g.rotation.z += dt * (Math.random() - 0.5);
        if (t.g.position.z >= 5.2) { t.g.position.z = 5.2 + (Math.random() - 0.5) * 1.6; t.g.position.x = S.binPos.x + (Math.random() - 0.5) * 2.2; t.g.rotation.set(Math.random() * 0.4, Math.random() * 3, Math.random() * 0.3); t.state = "binned"; t.binAge = 0; }
      } else if (t.state === "binned") {
        t.binAge += dt;
        if (t.binAge > 9) { scene.remove(t.g); tiles.splice(i, 1); }
      } else if (t.state === "off") {
        t.vy -= 20 * dt; t.g.position.x += dt * 2; t.g.position.y += t.vy * dt;
        if (t.g.position.y < -3) { scene.remove(t.g); tiles.splice(i, 1); }
      }
    }
  }
  requestAnimationFrame(frame);

  // ------------------------------------------------------------------ live run
  let liveBusy = false;
  function runLive({ imageUrl, rejectedCount, task, onStep }) {
    return new Promise((resolve) => {
      liveBusy = true;
      const wasPaused = paused; paused = false;
      const tex = loader.load(imageUrl); tex.colorSpace = THREE.SRGBColorSpace;
      const ghosts = Math.min(rejectedCount, 4);
      S.rejected += rejectedCount; updateBin();       // real specs rejected while making this live task
      for (let k = 0; k < ghosts; k++) setTimeout(() => spawn({ reject: true }), k * 330);
      setTimeout(() => {
        spawn({ live: true, reject: false, tex, task, onStep, done: () => { liveBusy = false; if (wasPaused) paused = true; resolve(); } });
      }, ghosts * 330 + 200);
    });
  }

  return {
    loadImages, setModels, focus, overview, runLive, setPanelInset, pan, rotate, tilt, zoomBy, resetView, camera, controls,
    setRejectedBase(n) { S.rejectedBase = n; updateBin(); },
    pause(v) { paused = v; },
    get paused() { return paused; },
    resize,
  };
}
