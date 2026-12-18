// 화장대 3D 장면(three.js). 화장대는 코드로 만들고, 제품은 스토리지 서버의 {id}.glb를 불러와 상판 위에 올린다.
// 제품 목록이 바뀌면(setProducts) 빠지는 제품은 줄어들며 사라지고, 새 제품은 순서대로 톡 튀어나온다.
// 계속 그리지 않고, 움직임이 있을 때만 프레임을 돌린다(invalidate).
// 길이 단위는 cm이고 화장대 상판 윗면이 y=0이다. 앞쪽이 +z.
import {
  AmbientLight, BoxGeometry, CanvasTexture, Color, CylinderGeometry, DirectionalLight, Group, HemisphereLight, Mesh,
  MeshBasicMaterial, MeshStandardMaterial, PerspectiveCamera, PlaneGeometry, Scene, SphereGeometry,
  SRGBColorSpace, Box3, Vector3, WebGLRenderer, MathUtils,
} from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { CATEGORY_COLOR, heightCm, layoutRows } from "./vanityLayout.js";

const ROW_Z = [10, -1, -12];   // 줄(앞→뒤)마다 앞뒤 자리
const ROW_LIMIT = 100;         // 한 줄에 놓을 수 있는 가로 길이
const GAP = 4;
const POP_MS = 560;
const POP_STAGGER_MS = 110;
const EXIT_MS = 200;
const DAY = { sky: new Color("#ffffff"), ground: new Color("#e9e4d6"), sun: new Color("#fff4e2") };
const NIGHT = { sky: new Color("#d8d2f0"), ground: new Color("#bdb6d4"), sun: new Color("#e6deff") };

const easeOutBack = (p) => { const c = 1.70158; return 1 + (c + 1) * (p - 1) ** 3 + c * (p - 1) ** 2; };
const easeOutCubic = (p) => 1 - (1 - p) ** 3;

function woodMaterial(color, roughness = 0.7) {
  return new MeshStandardMaterial({ color, roughness, metalness: 0 });
}

// 거울 면: 연한 하늘색에 비스듬한 빛줄기를 그린 그림이다(빛을 받지 않는 재질이라 늘 같은 밝기).
function mirrorTexture() {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 160;
  const g = canvas.getContext("2d");
  const base = g.createLinearGradient(0, 0, 256, 160);
  base.addColorStop(0, "#e8f0f2");
  base.addColorStop(1, "#c9d8dd");
  g.fillStyle = base;
  g.fillRect(0, 0, 256, 160);
  g.fillStyle = "rgba(255,255,255,0.45)";
  [[40, 26], [110, 12]].forEach(([x, w]) => {
    g.beginPath();
    g.moveTo(x, 0); g.lineTo(x + w, 0); g.lineTo(x + w - 70, 160); g.lineTo(x - 70, 160);
    g.closePath();
    g.fill();
  });
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  return texture;
}

function buildVanity() {
  const vanity = new Group();
  const top = woodMaterial("#f2eee5", 0.5);
  const wood = woodMaterial("#cdb894");
  const front = woodMaterial("#dccaa8");
  const dark = woodMaterial("#b79d77");
  const knob = woodMaterial("#8a7254", 0.45);
  const add = (geometry, material, x, y, z) => {
    const mesh = new Mesh(geometry, material);
    mesh.position.set(x, y, z);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    vanity.add(mesh);
    return mesh;
  };
  add(new RoundedBoxGeometry(130, 3, 46, 3, 0.9), top, 0, -1.5, 0);
  add(new BoxGeometry(120, 12, 40), wood, 0, -9, 0);
  [-40, 0, 40].forEach((x) => {
    add(new RoundedBoxGeometry(37, 9.5, 1.2, 2, 0.4), front, x, -9, 20.4);
    add(new SphereGeometry(0.95, 16, 12), knob, x, -9, 21.6);
  });
  [[-58, -18], [58, -18], [-58, 18], [58, 18]].forEach(([x, z]) => {
    add(new CylinderGeometry(2.1, 1.3, 66, 16), dark, x, -36, z);
  });
  // 거울: 받침 위에 세운 틀과 거울 면
  add(new RoundedBoxGeometry(84, 2, 6, 2, 0.6), wood, 0, 1, -19);
  add(new RoundedBoxGeometry(84, 50, 2.4, 3, 1), wood, 0, 27, -19.5);
  const glass = new Mesh(new PlaneGeometry(76, 42), new MeshBasicMaterial({ map: mirrorTexture() }));
  glass.position.set(0, 27, -18.2);
  vanity.add(glass);
  return vanity;
}

// 스토리지 서버에서 모델 정보(manifest.json)와 .glb를 받아 둔다. 같은 제품은 한 번만 받고 복제해 쓴다.
function createAssets(baseUrl) {
  const loader = new GLTFLoader();
  const templates = new Map();   // id → Promise<{object, size} | null>
  let manifest = null;           // Promise<Map id → {archetype, colors}>
  const base = (baseUrl || "").replace(/\/+$/, "");
  function loadManifest() {
    manifest ||= base
      ? fetch(`${base}/models/manifest.json`).then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.statusText))))
          .then((data) => new Map(data.models.map((m) => [m.id, m])))
          .catch(() => new Map())
      : Promise.resolve(new Map());
    return manifest;
  }
  function loadTemplate(id) {
    if (!templates.has(id)) {
      templates.set(id, base
        ? loader.loadAsync(`${base}/models/${id}.glb`).then((gltf) => {
            gltf.scene.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
            const box = new Box3().setFromObject(gltf.scene);
            return { object: gltf.scene, box };
          }).catch(() => null)
        : Promise.resolve(null));
    }
    return templates.get(id);
  }
  function dispose() {
    templates.forEach((promise) => promise.then((t) => t?.object.traverse((o) => {
      if (!o.isMesh) return;
      o.geometry.dispose();
      [].concat(o.material).forEach((m) => { Object.values(m).forEach((v) => v?.isTexture && v.dispose()); m.dispose(); });
    })));
  }
  return { loadManifest, loadTemplate, dispose };
}

// 제품 하나(모델 또는 불러오지 못했을 때의 대체 병)를 키에 맞춰 세워 {object, width}로 돌려준다. 발바닥이 y=0, 가운데가 x=z=0.
function buildItem(template, entry, info, product) {
  const height = heightCm(info?.archetype, product.category, product.volumeMl);
  const holder = new Group();
  let width;
  if (template) {
    const model = template.object.clone(true);
    const size = template.box.getSize(new Vector3());
    const center = template.box.getCenter(new Vector3());
    const scale = height / (size.y || 1);
    model.scale.setScalar(scale);
    model.position.set(-center.x * scale, -template.box.min.y * scale, -center.z * scale);
    holder.add(model);
    width = Math.max(size.x, size.z) * scale;
  } else {
    const color = info?.colors?.body || CATEGORY_COLOR[product.category] || "#d8d3c6";
    const radius = Math.max(height * 0.2, 1.8);
    const body = new Mesh(new CylinderGeometry(radius, radius, height, 20),
      new MeshStandardMaterial({ color, roughness: 0.55 }));
    body.position.y = height / 2;
    body.castShadow = true;
    body.receiveShadow = true;
    entry.ownGeometry = true;
    holder.add(body);
    width = radius * 2;
  }
  return { holder, width };
}

export function createVanityScene(container, { baseUrl = "", reducedMotion = false } = {}) {
  const renderer = new WebGLRenderer({ antialias: true, alpha: true });   // WebGL을 못 쓰면 여기서 던진다
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true;
  renderer.setClearAlpha(0);
  const canvas = renderer.domElement;
  canvas.style.display = "block";
  canvas.style.width = "100%";
  canvas.style.height = "100%";
  container.appendChild(canvas);

  const scene = new Scene();
  const hemi = new HemisphereLight(DAY.sky, DAY.ground, 1.5);
  const sun = new DirectionalLight(DAY.sun, 2.6);
  sun.position.set(-50, 110, 90);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.camera.left = -75;
  sun.shadow.camera.right = 75;
  sun.shadow.camera.top = 60;
  sun.shadow.camera.bottom = -60;
  sun.shadow.camera.near = 10;
  sun.shadow.camera.far = 300;
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.3;
  scene.add(hemi, sun, new AmbientLight("#ffffff", 0.15));
  scene.add(buildVanity());
  const shelf = new Group();   // 제품들이 서는 자리
  scene.add(shelf);

  let frame = 0;
  let disposed = false;
  const camera = new PerspectiveCamera(30, 1, 5, 800);
  const target = new Vector3(0, 10, 2);
  // 상판보다 14도 높은 곳에서 정면으로 본다. 거리는 resize()가 화면 비율에 맞춘다.
  camera.position.set(target.x, target.y + 100 * Math.sin(MathUtils.degToRad(14)), target.z + 100 * Math.cos(MathUtils.degToRad(14)));
  const controls = new OrbitControls(camera, canvas);
  controls.target.copy(target);
  controls.enableZoom = false;
  controls.enablePan = false;
  controls.enableDamping = true;
  controls.minAzimuthAngle = -0.6;
  controls.maxAzimuthAngle = 0.6;
  controls.minPolarAngle = MathUtils.degToRad(62);
  controls.maxPolarAngle = MathUtils.degToRad(86);
  controls.addEventListener("change", invalidate);

  // 화면이 가로로 길면 높이를 맞추고, 좁으면 상판 폭이 들어오게 물러선다.
  function fitDistance(aspect) {
    const half = Math.tan(MathUtils.degToRad(camera.fov) / 2);
    return Math.max(60 / 2 / half, 150 / (2 * half * aspect));
  }
  function resize() {
    const width = Math.max(container.clientWidth, 1);
    const height = Math.max(container.clientHeight, 1);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    const offset = camera.position.clone().sub(controls.target);
    offset.setLength(fitDistance(camera.aspect));
    camera.position.copy(controls.target).add(offset);
    controls.update();
    invalidate();
  }
  const observer = new ResizeObserver(resize);
  observer.observe(container);
  resize();

  const assets = createAssets(baseUrl);
  const items = new Map();       // 제품 번호 → {holder, width, row, x, z, phase, start, ownGeometry}
  let generation = 0;
  let tone = 0;                  // 0=아침 빛, 1=저녁 빛
  let toneGoal = 0;
  let last = 0;

  function invalidate() {
    if (!frame && !disposed) frame = requestAnimationFrame(tick);
  }

  function tick(now) {
    frame = 0;
    const dt = Math.min((now - (last || now)) / 1000, 0.1);
    last = now;
    let busy = false;
    const glide = 1 - Math.exp(-dt * 12);
    items.forEach((item, id) => {
      const { holder } = item;
      const age = now - item.start;
      if (item.phase === "in") {
        const p = MathUtils.clamp(age / POP_MS, 0, 1);
        holder.visible = age >= 0;
        holder.scale.setScalar(Math.max(easeOutBack(p), 0.0001));
        holder.position.y = (1 - easeOutCubic(p)) * 9;
        if (p >= 1) item.phase = "idle"; else busy = true;
      } else if (item.phase === "out") {
        const p = MathUtils.clamp(age / EXIT_MS, 0, 1);
        holder.scale.setScalar(Math.max(1 - p * p, 0.0001));
        if (p >= 1) { shelf.remove(holder); disposeItem(item); items.delete(id); } else busy = true;
        return;
      }
      const dx = item.x - holder.position.x;
      const dz = item.z - holder.position.z;
      if (Math.abs(dx) + Math.abs(dz) > 0.01) {
        holder.position.x += dx * glide;
        holder.position.z += dz * glide;
        busy = true;
      } else {
        holder.position.x = item.x;
        holder.position.z = item.z;
      }
    });
    if (Math.abs(toneGoal - tone) > 0.002) {
      tone += (toneGoal - tone) * (1 - Math.exp(-dt * 6));
      busy = true;
    } else tone = toneGoal;
    hemi.color.copy(DAY.sky).lerp(NIGHT.sky, tone);
    hemi.groundColor.copy(DAY.ground).lerp(NIGHT.ground, tone);
    sun.color.copy(DAY.sun).lerp(NIGHT.sun, tone);
    if (controls.update()) busy = true;
    renderer.render(scene, camera);
    if (busy) frame = requestAnimationFrame(tick); else last = 0;
  }

  function disposeItem(item) {
    if (!item.ownGeometry) return;   // 불러온 모델의 geometry는 복제끼리 나눠 쓰니 assets에서 한꺼번에 비운다
    item.holder.traverse((o) => { if (o.isMesh) { o.geometry.dispose(); o.material.dispose(); } });
  }

  // 놓인 제품의 자리를 다시 계산한다. 새 자리로는 부드럽게 미끄러진다.
  function arrange(order) {
    const placed = layoutRows(order.map((id) => items.get(id).width), { limit: ROW_LIMIT, gap: GAP });
    order.forEach((id, i) => {
      const item = items.get(id);
      item.x = placed[i].x;
      item.z = ROW_Z[Math.min(placed[i].row, ROW_Z.length - 1)];
    });
  }

  // 지금 놓을 제품들(순서대로)을 알린다. products: [{id, category, volumeMl}]
  async function setProducts(products) {
    const ticket = ++generation;
    const wanted = new Set(products.map((p) => p.id));
    const now = performance.now();
    items.forEach((item, id) => {
      if (!wanted.has(id) && item.phase !== "out") {
        item.phase = "out";
        item.start = reducedMotion ? now - EXIT_MS : now;
      }
    });
    invalidate();
    const fresh = products.filter((p) => !items.has(p.id) || items.get(p.id).phase === "out");
    const [manifest, templates] = await Promise.all([
      assets.loadManifest(),
      Promise.all(fresh.map((p) => assets.loadTemplate(p.id))),
    ]);
    if (ticket !== generation || disposed) return;   // 그 사이에 더 새 목록이 왔다
    const start = performance.now();
    fresh.forEach((product, i) => {
      const old = items.get(product.id);
      if (old) { shelf.remove(old.holder); disposeItem(old); }   // 빠지는 중에 다시 들어온 제품
      const entry = {};
      const { holder, width } = buildItem(templates[i], entry, manifest.get(product.id), product);
      holder.visible = false;
      holder.scale.setScalar(0.0001);
      shelf.add(holder);
      items.set(product.id, { ...entry, holder, width, x: 0, z: 0, phase: "in",
        start: reducedMotion ? start - POP_MS : start + i * POP_STAGGER_MS });
    });
    const order = products.map((p) => p.id);
    arrange(order);
    fresh.forEach((product) => {   // 새 제품은 제 자리에서 바로 튀어나온다
      const item = items.get(product.id);
      item.holder.position.set(item.x, 9, item.z);
    });
    invalidate();
  }

  function setNight(on) {
    toneGoal = on ? 1 : 0;
    if (reducedMotion) tone = toneGoal;
    invalidate();
  }

  function dispose() {
    disposed = true;
    cancelAnimationFrame(frame);
    observer.disconnect();
    controls.dispose();
    items.forEach(disposeItem);
    items.clear();
    assets.dispose();
    scene.traverse((o) => {
      if (!o.isMesh) return;
      o.geometry.dispose();
      [].concat(o.material).forEach((m) => { m.map?.dispose(); m.dispose(); });
    });
    renderer.dispose();
    canvas.remove();
  }

  return { setProducts, setNight, dispose };
}
