// 3D-прогулка по квартире: запечённый свет, точки обзора, двери, «сесть», день и вечер.
// Геометрия и свет приходят из assets/ (scene.glb, карты освещения, viewer.json),
// их собирает pipeline/blender/bake_web.py. Здесь нет ничего про конкретную квартиру.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

const params = new URLSearchParams(location.search);
const ASSETS = params.get('assets') || 'assets/';
const EYE = 1.6;            // высота глаз стоящего человека, м
const WALK_FOV = 60;        // объектив прогулки: шире — и предметы кажутся меньше, чем в жизни
const RADIUS = 0.22;        // «толщина» человека для столкновений, м

const canvas = document.getElementById('view');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(WALK_FOV, 1, 0.05, 200);
const orbit = new OrbitControls(camera, canvas);
orbit.enabled = false;
orbit.enableDamping = true;
orbit.maxPolarAngle = Math.PI * 0.49;

const state = {
  view: 'walk',           // walk | orbit
  mode: 'day', mix: 0, mixTo: 0,
  pos: new THREE.Vector2(1, 1), eye: EYE, eyeTo: EYE, yaw: 0, pitch: 0,
  go: null,               // цель перехода по двойному щелчку
  sitting: null,
  doorsOpen: false,
  keys: new Set(),
};
let V = null;                                   // viewer.json
const lit = [];                                 // материалы с картой освещения
const emissive = [];                            // светящиеся детали светильников
const doors = [];                               // { id, node, q0, sign, open, to, hinge, latch }
const floors = [];
const seatMeshes = new Map();
let ceiling = null;
const glassMat = new THREE.MeshBasicMaterial({ color: 0xdfe9ee, transparent: true, opacity: 0.14, depthWrite: false });

// ---------------------------------------------------------------- материал с запечённым светом
const VERT = `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
const FRAG = `
uniform sampler2D tDay; uniform sampler2D tEvening; uniform float uMix; uniform vec3 uColor; uniform float uRange;
varying vec2 vUv;
void main() {
  vec3 a = texture2D(tDay, vUv).rgb; vec3 b = texture2D(tEvening, vUv).rgb;
  vec3 light = mix(a * a, b * b, uMix) * uRange;     // карты хранят квадратный корень яркости
  gl_FragColor = vec4(uColor * light, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

function litMaterial(color, maps) {
  const m = new THREE.ShaderMaterial({
    uniforms: { tDay: { value: maps.day }, tEvening: { value: maps.evening }, uMix: { value: 0 },
                uColor: { value: color }, uRange: { value: V.range } },
    vertexShader: VERT, fragmentShader: FRAG,
    side: THREE.DoubleSide,     // грани с вывернутой нормалью иначе пропадают — и предмет выглядит чёрным
  });
  lit.push(m);
  return m;
}

function loadMap(file) {
  return new Promise((resolve, reject) => new THREE.TextureLoader().load(ASSETS + file, (t) => {
    t.flipY = false;
    t.colorSpace = THREE.NoColorSpace;
    t.generateMipmaps = false;
    t.minFilter = THREE.LinearFilter;
    t.magFilter = THREE.LinearFilter;
    resolve(t);
  }, undefined, reject));
}

// ---------------------------------------------------------------- загрузка
async function init() {
  V = await (await fetch(ASSETS + 'viewer.json')).json();
  document.getElementById('title').textContent = V.meta.name || 'Квартира';
  document.getElementById('release').textContent = [V.meta.release, V.meta.date].filter(Boolean).join(' · ');
  document.getElementById('info-basis').textContent = V.meta.basis || '';
  document.title = `${V.meta.name || 'Квартира'} — 3D-прогулка`;

  const maps = {};
  await Promise.all(Object.entries(V.atlases).flatMap(([g, files]) => Object.entries(files).map(async ([mode, file]) => {
    (maps[g] ||= {})[mode] = await loadMap(file);
  })));
  const gltf = await new GLTFLoader().loadAsync(ASSETS + V.glb);
  scene.add(gltf.scene);
  gltf.scene.updateMatrixWorld(true);

  const cache = new Map();
  const roots = [];
  gltf.scene.traverse((o) => { if (o.userData.kit_group) roots.push(o); });
  for (const o of roots) {
    const group = o.userData.kit_group;
    if (o.userData.kit_ceiling) ceiling = o;
    if (o.userData.kit_door) {
      const d = V.openings.find((x) => x.id === o.userData.kit_door);
      doors.push({ id: o.userData.kit_door, node: o, q0: o.quaternion.clone(), sign: o.userData.kit_door_sign || 1,
                   open: 0, to: 0, hinge: d.hinge, latch: d.latch });
    }
    o.traverse((mesh) => {
      if (!mesh.isMesh) return;
      mesh.userData.kit_root = o;
      const name = mesh.material.name || '';
      if (group === 'glass') { mesh.material = glassMat; mesh.renderOrder = 2; return; }
      if (V.emit[name]) {
        const e = V.emit[name];
        const mat = new THREE.MeshBasicMaterial({ color: new THREE.Color(e.rgb[0], e.rgb[1], e.rgb[2]) });
        mat.userData = { base: mat.color.clone(), day: e.day, evening: e.evening };
        emissive.push(mat);
        mesh.material = mat;
        return;
      }
      const key = name.replace(/\.\d+$/, '').replace(/__floor$/, '');
      const cfg = V.materials[key] || { color: '#bbbbbb' };
      if (!maps[group]) {                               // корпуса светильников: без карты освещения
        mesh.material = new THREE.MeshBasicMaterial({ color: new THREE.Color(cfg.color).multiplyScalar(0.6) });
        return;
      }
      const ck = group + '|' + key;
      if (!cache.has(ck)) cache.set(ck, litMaterial(new THREE.Color(cfg.color), maps[group]));
      mesh.material = cache.get(ck);
      if (o.name === 'floors') floors.push(mesh);
      if (o.userData.kit_item) seatMeshes.set(mesh, o.userData.kit_item);
    });
  }

  buildUI();
  const start = V.cameras.find((c) => c.id === params.get('stop')) || V.cameras[0];
  setMode(params.get('mode') || (start ? start.mode : 'day'), true);
  if (params.get('view') === 'orbit') setView('orbit'); else if (start) goStop(start.id, true); else teleport(V.rooms[0].center);
  if (params.get('shot')) document.body.classList.add('shot');
  resize();
  document.getElementById('loading').remove();
  renderer.setAnimationLoop(frame);
  requestAnimationFrame(() => requestAnimationFrame(() => { document.body.dataset.ready = '1'; }));
}

// ---------------------------------------------------------------- интерфейс
function button(parent, html, onClick) {
  const b = document.createElement('button');
  b.innerHTML = html;
  b.addEventListener('click', () => { onClick(); canvas.focus(); });
  parent.appendChild(b);
  return b;
}

function buildUI() {
  const stops = document.getElementById('stops');
  V.cameras.forEach((c, i) => { button(stops, `<b>${i + 1}</b>${c.title}`, () => goStop(c.id)).dataset.stop = c.id; });
  const seats = document.getElementById('seats');
  V.seats.forEach((s) => button(seats, s.name, () => sit(s.id)));
  const rooms = document.getElementById('rooms');
  V.rooms.forEach((r) => button(rooms, r.name, () => { setView('walk'); teleport(r.center); }));
  document.getElementById('btn-view').addEventListener('click', () => setView(state.view === 'walk' ? 'orbit' : 'walk'));
  document.getElementById('btn-mode').addEventListener('click', () => setMode(state.mode === 'day' ? 'evening' : 'day'));
  document.getElementById('btn-doors').addEventListener('click', () => setDoors(!state.doorsOpen));
  document.getElementById('btn-info').addEventListener('click', () => document.getElementById('info').showModal());
}

function setMode(mode, instant = false) {
  state.mode = mode === 'evening' ? 'evening' : 'day';
  state.mixTo = state.mode === 'evening' ? 1 : 0;
  if (instant) state.mix = state.mixTo;
  document.getElementById('btn-mode').textContent = state.mode === 'day' ? 'Вечер' : 'День';
  applyMix();
}

const skyA = new THREE.Color(), skyB = new THREE.Color();
function applyMix() {
  const k = state.mix;
  for (const m of lit) m.uniforms.uMix.value = k;
  for (const m of emissive) m.color.copy(m.userData.base).multiplyScalar(THREE.MathUtils.lerp(m.userData.day, m.userData.evening, k) * 2.2);
  skyA.set(V.sky.day[0]); skyB.set(V.sky.evening[0]);
  scene.background = skyA.lerp(skyB, k);
}

function setView(view) {
  state.view = view;
  orbit.enabled = view === 'orbit';
  if (ceiling) ceiling.visible = view !== 'orbit';
  document.getElementById('btn-view').textContent = view === 'orbit' ? 'Прогулка' : 'Облёт';
  document.getElementById('btn-view').classList.toggle('on', view === 'orbit');
  if (view === 'orbit') {
    const [x0, y0, x1, y1] = V.bounds;
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, span = Math.max(x1 - x0, y1 - y0);
    orbit.target.set(cx, 0.6, -cy);
    camera.fov = 45;
    camera.position.set(cx - span * 0.55, span * 0.95, -cy + span * 0.9);
    camera.updateProjectionMatrix();
    orbit.update();
    state.sitting = null;
  } else {
    camera.fov = WALK_FOV;
    camera.updateProjectionMatrix();
  }
}

function teleport(p) {
  state.pos.set(p[0], p[1]);
  state.eye = state.eyeTo = EYE;
  state.sitting = null;
  state.go = null;
  camera.fov = WALK_FOV;
  camera.updateProjectionMatrix();
}

function goStop(id, instant = false) {
  const c = V.cameras.find((x) => x.id === id);
  if (!c) return;
  setView('walk');
  state.pos.set(c.eye[0], c.eye[1]);
  state.eye = state.eyeTo = c.eye[2];
  const dx = c.target[0] - c.eye[0], dy = c.target[1] - c.eye[1], dz = c.target[2] - c.eye[2];
  state.yaw = Math.atan2(dy, dx);
  state.pitch = Math.atan2(dz, Math.hypot(dx, dy));
  state.sitting = null;
  state.go = null;
  camera.fov = c.fov ? 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(c.fov) / 2) / camera.aspect) * 180 / Math.PI : WALK_FOV;
  camera.fov = Math.min(camera.fov, 75);
  camera.updateProjectionMatrix();
  setMode(c.mode, instant);
  document.querySelectorAll('#stops button').forEach((b) => b.classList.toggle('on', b.dataset.stop === id));
}

function sit(id) {
  const s = V.seats.find((x) => x.id === id);
  if (!s) return;
  setView('walk');
  state.pos.set(s.pos[0], s.pos[1]);
  state.eyeTo = s.pos[2];
  state.yaw = Math.atan2(s.look[1], s.look[0]);
  state.pitch = -0.05;
  state.sitting = id;
  state.go = null;
  camera.fov = WALK_FOV;
  camera.updateProjectionMatrix();
}

function setDoors(open, instant = false) {
  state.doorsOpen = open;
  for (const d of doors) { d.to = open ? 1 : 0; if (instant) d.open = d.to; }
  document.getElementById('btn-doors').textContent = open ? 'Закрыть двери' : 'Открыть двери';
  if (instant) poseDoors();
}

const qTurn = new THREE.Quaternion(), yAxis = new THREE.Vector3(0, 1, 0);
function poseDoors() {
  for (const d of doors) {
    qTurn.setFromAxisAngle(yAxis, d.sign * d.open * Math.PI * 0.5);
    d.node.quaternion.copy(d.q0).multiply(qTurn);
  }
}

function nearestDoor() {
  let best = null;
  for (const d of doors) {
    const mx = (d.hinge[0] + d.latch[0]) / 2 - state.pos.x, my = (d.hinge[1] + d.latch[1]) / 2 - state.pos.y;
    const dist = Math.hypot(mx, my);
    const facing = (mx * Math.cos(state.yaw) + my * Math.sin(state.yaw)) / (dist || 1);
    if (dist < 2.4 && facing > 0.2 && (!best || dist < best.dist)) best = { d, dist };
  }
  return best && best.d;
}

// ---------------------------------------------------------------- ходьба и столкновения
function segments() {
  const out = V.collide.walls.slice();
  for (const s of V.collide.solids) {
    if (state.sitting === s.id) continue;
    for (let i = 0; i < s.poly.length; i++) {
      const a = s.poly[i], b = s.poly[(i + 1) % s.poly.length];
      out.push([a[0], a[1], b[0], b[1]]);
    }
  }
  for (const d of doors) if (d.open < 0.5) out.push([d.hinge[0], d.hinge[1], d.latch[0], d.latch[1]]);
  return out;
}

function collide(p) {
  const segs = segments();
  for (let pass = 0; pass < 3; pass++) {
    for (const [ax, ay, bx, by] of segs) {
      const dx = bx - ax, dy = by - ay;
      const t = Math.max(0, Math.min(1, ((p.x - ax) * dx + (p.y - ay) * dy) / (dx * dx + dy * dy || 1e-9)));
      const cx = ax + dx * t, cy = ay + dy * t;
      const ox = p.x - cx, oy = p.y - cy, dist = Math.hypot(ox, oy);
      if (dist < RADIUS && dist > 1e-6) { p.x = cx + ox / dist * RADIUS; p.y = cy + oy / dist * RADIUS; }
    }
  }
}

const clock = new THREE.Clock();
function frame() {
  const dt = Math.min(clock.getDelta(), 0.05);
  if (state.mix !== state.mixTo) {
    state.mix += Math.sign(state.mixTo - state.mix) * Math.min(Math.abs(state.mixTo - state.mix), dt / 0.7);
    applyMix();
  }
  let moving = false;
  for (const d of doors) if (d.open !== d.to) { d.open += Math.sign(d.to - d.open) * Math.min(Math.abs(d.to - d.open), dt / 0.6); moving = true; }
  if (moving) poseDoors();

  if (state.view === 'orbit') {
    orbit.update();
  } else {
    const k = state.keys;
    let f = (k.has('KeyW') || k.has('ArrowUp') ? 1 : 0) - (k.has('KeyS') || k.has('ArrowDown') ? 1 : 0);
    let s = (k.has('KeyD') ? 1 : 0) - (k.has('KeyA') ? 1 : 0);
    const turn = (k.has('ArrowLeft') ? 1 : 0) - (k.has('ArrowRight') ? 1 : 0);
    state.yaw += turn * dt * 1.6;
    if ((f || s) && state.sitting) {                  // встать: шаг вперёд от сиденья
      const seat = V.seats.find((x) => x.id === state.sitting);
      state.pos.x += seat.look[0] * 0.55; state.pos.y += seat.look[1] * 0.55;
      state.sitting = null; state.eyeTo = EYE;
    }
    if (f || s) {
      state.go = null;
      const sp = (k.has('ShiftLeft') || k.has('ShiftRight') ? 3.2 : 1.6) * dt / Math.hypot(f, s);
      state.pos.x += (Math.cos(state.yaw) * f + Math.sin(state.yaw) * s) * sp;
      state.pos.y += (Math.sin(state.yaw) * f - Math.cos(state.yaw) * s) * sp;
    } else if (state.go) {
      const dx = state.go.x - state.pos.x, dy = state.go.y - state.pos.y, dist = Math.hypot(dx, dy);
      if (dist < 0.05) state.go = null; else { const st = Math.min(dist, 2.4 * dt); state.pos.x += dx / dist * st; state.pos.y += dy / dist * st; }
    }
    if (!state.sitting) collide(state.pos);
    state.eye += (state.eyeTo - state.eye) * Math.min(1, dt * 6);
    camera.position.set(state.pos.x, state.eye, -state.pos.y);
    const cp = Math.cos(state.pitch);
    camera.lookAt(state.pos.x + Math.cos(state.yaw) * cp, state.eye + Math.sin(state.pitch), -(state.pos.y + Math.sin(state.yaw) * cp));
  }
  renderer.render(scene, camera);
}

// ---------------------------------------------------------------- ввод
function resize() {
  renderer.setSize(innerWidth, innerHeight, false);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
}
addEventListener('resize', resize);

addEventListener('keydown', (e) => {
  if (e.target.closest && e.target.closest('dialog')) return;
  state.keys.add(e.code);
  if (e.code === 'KeyL') setMode(state.mode === 'day' ? 'evening' : 'day');
  if (e.code === 'KeyO') setView(state.view === 'walk' ? 'orbit' : 'walk');
  if (e.code === 'KeyE') { const d = nearestDoor(); if (d) d.to = d.to ? 0 : 1; }
  if (/^Digit[1-9]$/.test(e.code)) { const c = V.cameras[Number(e.code.slice(5)) - 1]; if (c) goStop(c.id); }
  if (e.code.startsWith('Arrow')) e.preventDefault();
});
addEventListener('keyup', (e) => state.keys.delete(e.code));
addEventListener('blur', () => state.keys.clear());

let drag = null;
canvas.addEventListener('pointerdown', (e) => {
  if (state.view !== 'walk') return;
  drag = { x: e.clientX, y: e.clientY, moved: 0 };
  canvas.setPointerCapture(e.pointerId);
  canvas.classList.add('dragging');
});
canvas.addEventListener('pointermove', (e) => {
  if (!drag) return;
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  drag.x = e.clientX; drag.y = e.clientY; drag.moved += Math.abs(dx) + Math.abs(dy);
  state.yaw += dx * 0.0042;
  state.pitch = Math.max(-1.2, Math.min(1.2, state.pitch + dy * 0.0042));
});
canvas.addEventListener('pointerup', (e) => {
  canvas.classList.remove('dragging');
  if (drag && drag.moved < 5) click(e);
  drag = null;
});

const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
function pick(e) {
  ndc.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
  ray.setFromCamera(ndc, camera);
  return ray.intersectObjects(scene.children, true).filter((h) => h.object.visible && h.object.material !== glassMat)[0];
}

function click(e) {
  const hit = pick(e);
  if (!hit) return;
  const root = hit.object.userData.kit_root;
  const d = root && doors.find((x) => x.node === root);
  if (d) d.to = d.to ? 0 : 1;
}

canvas.addEventListener('dblclick', (e) => {
  if (state.view !== 'walk') return;
  const hit = pick(e);
  if (!hit) return;
  const item = seatMeshes.get(hit.object);
  if (item && V.seats.some((s) => s.id === item)) { sit(item); return; }
  if (floors.includes(hit.object) || hit.point.y < 0.05) {
    if (state.sitting) { state.sitting = null; state.eyeTo = EYE; }
    state.go = new THREE.Vector2(hit.point.x, -hit.point.z);
  }
});

// ---------------------------------------------------------------- для проверок
window.__viewer = {
  goStop: (id) => goStop(id, true),
  setMode: (m) => setMode(m, true),
  setDoors: (open) => setDoors(open, true),
  sit: (id) => { sit(id); state.eye = state.eyeTo; },
  setView,
  look: (x, y, yawDeg) => { setView('walk'); teleport([x, y]); state.yaw = THREE.MathUtils.degToRad(yawDeg); state.pitch = 0; },
  info: () => ({ stops: V.cameras.map((c) => c.id), seats: V.seats.map((s) => s.id), rooms: V.rooms, doors: doors.map((d) => d.id),
                 triangles: renderer.info.render.triangles, calls: renderer.info.render.calls,
                 textures: renderer.info.memory.textures, geometries: renderer.info.memory.geometries }),
};

init().catch((err) => {
  console.error(err);
  document.getElementById('loading').textContent = 'Не удалось загрузить модель. Откройте страницу через локальный сервер: start.command или python3 -m http.server.';
});
