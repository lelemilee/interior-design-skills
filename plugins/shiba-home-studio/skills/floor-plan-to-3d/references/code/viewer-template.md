# `viewer-template.html`

Save the code block below as `viewer-template.html` in your tools folder (see Prepare the tools in SKILL.md). Copy it exactly: it is 220 lines long. It is the viewer page that `make_viewer.py` fills in with the plan and its title.

Before saving, find the two placeholder words in capitals in the import map near the top. Replace the first with the web address of the three.js 0.170.0 module build (the file `build/three.module.js`) on a public CDN such as unpkg or jsDelivr, and the second with the address of the same version's `examples/jsm/` folder, ending with a slash. This keeps the line count the same. If the finished page stays blank, the browser console will show that one of these addresses is wrong or blocked.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root { color-scheme: light; }
  * { box-sizing: border-box; }
  html, body { margin: 0; height: 100%; font: 14px/1.4 system-ui, sans-serif; color: #2b2a27; background: #efece6; }
  #app { position: fixed; inset: 0; }
  #panel { position: fixed; top: 12px; left: 12px; width: 260px; max-height: calc(100% - 24px); overflow: auto;
           background: #fbfaf7; border: 1px solid #e4e0d8; border-radius: 12px; padding: 14px; box-shadow: 0 4px 18px rgba(0,0,0,.08); }
  h1 { font-size: 16px; margin: 0 0 2px; }
  .note { color: #77736b; font-size: 12px; margin: 0 0 12px; }
  h2 { font-size: 12px; text-transform: uppercase; letter-spacing: .06em; color: #77736b; margin: 14px 0 6px; }
  .row { display: flex; flex-wrap: wrap; gap: 6px; }
  button { font: inherit; font-size: 13px; padding: 6px 10px; border-radius: 8px; border: 1px solid #e4e0d8;
           background: #fff; color: #2b2a27; cursor: pointer; transition: background .15s, transform .05s; }
  button:hover { background: #f3efe8; }
  button:active { transform: translateY(1px); background: #ebe5db; }
  button:focus-visible, input:focus-visible + span { outline: 2px solid #b5613a; outline-offset: 2px; }
  button[aria-pressed="true"] { background: #2b2a27; color: #fff; border-color: #2b2a27; }
  label { display: flex; align-items: center; gap: 8px; margin: 4px 0; cursor: pointer; }
  .label3d { font-size: 12px; padding: 2px 6px; border-radius: 6px; background: rgba(255,255,255,.85); color: #2b2a27; pointer-events: none; white-space: nowrap; }
  .size { color: #77736b; }
  #hint { position: fixed; right: 12px; bottom: 12px; font-size: 12px; color: #77736b; background: rgba(251,250,247,.9); padding: 6px 10px; border-radius: 8px; }
  @media (max-width: 640px) { #panel { top: auto; bottom: 0; left: 0; right: 0; width: auto; max-height: 42%; border-radius: 12px 12px 0 0; } #hint { display: none; } }
</style>
<script type="importmap">
{ "imports": {
  "three": "THREE_MODULE_URL",
  "three/addons/": "THREE_ADDONS_URL"
} }
</script>
</head>
<body>
<div id="plan-data" data-plan="__PLAN_ATTR__" hidden></div>
<div id="app"></div>
<aside id="panel" aria-label="Plan controls">
  <h1 id="title"></h1>
  <p class="note" id="note"></p>
  <h2>View</h2>
  <div class="row">
    <button id="v3d" aria-pressed="true">3D</button>
    <button id="vtop" aria-pressed="false">Top</button>
    <button id="vwalls" aria-pressed="true">Walls</button>
    <button id="vlabels" aria-pressed="true">Labels</button>
  </div>
  <h2>Rooms</h2>
  <div class="row" id="rooms"></div>
  <div id="layerbox" hidden><h2>Options</h2><div id="layers"></div></div>
</aside>
<div id="hint">Drag to turn, scroll to zoom, right drag to move</div>
<script type="module">
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CSS2DRenderer, CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';

const PLAN = JSON.parse(document.getElementById('plan-data').dataset.plan);

const H = PLAN.ceiling || 2.6;
const FLOOR = { cement: 0xd6d1c8, wood: 0xd9b98f, tile: 0xe6e8e8, carpet: 0xcfc4b4 };
const KIND = {
  sofa: [0.8, 0xb9ad9a], pillows: [0, 0], rug: [0.02, 0xcabba3], coffee_table: [0.4, 0xa9825a], side_table: [0.5, 0xa9825a],
  floor_lamp: [1.5, 0xf2e6cf], ceiling_fan: [0, 0], pendant: [0, 0], tv_console: [0.45, 0xa9825a], plant: [1.1, 0x6f8c55],
  counter: [0.9, 0xe9e6e0], island: [0.9, 0xc9b79c], dining_table: [0.75, 0xa9825a], chair: [0.85, 0x8c7a62],
  bed: [0.55, 0xf0ebe2], wardrobe: [2.3, 0xe3ddd2], vanity: [0.85, 0xa9825a], desk: [0.75, 0xa9825a], daybed: [0.5, 0xd8cfc0],
};
const FACING = { S: 0, E: Math.PI / 2, N: Math.PI, W: -Math.PI / 2 };

document.getElementById('title').textContent = PLAN.name || 'Floor plan';
document.getElementById('note').textContent = PLAN.note || '';
document.title = PLAN.name || 'Floor plan';

const app = document.getElementById('app');
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
app.appendChild(renderer.domElement);
const labels = new CSS2DRenderer();
labels.domElement.style.position = 'fixed'; labels.domElement.style.inset = '0'; labels.domElement.style.pointerEvents = 'none';
app.appendChild(labels.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xefece6);
scene.add(new THREE.HemisphereLight(0xffffff, 0xd8d0c4, 1.6));
const sun = new THREE.DirectionalLight(0xffffff, 1.6);
sun.position.set(6, 12, -4); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -15, right: 15, top: 15, bottom: -15 });
scene.add(sun);

// Plan (x, y) maps to three (x, z); y up.
const pts = PLAN.walls.flatMap(w => [w.from, w.to]);
const minX = Math.min(...pts.map(p => p[0])), maxX = Math.max(...pts.map(p => p[0]));
const minY = Math.min(...pts.map(p => p[1])), maxY = Math.max(...pts.map(p => p[1]));
const centre = new THREE.Vector3((minX + maxX) / 2, 0, (minY + maxY) / 2);
const span = Math.max(maxX - minX, maxY - minY);

const camera = new THREE.PerspectiveCamera(45, 1, 0.05, 200);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;

const wallGroup = new THREE.Group(); scene.add(wallGroup);
const labelGroup = new THREE.Group(); scene.add(labelGroup);
const layerGroups = {};
const mat = c => new THREE.MeshStandardMaterial({ color: c, roughness: 0.85 });
const wallMat = mat(0xf7f5f0), glassMat = new THREE.MeshStandardMaterial({ color: 0x9fc3d8, transparent: true, opacity: 0.35 });

function slab(w, h, d, m) { const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); o.castShadow = o.receiveShadow = true; return o; }
function label(text, x, y, z, sub) {
  const el = document.createElement('div'); el.className = 'label3d';
  el.textContent = text;
  if (sub) { const s = document.createElement('span'); s.className = 'size'; s.textContent = ' ' + sub; el.appendChild(s); }
  const o = new CSS2DObject(el); o.position.set(x, y, z); labelGroup.add(o); return o;
}

for (const w of PLAN.walls) {
  const a = new THREE.Vector2(...w.from), b = new THREE.Vector2(...w.to);
  const L = a.distanceTo(b), u = b.clone().sub(a).normalize(), t = w.thickness || 0.15, ang = Math.atan2(u.y, u.x);
  const piece = (s0, s1, z0, z1, m = wallMat) => {
    if (s1 - s0 < 1e-3 || z1 - z0 < 1e-3) return;
    const c = a.clone().add(u.clone().multiplyScalar((s0 + s1) / 2));
    const o = slab(s1 - s0, z1 - z0, m === glassMat ? 0.02 : t, m);
    o.position.set(c.x, (z0 + z1) / 2, c.y); o.rotation.y = -ang; wallGroup.add(o);
  };
  let cur = -t / 2;
  for (const o of [...(w.openings || [])].sort((p, q) => p.at - q.at)) {
    const s0 = o.at, s1 = o.at + o.width, head = o.head ?? 2.1;
    piece(cur, s0, 0, H); piece(s0, s1, head, H);
    if (o.kind === 'window') { const sill = o.sill ?? 0.9; piece(s0, s1, 0, sill); piece(s0, s1, sill, head, glassMat); }
    cur = s1;
  }
  piece(cur, L + t / 2, 0, H);
}

const roomCentres = {};
for (const r of PLAN.rooms) {
  const shape = new THREE.Shape(r.polygon.map(([x, y]) => new THREE.Vector2(x, -y)));
  const g = new THREE.ShapeGeometry(shape); g.rotateX(-Math.PI / 2);
  const fm = mat(FLOOR[r.floor] ?? FLOOR.cement); fm.side = THREE.DoubleSide;
  const o = new THREE.Mesh(g, fm); o.receiveShadow = true; scene.add(o);
  const xs = r.polygon.map(p => p[0]), ys = r.polygon.map(p => p[1]);
  const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
  const area = Math.abs(r.polygon.reduce((s, [x, y], i) => { const [x2, y2] = r.polygon[(i + 1) % r.polygon.length]; return s + x * y2 - x2 * y; }, 0) / 2);
  roomCentres[r.name] = { x: cx, y: cy, size: Math.max(...xs) - Math.min(...xs) + Math.max(...ys) - Math.min(...ys) };
  label(r.name, cx, 0.05, cy, area.toFixed(1) + ' sq m');
}

for (const f of PLAN.furniture || []) {
  const [h, colour] = KIND[f.type] ?? [0.8, 0xb7a993];
  if (!h) continue;
  const w = f.w ?? 0.5, d = f.d ?? 0.5;
  const o = slab(w, h, d, mat(colour));
  o.position.set(f.at[0], h / 2, f.at[1]); o.rotation.y = -(FACING[f.facing] ?? 0);
  if (f.type === 'rug') o.castShadow = false;
  let parent = scene;
  if (f.layer) { parent = layerGroups[f.layer] ??= Object.assign(new THREE.Group(), { name: f.layer }); scene.add(parent); }
  parent.add(o);
}

// Controls
const press = (btn, on) => btn.setAttribute('aria-pressed', String(on));
function view3d() {
  camera.position.set(centre.x - span * 0.55 * fit, span * 0.9 * fit, centre.z + span * 0.95 * fit);
  controls.target.copy(centre); controls.enableRotate = true; controls.update();
  press(v3d, true); press(vtop, false);
}
function viewTop() {
  camera.position.set(centre.x, span * 1.35 * fit, centre.z + 0.001);
  controls.target.copy(centre); controls.enableRotate = false; controls.update();
  press(v3d, false); press(vtop, true);
}
const v3d = document.getElementById('v3d'), vtop = document.getElementById('vtop');
v3d.onclick = view3d; vtop.onclick = viewTop;
const vw = document.getElementById('vwalls');
vw.onclick = () => { wallGroup.visible = !wallGroup.visible; press(vw, wallGroup.visible); };
const vl = document.getElementById('vlabels');
vl.onclick = () => { labelGroup.visible = !labelGroup.visible; labels.domElement.style.display = labelGroup.visible ? '' : 'none'; press(vl, labelGroup.visible); };

const roomBox = document.getElementById('rooms');
const all = document.createElement('button'); all.textContent = 'Whole plan'; all.onclick = view3d; roomBox.appendChild(all);
for (const [name, c] of Object.entries(roomCentres)) {
  const b = document.createElement('button'); b.textContent = name;
  b.onclick = () => {
    controls.target.set(c.x, 0.8, c.y);
    camera.position.set(c.x - c.size * 0.35 * fit, c.size * 0.7 * fit, c.y + c.size * 0.55 * fit);
    controls.enableRotate = true; controls.update(); press(v3d, true); press(vtop, false);
  };
  roomBox.appendChild(b);
}
const layerNames = Object.keys(layerGroups);
if (layerNames.length) {
  document.getElementById('layerbox').hidden = false;
  for (const n of layerNames) {
    const l = document.createElement('label');
    l.innerHTML = '<input type="checkbox" checked> <span></span>';
    l.querySelector('span').textContent = n;
    l.querySelector('input').onchange = e => { layerGroups[n].visible = e.target.checked; };
    document.getElementById('layers').appendChild(l);
  }
}

// On a narrow screen the panel covers the bottom, so the picture is centred in
// the space above it, and the camera starts further back so the plan fits.
let fit = 1;
function resize() {
  const w = innerWidth, h = innerHeight;
  const p = matchMedia('(max-width: 640px)').matches ? document.getElementById('panel').offsetHeight : 0;
  renderer.setSize(w, h); labels.setSize(w, h);
  camera.aspect = w / (h + p);
  camera.setViewOffset(w, h + p, 0, p, w, h);
  fit = p ? Math.max(1, 1.3 / camera.aspect) : 1;
}
addEventListener('resize', resize); resize();
view3d();
renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); labels.render(scene, camera); });
</script>
</body>
</html>
```
