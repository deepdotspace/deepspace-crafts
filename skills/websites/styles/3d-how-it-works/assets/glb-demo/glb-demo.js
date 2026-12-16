// A scroll-driven "how it works" page for a GLB of named parts, such as the one
// scripts/make_parts.py writes. Each top-level node of the GLB is a part; its glTF extras
// (label, note, explode, stage, shell, anchor) arrive as userData, which explode.js reads.
// The page's scroll progress (0..1) drives explode, x-ray and the section cut through keys.
//   ?model=parts.glb   which GLB to load      ?p=0.5   pin the progress, for stills and checks
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Exploder, Labels, Xray, Section, Picker } from '../explode.js';

const params = new URLSearchParams(location.search);
const canvas = document.getElementById('gl');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight, false);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.localClippingEnabled = true;
renderer.setClearColor(getComputedStyle(document.documentElement).getPropertyValue('--paper').trim());

const scene = new THREE.Scene();
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.85;
const camera = new THREE.PerspectiveCamera(28, innerWidth / innerHeight, 0.01, 20);
const key = new THREE.DirectionalLight('#fff4e6', 2.0);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.bias = -0.0004; key.shadow.radius = 4;
scene.add(key, key.target);
const floor = new THREE.Mesh(new THREE.PlaneGeometry(8, 8), new THREE.ShadowMaterial({ opacity: 0.14 }));
floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);

// ---------------------------------------------------------------- scroll keys
const clamp01 = (v) => Math.min(1, Math.max(0, v));
const ramp = (p, a, b) => clamp01((p - a) / (b - a));
const keys = (p) => ({
  explode: p < 0.74 ? ramp(p, 0.12, 0.58) : 1 - ramp(p, 0.74, 0.88),
  xray: p >= 0.72 && p < 0.87,
  cut: ramp(p, 0.87, 0.94),                     // 0 = no cut .. 1 = front half of the shells cut away
  turn: -0.55 + p * 1.1,                        // a slow turn of the whole assembly
});

const captions = [...document.querySelectorAll('.caption p')];
const progress = () => params.has('p') ? +params.get('p') : clamp01(scrollY / Math.max(1, document.documentElement.scrollHeight - innerHeight));

// ---------------------------------------------------------------- load the parts
const gltf = await new GLTFLoader().loadAsync(params.get('model') || 'parts.glb');
const assembly = gltf.scene;
scene.add(assembly);
assembly.traverse((o) => { if (o.isMesh) o.castShadow = o.receiveShadow = true; });
const parts = [...assembly.children];

const ex = new Exploder(assembly);
const assembled = new THREE.Box3().setFromObject(assembly);
const xray = new Xray(assembly);
const section = new Section(assembly, [0, 0, -1]);

const labels = new Labels(document.querySelector('.labels'), camera, canvas);
const labelsEl = document.querySelector('.labels');
for (const part of parts) {
  const u = part.userData;
  const anchor = u.anchor || part.worldToLocal(new THREE.Box3().setFromObject(part).getCenter(new THREE.Vector3())).toArray();
  labels.add(part, u.label || part.name, { note: u.note || '', anchor });
}
new Picker(canvas, camera, parts, { onHover: (p) => labels.items.forEach((it) => { it.focus = it.object === p; }) });

// ---------------------------------------------------------------- framing
const viewDir = new THREE.Vector3(0.42, 0.3, 1).normalize();
const now = new THREE.Box3();
function frame() {
  const { min: lo, max: hi } = now.setFromObject(assembly);
  const centre = lo.clone().add(hi).multiplyScalar(0.5);
  const halfH = (hi.y - lo.y) / 2, halfW = Math.max(hi.x - lo.x, hi.z - lo.z) / 2;
  const t = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  const d = Math.max(halfH / (t * 0.74), halfW / (t * camera.aspect * 0.4));   // room for the title, caption and label columns
  camera.position.copy(centre).addScaledVector(viewDir, d);
  camera.lookAt(centre);
  floor.position.y = lo.y - 0.002;
  floor.material.opacity = 0.14 * (1 - THREE.MathUtils.smoothstep(ex.t, 0, 0.25));   // a contact shadow only while assembled
  key.position.copy(centre).add(new THREE.Vector3(0.15, 1.6, 0.3).multiplyScalar(Math.max(0.3, halfH * 2)));   // nearly overhead, so shadows fall under their parts
  key.target.position.copy(centre);
  const s = Math.max(0.3, halfH * 1.6);
  Object.assign(key.shadow.camera, { left: -s, right: s, top: s, bottom: -s, near: 0.05, far: 6 });
  key.shadow.camera.updateProjectionMatrix();
}
function resize() { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); }
addEventListener('resize', resize);
resize();

// the section plane faces away from the camera, so the shells' near half is cut away
const cutNormal = new THREE.Vector3(-viewDir.x, 0, -viewDir.z).normalize();
section.plane.normal.copy(cutNormal);
const radius = Math.max(assembled.max.x - assembled.min.x, assembled.max.z - assembled.min.z) / 2;

let frames = 0;
function render() {
  const p = progress(), k = keys(p);
  ex.set(k.explode);
  assembly.rotation.y = k.turn;
  if (xray.on !== k.xray) xray.set(k.xray, 0.12);
  section.set(k.cut > 0 ? radius * 1.2 * (1 - k.cut) : null);
  frame();
  renderer.render(scene, camera);
  labelsEl.style.opacity = THREE.MathUtils.smoothstep(k.explode, 0.25, 0.6);
  labels.update();
  for (const c of captions) c.classList.toggle('on', p >= +c.dataset.from && p < +c.dataset.to);
  if (++frames === 3) window.__ready = true;
  requestAnimationFrame(render);
}
requestAnimationFrame(render);
window.__app = { renderer, scene, camera, assembly, ex, xray, section };
