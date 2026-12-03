// Results landscape: one row per model, one column per category, bar height = accuracy.
// Tall coloured bar = with the image. Thin pale bar beside it = the same questions asked blind.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { CSS2DRenderer, CSS2DObject } from "three/addons/renderers/CSS2DRenderer.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

const INK = 0x252d45, H = 9;
const ease = (t) => 1 - Math.pow(1 - t, 4);

export function createResults3D(container, { onHover }) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  container.appendChild(renderer.domElement);
  const labels = new CSS2DRenderer();
  labels.domElement.style.cssText = "position:absolute;inset:0;pointer-events:none";
  container.appendChild(labels.domElement);

  const scene = new THREE.Scene();
  const FR = 14;
  const camera = new THREE.OrthographicCamera(-FR, FR, FR, -FR, -100, 200);
  camera.position.set(22, 24, 26);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0, H * 0.42, 0);
  controls.enableDamping = true; controls.minPolarAngle = 0.35; controls.maxPolarAngle = 1.35;
  controls.minZoom = 0.5; controls.maxZoom = 3; controls.enablePan = false;
  controls.autoRotate = !matchMedia("(prefers-reduced-motion: reduce)").matches; controls.autoRotateSpeed = 0.35;
  renderer.domElement.addEventListener("pointerdown", () => (controls.autoRotate = false));

  scene.add(new THREE.HemisphereLight(0xffffff, 0xd9d0bd, 1.3));
  const sun = new THREE.DirectionalLight(0xfff8ee, 1.8);
  sun.position.set(-10, 26, 14); sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024);
  Object.assign(sun.shadow.camera, { left: -25, right: 25, top: 25, bottom: -25 });
  scene.add(sun);

  const world = new THREE.Group(); scene.add(world);
  let bars = [], grow = 0;
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();

  function label(html, cls, pos) {
    const el = document.createElement("div"); el.className = cls; el.innerHTML = html;
    const o = new CSS2DObject(el); o.position.copy(pos); world.add(o); return o;
  }

  function build(models, cats, catName) {
    while (world.children.length) world.remove(world.children[0]);
    bars = [];
    const nx = cats.length, nz = models.length, gx = 2.6, gz = 2.8;
    const W = nx * gx, D = nz * gz;
    const plinth = new THREE.Mesh(new RoundedBoxGeometry(W + 2, 0.5, D + 2, 2, 0.15), new THREE.MeshStandardMaterial({ color: 0xf6f1e7, roughness: 0.95 }));
    plinth.position.y = -0.25; plinth.receiveShadow = true; world.add(plinth);
    plinth.add(new THREE.LineSegments(new THREE.EdgesGeometry(plinth.geometry, 35), new THREE.LineBasicMaterial({ color: 0xb9b2a2 })));
    // reference planes at 50% and 100%
    [0.5, 1].forEach((v) => {
      const g = new THREE.EdgesGeometry(new THREE.BoxGeometry(W + 1.2, 0.001, D + 1.2));
      const l = new THREE.LineSegments(g, new THREE.LineDashedMaterial({ color: 0x9aa3b8, dashSize: 0.3, gapSize: 0.25 }));
      l.computeLineDistances(); l.position.y = v * H; world.add(l);
      label(`${v * 100}%`, "r3-axis", new THREE.Vector3(-W / 2 - 1.3, v * H, D / 2 + 0.6));
    });
    const x = (i) => -W / 2 + gx / 2 + i * gx, z = (k) => -D / 2 + gz / 2 + k * gz;
    cats.forEach((c, i) => label(catName(c), "r3-cat", new THREE.Vector3(x(i), 0, D / 2 + 1.2)));
    models.forEach((m, k) => {
      label(`<i style="background:${m.css}"></i>${m.label}`, "r3-model", new THREE.Vector3(W / 2 + 1.4, 0.2, z(k)));
      cats.forEach((c, i) => {
        const v = m.values[c];
        if (!v || v.acc == null) return;
        const h = Math.max(0.08, v.acc * H);
        const mat = new THREE.MeshStandardMaterial({ color: m.hex, roughness: 0.5, metalness: 0.05 });
        const b = new THREE.Mesh(new RoundedBoxGeometry(1.35, h, 1.35, 2, 0.08), mat);
        b.position.set(x(i) - 0.25, h / 2, z(k)); b.castShadow = b.receiveShadow = true;
        b.add(new THREE.LineSegments(new THREE.EdgesGeometry(b.geometry, 35), new THREE.LineBasicMaterial({ color: new THREE.Color(m.hex).multiplyScalar(0.55) })));
        b.userData = { h, m, c, v, kind: "image" }; b.scale.y = 0.001; world.add(b); bars.push(b);
        if (m.blind?.[c]?.acc != null) {
          const hb = Math.max(0.06, m.blind[c].acc * H);
          const gb = new THREE.Mesh(new RoundedBoxGeometry(0.45, hb, 0.45, 2, 0.05), new THREE.MeshStandardMaterial({ color: new THREE.Color(m.hex).lerp(new THREE.Color(0xffffff), 0.6), roughness: 0.8 }));
          gb.position.set(x(i) + 0.75, hb / 2, z(k)); gb.castShadow = true;
          gb.userData = { h: hb, m, c, v: m.blind[c], kind: "blind" }; gb.scale.y = 0.001; world.add(gb); bars.push(gb);
        }
      });
    });
    grow = 0;
    const span = Math.max(W + 4, D + 4, H * 1.9) + 4;
    camera.zoom = Math.min(2, (2 * FR) / span * Math.min(1, container.clientWidth / container.clientHeight)); camera.updateProjectionMatrix();
  }

  renderer.domElement.addEventListener("pointermove", (e) => {
    const r = renderer.domElement.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    const hit = ray.intersectObjects(bars, false)[0];
    bars.forEach((b) => b.material.emissive?.setHex(0x000000));
    if (hit) { hit.object.material.emissive.setHex(0x222222); onHover?.(hit.object.userData, e.clientX - r.left, e.clientY - r.top); }
    else onHover?.(null);
  });
  renderer.domElement.addEventListener("pointerleave", () => onHover?.(null));

  function resize() {
    const w = container.clientWidth, h = container.clientHeight; if (!w || !h) return;
    renderer.setSize(w, h); labels.setSize(w, h);
    const a = w / h; camera.left = -FR * a; camera.right = FR * a; camera.top = FR; camera.bottom = -FR; camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(container);

  let last = performance.now();
  (function loop(now) {
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    if (grow < 1) { grow = Math.min(1, grow + dt / 1.1); bars.forEach((b, i) => { const k = ease(Math.max(0, Math.min(1, grow * 1.6 - (i % 9) * 0.06))); b.scale.y = Math.max(0.001, k); b.position.y = (b.userData.h * k) / 2; }); }
    controls.update(); renderer.render(scene, camera); labels.render(scene, camera);
    requestAnimationFrame(loop);
  })(last);

  return { build, resize };
}
