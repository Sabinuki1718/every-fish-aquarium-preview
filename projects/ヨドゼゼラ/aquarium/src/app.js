/* ヨドゼゼラの水槽。three.js r170（window.THREE）と AquariumLib（配置の保存・画質）を使う。
   単位は cm。水槽の中心が原点、底面 y=0、手前のガラスが +z、左が -x。配置は承認版レイアウト v1。 */
(() => {
'use strict';
const T = THREE, V3 = T.Vector3, A = window.AQUARIUM_ASSETS, LIB = window.AquariumLib, L = A.layout;
const $ = id => document.getElementById(id), rad = Math.PI / 180, clamp = T.MathUtils.clamp, lerp = T.MathUtils.lerp;
const status = $('status');
const say = (text, retry) => { status.hidden = false; status.querySelector('p').textContent = text; status.querySelector('button').hidden = !retry; };
status.querySelector('button').addEventListener('click', () => location.reload());
const store = { get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch { /* 保存できなくても動かす */ } } };
function seeded(id) { let h = 2166136261; for (const c of String(id)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); h >>>= 0; return () => { h = (h + 0x6D2B79F5) >>> 0; let t = Math.imul(h ^ (h >>> 15), 1 | h); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

// ---------- 画質 ----------
const QKEY = 'yodozezera-aquarium:quality', requested = store.get(QKEY) || 'auto';
const quality = { ...LIB.chooseAquariumQuality({ userAgent: navigator.userAgent, userAgentMobile: navigator.userAgentData?.mobile, maxTouchPoints: navigator.maxTouchPoints, coarsePointer: matchMedia('(pointer:coarse)').matches, requestedQuality: requested }) };
const STD = quality.name === 'standard';
if (!STD) { quality.pixelRatioCap = 1.5; quality.maxCanvasSide = 1280; }     // 魚の模様が読めるよう、単一描画のまま少し細かくする
$('quality').value = requested;
$('quality').addEventListener('change', e => { store.set(QKEY, e.target.value); location.reload(); });

// ---------- 描画の用意 ----------
const canvas = $('view'), stage = $('stage');
let renderer;
try { renderer = new T.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' }); }
catch { say('この端末では3D表示を始められませんでした。ほかのアプリを閉じるか、別のブラウザで開いてください。', true); return; }
canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); say('描画が中断されました。再読み込みしてください。続くときは画質を「軽量」にしてください。', true); });
const ROOM = new T.Color('#e4e9df'), WATERC = new T.Color('#7f8c60');
renderer.setClearColor(ROOM, 1);
renderer.shadowMap.enabled = STD; renderer.shadowMap.type = T.PCFSoftShadowMap;
const scene = new T.Scene(), camera = new T.PerspectiveCamera(30, 1, 0.5, 600);
scene.add(new T.HemisphereLight('#fbffee', '#8d8868', 1.55));
const sun = new T.DirectionalLight('#fff6e0', 1.75); sun.position.set(-14, 60, 26);
if (STD) { sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -36, right: 36, top: 36, bottom: -36, near: 10, far: 110 }); sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.05; sun.shadow.radius = 5; }
scene.add(sun);

const { w: W, d: D, h: H, water: WL } = L.tank;
const ground = (x, z) => 4.6 - z * 0.085 + 0.28 * Math.sin(x * 0.21 + 1) * Math.cos(z * 0.27) + 0.14 * Math.sin(x * 0.55 + z * 0.4);
const uTime = { value: 0 }, loader = new T.TextureLoader();
const tex = (name, repeat) => new Promise((ok, no) => loader.load(A.textures[name], t => {
  t.colorSpace = T.SRGBColorSpace; if (repeat) { t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(...repeat); } t.anisotropy = STD ? 8 : 4; ok(t);
}, undefined, () => no(new Error('画像 ' + name))));

// 水面のゆらぎが底に落とす、ごく弱い光の網
const CAU_V = '#include <project_vertex>\n vCW=(modelMatrix*vec4(transformed,1.)).xyz; vCN=normalize(mat3(modelMatrix)*objectNormal);';
const CAU_H = `uniform float uTime,uCau; varying vec3 vCW,vCN;
 float cnet(vec2 p,float t){float a=sin(p.x+t*.8+sin(p.y*.7+t*.45)*1.7)*sin(p.y*1.13-t*.65+sin(p.x*.8-t*.4)*1.7);return pow(1.-abs(a),6.);}
 float cau(vec3 w,float t){vec2 p=w.xz*.34;return .6*cnet(p,t)+.4*cnet(p*1.7+3.1,t*1.2);}\n`;
function caustics(sh, k) {
  sh.uniforms.uTime = uTime; sh.uniforms.uCau = { value: k };
  sh.vertexShader = 'varying vec3 vCW,vCN;\n' + sh.vertexShader.replace('#include <project_vertex>', CAU_V);
  sh.fragmentShader = CAU_H + sh.fragmentShader.replace('#include <opaque_fragment>', 'outgoingLight*=1.+uCau*smoothstep(.1,.8,normalize(vCN).y)*cau(vCW,uTime);\n#include <opaque_fragment>');
}
const lambert = (o, k = 0, key = '') => { const m = new T.MeshLambertMaterial(o); if (k) { m.onBeforeCompile = sh => caustics(sh, k); m.customProgramCacheKey = () => 'cau' + key; } return m; };
const mesh = (g, m, parent = scene, cast = true) => { const o = new T.Mesh(g, m); o.castShadow = cast; o.receiveShadow = true; parent.add(o); return o; };
const attr = (g, n, a, s) => g.setAttribute(n, new T.Float32BufferAttribute(a, s));

// ---------- 水槽・底床・背景 ----------
let backM, sides = [];
async function buildTank() {
  const [fl, bg] = await Promise.all([tex('floor', [3, 1.5]), tex('background')]);
  backM = mesh(new T.PlaneGeometry(W, WL + 0.4), new T.MeshBasicMaterial({ map: bg }), scene, false); backM.position.set(0, (WL + 0.4) / 2, -D / 2 - 0.05); backM.receiveShadow = false;
  const g = new T.PlaneGeometry(W, D, 120, 60).rotateX(-Math.PI / 2), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) p.setY(i, ground(p.getX(i), p.getZ(i)));
  g.computeVertexNormals(); mesh(g, lambert({ map: fl, side: T.DoubleSide, color: '#f3eee2' }, STD ? 0.3 : 0.22, 'f'), scene, false);
  const cut = fl.clone(); cut.repeat.set(1, 1); cut.needsUpdate = true; const cm = lambert({ map: cut, side: T.DoubleSide, color: '#b9b2a4' });
  const skirt = (x0, z0, x1, z1) => {
    const P = [], U = [], I = [], n = 100;
    for (let i = 0; i <= n; i++) { const x = lerp(x0, x1, i / n), z = lerp(z0, z1, i / n), y = ground(x, z), s = Math.hypot(x - x0, z - z0) / 20; P.push(x, 0, z, x, y, z); U.push(s, 0, s, y / 20); if (i < n) { const k = i * 2; I.push(k, k + 2, k + 1, k + 1, k + 2, k + 3); } }
    const s = new T.BufferGeometry(); attr(s, 'position', P, 3); attr(s, 'uv', U, 2); s.setIndex(I); s.computeVertexNormals(); mesh(s, cm, scene, false);
  };
  const a = W / 2, b = D / 2; skirt(-a, b, a, b); skirt(a, b, a, -b); skirt(a, -b, -a, -b); skirt(-a, -b, -a, b);
  const base = mesh(new T.PlaneGeometry(W, D).rotateX(Math.PI / 2), cm, scene, false); base.position.y = 0.02;
  // 側面のガラス越しに、向こう側だけ水の色がつく（内側から見える面だけ描く）
  const sm = new T.MeshBasicMaterial({ color: '#93a06f', transparent: true, opacity: 0.42, depthWrite: false });
  for (const s of [-1, 1]) { const m = mesh(new T.PlaneGeometry(D, WL), sm, scene, false); m.rotation.y = -s * Math.PI / 2; m.position.set(s * W / 2, WL / 2, 0); m.renderOrder = -1; sides.push(m); }
  const e = new T.LineSegments(new T.EdgesGeometry(new T.BoxGeometry(W + 0.3, H, D + 0.3)).translate(0, H / 2, 0), new T.LineBasicMaterial({ color: '#7d8e88' })); scene.add(e);
}

// ---------- 配置物 ----------
const items = new Map();       // id -> {root, kind, o, r, label, circles:[[x,z,r]], colorMesh}
const nz = (x, y, z) => Math.sin(x * 2.1 + y * 1.3) * Math.cos(z * 1.9 - y) + 0.5 * Math.sin(x * 4.7 - z * 3.1) * Math.cos(y * 4.1) + 0.25 * Math.sin(x * 9 + y * 8 + z * 10);
let stoneTex; const stoneMats = new Map();
function stoneMat(id, color) {
  const key = id + color; if (stoneMats.has(key)) return stoneMats.get(key);
  const r = seeded('t' + id), off = { value: new V3(r() * 5, r() * 5, r() * 5) }, m = new T.MeshLambertMaterial({ map: stoneTex[color], vertexColors: true });
  m.onBeforeCompile = sh => {
    sh.uniforms.uOff = off;
    sh.vertexShader = 'varying vec3 vOP,vON;\n' + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvOP=position;vON=normal;');
    sh.fragmentShader = 'uniform vec3 uOff; varying vec3 vOP,vON;\n' + sh.fragmentShader.replace('#include <map_fragment>', `vec3 bw=pow(abs(normalize(vON)),vec3(5.));bw/=bw.x+bw.y+bw.z;vec3 P=vOP*.072+uOff;
      diffuseColor*=texture2D(map,P.zy)*bw.x+texture2D(map,P.xz)*bw.y+texture2D(map,P.xy)*bw.z;`);
    caustics(sh, STD ? 0.26 : 0.2);
  };
  m.customProgramCacheKey = () => 'stone'; stoneMats.set(key, m); return m;
}
function weld(g) {      // 面ごとに分かれた頂点の法線をならす
  const p = g.attributes.position, n = g.attributes.normal, M = new Map(), k = i => Math.round(p.getX(i) * 300) + ',' + Math.round(p.getY(i) * 300) + ',' + Math.round(p.getZ(i) * 300);
  for (let i = 0; i < p.count; i++) { const q = k(i); if (!M.has(q)) M.set(q, new V3()); M.get(q).add(new V3().fromBufferAttribute(n, i)); }
  for (let i = 0; i < p.count; i++) { const v = M.get(k(i)).clone().normalize(); n.setXYZ(i, v.x, v.y, v.z); }
}
function makeStone(o) {
  const R = seeded('shape' + o.id), rr = (a, b) => a + (b - a) * R(), g = new T.IcosahedronGeometry(1, STD ? 22 : 14), p = g.attributes.position, v = new V3(), C = [], k = R() * 30;
  const cuts = [...Array(8)].map(() => [new V3(rr(-1, 1), rr(-0.4, 1), rr(-1, 1)).normalize(), rr(0.7, 0.9)]);
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    for (const [n, d] of cuts) { const e = v.dot(n) - d; if (e > 0) v.addScaledVector(n, -e * 0.86); }
    v.multiplyScalar(1 + 0.045 * nz(v.x + k, v.y, v.z) + 0.012 * nz(v.x * 4 + k, v.y * 4, v.z * 4));
    const al = clamp(v.y * 1.2 - 0.15 + 0.35 * nz(v.x * 2 + k, v.y, v.z * 2), 0, 1); C.push(1 - 0.28 * al, 1 - 0.1 * al, 1 - 0.5 * al);
    p.setXYZ(i, v.x * o.size[0] / 2, v.y * o.size[1] / 2 + o.size[1] * 0.3, v.z * o.size[2] / 2);
  }
  attr(g, 'color', C, 3); g.computeVertexNormals(); weld(g);
  const root = new T.Group(), m = mesh(g, stoneMat(o.id, o.color), root), a = o.size[0] / 2, b = o.size[2] / 2, r = Math.min(a, b), circles = a > b * 1.15 ? [[-(a - r), 0, r], [a - r, 0, r]] : [[0, 0, Math.max(a, b)]];
  return { root, colorMesh: m, r: Math.max(a, b), circles };
}
function branch(pts, r0, r1, par, mat, seed) {
  const R = seeded(seed), c = new T.CatmullRomCurve3(pts.map(p => new V3(...p))), n = 90, m = 18, g = new T.TubeGeometry(c, n, 1, m), p = g.attributes.position, uv = g.attributes.uv, q = new V3(), v = new V3(), len = c.getLength(), ph = R() * 9, kn = [...Array(3)].map(() => [R(), R() * m, 0.18 + 0.2 * R()]);
  for (let i = 0; i <= n; i++) {
    c.getPointAt(i / n, q); const t = i / n, end = Math.min(1, t * n / 2.2 + 0.25, (1 - t) * n / 2.2 + 0.12), r = lerp(r0, r1, t) * Math.sqrt(end) * (1 + 0.1 * Math.sin(t * 7 + ph) + 0.05 * Math.sin(t * 17 + ph * 2));
    for (let j = 0; j <= m; j++) {
      const k = i * (m + 1) + j, a = (j % m) / m * 6.283; let f = 1 + 0.09 * Math.sin(a * 2 + ph + t * 3) + 0.05 * Math.sin(a * 5 + t * 9) + 0.035 * Math.sin(a * 9 - t * 4);
      for (const [kt, kj, kh] of kn) { const dj = Math.abs(((j - kj) % m + m * 1.5) % m - m / 2); f += kh * Math.exp(-(((t - kt) * len / (r0 * 1.1)) ** 2) - (dj / 2.2) ** 2); }
      v.fromBufferAttribute(p, k).sub(q).multiplyScalar(r * f).add(q); p.setXYZ(k, v.x, v.y, v.z); uv.setXY(k, j / m * Math.max(1, Math.round(r0 * 0.9)) * 0.7, t * len / 16 + ph);
    }
  }
  g.computeVertexNormals(); mesh(g, mat, par);
}
async function makeWood(o) {
  const t = await tex('wood', [1, 1]), m = lambert({ map: t, color: '#f2e6d6' }, STD ? 0.24 : 0.18, 'w'), root = new T.Group(), l = o.length / 2;
  branch([[-l, 0.4, 1.6], [-l * 0.5, 1.3, 0.4], [0, 1.7, -0.5], [l * 0.5, 2.6, 0.2], [l, 1.6, 1.4]], 0.7, 1.65, root, m, 'a');
  branch([[-l * 0.15, 1.7, -0.4], [-l * 0.35, 4, -1.8], [-l * 0.62, 6.3, -2.2], [-l * 0.72, 9, -3.3]], 0.8, 0.22, root, m, 'b');
  branch([[-l * 0.45, 4.6, -1.9], [-l * 0.4, 6.6, -0.9], [-l * 0.5, 8, -0.2]], 0.36, 0.12, root, m, 'c');
  branch([[l * 0.35, 2.4, 0], [l * 0.3, 4.4, 1], [l * 0.12, 6, 1.4]], 0.6, 0.16, root, m, 'd');
  return { root, r: l * 0.62, circles: [[-l * 0.8, 1.1, 1.1], [-l * 0.4, 0.1, 1.5], [0, -0.5, 1.7], [l * 0.4, 0, 1.8], [l * 0.85, 0.9, 1.9]] };
}
// 切り抜き画像の草。細い葉が遠くで消えないよう、縮小時にアルファを補う。根元を固定して先ほど大きく揺れる
const plantMats = [];
function plantMat(map, sway, h0, h1) {
  const m = new T.MeshLambertMaterial({ map, alphaTest: 0.38, side: T.DoubleSide, color: '#dbe3d0' }), u = { uTime, uSway: { value: sway }, uH: { value: new T.Vector2(h0, h1) } };
  m.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, u);
    sh.vertexShader = 'uniform float uTime,uSway; uniform vec2 uH; attribute float aPh;\n' + sh.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
      float hh=clamp((position.y-uH.x)/(uH.y-uH.x),0.,1.); hh=pow(hh,1.6)*uSway;
      transformed.x+=hh*(sin(uTime*.7+aPh)+.4*sin(uTime*1.6+aPh*2.3)); transformed.z+=hh*.6*sin(uTime*.55+aPh*1.7);`)
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal=normalize(vec3(normal.x*.35,1.,normal.z*.35));');
    sh.fragmentShader = sh.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
      vec2 tx=vMapUv*vec2(textureSize(map,0)); float lod=max(0.,.5*log2(max(dot(dFdx(tx),dFdx(tx)),dot(dFdy(tx),dFdy(tx))))); diffuseColor.a=min(1.,diffuseColor.a*(1.+lod*.42));`)
      .replace('#include <normal_fragment_begin>', 'float faceDirection=1.; vec3 normal=normalize(vNormal); vec3 nonPerturbedNormal=normal;');
  };
  m.customProgramCacheKey = () => 'plant'; plantMats.push(m); return m;
}
function merge(list) { return T.BufferGeometryUtils ? T.BufferGeometryUtils.mergeGeometries(list) : T.mergeGeometries(list); }
const tag = (g, ph) => { attr(g, 'aPh', new Float32Array(g.attributes.position.count).fill(ph), 1); return g; };
function spots(o, id, min) { const R = seeded(id), out = []; for (let i = 0; i < o.count; i++) { const a = i * 2.4 + 0.6, r = Math.sqrt((i + 0.45) / o.count); out.push([o.spread[0] * r * Math.cos(a) + (R() - 0.5), o.spread[1] * r * Math.sin(a) + (R() - 0.5) * 0.6, R]); } return out; }
async function makeReed(o) {
  const [t, st] = await Promise.all([tex('reed'), tex('reed-stem', [1, 1])]), root = new T.Group(), stems = [], tops = [], roots = [], S = spots(o, o.id), y0 = -0.6;
  S.forEach(([x, z, R], i) => {
    const old = i % 5 === 4, top = old ? 12 + 12 * R() : 31 + 5 * R(), lx = (R() - 0.5) * 3, lz = (R() - 0.5) * 1.6, c = new T.CatmullRomCurve3([new V3(x, y0, z), new V3(x + lx * 0.35, top * 0.45, z + lz * 0.35), new V3(x + lx, top, z + lz)]), rd = 0.15 + 0.05 * R();
    const g = new T.TubeGeometry(c, 26, rd, 8), uv = g.attributes.uv, p = g.attributes.position;
    const q = new V3(); for (let k = 0; k <= 26; k++) { c.getPointAt(k / 26, q); for (let j = 0; j <= 8; j++) { const n = k * 9 + j; uv.setXY(n, 0.1 + 0.8 * Math.abs(j - 4) / 4, k / 26 * top / 30 + i * 0.37); } }
    attr(g, 'color', [...Array(p.count)].flatMap(() => old ? [1.5, 1.1, 0.9] : [0.92, 1, 1.05]), 3); stems.push(g);
    if (!old) {      // 水上に出る葉は画像の上半分をそのまま使う
      const v0 = A.topV, hh = 17 + 3 * R(), ww = hh / (1 - v0) * A.aspect.reed, a0 = (R() - 0.5) * 1.3, tl = Math.atan2(lx, top) * 0.8;
      for (const da of [0, 1.45]) { const P = new T.PlaneGeometry(ww, hh, 1, 6), u = P.attributes.uv; for (let k = 0; k < u.count; k++) u.setY(k, v0 + u.getY(k) * (1 - v0)); P.translate(ww * (0.5 - A.topU), hh / 2, 0); P.rotateY(a0 + da); P.rotateZ(-tl); P.translate(x + lx, top - 0.15, z + lz); tops.push(tag(P, i * 1.3)); }
    }
    for (let k = 0; k < 8; k++) { const b = R() * 6.28, l = 1 + 2.2 * R(), X = x + Math.cos(b) * l, Z = z + Math.sin(b) * l; roots.push(new T.TubeGeometry(new T.CatmullRomCurve3([new V3(x, 0.5 + R(), z), new V3((x + X) / 2, 0.25 + 0.5 * R(), (z + Z) / 2), new V3(X, -0.35, Z)]), 6, 0.05, 4)); }
  });
  mesh(merge(stems), lambert({ map: st, vertexColors: true }, 0.15, 'r'), root); mesh(merge(tops), plantMat(t, 0.4, 32, 54), root); mesh(merge(roots), lambert({ color: '#5a4630' }), root);
  return { root, r: Math.max(...o.spread), circles: [[-3.6, 0, 4], [3.2, 0, 4]], soft: true };
}
async function makeHornwort(o) {
  const t = await (makeHornwort.t ??= tex('hornwort')), root = new T.Group(), G = [], bu = A.baseU.hornwort, S = spots({ ...o, count: Math.round(o.count * 1.7) }, o.id);
  S.forEach(([x, z, R], i) => {
    const h = o.height * (0.62 + 0.48 * R()), w = h * A.aspect.hornwort * (h < 13 ? 1.25 : 1.05), a0 = R() * 3, bx = (R() - 0.5) * 6 * h / 20, bz = (R() - 0.5) * 2.4 * h / 20;
    for (let k = 0; k < 3; k++) { const P = new T.PlaneGeometry(w, h, 1, 10); P.translate(w * (0.5 - bu), h / 2, 0); P.rotateY(a0 + k * Math.PI / 3); const p = P.attributes.position; for (let j = 0; j < p.count; j++) { const f = (p.getY(j) / h) ** 2; p.setXYZ(j, p.getX(j) + bx * f + x, p.getY(j) - 0.7, p.getZ(j) + bz * f + z); } G.push(tag(P, i * 1.7)); }
  });
  mesh(merge(G), plantMat(t, 0.9, 0, o.height), root); return { root, r: Math.max(...o.spread), circles: [[0, 0, Math.min(...o.spread) + 0.6]], soft: true };
}
async function makeTrapa(o) {
  const t = await (makeTrapa.t ??= tex('trapa')), root = new T.Group(), s = o.r * 2.25, g = new T.PlaneGeometry(s, s * 0.98, 16, 16).rotateX(-Math.PI / 2), p = g.attributes.position, y = WL + 0.18, gy = ground(...o.pos);
  for (let i = 0; i < p.count; i++) { const d = Math.hypot(p.getX(i), p.getZ(i)) / (s / 2); p.setY(i, 0.5 * Math.max(0, 1 - d) ** 1.4); }
  g.computeVertexNormals(); const m = new T.MeshLambertMaterial({ map: t, alphaTest: 0.45, side: T.DoubleSide }), leaf = mesh(g, m, root); leaf.position.y = y - gy; leaf.rotation.y = o.pos[0]; plantMats.push(m);
  mesh(new T.TubeGeometry(new T.CatmullRomCurve3([new V3(0, y - gy, 0), new V3(1.5, 21, -0.8), new V3(-0.8, 10, -1), new V3(0.4, -0.5, -0.6)]), 30, 0.09, 6), lambert({ color: '#6d5c38' }), root);
  return { root, r: o.r, circles: [], leaf, high: true };
}
let shellT;
function makeMussel(o) {
  shellT ??= (() => { const c = document.createElement('canvas'); c.width = 512; c.height = 256; const g = c.getContext('2d'), R = seeded('shell'); g.fillStyle = '#4b4326'; g.fillRect(0, 0, 512, 256); const ux = 165, uy = 12;
    for (let i = 95; i > 0; i--) { const v = R(), k = i / 95; g.strokeStyle = v < 0.16 ? 'rgba(24,20,10,.42)' : v < 0.6 ? 'rgba(84,75,40,.2)' : 'rgba(48,42,20,.24)'; g.lineWidth = v < 0.16 ? 3 : 2; g.beginPath(); g.ellipse(ux + 85 * k, uy + 60 * k, 300 * k, 190 * k, 0.12, 0, 7); g.stroke(); }
    const q = g.createRadialGradient(ux, uy, 0, ux, uy, 52); q.addColorStop(0, 'rgba(150,138,104,.6)'); q.addColorStop(1, 'rgba(120,108,70,0)'); g.fillStyle = q; g.fillRect(0, 0, 512, 256); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4; return t; })();
  // 殻は前（-x）が丸く、後ろ（+x）が細長い。二枚の合わせ目は薄い縁になる
  const g = new T.SphereGeometry(1, 48, 32), p = g.attributes.position, uv = g.attributes.uv, v = new V3();
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const x = v.x, y = v.y, X = x * 2.7, Y = y * (1.25 - 0.32 * Math.max(0, x)) + (y > 0 ? 0.22 * Math.exp(-(((x + 0.42) / 0.25) ** 2)) : 0), z = Math.sign(v.z) * Math.abs(v.z) ** 1.35 * 0.86 * (1 - 0.32 * Math.max(0, x)); p.setXYZ(i, X, Y, z); uv.setXY(i, 0.5 + X / 5.6, 0.5 + Y / 2.9); }
  g.computeVertexNormals(); const m = mesh(g, new T.MeshPhongMaterial({ map: shellT, shininess: 22, specular: '#24221a' }));
  m.position.set(o.pos[0], ground(...o.pos) - 0.05, o.pos[1]); m.rotation.set(0.32, o.rot_deg * rad, 0.42, 'YXZ'); fixed.push([o.pos[0], o.pos[1], 2.1]);
}
const fixed = [];
async function makeLeaves(o) {
  const t = await tex('leaves'), R = seeded('leaves3'), G = [], Q = [[0.43, 0.24, 0.57, 0.76], [0.09, 0.54, 0.42, 0.91], [0.58, 0.55, 0.91, 0.91], [0.09, 0.08, 0.44, 0.44], [0.58, 0.08, 0.92, 0.45]];
  for (let i = 0, guard = 0; i < o.count && guard < 200; guard++) {
    const x = (R() - 0.5) * 53, z = -3 + 16 * R(); if (obstacles().some(c => Math.hypot(c[0] - x, c[1] - z) < c[2] + 1)) continue;
    const [u0, v0, u1, v1] = Q[i % 5], k = 7.6 + 2 * R(), w = (u1 - u0) * k, h = (v1 - v0) * k, g = new T.PlaneGeometry(w, h, 6, 6).rotateX(-Math.PI / 2), p = g.attributes.position, uv = g.attributes.uv, a = R() * 6.28, cu = 0.25 + 0.35 * R(); g.rotateY(a);
    for (let j = 0; j < p.count; j++) { const X = p.getX(j), Z = p.getZ(j); uv.setXY(j, lerp(u0, u1, uv.getX(j)), lerp(v0, v1, uv.getY(j))); p.setXYZ(j, X + x, ground(X + x, Z + z) + 0.07 + cu * (X * X + Z * Z) / 5, Z + z); }
    g.computeVertexNormals(); G.push(g); i++;
  }
  mesh(merge(G), new T.MeshLambertMaterial({ map: t, alphaTest: 0.5, side: T.DoubleSide, color: '#8f9484' }));
}

// ---------- 配置の状態 ----------
const KIND = { stone: 'stone', wood: 'wood', reed: 'plant', hornwort: 'plant', trapa: 'plant' };
const approved = L.objects.filter(o => KIND[o.kind]).map(o => ({ id: o.id, kind: KIND[o.kind], position: [o.pos[0], 0, o.pos[1]], rotation: [0, (o.rot_deg || 0) * rad, 0], ...(o.color ? { colorId: o.color } : {}) }));
const REV = 'layout-v' + L.version, SKEY = 'yodozezera-aquarium:' + REV, state = LIB.createAquariumState(approved, { palette: ['gray', 'brown'], revision: REV });
const current = id => state.snapshot().objects.find(o => o.id === id);
let obs = null;
const obstacles = () => obs ??= [...fixed, ...[...items.values()].flatMap(e => { const c = Math.cos(e.root.rotation.y), s = Math.sin(e.root.rotation.y); return e.circles.map(([x, z, r]) => [e.root.position.x + x * c + z * s, e.root.position.z - x * s + z * c, r, e.soft ? 1 : 0]); })];
function clampPos(id, x, z) { const r = Math.min(items.get(id).r * 0.92, D / 2 - 1.5); return [clamp(x, -W / 2 + r, W / 2 - r), clamp(z, -D / 2 + Math.min(r, 6.6), D / 2 - Math.min(r, 6.6))]; }
function applyState() {
  for (const o of state.snapshot().objects) { const e = items.get(o.id), x = o.position[0], z = o.position[2]; e.root.position.set(x, ground(x, z), z); e.root.rotation.y = o.rotation[1]; if (e.colorMesh) e.colorMesh.material = stoneMat(o.id, o.colorId); }
  obs = null; updatePanel();
}
const save = () => store.set(SKEY, JSON.stringify(state.snapshot()));
const loadSaved = () => { try { const r = store.get(SKEY); return r ? state.load(JSON.parse(r)) : false; } catch { return false; } };

// ---------- 魚 ----------
const fish = [], SEXTAIL = ['Spine4', 'Spine5', 'Spine6', 'Spine7', 'Tail1', 'Tail2', 'Tail3'];
const ACT = { swim: ['Cruise', '泳いでいます'], hover: ['Hover', '底の少し上で留まっています'], rest: ['Rest', '底で休んでいます'], forage: ['Forage', '底をついばんでいます'], follow: ['School', '仲間について泳いでいます'], guard: ['Guard', '縄張りを守っています'], flee: ['Cruise', '離れようとしています'] };
const FLOORS = { Rest: 0.101 }, angd = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b));
function b64(s) { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u.buffer; }
const blobT = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'), q = g.createRadialGradient(32, 32, 2, 32, 32, 32); q.addColorStop(0, 'rgba(30,24,12,.55)'); q.addColorStop(1, 'rgba(30,24,12,0)'); g.fillStyle = q; g.fillRect(0, 0, 64, 64); return new T.CanvasTexture(c); })();
const clone = o => (T.SkeletonUtils?.clone ?? T.SkeletonUtils)(o);
function addFish(f, gltf) {
  const model = clone(gltf.scene), s = f.length_cm / 1.0057, root = new T.Group(), R = seeded(f.id);
  model.scale.setScalar(s); model.rotation.y = -Math.PI / 2; root.add(model); scene.add(root);
  model.traverse(o => { if (o.isMesh) { o.frustumCulled = false; o.castShadow = STD && !o.material.transparent; o.receiveShadow = false; if (o.material.transparent) o.renderOrder = 2; } });
  const mixer = new T.AnimationMixer(model), act = {}; for (const c of gltf.animations) act[c.name] = mixer.clipAction(c);
  const bones = SEXTAIL.map(n => model.getObjectByName(n)), blob = STD ? null : mesh(new T.PlaneGeometry(f.length_cm * 1.1, 2.6).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ map: blobT, transparent: true, depthWrite: false }), scene, false);
  const F = { f, root, model, mixer, act, bones, s, R, blob, yaw: f.heading_deg * rad, x: f.pos[0], z: f.pos[1], y: 0, bend: 0, q: new T.Quaternion(), state: null, clip: null, t: 0, until: 0, v: 0, turn: 0, goal: null, pitch: 0, lift: 0.6, next: [], cool: 15 + R() * 20, paused: false, home: null };
  if (f.home) { const o = L.objects.find(o => o.id === f.home); F.home = { id: f.home, dx: f.pos[0] - o.pos[0], dz: f.pos[1] - o.pos[1], r0: (o.rot_deg || 0) * rad }; }
  setState(F, f.start || 'hover'); mixer.update(R() * 3); F.y = ground(F.x, F.z) + (FLOORS[F.clip] ?? 0.179) * s; fish.push(F); return F;
}
function setState(F, st, o = {}) {
  const name = ACT[st][0], a = F.act[name], once = st === 'guard' || st === 'forage';
  F.state = st; F.t = 0; F.goal = o.goal || null; F.partner = o.partner || null;
  F.until = o.dur ?? { hover: 4 + 7 * F.R(), rest: 6 + 12 * F.R(), swim: 14, follow: 9 + 6 * F.R(), flee: 1.8, guard: a.getClip().duration, forage: a.getClip().duration }[st];
  if (F.clip !== name || once) { const p = F.act[F.clip]; a.reset(); a.setLoop(once ? T.LoopOnce : T.LoopRepeat); a.clampWhenFinished = once; a.setEffectiveWeight(1).play(); if (p && p !== a) { p.crossFadeTo(a, 0.6, false); } F.clip = name; }
  a.setEffectiveTimeScale(st === 'flee' ? 2.3 : st === 'swim' ? 0.85 + 0.25 * F.R() : 1);
}
function homeXZ(F) { const e = items.get(F.home.id), a = e.root.rotation.y - F.home.r0, c = Math.cos(a), s = Math.sin(a); return free(e.root.position.x + F.home.dx * c + F.home.dz * s, e.root.position.z - F.home.dx * s + F.home.dz * c); }
function free(x, z) {      // 石・流木・草の中を避けた、いちばん近い場所
  for (let k = 0; k < 8; k++) { for (const [cx, cz, r] of obstacles()) { const dx = x - cx, dz = z - cz, d = Math.hypot(dx, dz) || 0.01, m = r + 2.6; if (d < m) { x = cx + dx / d * m; z = cz + dz / d * m; } } x = clamp(x, -W / 2 + 5, W / 2 - 5); z = clamp(z, -D / 2 + 3.5, D / 2 - 3); }
  return [x, z];
}
function blocked(x0, z0, x1, z1) { const dx = x1 - x0, dz = z1 - z0, q = dx * dx + dz * dz || 1; return obstacles().some(([x, z, r, soft]) => { if (soft) return false; const k = clamp(((x - x0) * dx + (z - z0) * dz) / q, 0, 1); return Math.hypot(x0 + dx * k - x, z0 + dz * k - z) < r + 1.1; }); }
function pickGoal(F) {
  if (F.home && F.R() < 0.72) { const [hx, hz] = homeXZ(F); return free(hx + (F.R() - 0.5) * 13, hz + (F.R() - 0.5) * 9); }
  for (let k = 0; k < 12; k++) { const x = (F.R() - 0.5) * (W - 12), z = -6 + F.R() * 18, [a, b] = free(x, z); if (Math.hypot(a - F.x, b - F.z) > 10 && !fish.some(G => G !== F && Math.hypot(G.x - a, G.z - b) < 9)) return [a, b]; }
  return free((F.R() - 0.5) * 40, 6);
}
function decide(F) {
  const r = F.R(), near = fish.filter(G => G !== F && Math.hypot(G.x - F.x, G.z - F.z) < 13).sort((a, b) => Math.hypot(a.x - F.x, a.z - F.z) - Math.hypot(b.x - F.x, b.z - F.z))[0];
  if (F.home && F.cool <= 0) { const [hx, hz] = homeXZ(F); if (Math.hypot(hx - F.x, hz - F.z) > 8) { if ((F.tries = (F.tries || 0) + 1) < 3) return setState(F, 'swim', { goal: [hx, hz] }); F.tries = 0; F.cool = 20; } else F.tries = 0; if (near && near.state !== 'flee') { F.cool = 32 + 34 * F.R(); F.partner0 = near; return setState(F, 'guard', { partner: near }); } }
  if (F.state === 'swim' || F.state === 'follow' || F.state === 'flee') { return setState(F, r < 0.42 ? 'forage' : r < 0.74 ? 'hover' : 'rest'); }
  if (F.state !== 'forage' && r < 0.3) return setState(F, 'forage');
  if (!F.home && r < 0.5) { const G = fish.find(G => G !== F && !G.home); if (G && G.state !== 'rest' && Math.hypot(G.x - F.x, G.z - F.z) > 6) return setState(F, 'follow', { partner: G }); }
  setState(F, 'swim', { goal: pickGoal(F) });
}
const qBack = new T.Quaternion(), UP = new V3(0, 1, 0);
function updateFish(F, dt) {
  if (F.paused) return;
  F.t += dt; F.cool -= dt;
  const moving = F.state === 'swim' || F.state === 'follow' || F.state === 'flee'; let want = 0, tx = 0, tz = 0, wantTurn = 0;
  if (F.state === 'follow' && F.partner) { const G = F.partner; F.goal = free(G.x + Math.cos(G.yaw) * 5.5, G.z + Math.sin(G.yaw) * 5.5 + 3); }
  if (moving && F.goal) {
    // まっすぐ行くと石や流木に当たるときは、手前の広場を回る
    const to = blocked(F.x, F.z, F.goal[0], F.goal[1]) ? [clamp(lerp(F.x, F.goal[0], 0.35), -23, 23), 10.5] : F.goal, dx = to[0] - F.x, dz = to[1] - F.z, d = Math.hypot(dx, dz); tx = dx / (d || 1); tz = dz / (d || 1);
    for (const [cx, cz, r] of obstacles()) { const ox = F.x - cx, oz = F.z - cz, e = Math.hypot(ox, oz) || 0.01, g = r + 5.2 - e; if (g > 0) { const k = (g / 5.2) ** 1.5 * 1.7; const sd = Math.sign(oz * tx - ox * tz) || 1; tx += k * (ox / e) + k * 0.8 * sd * (oz / e); tz += k * (oz / e) - k * 0.8 * sd * (ox / e); } }
    for (const G of fish) if (G !== F) { const ox = F.x - G.x, oz = F.z - G.z, e = Math.hypot(ox, oz) || 0.01; if (e < 10) { const k = (1 - e / 10) * 1.7; tx += k * ox / e; tz += k * oz / e; } }
    const wx = W / 2 - 4.5, bz = -D / 2 + 3.6, fz = D / 2 - 2.8; if (F.x > wx) tx -= (F.x - wx) * 0.7; if (F.x < -wx) tx += (-wx - F.x) * 0.7; if (F.z < bz) tz += (bz - F.z) * 0.8; if (F.z > fz) tz -= (F.z - fz) * 0.8;
    // yaw 0 で頭が -x、正で奥（-z）へ向く
    wantTurn = clamp(angd(Math.atan2(-tz, -tx), F.yaw) * 1.6, -1.7, 1.7); if (F.state === 'flee') wantTurn *= 2.4;
    const base = (F.state === 'follow' ? 0.351 : 0.443) * F.f.length_cm * F.act[F.clip].getEffectiveTimeScale(); want = base * (F.state === 'flee' ? 1.25 : 1) * (0.45 + 0.55 * Math.max(0, Math.cos(Math.min(1.5, Math.abs(wantTurn / 1.7)))));
    if (F.state === 'follow') want *= clamp((d - 1) / 5, 0.25, 1.15);
    if (d < 2.4 && to === F.goal && F.state === 'swim') F.until = 0;
  } else if (F.state === 'guard' && F.partner && F.t < 1.2) { wantTurn = clamp(angd(Math.atan2(-(F.partner.z - F.z), -(F.partner.x - F.x)), F.yaw) * 1.8, -1.6, 1.6); }
  if (F.state === 'guard' && F.partner && F.t > 1.5 && !F.sent) { const G = F.partner; if (Math.hypot(G.x - F.x, G.z - F.z) < 14 && G.state !== 'flee') { const a = Math.atan2(G.z - F.z, G.x - F.x) + (F.R() - 0.5) * 0.8; setState(G, 'flee', { goal: free(G.x + Math.cos(a) * 16, G.z + Math.sin(a) * 9) }); } F.sent = true; }
  if (F.state !== 'guard') F.sent = false;
  F.v += (want - F.v) * Math.min(1, dt * (want > F.v ? 1.8 : 1.3)); F.turn += (wantTurn - F.turn) * Math.min(1, dt * 3.2); F.yaw += F.turn * dt;
  F.x -= Math.cos(F.yaw) * F.v * dt; F.z -= Math.sin(F.yaw) * F.v * dt;
  // 魚どうしも体の3点で間隔をとる。休んでいる魚は押されにくい
  for (const G of fish) if (G !== F && Math.hypot(F.x - G.x, F.z - G.z) < 9) for (const k of [-0.36, 0, 0.34]) for (const j of [-0.36, 0, 0.34]) {
    const ox = F.x + Math.cos(F.yaw) * k * 7 - G.x - Math.cos(G.yaw) * j * 7, oz = F.z + Math.sin(F.yaw) * k * 7 - G.z - Math.sin(G.yaw) * j * 7, e = Math.hypot(ox, oz) || 0.01; if (e < 2.7) { const p = (2.7 - e) * Math.min(1, dt * (moving ? 3.2 : 1)); F.x += ox / e * p; F.z += oz / e * p; } }
  // 体（前・中・後の3点）が石や流木に重ならないよう押し戻す
  for (const [cx, cz, r, soft] of obstacles()) for (const k of [-0.38, 0, 0.36]) { const px = F.x + Math.cos(F.yaw) * k * 7, pz = F.z + Math.sin(F.yaw) * k * 7, ox = px - cx, oz = pz - cz, e = Math.hypot(ox, oz) || 0.01, m = r + (soft ? -1 : 0.75); if (e < m) { const p = (m - e) * Math.min(1, dt * (soft ? 6 : 16)); F.x += ox / e * p; F.z += oz / e * p; } }
  const ex = Math.abs(Math.cos(F.yaw)) * 3.6 + 0.7, ez = Math.abs(Math.sin(F.yaw)) * 3.6 + 0.9; F.x = clamp(F.x, -W / 2 + ex, W / 2 - ex); F.z = clamp(F.z, -D / 2 + ez, D / 2 - ez);
  // 高さは実際の底から。着底・摂餌では底の傾きに体を合わせる
  const low = F.state === 'rest' || F.state === 'forage', lift = low ? 0 : moving ? 0.5 + F.lift * (1 + Math.sin(F.t * 0.5 + F.s)) : 0.25, hc = ground(F.x, F.z), hx = -Math.cos(F.yaw) * 3, hz = -Math.sin(F.yaw) * 3, sl = Math.atan2(ground(F.x + hx, F.z + hz) - ground(F.x - hx, F.z - hz), 6);
  const gy = hc + (FLOORS[F.clip] ?? 0.179) * F.s + lift, k = Math.min(1, dt * (low ? 1.7 : 1.1)); const vy = (gy - F.y) * k; F.y += vy; F.pitch += ((low ? sl : clamp(vy / dt * 0.1, -0.16, 0.16)) - F.pitch) * Math.min(1, dt * 2.5);
  F.root.position.set(F.x, F.y, F.z); F.root.rotation.set(0, -F.yaw, -F.pitch, 'YXZ');
  // 旋回の向きへ、体の後ろ半分をゆるく曲げる（クリップの骨の動きに重ね、次のコマで戻す）
  F.bend += (clamp(F.turn * 0.055, -0.12, 0.12) - F.bend) * Math.min(1, dt * 4);
  qBack.copy(F.q).invert(); for (const b of F.bones) b.quaternion.multiply(qBack);
  F.mixer.update(dt); F.q.setFromAxisAngle(UP, F.bend); for (const b of F.bones) b.quaternion.multiply(F.q);
  if (F.blob) { F.blob.position.set(F.x + 0.5, hc + 0.12, F.z - 0.6); F.blob.rotation.y = -F.yaw; F.blob.material.opacity = clamp(1.25 - (F.y - hc) * 0.22, 0.25, 1); }
  if (F.t > F.until) decide(F);
}

// ---------- 水面 ----------
let surface, rtA, rtB, reflCam; const surfRes = new T.Vector2();
function buildWater() {
  if (STD) { rtA = new T.WebGLRenderTarget(2, 2, { samples: 4 }); rtB = new T.WebGLRenderTarget(2, 2); for (const r of [rtA, rtB]) r.texture.colorSpace = T.SRGBColorSpace; reflCam = camera.clone(); }
  const mat = new T.ShaderMaterial({ transparent: !STD, side: T.DoubleSide, depthWrite: STD, uniforms: { uTime, uA: { value: rtA?.texture }, uB: { value: rtB?.texture }, uVP: { value: new T.Matrix4() }, uRes: { value: surfRes }, uRT: { value: STD ? 1 : 0 }, uTint: { value: new T.Color('#c3cf9f') }, uSky: { value: new T.Color('#eef3e4') }, uHalf: { value: new T.Vector2(W / 2, D / 2) } },
    vertexShader: `uniform float uTime; uniform mat4 uVP; varying vec3 vW,vN; varying vec4 vR;
      float wave(vec2 p,float t){return .045*sin(p.x*.33+t*1.3)+.035*sin(p.y*.47-t*1.1+p.x*.09)+.018*sin((p.x+p.y)*.83+t*1.9);}
      void main(){vec4 w=modelMatrix*vec4(position,1.);float e=.05,h=wave(w.xz,uTime);vN=normalize(vec3(-(wave(w.xz+vec2(e,0.),uTime)-h)/e,1.,-(wave(w.xz+vec2(0.,e),uTime)-h)/e));w.y+=h;vW=w.xyz;vR=uVP*w;gl_Position=projectionMatrix*viewMatrix*w;}`,
    fragmentShader: `uniform sampler2D uA,uB; uniform vec2 uRes,uHalf; uniform float uRT; uniform vec3 uTint,uSky; varying vec3 vW,vN; varying vec4 vR;
      void main(){vec3 V=normalize(cameraPosition-vW);bool ab=cameraPosition.y>vW.y;vec3 N=ab?vN:-vN;float c=clamp(abs(dot(V,N)),0.,1.);vec2 s=gl_FragCoord.xy/uRes,o=vN.xz*.12;
       vec3 rf=uRT>.5?texture2D(uA,clamp(s+o*.35,.001,.999)).rgb:uTint;vec3 col;
       if(ab){col=mix(rf*mix(vec3(1.),uTint,.25),uSky,.03+.5*pow(1.-c,5.));}
       else{vec2 r=vR.xy/vR.w*.5+.5;vec3 rl=uRT>.5?texture2D(uB,clamp(r+o*.5,.001,.999)).rgb:uTint;float t=1.-smoothstep(.6,.72,c);col=mix(mix(rf,uSky,.35),rl*vec3(.93,.96,.88),max(t,.2));}
       col+=.35*pow(max(dot(reflect(-normalize(vec3(-.2,1.,.4)),vN),V),0.),180.);vec2 e=uHalf-abs(vW.xz);col+=.1*(1.-smoothstep(0.,.3,min(e.x,e.y)));
       gl_FragColor=vec4(col,uRT>.5?1.:.22+.4*(1.-c));
       #include <colorspace_fragment>
      }` });
  surface = new T.Mesh(new T.PlaneGeometry(W - 0.06, D - 0.06, STD ? 120 : 60, STD ? 60 : 30).rotateX(-Math.PI / 2), mat); surface.position.y = WL; surface.renderOrder = 3; scene.add(surface);
}
function waterPasses() {
  const r = ring.visible; surface.visible = ring.visible = false; const au = renderer.shadowMap.autoUpdate;
  renderer.setRenderTarget(rtA); renderer.render(scene, camera); renderer.shadowMap.autoUpdate = false;
  if (camera.position.y < WL) { reflCam.copy(camera); reflCam.position.y = 2 * WL - camera.position.y; const t = controls.target.clone(); t.y = 2 * WL - t.y; reflCam.lookAt(t); reflCam.updateMatrixWorld(); surface.material.uniforms.uVP.value.multiplyMatrices(reflCam.projectionMatrix, reflCam.matrixWorldInverse); renderer.setRenderTarget(rtB); renderer.render(scene, reflCam); }
  renderer.setRenderTarget(null); surface.visible = true; ring.visible = r; return au;
}

// ---------- 視点・観察 ----------
const controls = new T.OrbitControls(camera, canvas); controls.enableDamping = true; controls.enablePan = false; controls.maxPolarAngle = Math.PI * 0.6;
const fit = (m = 1.04) => { const v = camera.fov * rad, h = 2 * Math.atan(Math.tan(v / 2) * camera.aspect); return Math.max(W / 2 * m / Math.tan(h / 2) + D / 2, (camera.aspect < 1 ? 24 : 26.5) / Math.tan(v / 2) + D / 2); };
const VIEWS = { front: () => [[0, 24, fit()], [0, camera.aspect < 1 ? 18 : 22, 0]], oblique: () => { const d = fit(1.12); return [[-d * 0.52, 14 + d * 0.27, d * 0.8], [0, 15, 0]]; }, top: () => [[0, fit(1.1) + 14, 0.1], [0, 5, 0]] };
let view = 'front', watch = null, mode = 'view';
function setView(n) { stopWatch(); view = n; const [p, t] = VIEWS[n](); controls.minDistance = 14; controls.maxDistance = 330; camera.position.set(...p); controls.target.set(...t); controls.update(); }
const INFO = { name: 'ヨドゼゼラ', sci: 'Biwia yodoensis', text: { 雄: '背びれの後ろの縁がふくらみ、細かいギザギザがあるのが雄の特徴とされる。繁殖期には縄張りを持ち、水草などの根に産まれた卵を守る。', 雌: '背びれの縁がまっすぐで、ギザギザはない。口ひげがなく、小さな口が下を向く。流れのゆるい砂泥の底でくらす。' } };
function startWatch(id) {
  const F = fish.find(F => F.f.id === id); if (!F) return setView(view);
  if (mode === 'edit') setMode('view'); if (watch && watch !== F) watch.paused = false; watch = F;
  let sx = -Math.sin(F.yaw), sz = Math.cos(F.yaw); if (sz < 0) { sx = -sx; sz = -sz; } sz = Math.max(sz, 0.75); const n = Math.hypot(sx, sz), d = camera.aspect < 1 ? 25 : 21;
  const dy = camera.aspect < 1 ? -2 : 0.6; controls.minDistance = 6; controls.maxDistance = 60; controls.target.set(F.x, F.y + dy, F.z); camera.position.set(F.x + sx / n * d, F.y + dy + 2.6, F.z + sz / n * d); controls.update();
  F.px = F.x; F.py = F.y; F.pz = F.z; renderer.setClearColor(WATERC, 1); if (surface) sides.forEach(s => s.material.opacity = 0.85);
  $('info-name').textContent = INFO.name + '（' + F.f.sex + '）'; $('info-sci').textContent = INFO.sci; $('info-text').textContent = INFO.text[F.f.sex]; $('info').hidden = false; document.body.dataset.watch = '1'; $('watch').value = id; $('stop').textContent = '止める';
}
function stopWatch() { if (watch) watch.paused = false; watch = null; delete document.body.dataset.watch; $('info').hidden = true; $('watch').value = ''; renderer.setClearColor(ROOM, 1); sides.forEach(s => s.material.opacity = 0.42); }
function follow() {
  if (!watch) return; const F = watch, d = new V3(F.x - F.px, F.y - F.py, F.z - F.pz); camera.position.add(d); controls.target.add(d); F.px = F.x; F.py = F.y; F.pz = F.z;
  camera.position.x = clamp(camera.position.x, -W / 2 + 1, W / 2 - 1); camera.position.z = Math.max(camera.position.z, -D / 2 + 1.5); camera.position.y = Math.max(camera.position.y, ground(camera.position.x, clamp(camera.position.z, -D / 2, D / 2)) + 1);
  const a = ACT[F.state][1]; if ($('info-act').textContent !== a) $('info-act').textContent = a;
}
$('watch').addEventListener('change', e => e.target.value ? startWatch(e.target.value) : setView('front'));
$('info-close').addEventListener('click', () => setView('front'));
$('next').addEventListener('click', () => startWatch(fish[(fish.indexOf(watch) + 1) % fish.length].f.id));
$('stop').addEventListener('click', () => { watch.paused = !watch.paused; $('stop').textContent = watch.paused ? '動かす' : '止める'; });
document.querySelectorAll('[data-view]').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));
function resize() {
  const r = stage.getBoundingClientRect(), s = LIB.aquariumDrawingSize(quality, r.width, r.height, devicePixelRatio); renderer.setPixelRatio(s.pixelRatio); renderer.setSize(s.cssWidth, s.cssHeight, false);
  camera.aspect = s.cssWidth / s.cssHeight; camera.fov = camera.aspect < 1 ? 42 : 28; if (mode === 'edit' && camera.aspect < 1) camera.setViewOffset(s.cssWidth, s.cssHeight, 0, s.cssHeight * 0.25, s.cssWidth, s.cssHeight); else camera.clearViewOffset(); camera.updateProjectionMatrix(); surfRes.set(s.drawingWidth, s.drawingHeight); if (rtA) { rtA.setSize(s.drawingWidth, s.drawingHeight); rtB.setSize(s.drawingWidth >> 1, s.drawingHeight >> 1); }
}
addEventListener('resize', () => { const a = camera.aspect; resize(); if (!watch && (a < 1) !== (camera.aspect < 1)) setView(view); });

// ---------- 配置の変更 ----------
let selected = null, drag = null, down = null; const ray = new T.Raycaster(), ndc = new T.Vector2(), plane = new T.Plane(UP.clone(), 0), hit = new V3();
const ring = new T.Mesh(new T.RingGeometry(1, 1.05, 72).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ color: '#c8452e', transparent: true, opacity: 0.9, depthTest: false })); ring.renderOrder = 5; ring.visible = false; scene.add(ring);
function setMode(m) { mode = m; document.body.dataset.mode = m; $('mode-view').setAttribute('aria-pressed', m === 'view'); $('mode-edit').setAttribute('aria-pressed', m === 'edit'); $('edit-panel').hidden = m !== 'edit'; if (surface) resize(); if (m === 'edit') { stopWatch(); setView('oblique'); if (!selected) select('stone-1'); } else select(null); }
$('mode-view').addEventListener('click', () => setMode('view')); $('mode-edit').addEventListener('click', () => setMode('edit'));
function select(id) { selected = id; $('obj-select').value = id || ''; ring.visible = !!id; updatePanel(); }
function updatePanel() {
  const e = items.get(selected); $('obj-controls').hidden = !e; if (!e) return; const o = current(selected);
  $('pos-x').value = o.position[0]; $('pos-z').value = o.position[2]; $('rot-y').value = Math.round(angd(o.rotation[1], 0) / rad); $('stone-color').hidden = e.kind !== 'stone';
  document.querySelectorAll('[data-color]').forEach(b => b.setAttribute('aria-pressed', b.dataset.color === o.colorId)); ring.scale.setScalar(e.r + 0.8); ring.position.set(e.root.position.x, e.high ? WL + 0.8 : e.root.position.y + 0.25, e.root.position.z);
}
function move(id, x, z, ry) { const p = clampPos(id, x, z); state.setTransform(id, { position: [p[0], 0, p[1]], rotation: [0, ry, 0] }); applyState(); }
$('obj-select').addEventListener('change', e => select(e.target.value || null));
for (const [i, f] of [['pos-x', (o, v) => [v, o.position[2], o.rotation[1]]], ['pos-z', (o, v) => [o.position[0], v, o.rotation[1]]], ['rot-y', (o, v) => [o.position[0], o.position[2], v * rad]]]) $(i).addEventListener('input', e => { if (selected) { move(selected, ...f(current(selected), +e.target.value)); save(); } });
document.querySelectorAll('[data-color]').forEach(b => b.addEventListener('click', () => { state.setStoneColor(selected, b.dataset.color); applyState(); save(); }));
document.querySelectorAll('[data-all]').forEach(b => b.addEventListener('click', () => { state.setAllStoneColors(b.dataset.all); applyState(); save(); }));
$('reset').addEventListener('click', () => { state.restoreDefault(); applyState(); save(); flash('最初の配置と色に戻しました'); });
function flash(s) { const n = $('toast'); n.textContent = s; n.hidden = false; clearTimeout(flash.t); flash.t = setTimeout(() => n.hidden = true, 2400); }
const aim = ev => { const r = canvas.getBoundingClientRect(); ndc.set((ev.clientX - r.left) / r.width * 2 - 1, 1 - (ev.clientY - r.top) / r.height * 2); ray.setFromCamera(ndc, camera); return r; };
canvas.addEventListener('pointerdown', ev => {
  down = { x: ev.clientX, y: ev.clientY }; if (mode !== 'edit') return; aim(ev); let id = null;
  for (const h of ray.intersectObjects([...items.values()].map(e => e.root), true)) { let o = h.object; while (o && !o.userData.id) o = o.parent; if (o) { id = o.userData.id; break; } }
  if (!id) return; select(id); const e = items.get(id); plane.constant = -(e.high ? WL : e.root.position.y); if (!ray.ray.intersectPlane(plane, hit)) return;
  drag = { id, dx: e.root.position.x - hit.x, dz: e.root.position.z - hit.z, p: ev.pointerId }; controls.enabled = false; canvas.setPointerCapture(ev.pointerId);
});
canvas.addEventListener('pointermove', ev => { if (!drag || ev.pointerId !== drag.p) return; aim(ev); if (ray.ray.intersectPlane(plane, hit)) move(drag.id, hit.x + drag.dx, hit.z + drag.dz, current(drag.id).rotation[1]); });
const endDrag = ev => { if (drag && ev.pointerId === drag.p) { drag = null; controls.enabled = true; save(); } };
canvas.addEventListener('pointercancel', endDrag);
canvas.addEventListener('pointerup', ev => {
  endDrag(ev); if (mode !== 'view' || !down || Math.hypot(ev.clientX - down.x, ev.clientY - down.y) > 7) return;
  const r = aim(ev); let best = null, bd = 46; for (const F of fish) for (const k of [-2.5, 0, 2.2]) { const p = new V3(F.x + Math.cos(F.yaw) * k, F.y, F.z + Math.sin(F.yaw) * k), dist = p.distanceTo(camera.position); p.project(camera); const d = Math.hypot((p.x + 1) / 2 * r.width - (ev.clientX - r.left), (1 - p.y) / 2 * r.height - (ev.clientY - r.top)); if (d < bd) { bd = d; best = [F, dist]; } }
  if (!best) return; const h = ray.intersectObjects([...items.values()].filter(e => e.kind !== 'plant').map(e => e.root), true)[0]; if (h && h.distance < best[1] - 3) return; startWatch(best[0].f.id);
});

// ---------- ループ ----------
const clock = new T.Clock(); let acc = 0, hold = false;
function step(dt) { uTime.value += dt; for (const F of fish) updateFish(F, dt); for (const e of items.values()) if (e.leaf) { e.leaf.rotation.z = 0.012 * Math.sin(uTime.value * 0.9 + e.r); e.leaf.position.y += Math.cos(uTime.value * 0.8 + e.r) * 0.0012; } }
function draw() { follow(); controls.update(); const au = STD ? waterPasses() : true; renderer.render(scene, camera); if (STD) renderer.shadowMap.autoUpdate = au; }
function loop() { requestAnimationFrame(loop); if (document.hidden || hold) { clock.getDelta(); return; } acc += Math.min(clock.getDelta(), 0.1); if (acc < 0.95 / quality.fps) return; const dt = Math.min(acc, 0.1); acc = 0; step(dt); draw(); }
window.__aquarium = { fish, items, setView, startWatch, setState, state, obstacles, renderer, quality, ground, hold(v) { hold = v; }, step, draw, cam(p, t) { controls.minDistance = 1; camera.position.set(...p); controls.target.set(...t); controls.update(); } };

(async () => {
  try {
    say('水槽を準備しています…'); const [g, b] = await Promise.all([tex('stone-gray', [1, 1]), tex('stone-brown', [1, 1])]); stoneTex = { gray: g, brown: b }; await buildTank();
    const count = {}, make = { stone: makeStone, wood: makeWood, reed: makeReed, hornwort: makeHornwort, trapa: makeTrapa };
    for (const o of L.objects) { if (o.kind === 'mussel') makeMussel(o); if (!make[o.kind]) continue; const e = await make[o.kind](o); e.kind = KIND[o.kind]; e.o = o; e.root.userData.id = o.id; const n = L.objects.filter(q => q.kind === o.kind).length; count[o.kind] = (count[o.kind] || 0) + 1; e.label = { stone: '石', wood: '流木', reed: 'ヨシ', hornwort: 'マツモ', trapa: 'ヒシ' }[o.kind] + (n > 1 ? count[o.kind] : ''); scene.add(e.root); items.set(o.id, e); $('obj-select').append(new Option(e.label, o.id)); }
    applyState(); await makeLeaves(L.objects.find(o => o.kind === 'leaves')); if (loadSaved()) { applyState(); flash('前回の配置を読み込みました'); }
    buildWater(); resize(); setView('front'); say('ヨドゼゼラを呼んでいます…');
    const gl = new T.GLTFLoader(), models = {}; for (const s of ['雄', '雌']) { models[s] = await gl.parseAsync(b64(await A.model(s, quality.name)), ''); await new Promise(r => setTimeout(r)); }
    const n = {}; for (const f of L.fish) { addFish(f, models[f.sex]); n[f.sex] = (n[f.sex] || 0) + 1; $('watch').append(new Option(f.sex + n[f.sex], f.id)); }
    step(0.016); draw(); status.hidden = true; window.__aquarium.ready = true; loop();
  } catch (e) { console.error(e); say('読み込みに失敗しました。通信を確かめて再読み込みしてください。（' + (e.message || e) + '）', true); }
})();
setMode('view');
})();
