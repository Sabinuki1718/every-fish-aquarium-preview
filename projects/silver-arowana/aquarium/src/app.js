/* シルバーアロワナの水槽 — three.js r170 (window.THREE) + AquariumLib (aquarium-state / mobile-quality / fish-watch).
   Assets come from window.AQUARIUM_ASSETS: relative URLs (published page) or data: URIs (offline file).
   Units: metres. Tank centre on the floor at the origin, front glass +z, left -x. Layout v1 (approved 2026-12-10). */
(() => {
  'use strict';
  const A = window.AQUARIUM_ASSETS, LIB = window.AquariumLib;
  const $ = id => document.getElementById(id);
  const status = $('status');
  const say = (text, retry) => {
    status.hidden = false; status.querySelector('p').textContent = text;
    status.querySelector('button').hidden = !retry;
  };
  status.querySelector('button').addEventListener('click', () => location.reload());

  // ---------- quality ----------
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* storage unavailable: keep running */ } },
  };
  const QUALITY_KEY = 'silver-arowana:quality';
  const urlQ = new URLSearchParams(location.search).get('quality');
  const requested = urlQ || store.get(QUALITY_KEY) || 'auto';
  const quality = LIB.chooseAquariumQuality({
    userAgent: navigator.userAgent, userAgentMobile: navigator.userAgentData?.mobile,
    maxTouchPoints: navigator.maxTouchPoints, coarsePointer: matchMedia('(pointer:coarse)').matches,
    requestedQuality: requested,
  });
  $('quality').value = ['auto', 'standard', 'light'].includes(requested) ? requested : 'auto';
  $('quality').addEventListener('change', e => { store.set(QUALITY_KEY, e.target.value); location.reload(); });
  $('quality-now').textContent = quality.name === 'light' ? '軽量で表示中' : '標準で表示中';
  const STD = quality.name === 'standard';

  // ---------- renderer ----------
  const canvas = $('view'), stage = $('stage');
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: quality.antialias, powerPreference: 'high-performance' });
  } catch (e) {
    say('この端末・ブラウザでは3D表示（WebGL）を開始できませんでした。別のブラウザで開くか、ほかのアプリを閉じてから再読み込みしてください。', true);
    return;
  }
  canvas.addEventListener('webglcontextlost', e => {
    e.preventDefault(); say('画面の描画が中断されました（メモリー不足など）。再読み込みしてください。軽量表示にすると安定することがあります。', true);
  });
  const CLEAR = 0x0f1317, WATER_CLEAR = 0x1c3036;
  renderer.setClearColor(CLEAR, 1);
  if (STD) { renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; }
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(34, 1, 0.02, 20);
  scene.add(new THREE.HemisphereLight(0xf4f7ff, 0x3a2626, 1.9));
  const sun = new THREE.DirectionalLight(0xfff8ee, 1.6); sun.position.set(0.25, 1.6, 0.5); scene.add(sun);
  if (STD) {
    sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024);
    Object.assign(sun.shadow.camera, { left: -0.85, right: 0.85, top: 0.45, bottom: -0.45, near: 0.5, far: 2.5 });
    sun.shadow.bias = -0.0008; sun.shadow.radius = 4;
  }

  // ---------- tank ----------
  const L = A.layout, cm = 0.01;
  const W = L.tank.w * cm, D = L.tank.d * cm, H = L.tank.h * cm, WL = L.tank.water * cm;
  // garnet sand ~4 cm deep at the front, rising toward the back, with gentle undulation
  const ground = (x, z) => 0.04 + 0.024 * (0.5 - z / D) + 0.004 * Math.sin(x * 4.3 + 1.3) * Math.cos(z * 6.1) + 0.002 * Math.sin(x * 11 + z * 7);

  const uniformsCommon = { uTime: { value: 0 }, uCaustic: { value: STD ? 2.2 : 1.4 } };
  const loader = new THREE.TextureLoader();
  const tex = (url, { repeat, srgb = true } = {}) => new Promise((ok, fail) => loader.load(url, t => {
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = t.wrapT = THREE.RepeatWrapping; if (repeat) t.repeat.set(...repeat);
    t.anisotropy = STD ? 8 : 2; ok(t);
  }, undefined, () => fail(new Error('画像を読み込めませんでした: ' + url))));

  // ---------- underwater look: custom shader chunks shared by everything in or behind the tank ----------
  // underwater(): along the view ray's path through the water box (from where it enters, at the glass or the surface,
  // to the point) red is absorbed fastest and lit-water haze builds up, brighter toward the surface; light reaching a
  // point inside has come down through (surface - y) of water. Linear colour, per metre. The back screen behind the
  // tank gets the whole path. Caustics: a network of bright lines from the moving surface, projected down along the
  // sun and added to the direct (sun) light only, so they stay out of shadows: two layers of moving cells (standard)
  // or crossed waves (light).
  const SUN_DIR = new THREE.Vector3(0.25, 1.6, 0.5).normalize();
  const waterU = {
    uBox: { value: new THREE.Vector3(W / 2, WL, D / 2) }, uSunDir: { value: SUN_DIR },
    uAbsorb: { value: new THREE.Vector3(0.30, 0.09, 0.08) }, uHaze: { value: new THREE.Color(0x36595a) }, uHazeK: { value: 0.18 },
  };
  const WATER = `
    uniform vec3 uBox; uniform vec3 uSunDir; uniform vec3 uAbsorb; uniform vec3 uHaze; uniform float uHazeK;
    uniform float uTime; uniform float uCaustic;
    float inWater(vec3 P){ return step(P.y, uBox.y) * step(abs(P.x), uBox.x + 0.003) * step(abs(P.z), uBox.z + 0.003); }
    vec3 underwater(vec3 col, vec3 P){
      vec3 ro = cameraPosition, rd = P - ro; float len = max(length(rd), 1e-4); rd /= len;
      vec3 inv = (step(0., rd) * 2. - 1.) / max(abs(rd), vec3(1e-5));
      vec3 t0 = (vec3(-uBox.x, 0., -uBox.z) - ro) * inv, t1 = (uBox - ro) * inv, tn3 = min(t0, t1), tf3 = max(t0, t1);
      float tn = max(max(tn3.x, tn3.y), max(tn3.z, 0.)), tf = min(min(tf3.x, tf3.y), min(tf3.z, len));
      float d = max(tf - tn, 0.);
      col *= mix(vec3(1.), exp(-uAbsorb * 0.5 * max(uBox.y - P.y, 0.)), inWater(P));
      vec3 T = exp(-(uAbsorb + uHazeK) * d);
      float ym = clamp((ro.y + rd.y * 0.5 * (tn + tf)) / uBox.y, 0., 1.);
      return col * T + uHaze * (0.5 + 0.7 * ym) * (1. - T);
    }
#ifdef CAUSTIC_CELLS
    vec2 cHash(vec2 p){ p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3))); return fract(sin(p) * 43758.5453); }
    float cEdge(vec2 p, float t){                     // distance to the nearest border between slowly moving cells
      vec2 g = floor(p), f = fract(p); float d1 = 8., d2 = 8.;
      for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
        vec2 o = vec2(float(i), float(j)), h = cHash(g + o);
        vec2 r = o + 0.5 + 0.38 * sin(t * (0.5 + 0.6 * h.yx) + 6.2831 * h) - f;
        float dd = dot(r, r);
        if (dd < d1) { d2 = d1; d1 = dd; } else if (dd < d2) d2 = dd;
      }
      return sqrt(d2) - sqrt(d1);
    }
    float causticAt(vec2 p, float t){
      vec2 q = p * 15. + 0.5 * vec2(sin(p.y * 9. + t * 0.6), sin(p.x * 8. - t * 0.5));
      q += 0.22 * vec2(sin(q.y * 1.9 + t * 0.8), sin(q.x * 1.7 - t * 0.7));        // bend the cell borders
      float a = cEdge(q, t * 0.9), b = cEdge(q * 1.43 + 3.7, t * 1.15);
      float c = pow(1. - smoothstep(0., 0.22, a), 3.) * 0.75 + pow(1. - smoothstep(0., 0.18, b), 3.) * 0.5;
      float blur = clamp(length(fwidth(q)) * 1.2 - 0.3, 0., 1.);     // far away the cells average out
      return mix(c, 0.22, blur) * 1.6;
    }
#else
    float causticAt(vec2 p, float t){
      float c = sin(p.x*15. + t*0.8 + sin(p.y*12. - t*0.6)*1.6) + sin(p.y*17. - t*0.7 + sin(p.x*13. + t*0.5)*1.4);
      c = 1. - abs(c*0.5);
      return pow(clamp(c,0.,1.), 6.);
    }
#endif
    float causticUnder(vec3 P){
      float dep = max(uBox.y - P.y, 0.);
      vec2 cp = P.xz - uSunDir.xz / uSunDir.y * dep;
      return uCaustic * causticAt(cp, uTime) * (1. - 0.45 * clamp(dep / uBox.y, 0., 1.)) * inWater(P);
    }
`;
  // hook the chunk into a built-in material's shader (inside onBeforeCompile); caustics: how much they brighten its
  // sun light (0: none)
  const addWater = (sh, caustics) => {
    Object.assign(sh.uniforms, uniformsCommon, waterU);
    sh.vertexShader = 'varying vec3 vWaterP;\n' + sh.vertexShader.replace('#include <project_vertex>',
      '#include <project_vertex>\nvWaterP = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = (STD ? '#define CAUSTIC_CELLS\n' : '') + 'varying vec3 vWaterP;\n' + WATER + sh.fragmentShader
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' + (caustics ? `reflectedLight.directDiffuse *= 1. + ${caustics.toFixed(2)} * causticUnder(vWaterP);` : ''))
      .replace('#include <tonemapping_fragment>', 'gl_FragColor.rgb = underwater(gl_FragColor.rgb, vWaterP);\n#include <tonemapping_fragment>');
  };

  // closed sand bed: top follows ground(), sides and bottom closed; UVs from world position (1 tile = 20 cm)
  function sandGeometry() {
    const g = new THREE.BoxGeometry(W - 0.004, 1, D - 0.004, 150, 1, 60);
    g.translate(0, 0.5, 0);
    const p = g.attributes.position, n = g.attributes.normal, uv = g.attributes.uv, TILE = 0.2;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), z = p.getZ(i);
      if (p.getY(i) > 0.5) p.setY(i, ground(x, z)); else p.setY(i, 0.002);
      const y = p.getY(i), nx = Math.abs(n.getX(i)), ny = Math.abs(n.getY(i));
      if (ny > 0.5) uv.setXY(i, x / TILE, z / TILE); else if (nx > 0.5) uv.setXY(i, z / TILE, y / TILE); else uv.setXY(i, x / TILE, y / TILE);
    }
    g.computeVertexNormals();
    return g;
  }

  function backScreenTexture() {          // plain charcoal, a little lighter toward the top (approved: simple dark backscreen)
    const c = document.createElement('canvas'); c.width = 16; c.height = 256;
    const x = c.getContext('2d'), gr = x.createLinearGradient(0, 0, 0, 256);
    gr.addColorStop(0, '#2a3238'); gr.addColorStop(0.55, '#1b2126'); gr.addColorStop(1, '#14181c');
    x.fillStyle = gr; x.fillRect(0, 0, 16, 256);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  }

  let sandMat;
  async function buildTank() {
    const sandT = await tex(A.textures.sand);
    sandMat = new THREE.MeshStandardMaterial({ map: sandT, color: 0x9c9c9c, bumpMap: sandT, bumpScale: 1.2, roughness: 0.92 });
    sandMat.onBeforeCompile = sh => {
      addWater(sh, 1);
      // garnet grains: here and there a facet catches the sun and glints (only in sunlight; fades where a grain is
      // smaller than a pixel, so the far sand does not shimmer)
      sh.fragmentShader = sh.fragmentShader.replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
        { vec2 gc = floor(vWaterP.xz / 0.0018);
          vec3 hh = fract(sin(vec3(dot(gc, vec2(127.1, 311.7)), dot(gc, vec2(269.5, 183.3)), dot(gc, vec2(419.2, 371.9)))) * 43758.5453);
          vec3 gn = normalize(vec3(hh.x - 0.5, 1.1, hh.y - 0.5)), Vw = normalize(cameraPosition - vWaterP);
          float g = pow(max(dot(gn, normalize(Vw + uSunDir)), 0.), 400.) * step(0.9, hh.z);
          float fade = 1. - smoothstep(0.5, 1.3, length(fwidth(vWaterP.xz)) / 0.0018);
          float lit = clamp(3. * dot(reflectedLight.directDiffuse, vec3(0.333)) / max(dot(diffuseColor.rgb, vec3(0.333)), 1e-3), 0., 1.);
          reflectedLight.directSpecular += vec3(1., 0.42, 0.38) * g * fade * lit * 2.2; }`);
    };
    sandMat.customProgramCacheKey = () => 'sand-water';
    const sand = new THREE.Mesh(sandGeometry(), sandMat); sand.receiveShadow = true; scene.add(sand);
    // back screen: one-sided, facing the front, just behind the back glass (seen through from behind the tank)
    const bsMat = new THREE.MeshBasicMaterial({ map: backScreenTexture(), side: THREE.FrontSide });
    bsMat.onBeforeCompile = sh => addWater(sh, 0); bsMat.customProgramCacheKey = () => 'backscreen-water';
    const bs = new THREE.Mesh(new THREE.PlaneGeometry(W, H), bsMat);
    bs.position.set(0, H / 2, -D / 2 - 0.006); scene.add(bs);
    // glass panes: a Fresnel reflection of a dim room (stronger at grazing angles, as on the side panes seen from the
    // front) and the green cut edge of thick float glass along each pane's border; premultiplied so the reflection
    // adds light while the pane itself dims what is behind it only a little
    const glassMat = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, side: THREE.DoubleSide,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
      uniforms: { uBox: waterU.uBox, uH: { value: H }, uHaze: waterU.uHaze, uGround: { value: ground(0, 0) } },
      vertexShader: `varying vec3 vP; varying vec3 vN;
        void main(){ vec4 w = modelMatrix * vec4(position, 1.); vP = w.xyz; vN = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: `uniform vec3 uBox; uniform float uH; uniform vec3 uHaze; uniform float uGround; varying vec3 vP; varying vec3 vN;
        void main(){
          vec3 V = normalize(cameraPosition - vP), N = normalize(vN); N *= dot(N, V) < 0. ? -1. : 1.;
          float c = clamp(dot(N, V), 0., 1.); float F = 0.04 + 0.96 * pow(1. - c, 5.);
          vec3 R = reflect(-V, N);
          vec3 room = mix(vec3(0.012, 0.014, 0.016), vec3(0.11, 0.12, 0.125), smoothstep(-0.15, 0.75, R.y));
          room += vec3(0.55, 0.57, 0.6) * pow(max(dot(R, normalize(vec3(-0.45, 0.5, 0.74))), 0.), 30.);
          bool fb = abs(abs(vP.z) - uBox.z) < abs(abs(vP.x) - uBox.x);
          float e = min(fb ? uBox.x - abs(vP.x) : uBox.z - abs(vP.z), min(vP.y, uH - vP.y));
          // a pane seen from the water side (the far panes, or any pane when watching from inside): glass meets water,
          // not air - a much weaker reflection, and its cut edge is not lit up
          vec3 nOut = fb ? vec3(0., 0., sign(vP.z)) : vec3(sign(vP.x), 0., 0.);
          float fromAir = step(0., dot(nOut, cameraPosition - vP));
          F *= mix(0.12, 1., fromAir);
          float edge = (1. - smoothstep(0.003, 0.008, e)) * fromAir;
          vec3 col = room * F + vec3(0.045, 0.09, 0.07) * edge;
          float a = F * 0.85 + edge * 0.2 + 0.02;
          // below the water line, seen through the water at a steep angle (past about 49 degrees from the pane's
          // normal) the pane reflects totally, like a mirror of the tank: shown as the lit water above and the dark
          // sand at the bottom, so the end panes do not look like holes into the room
          float tir = (1. - fromAir) * step(vP.y, uBox.y) * (1. - smoothstep(0.58, 0.7, abs(dot(nOut, V))));
          vec3 inside = mix(vec3(0.03, 0.016, 0.016), uHaze * (0.18 + 0.34 * vP.y / uBox.y), smoothstep(uGround - 0.01, uGround + 0.03, vP.y));
          col = mix(col, inside, tir); a = mix(a, 0.7, tir);
          gl_FragColor = vec4(col, clamp(a, 0., 1.));
          #include <colorspace_fragment>
        }`,
    });
    for (const [w, h, x, y, z, ry] of [[W, H, 0, H / 2, D / 2, 0], [D, H, -W / 2, H / 2, 0, Math.PI / 2], [D, H, W / 2, H / 2, 0, Math.PI / 2], [W, H, 0, H / 2, -D / 2, 0]]) {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), glassMat); m.position.set(x, y, z); m.rotation.y = ry; m.renderOrder = 4; scene.add(m);
    }
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(W, H, D)), new THREE.LineBasicMaterial({ color: 0x7c8a90 }));
    edges.position.y = H / 2; scene.add(edges);
    const trimMat = new THREE.MeshStandardMaterial({ color: 0x15181b, roughness: 0.6 });
    const base = new THREE.Mesh(new THREE.BoxGeometry(W + 0.02, 0.02, D + 0.02), trimMat); base.position.y = -0.01; scene.add(base);
    const stand = new THREE.Mesh(new THREE.BoxGeometry(W + 0.04, 0.7, D + 0.04), new THREE.MeshStandardMaterial({ color: 0x1d2226, roughness: 0.8 }));
    stand.position.y = -0.37; scene.add(stand);
  }

  // ---------- driftwood (editable) ----------
  const editables = new Map();      // id -> {root, kind, radius, label, meshes}
  let woodMats;                     // colorId -> material
  // The user's driftwood models (Drive driftwood-l.glb / -r.glb, decoded to {p, n, i}; Y up, about 1 unit, no UVs).
  // Scaled to the layout height with the root on the sand; the bark texture is projected from three directions
  // in the wood's own coordinates (one tile = 16 cm, grain vertical on the sides), so it stays put when moved.
  // Java fern (Microsorum) portions cut from the user's model (tools/make_ferns.py) and tied onto the wood: the rhizome
  // sits on the wood surface a little into the bark, the clump leans with the surface but mostly grows upward, and the
  // fan of leaves opens away from the wood. Leaves sway slowly, more toward their tips.
  let fernData, fernMat;
  const fernGeos = [];
  function makeFern(e) {
    const pc = fernData.pieces[e.piece];
    const g = fernGeos[e.piece] ??= (() => {
      const b = new THREE.BufferGeometry();
      b.setAttribute('position', new THREE.Float32BufferAttribute(pc.p, 3)); b.setAttribute('normal', new THREE.Float32BufferAttribute(pc.n, 3));
      b.setAttribute('uv', new THREE.Float32BufferAttribute(pc.uv, 2)); b.setIndex(pc.i); b.computeBoundingSphere(); return b;
    })();
    const mesh = new THREE.Mesh(g, fernMat); mesh.castShadow = STD; mesh.userData.fern = true;
    const n = new THREE.Vector3(...e.normal), up = new THREE.Vector3(0, 1, 0).lerp(n, 0.35).normalize();
    const holder = new THREE.Group();
    holder.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), up);
    const spin = new THREE.Group();
    // turn the piece so its leaves fan out along the surface normal's horizontal direction (or the stored yaw if flat)
    const h = Math.hypot(n.x, n.z), outA = Math.atan2(pc.out[1], pc.out[0]);
    spin.rotation.y = h > 0.3 ? outA - Math.atan2(n.z, n.x) : THREE.MathUtils.degToRad(e.yaw_deg);
    spin.add(mesh); holder.add(spin);
    holder.position.set(...e.at).addScaledVector(n, -0.006);
    holder.scale.setScalar(e.height_cm * cm / pc.h);
    return holder;
  }

  async function makeWood(o) {
    const res = await fetch(A.models[o.model].geometry);
    if (!res.ok) throw new Error('流木のモデルを読み込めませんでした: ' + A.models[o.model].geometry);
    const d = await res.json();
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(d.p, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(d.n, 3));
    g.setIndex(d.i); g.computeBoundingBox();
    const bb = g.boundingBox, s = o.height_cm * cm / (bb.max.y - bb.min.y);
    g.translate(-(bb.min.x + bb.max.x) / 2, -bb.min.y, -(bb.min.z + bb.max.z) / 2); g.scale(s, s, s);
    g.computeBoundingSphere();
    const m = new THREE.Mesh(g, woodMats.dark); m.castShadow = STD; m.receiveShadow = STD;
    const root = new THREE.Group(); root.add(m); root.userData.id = o.id; scene.add(root);
    // footprint samples (x, z, extra margin) for keeping the whole piece inside the glass at any rotation;
    // the ferns' leaves count too, with 1.2 cm more room for their sway
    const p = g.attributes.position, foot = [];
    for (let k = 0; k < p.count; k += 7) foot.push([p.getX(k), p.getZ(k), 0]);
    const v = new THREE.Vector3();
    for (const e of o.epiphytes || []) {
      const f = makeFern(e); root.add(f); f.updateMatrixWorld(true);
      const mesh = f.children[0].children[0], fp = mesh.geometry.attributes.position, mw = new THREE.Matrix4().copy(f.matrix).multiply(f.children[0].matrix);
      for (let k = 0; k < fp.count; k += 11) { v.fromBufferAttribute(fp, k).applyMatrix4(mw); foot.push([v.x, v.z, 0.012]); }
    }
    let r = 0; for (const [x, z] of foot) r = Math.max(r, Math.hypot(x, z));
    editables.set(o.id, { root, meshes: [m], kind: 'wood', radius: r, foot, label: o.label });
  }

  // ---------- layout state (approved layout v1 -> aquarium-state) ----------
  const woods = L.objects.filter(o => o.kind === 'driftwood').map(o => ({ ...o, model: o.id, label: o.pos[0] < 0 ? '左の流木' : '右の流木' }));
  const approved = woods.map(o => ({ id: o.id, kind: 'wood', position: [o.pos[0] * cm, 0, o.pos[2] * cm], rotation: [0, (o.rot_y_deg || 0) * Math.PI / 180, 0] }));
  const COLOR_IDS = { 'dark-brown': 'dark', 'grey-weathered': 'weathered' };   // layout.json names -> material ids
  const DEFAULT_COLORS = Object.fromEntries(woods.map(o => [o.id, COLOR_IDS[o.color] || o.color || 'dark']));
  const REVISION = 'layout-v' + L.version;
  const SAVE_KEY = 'silver-arowana:aquarium:' + REVISION;
  const state = LIB.createAquariumState(approved, { palette: ['dark', 'weathered'], revision: REVISION });
  let woodColors = { ...DEFAULT_COLORS };
  function clampPos(id, x, z, ry) {          // shift so every footprint sample stays 5 mm inside the glass
    const e = editables.get(id), c = Math.cos(ry), sn = Math.sin(ry), m = 0.005;
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
    for (const [px, pz, q] of e.foot) { const wx = px * c + pz * sn, wz = -px * sn + pz * c; x0 = Math.min(x0, wx - q); x1 = Math.max(x1, wx + q); z0 = Math.min(z0, wz - q); z1 = Math.max(z1, wz + q); }
    const cx = Math.min(W / 2 - m - x1, Math.max(-W / 2 + m - x0, x)), cz = Math.min(D / 2 - m - z1, Math.max(-D / 2 + m - z0, z));
    return [cx, cz];
  }
  function applyState() {
    for (const o of state.snapshot().objects) {
      const e = editables.get(o.id); if (!e) continue;
      const [x, z] = clampPos(o.id, o.position[0], o.position[2], o.rotation[1]);
      e.root.position.set(x, ground(x, z) - 0.02, z); e.root.rotation.y = o.rotation[1];
      for (const m of e.meshes) m.material = woodMats[woodColors[o.id]] || woodMats.dark;
    }
    updatePanel();
  }
  const save = () => store.set(SAVE_KEY, JSON.stringify({ layout: state.snapshot(), colors: woodColors }));
  function loadSaved() {
    const raw = store.get(SAVE_KEY); if (!raw) return false;
    try {
      const s = JSON.parse(raw);
      if (!state.load(s.layout)) return false;
      for (const id of Object.keys(DEFAULT_COLORS)) if (s.colors && woodMats[s.colors[id]]) woodColors[id] = s.colors[id];
      return true;
    } catch { return false; }
  }

  // ---------- fish ----------
  // Geometry: head -X, back +Y, body length 1 (x -0.5 snout .. 0.5 tail). aW: 0 at the fin root .. 1 at its edge;
  // aPart: 0 body, 1 dorsal, 2 anal, 3 caudal, 4 pectoral, 5 pelvic, 6 barbel, 7 mouth cavity.
  // aJaw: 0 head, 1 lower jaw (cut free along the gape by tools/mouth_cut.py), 0.5 the cavity's inner line.
  // aFin (dorsal/anal/caudal): x = 0 at the fin base .. 1 at its margin, y = distance from the base (tools/make_fish.py).
  // aEye: +w on the left (+z) eyeball cap, -w on the right, 0 elsewhere (w 1 over pupil and iris, 0 at the cap's edge).
  // All motion is per-fish uniforms.
  const fishes = [];
  const FISH_VERT = `
    attribute float aW; attribute float aPart; attribute float aJaw; attribute vec2 aFin; attribute float aEye; varying float vFinA; varying float vSlit; varying float vDisp; varying float vPart; varying float vW;
    uniform float uPhase; uniform float uAmp; uniform float uTurn; uniform float uFlap; uniform float uFlapLag; uniform float uPelv; uniform float uMouth; uniform float uGill; uniform float uFinT; uniform float uFinPh; uniform float uFinA; uniform float uPecBack;
    uniform vec3 uEyeCL; uniform vec3 uEyeCR; uniform vec2 uGazeL; uniform vec2 uGazeR;
    uniform vec3 uPecL; uniform vec3 uPecR; uniform vec3 uPelL; uniform vec3 uPelR;
    vec3 hingeX(vec3 p, vec3 r, float ang){       // rotate about a line along x through r (fin root)
      vec2 q = p.yz - r.yz; float c = cos(ang), s = sin(ang);
      return vec3(p.x, r.y + c*q.x - s*q.y, r.z + s*q.x + c*q.y);
    }
`;
  const FISH_BEGIN = `#include <begin_vertex>
    float side = transformed.z >= 0. ? 1. : -1.;
    // eyes: the eyeball cap turns about the centre of the sphere its surface fits (so it neither sinks nor bulges) by the
    // gaze (x: forward > 0, y: up > 0, radians, in head coordinates), less toward the cap's edge
    if (aEye != 0.) {
      float sd = sign(aEye); vec2 g = (sd > 0. ? uGazeL : uGazeR) * abs(aEye);
      vec3 c = sd > 0. ? uEyeCL : uEyeCR;
      float a = -sd * g.x, b = -sd * g.y;
      mat3 R = mat3(1., 0., 0., 0., cos(b), sin(b), 0., -sin(b), cos(b)) * mat3(cos(a), 0., -sin(a), 0., 1., 0., sin(a), 0., cos(a));
      transformed = c + R * (transformed - c);
      vNormal = normalize(normalMatrix * (R * objectNormal));
    }
    vFinA = 1.;
    if (aPart > 3.5 && aPart < 4.5) {          // pectoral: rows down/back from its root line, tips lagging
      vec3 r = side > 0. ? uPecL : uPecR;
      float ang = side * (uFlap * aW + uFlapLag * aW * aW);
      transformed = hingeX(transformed, r, ang);
      // and swings back toward the flank (uPecBack > 0: laid back in a glide) or forward (< 0: braking, sculling)
      vec2 q = transformed.xz - r.xz; float b = uPecBack * aW, cb = cos(b), sb = sin(b);
      transformed.xz = r.xz + vec2(cb * q.x + sb * side * q.y, -sb * side * q.x + cb * q.y);
    } else if (aPart > 4.5 && aPart < 5.5) {   // pelvic: small spread and fold
      vec3 r = side > 0. ? uPelL : uPelR;
      transformed = hingeX(transformed, r, -side * uPelv * aW);
    } else if (aPart > 5.5 && aPart < 6.5) {   // barbels: drift
      transformed.z += aW * 0.006 * sin(uFinT * 1.1 + side);
      transformed.y += aW * 0.004 * sin(uFinT * 0.8 + 1.);
    }
    // breathing. Mouth: the mesh is cut along the gape (measured on this model, tools/mouth_cut.py), so the lower jaw
    // and the barbels on its tip swing down about the jaw joint (-0.368, -0.040) without stretching any skin; the
    // cavity behind the lips opens with it (its inner line turns half as far). Gill cover: inside the opercle edge
    // (an ellipse round (-0.33, 0.012)) it flares outward at its rear edge; vSlit is 0 or 1 at the vertices, so the
    // triangles straddling the edge get in-between values and are drawn dark where they have been pulled open.
    float body0 = step(aPart, 0.5);
    vPart = aPart; vW = aW; vDisp = 0.;
    if (aJaw > 0.) {
      vec2 q = transformed.xy - vec2(-0.368, -0.040); float a = 0.30 * uMouth * aJaw, ca = cos(a), sa = sin(a);
      transformed.xy = vec2(-0.368, -0.040) + vec2(ca * q.x - sa * q.y, sa * q.x + ca * q.y);
    }
    vec2 eo = (transformed.xy - vec2(-0.33, 0.012)) / vec2(0.080, 0.076);
    float gillW = body0 * step(dot(eo, eo), 1.) * step(-0.36, transformed.x) * step(0.02, abs(transformed.z));
    vSlit = gillW;
    float flare = gillW * uGill * 0.016 * smoothstep(-0.36, -0.255, transformed.x) * smoothstep(0.02, 0.05, abs(transformed.z));
    transformed.z += side * flare; vDisp += flare;
    // body wave: mostly behind the middle (arowanas cruise with the rear body and the long dorsal/anal fins)
    float s = clamp(transformed.x + 0.5, 0., 1.);
    // turning: the wave reaches further forward and the whole body curls into a C toward the inside of the turn
    float aT = abs(uTurn);
    float bend = uAmp * pow(smoothstep(0.2 - 0.17 * min(aT, 1.), 1., s), 1.4);
    transformed.z += bend * sin(uPhase - s * 5.2) + uTurn * 0.24 * (s - 0.42) * (s - 0.42);
    // dorsal, anal and caudal: in the arowana the long dorsal and anal fins sit far back and run almost into the small
    // rounded caudal, so the three work as one soft fan behind the body. A ripple runs along the dorsal and anal fins
    // from front to back (about one wave over their length) and on into the caudal (the wave coordinate is x for all
    // three, so the fan stays one surface); it grows toward the rear and out along the soft rays (bending them, not
    // tilting them), the margins trail the body wave, and the free edges flutter a little. Turns make it stronger.
    if (aPart > 0.5 && aPart < 3.5) {
      float h = aFin.x, x = transformed.x;
      float rear = mix(0.3, 1., smoothstep(0.02, 0.36, x));
      float ray = pow(h, 1.6);
      float big = uFinA * (1. + 0.45 * min(aT, 1.));
      float caud = step(2.5, aPart);
      float amp = mix(0.012 * rear, 0.015, caud) * big;
      float wave = amp * ray * sin(uFinPh - 17. * x);
      float lag = (0.9 + 0.3 * caud) * h, bendT = bend * min(1., 0.024 / uAmp);   // trailing capped in hard turns
      float trail = bendT * ray * (sin(uPhase - s * 5.2 - lag) - sin(uPhase - s * 5.2));
      float edge = 0.0022 * uFinA * smoothstep(0.55, 1., h) * sin(uFinT * 7.3 - x * 46. + aPart * 2.1);
      transformed.z += wave + trail + edge;
    }
    if (aPart > 0.5 && aPart < 5.5) vFinA = mix(1., 0.5, smoothstep(0.15, 1., aW));`;
  const fishShadeU = { uEnvLo: { value: new THREE.Color(0x2a4144) }, uEnvHi: { value: new THREE.Color(0xe4f0ef) }, uSilver: { value: 0.55 } };
  function fishMaterial(map, u, fin) {
    const m = new THREE.MeshPhongMaterial({ map, specular: 0x8c949a, shininess: 38, side: THREE.DoubleSide, transparent: fin, depthWrite: !fin });
    m.onBeforeCompile = sh => {
      addWater(sh, 0.45);
      Object.assign(sh.uniforms, u, fishShadeU);
      sh.fragmentShader = 'uniform vec3 uEnvLo; uniform vec3 uEnvHi; uniform float uSilver;\n' + sh.fragmentShader.replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
        {
          // silver arowana skin: the guanine platelets in the large scales act as small mirrors. They pick up the bright
          // surface overhead and the darker water around (more toward the outline of the body); scale centres - the
          // bright parts of the texture - reflect most, and thin-film colours (pink, gold, blue-green) shift with the
          // angle. Highlights take the same colours.
          vec3 Vv = normalize(vViewPosition);
          float nv = clamp(dot(normal, Vv), 0., 1.);
          vec3 Rw = (vec4(reflect(-Vv, normal), 0.) * viewMatrix).xyz;
          float lum = dot(diffuseColor.rgb, vec3(0.3, 0.59, 0.11));
          vec3 film = 0.5 + 0.5 * cos(6.2832 * (vec3(0.0, 0.33, 0.67) + 1.3 * nv + 0.6 * lum));
          vec3 tint = mix(vec3(1.), film, 0.35);
          vec3 env = mix(uEnvLo, uEnvHi, smoothstep(-0.3, 0.9, Rw.y));
          float skin = vPart < 0.5 ? 1. : 0.3;
          reflectedLight.indirectSpecular += env * tint * (0.2 + 0.6 * pow(1. - nv, 3.)) * smoothstep(0.06, 0.45, lum) * uSilver * skin;
          reflectedLight.directSpecular *= tint;
          // thin fins and barbels: sunlight through the membrane when the sun is behind them (as seen from here)
          reflectedLight.directDiffuse += diffuseColor.rgb * directionalLights[0].color * max(-dot(normal, directionalLights[0].direction), 0.) * (1. - skin) * 0.7 * RECIPROCAL_PI;
        }`);
      sh.vertexShader = FISH_VERT + sh.vertexShader.replace('#include <begin_vertex>', FISH_BEGIN);
      sh.fragmentShader = 'varying float vFinA; varying float vSlit; varying float vDisp; varying float vPart; varying float vW;\n' + sh.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
        ${fin ? 'diffuseColor.a *= vFinA;' : `
        // dark only where a straddling triangle has really been pulled open (vDisp is about half the gap there)
        float open = 4. * vSlit * (1. - vSlit) * smoothstep(0.0015, 0.006, vDisp);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.16, 0.05, 0.05), clamp(open * 1.6, 0., 0.92));`}`)
        // mouth cavity: unlit, pale pink at the lips going dark toward the throat (shadowed inside the head)
        .replace('#include <opaque_fragment>', `#include <opaque_fragment>
        if (vPart > 6.5) gl_FragColor.rgb = mix(mix(vec3(0.30, 0.14, 0.14), vec3(0.09, 0.035, 0.035), smoothstep(0., 0.2, vW)), vec3(0.012, 0.005, 0.005), smoothstep(0.2, 0.65, vW));`);
    };
    m.customProgramCacheKey = () => fin ? 'arowana-fin-water' : 'arowana-body-water';
    return m;
  }
  async function loadFish(f, i) {
    const M = A.models[f.model];
    const res = await fetch(M.geometry);
    if (!res.ok) throw new Error('モデルを読み込めませんでした: ' + M.geometry);
    const data = await res.json();
    const map = await tex(M[quality.name === 'light' ? 'light' : 'standard']);
    map.flipY = false; map.wrapS = map.wrapT = THREE.ClampToEdgeWrapping;   // glTF UVs
    const pos = new THREE.Float32BufferAttribute(data.p, 3), nor = new THREE.Float32BufferAttribute(data.n, 3), uvA = new THREE.Float32BufferAttribute(data.uv, 2);
    const wA = new THREE.Float32BufferAttribute(data.w, 1), pA = new THREE.Float32BufferAttribute(data.part, 1), jA = new THREE.Float32BufferAttribute(data.jaw, 1);
    const fA = new THREE.Float32BufferAttribute(data.fin, 2), eA = new THREE.Float32BufferAttribute(data.eye, 1);
    // split triangles: fin sheets (translucent toward their edges) and the opaque body
    const bodyIdx = [], finIdx = [];
    for (let k = 0; k < data.i.length; k += 3) {
      const a = data.i[k], b = data.i[k + 1], c = data.i[k + 2];
      const isFin = [a, b, c].some(v => data.part[v] >= 1 && data.part[v] <= 5 && data.w[v] > 0.35);
      (isFin ? finIdx : bodyIdx).push(a, b, c);
    }
    const geo = idx => { const g = new THREE.BufferGeometry(); g.setAttribute('position', pos); g.setAttribute('normal', nor); g.setAttribute('uv', uvA); g.setAttribute('aW', wA); g.setAttribute('aPart', pA); g.setAttribute('aJaw', jA); g.setAttribute('aFin', fA); g.setAttribute('aEye', eA); g.setIndex(idx); g.computeBoundingSphere(); return g; };
    const v3 = a => new THREE.Vector3(...a);
    const h = data.hinge;
    const u = {
      uPhase: { value: i * 2.1 }, uAmp: { value: 0.02 }, uTurn: { value: 0 }, uFlap: { value: 0 }, uFlapLag: { value: 0 }, uPelv: { value: 0 }, uMouth: { value: 0 }, uGill: { value: 0 }, uFinT: { value: 0 }, uFinPh: { value: i * 2.1 }, uFinA: { value: 1 }, uPecBack: { value: 0 },
      uEyeCL: { value: v3(data.eyes.L.centre) }, uEyeCR: { value: v3(data.eyes.R.centre) }, uGazeL: { value: new THREE.Vector2() }, uGazeR: { value: new THREE.Vector2() },
      uPecL: { value: v3(h.pectoralL.root) }, uPecR: { value: v3(h.pectoralR.root) }, uPelL: { value: v3(h.pelvicL.root) }, uPelR: { value: v3(h.pelvicR.root) },
    };
    const model = new THREE.Group();
    const body = new THREE.Mesh(geo(bodyIdx), fishMaterial(map, u, false));
    const fins = new THREE.Mesh(geo(finIdx), fishMaterial(map, u, true)); fins.renderOrder = 2;
    for (const m of [body, fins]) { m.frustumCulled = false; m.castShadow = STD; model.add(m); }
    const root = new THREE.Group(); root.add(model);
    root.scale.setScalar(f.length_cm * cm); root.rotation.order = 'YZX'; root.userData.fishId = f.id; scene.add(root);
    let seed = 1013 + 7919 * i;                     // each fish its own, repeatable sequence of glances
    const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    let seedB = 4271 + 104729 * i;                  // and its own, repeatable sequence of behaviours
    const rb = () => { seedB = (seedB * 48271) % 2147483647; return seedB / 2147483647; };
    fishes.push({ id: f.id, root, u, geo: { p: data.p, part: data.part, jaw: data.jaw }, path: f.path, held: false, phase: i * 1.3, breath: 0, rnd, eyeT: 0.5, gaze: { L: [0, 0], R: [0, 0] }, gazeTo: { L: [0, 0], R: [0, 0] },
      rb, b: { act: 'cruise', base: 'cruise', t: 0, dur: 9, pend: null, want: null }, ang: PATH.ph + i * 2.2, lift: 0, liftV: 0, hov: 0, look: 0, pant: 0, prevTs: 99 });
  }
  // upper-layer cruising loop through the open centre, between the two pieces of wood. The fish (55 cm) is nearly as
  // long as the tank is deep (60 cm), so it can only turn round near the middle of the depth: the loop is small and
  // centred (found by a search over loop shapes against the fish's real outline, the glass and the wood/fern points:
  // about 1 cm from the front/back glass at the turns, about 5 cm from the wood, same speed and turn rate as before).
  // a is the angle round the loop: a = 0 mid-front heading right, pi/2 the right-hand turn, pi mid-back heading left.
  // lift (0-1) raises the loop to SURF_Y for the surface patrol (a bigger loop would not fit there either: the turns
  // are limited by the depth of the tank, not by the wood).
  const PATH = { c: [0.035, 0.41, -0.008], a: [0.14, 0.015, 0.087], k: 0.006, w: 0.298, ph: 0.4 };
  const SURF_Y = 0.452;          // body centre under the surface: the back and the dorsal fin about 1 cm below it
  const pathAt = (a, lift = 0) => {
    const wob = Math.sin(0.5 * a + 1.1);
    const x = PATH.c[0] + PATH.a[0] * Math.sin(a) + PATH.k * Math.sin(2 * a + 0.7);
    const y = PATH.c[1] + PATH.a[1] * wob * (1 - lift) + (SURF_Y - PATH.c[1]) * lift;
    const z = PATH.c[2] + PATH.a[2] * Math.cos(a);
    // derivatives: d by the loop angle, dl by the lift
    const d = [PATH.a[0] * Math.cos(a) + 2 * PATH.k * Math.cos(2 * a + 0.7), PATH.a[1] * 0.5 * Math.cos(0.5 * a + 1.1) * (1 - lift), -PATH.a[2] * Math.sin(a)];
    return { p: [x, y, z], d, dl: SURF_Y - PATH.c[1] - PATH.a[1] * wob };
  };

  // ---------- behaviour ----------
  // Silver arowanas live just under the surface of flooded forest and slow shore water and take insects at and above
  // the surface (research.md, FishBase). Here the fish does one thing at a time: cruising the loop in the upper water
  // or patrolling right under the surface (the two "bases"), and now and then hanging almost still on its pectoral
  // fins, a short dash with a glide, or - only under the surface - a strike at the surface as if at an insect (a
  // display: there is no food in the tank). Durations, odds, speeds and angles are display values chosen for watching,
  // not measured from wild fish. Each extra starts only where the loop has room for it (windows on the loop angle).
  const ACTS = { cruise: '上層を周回', surface: '水面直下の見回り', hover: 'ホバリング（胸鰭で静止）', burst: '急発進と滑空', strike: '水面の虫を狙う（演出）' };
  // top outline of the model (m above the body centre, m in front of / behind it), from its 2.75 cm slices
  const TOP_FRONT = [[0.073, 0.0275], [0.073, 0.055], [0.072, 0.0825], [0.070, 0.11], [0.067, 0.1375], [0.064, 0.165], [0.058, 0.1925], [0.049, 0.22], [0.040, 0.2475], [0.035, 0.275]];
  const TOP_BACK = [[0.083, 0.0275], [0.088, 0.055], [0.089, 0.0825], [0.088, 0.11], [0.084, 0.1375], [0.079, 0.165], [0.071, 0.1925], [0.061, 0.22], [0.052, 0.2475], [0.042, 0.275]];
  const TC = 1.15;               // strike: seconds from the start to the moment the jaw reaches the surface
  const inWin = (a, lo, hi) => { const m = ((a % Math.PI) + Math.PI) % Math.PI; return m >= lo && m <= hi; };   // both halves of the loop
  const sstep = (a, b, x) => { const q = Math.min(1, Math.max(0, (x - a) / (b - a))); return q * q * (3 - 2 * q); };
  const EXTRA = {
    hover: { ready: F => inWin(F.ang, Math.PI - 0.34, Math.PI - 0.12), dur: F => 5.5 + 4 * F.rb() },          // comes to rest mid-straight
    burst: { ready: F => inWin(F.ang, Math.PI / 2 + 0.4, Math.PI / 2 + 0.7), dur: () => 4.2 },                // just out of a turn
    strike: { ready: F => F.lift > 0.97 && inWin(F.ang, Math.PI - 0.5, Math.PI - 0.3), dur: () => 3.4 },       // reaches up mid-straight
  };
  function behave(F, dt) {
    const B = F.b; B.t += dt;
    if (!EXTRA[B.act]) {
      if (B.pend) { if (EXTRA[B.pend].ready(F)) { B.act = B.pend; B.pend = null; B.t = 0; B.dur = EXTRA[B.act].dur(F); } }
      else if (B.t > B.dur) plan(F);
    } else if (B.t > B.dur) { B.act = B.base; B.t = 0; B.dur = B.want ? (EXTRA[B.want] ? 3 + 2 * F.rb() : 1e9) : 8 + 8 * F.rb(); }
  }
  function plan(F) {             // a base has run its time: queue an extra, or change between the upper water and the surface
    const B = F.b, r = F.rb();
    if (B.want) { if (EXTRA[B.want]) B.pend = B.want; else B.dur = 1e9; return; }
    if (B.base === 'surface' ? r < 0.62 : r < 0.45) {
      const q = F.rb();
      B.pend = B.base === 'surface' ? (q < 0.55 ? 'strike' : q < 0.8 ? 'hover' : 'burst') : (q < 0.55 ? 'hover' : 'burst');
    } else {
      B.base = B.base === 'surface' ? (r < 0.88 ? 'cruise' : 'surface') : (r < 0.85 ? 'surface' : 'cruise');
      B.act = B.base; B.t = 0; B.dur = 12 + 10 * F.rb();
    }
  }
  function setWant(F, w) {       // the panel's choice: '' lets the fish choose; a base stays; an extra repeats
    const B = F.b; B.want = ACTS[w] ? w : null;
    if (!B.want) { if (!EXTRA[B.act]) B.dur = Math.min(B.dur, B.t + 4); return; }
    if (!EXTRA[w]) { B.base = w; B.pend = null; if (!EXTRA[B.act]) { B.act = w; B.t = 0; B.dur = 1e9; } return; }   // an extra under way finishes first
    if (w === 'strike') { B.base = 'surface'; if (!EXTRA[B.act]) B.act = 'surface'; }
    B.pend = w;
  }
  const actLabel = F => F.held ? '止めています（観察用）' : F.b.pend === 'strike' && F.lift < 0.97 ? '水面へ浮上中（虫を狙う前）' : ACTS[F.b.act];
  const ringU = { value: new THREE.Vector4(0, 0, -100, 0) };     // ripple ring on the surface: x, z, start time, strength
  const snout = new THREE.Vector3();
  function touchPoint(F) {       // where the head meets the surface: the highest head vertices as the shader draws them (jaw, curl)
    F.root.updateMatrixWorld();
    const G = F.geo, top = [];
    for (let i = 0; i < G.p.length / 3; i++) {
      if (G.p[3 * i] > -0.42 || G.part[i] > 5.5) continue;
      let x = G.p[3 * i], y = G.p[3 * i + 1];
      if (G.jaw[i] > 0) { const qx = x + 0.368, qy = y + 0.040, a = 0.30 * F.u.uMouth.value * G.jaw[i], c = Math.cos(a), sn = Math.sin(a); x = -0.368 + c * qx - sn * qy; y = -0.040 + sn * qx + c * qy; }
      snout.set(x, y, G.p[3 * i + 2] + F.u.uTurn.value * 0.24 * (Math.max(0, x + 0.5) - 0.42) ** 2);
      F.root.localToWorld(snout); top.push([snout.y, snout.x, snout.z, x]);
    }
    const mean = L => { const n = Math.min(12, L.length); let x = 0, z = 0; for (let k = 0; k < n; k++) { x += L[k][1] / n; z += L[k][2] / n; } return [x, z]; };
    const a = mean(top.slice().sort((a, b) => b[0] - a[0])), b = mean(top.sort((a, b) => a[3] - b[3]));   // highest, and front-most (jaw tip)
    return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
  }

  function updateFish(F, dt, T) {
    const B = F.b;
    if (!F.held) behave(F, dt);
    // under the surface it patrols the straights more slowly, but takes the turns at the usual speed (the turn curl
    // keeps its head and barbels clear of the front and back glass there)
    const base = B.base === 'surface' ? 0.8 + 0.2 * Math.sin(F.ang) ** 2 : 1;
    // hovering (and the stop button): slows to almost nothing on the pectoral fins
    F.hov += ((F.held || (B.act === 'hover' && B.t < B.dur - 1.6) ? 1 : 0) - F.hov) * Math.min(1, dt * (F.held ? 2.5 : 1.1));
    F.look += ((!F.held && B.act === 'hover' && B.t < B.dur - 1.6 ? 1 : 0) - F.look) * Math.min(1, dt * 1.1);
    const hw = F.hov;
    // burst: a few hard tail beats (0-0.8 s), then a glide with the fins laid back while the speed dies away
    const tb = B.act === 'burst' ? B.t : 99, ts = B.act === 'strike' ? B.t : 99;
    const push = tb < 99 ? sstep(0, 0.15, tb) * (1 - sstep(0.7, 0.9, tb)) : 0;
    const glide = tb < 99 ? sstep(0.75, 0.95, tb) * (1 - sstep(3.0, 4.2, tb)) : 0;
    // strike: slows and fixes its eyes up ahead (aim), beats hard and tilts the head up until the upper jaw reaches
    // the surface with the mouth wide open (lunge), snaps it shut and flares the gill covers, then settles back
    const aim = sstep(0, 0.5, ts) * (1 - sstep(TC + 0.3, TC + 1.0, ts));
    const lunge = sstep(0.6, TC, ts) - sstep(TC + 0.25, TC + 1.6, ts);
    const thrust = sstep(0.6, 0.75, ts) * (1 - sstep(TC - 0.1, TC + 0.1, ts));
    let spd = base;
    if (tb < 99) spd = base + (2.4 - base) * (tb < 0.85 ? sstep(0, 0.35, tb) : Math.exp(-(tb - 0.85) / 1.4)) * (1 - sstep(3.0, 4.2, tb));
    spd += (0.5 - base) * aim + 1.3 * (sstep(0.6, 0.9, ts) - sstep(TC, TC + 0.6, ts));
    spd = spd * (1 - hw) + (F.held ? 0 : 0.04) * hw;
    // rising to the surface and back: a critically damped spring, so the climb starts and ends gently
    F.liftV += ((B.base === 'surface' ? 1 : 0) - F.lift) * 0.30 * dt - F.liftV * 1.1 * dt;
    F.lift += F.liftV * dt;
    F.ang += PATH.w * spd * dt;
    const P = pathAt(F.ang, F.lift), rate = PATH.w * spd;
    const v = [P.d[0] * rate, P.d[1] * rate + P.dl * F.liftV * 1, P.d[2] * rate], hs = Math.hypot(v[0], v[2]);
    const yaw = Math.atan2(P.d[2], -P.d[0]);
    let dyaw = yaw - (F.yaw ?? yaw); dyaw = Math.atan2(Math.sin(dyaw), Math.cos(dyaw));
    F.yaw = yaw; F.turn = (F.turn ?? 0) * 0.94 + (dt > 0 ? dyaw / dt : 0) * 0.06;
    // climbing or diving tilts the body, but near the surface only as far as keeps the top outline (the back and head
    // in front of the centre when nose up, the dorsal fin behind it when nose down) 7 mm under the surface (its waves are 3 mm)
    const room = side => Math.min(...side.map(([h, r]) => Math.asin(Math.min(1, Math.max(0, (0.543 - P.p[1] - h) / r)))));
    const climb = Math.max(-room(TOP_BACK), Math.min(room(TOP_FRONT), Math.atan2(v[1], Math.max(hs, 0.03)) * 0.7 + 0.03 * hw));
    const pitch = climb + 0.2 * Math.max(0, lunge);
    // the highest of the jaw tip and the forehead (from the model) comes to the surface, within its small waves
    const top = Math.max(0.275 * Math.sin(pitch) + 0.035 * Math.cos(pitch), 0.165 * Math.sin(pitch) + 0.063 * Math.cos(pitch));
    const rise = lunge > 0 ? lunge * Math.max(0, 0.5505 - (P.p[1] + top)) : 0;
    const look = F.look * 0.045 * Math.sin(T * 0.8 + F.phase * 0.2);      // hovering: the head swings slowly, looking about
    F.root.position.set(P.p[0], P.p[1] + rise, P.p[2]);
    F.root.rotation.set(-0.25 * F.turn, yaw + look, -pitch);
    const speed = Math.hypot(...v);
    // body wave: phases integrate with time (no jumps when the speed changes); small and slow when hovering, hard and
    // fast in the burst and the lunge, almost still in the glide
    const beat = 3.2 + 40 * speed + 3 * Math.abs(F.turn);
    F.u.uPhase.value += dt * ((beat * (1 - hw) + 1.6 * hw) * (1 - glide) + 1.2 * glide + 8 * push + 6 * thrust);
    let amp = (0.016 + 0.06 * Math.min(Math.abs(F.turn), 0.5)) * (1 - hw) + 0.006 * hw;
    amp += (0.048 - amp) * Math.max(push, thrust);
    amp += (0.005 - amp) * glide;
    F.u.uAmp.value = amp;
    // turn bend: follows the yaw rate, with an extra kick while a turn is tightening
    const dTurn = dt > 0 ? (F.turn - (F.prevTurn ?? F.turn)) / dt : 0; F.prevTurn = F.turn;
    F.kick = (F.kick ?? 0) * 0.92 + dTurn * 0.08;
    F.u.uTurn.value = Math.max(-1.1, Math.min(1.1, F.turn * 1.8 + F.kick * 3)) * (1 - hw) * (1 - 0.5 * Math.max(0, lunge));   // straighter in the lunge
    F.u.uFinT.value += dt * (1 - 0.3 * hw);
    // fan ripple: keeps time with the body wave; goes on slower when hovering (it holds the fish in place), calms in
    // the glide and grows in the lunge
    F.u.uFinPh.value += dt * ((beat * (1 - hw) + 2.6 * hw) * (1 - 0.6 * glide) + 6 * push + 4 * thrust);
    F.u.uFinA.value += ((1 - 0.2 * hw - 0.4 * glide + 0.15 * thrust) - F.u.uFinA.value) * Math.min(1, dt * 2);
    // pectorals: slow strokes when swimming; quicker, wider sculling when hovering; spread to steady the aim; laid
    // back against the body in the glide. Pelvics follow.
    F.phase += dt * (1.5 + 1.6 * hw);
    const whim = 0.5 + 0.5 * Math.sin(T * 0.23 + F.id.length);     // slow change in how wide the pectorals open
    const st = 0.5 + 0.5 * Math.sin(F.phase);
    let flap = (-0.12 + 0.28 * st * (0.6 + 0.4 * whim)) * (1 - hw) + (-0.2 + 0.3 * st) * hw;
    flap += (-0.1 - flap) * aim * 0.7;
    flap += (0.1 - flap) * glide;
    F.u.uFlap.value = flap;
    F.u.uPecBack.value = 0.12 * hw * Math.sin(F.phase + 0.8) - 0.3 * aim + 0.45 * glide;   // sculling strokes row fore and aft
    F.u.uFlapLag.value = (0.08 + 0.06 * hw) * Math.sin(F.phase - 1.2) * (1 - glide);
    F.u.uPelv.value = (0.05 + 0.07 * (0.5 + 0.5 * Math.sin(F.phase * 0.7 + 0.8)) + 0.05 * hw) * (1 - glide);
    // eyes: hold a gaze for 1.2-4 s, then a quick jump (saccade, about 0.1 s) to the next. Arowanas, surface feeders,
    // look up and forward more than down or back, more so under the surface; when hovering the glances come quicker.
    // Mostly both eyes together; now and then each goes its own way. In turns both lead into the turn (the eye on the
    // outside looks forward). Aiming at the surface and in the burst they fix ahead. Within about 7-9 degrees.
    F.eyeT -= dt * (1 + 1.2 * F.look);
    if (F.eyeT <= 0) {
      F.eyeT = 1.2 + 2.8 * F.rnd();
      const up = 0.04 * F.lift;
      const pick = () => [-0.07 + 0.19 * F.rnd(), -0.04 + up + 0.15 * F.rnd()];
      F.gazeTo.L = pick(); F.gazeTo.R = F.rnd() < 0.25 ? pick() : F.gazeTo.L.slice();
    }
    const fix = Math.max(aim, push), fixTo = aim >= push ? [0.1, 0.13] : [0.08, 0.02];
    const lead = Math.max(-0.05, Math.min(0.05, (F.turn || 0) * 0.08)) * (1 - hw);
    for (const [k, sgn, U] of [['L', -1, F.u.uGazeL], ['R', 1, F.u.uGazeR]]) {
      const g = F.gaze[k], to = F.gazeTo[k], q = Math.min(1, dt * 16);
      g[0] += ((to[0] + sgn * lead) * (1 - fix) + fixTo[0] * fix - g[0]) * q; g[1] += (to[1] * (1 - fix) + fixTo[1] * fix - g[1]) * q;
      const tr = 0.004 * Math.sin(T * 2.3 + F.phase + sgn), tp = 0.003 * Math.sin(T * 1.7 + 2 * sgn);
      U.value.set(Math.max(-0.12, Math.min(0.16, g[0] + tr)), Math.max(-0.07, Math.min(0.13, g[1] + tp)));
    }
    // breathing: mouth opens (water in), closes, then the gill covers flare (water out); depth varies slowly. Faster
    // and deeper for a while after the burst or the strike, slower when hovering. The strike opens the mouth wide.
    if (tb > 0.8 && tb < 99) F.pant = 1; else if (ts > TC && ts < 99) F.pant = Math.max(F.pant, 0.7);
    F.pant = Math.max(0, F.pant - dt / 14);
    F.breath += dt * 2.4 * (1 + 0.45 * F.pant) * (1 - 0.2 * hw);
    let deep = 0.75 + 0.25 * Math.sin(T * 0.17 + 1.3); deep += (1 - deep) * F.pant;
    deep *= 1 - 0.45 * sstep(0.2, 0.45, Math.abs(F.turn));      // shallower in the tightest part of a turn: the jaw (and the barbels on it) stays clear of the glass
    const gape = 1.9 * sstep(0.85, TC, ts) * (1 - sstep(TC + 0.05, TC + 0.22, ts));
    const flush = 1.25 * sstep(TC + 0.1, TC + 0.3, ts) * (1 - sstep(TC + 0.5, TC + 1.3, ts));
    F.u.uMouth.value = Math.max(deep * Math.pow(Math.max(0, Math.sin(F.breath)), 1.3), gape);
    F.u.uGill.value = Math.max(deep * Math.pow(Math.max(0, Math.sin(F.breath - 1.9)), 1.3), flush);
    if (B.act === 'strike' && F.prevTs < TC && ts >= TC) {         // the upper jaw breaks the surface: a ring spreads from it
      const c = touchPoint(F); ringU.value.set(c[0], c[1], T, 1);
    }
    F.prevTs = ts;
  }

  // ---------- water surface ----------
  let surface, rtRefr, rtRefl, reflCam;
  function buildWater() {
    const res = new THREE.Vector2();
    if (STD) {
      rtRefr = new THREE.WebGLRenderTarget(2, 2, { depthBuffer: true });
      rtRefl = new THREE.WebGLRenderTarget(2, 2, { depthBuffer: true });
      reflCam = camera.clone();
    }
    const mat = new THREE.ShaderMaterial({
      transparent: !STD, side: THREE.DoubleSide, depthWrite: true,
      uniforms: {
        uTime: uniformsCommon.uTime, uRefr: { value: STD ? rtRefr.texture : null }, uRefl: { value: STD ? rtRefl.texture : null },
        uReflVP: { value: new THREE.Matrix4() }, uRes: { value: res }, uUseRT: { value: STD ? 1 : 0 },
        uTint: { value: new THREE.Color(0x9cc6c8) }, uSky: { value: new THREE.Color(0x3a454d) }, uHalf: { value: new THREE.Vector2(W / 2, D / 2) },
        uCaustic: uniformsCommon.uCaustic, uRing: ringU, ...waterU,
      },
      vertexShader: `
        uniform float uTime; uniform mat4 uReflVP; varying vec3 vW; varying vec4 vReflClip; varying vec3 vN;
        float wave(vec2 p, float t){ return 0.0016*sin(p.x*9.+t*1.1) + 0.0012*sin(p.y*13.-t*0.9+p.x*3.) + 0.0006*sin((p.x+p.y)*23.+t*1.8); }
        void main(){
          vec4 w = modelMatrix * vec4(position,1.);
          float e = 0.002;
          float h = wave(w.xz,uTime), hx = wave(w.xz+vec2(e,0.),uTime), hz = wave(w.xz+vec2(0.,e),uTime);
          w.y += h; vN = normalize(vec3(-(hx-h)/e, 1., -(hz-h)/e));
          vW = w.xyz; vReflClip = uReflVP * w;
          gl_Position = projectionMatrix * viewMatrix * w;
        }`,
      fragmentShader: WATER + `
        uniform sampler2D uRefr; uniform sampler2D uRefl; uniform vec2 uRes; uniform float uUseRT;
        uniform vec3 uTint; uniform vec3 uSky; uniform vec2 uHalf; uniform vec4 uRing;
        varying vec3 vW; varying vec4 vReflClip; varying vec3 vN;
        void main(){
          vec3 V = normalize(cameraPosition - vW);
          bool above = cameraPosition.y > vW.y;
          // fine ripples (2-4 cm) on top of the mesh waves, per pixel: they break the highlights into small glints and
          // bend the refraction only a little; they fade where a ripple would be smaller than a few pixels
          float rf = 1. - smoothstep(0.002, 0.006, length(fwidth(vW.xz)));
          vec2 q = vW.xz, rp = vec2(0.);
          for (int k = 0; k < 4; k++) {                          // four ripple trains in different directions
            float fk = float(k), a = 0.35 + 0.8 * fk, kk = 170. + 41. * fk;
            vec2 dk = vec2(cos(a), sin(a));
            rp += dk * cos(dot(dk, q) * kk + uTime * (2.6 + 0.5 * fk) + fk * 1.7) * (1. - 0.15 * fk);
          }
          rp *= 0.022 * rf;
          // rings where the fish's jaw broke the surface (strike): a packet of 3 cm ripples spreading at about 13 cm/s
          vec2 ringN = vec2(0.); float age = uTime - uRing.z;
          if (age > 0. && age < 4.5) {
            vec2 dq = vW.xz - uRing.xy; float r = length(dq) + 1e-4, fr = 0.012 + 0.13 * age, sg = 0.018 + 0.028 * age;
            ringN = dq / r * uRing.w * 0.3 * exp(-1.0 * age) * exp(-pow((r - fr) / sg, 2.)) * sin((r - fr) * 210.);
            rp += ringN;
          }
          vec3 vNd = normalize(vN + vec3(rp.x, 0., rp.y));
          vec3 N = above ? vNd : -vNd;
          float cosT = clamp(abs(dot(V, N)), 0., 1.);
          vec2 sUV = gl_FragCoord.xy / uRes;
          vec2 off = vN.xz * 0.35 + ringN * 0.05;
          vec3 refr = uUseRT > .5 ? texture2D(uRefr, clamp(sUV + off, 0.001, .999)).rgb : uTint;
          vec3 col;
          if (above) {
            float fres = 0.04 + 0.6 * pow(1. - cosT, 5.);
            col = mix(refr * mix(vec3(1.), uTint, .2), uSky, fres);
          } else {
            vec2 rUV = vReflClip.xy / vReflClip.w * .5 + .5;
            vec3 refl = uUseRT > .5 ? texture2D(uRefl, clamp(rUV + off, 0.001, .999)).rgb : uTint * .6;
            float tir = 1. - smoothstep(0.6, 0.72, cosT);          // total internal reflection past ~48.6 deg
            col = mix(mix(refr, uSky, .25), refl, max(tir, 0.2));
          }
          vec3 L = normalize(vec3(0.25, 1.6, 0.5));
          float spec = pow(max(dot(reflect(-L, vNd), V), 0.), 260.);
          col += spec * 0.6 + 0.35 * length(ringN);
          vec2 edge = uHalf - abs(vW.xz);                          // meniscus: a fine bright line along the glass
          col += 0.16 * (1. - smoothstep(0.0, 0.006, min(edge.x, edge.y)));
          col = underwater(col, vW);                               // seen from below through the water
          gl_FragColor = vec4(col, uUseRT > .5 ? 1. : min(1., 0.22 + 0.4 * (1. - cosT) + 1.6 * length(ringN)));
          #include <colorspace_fragment>
        }`,
    });
    surface = new THREE.Mesh(new THREE.PlaneGeometry(W - 0.002, D - 0.002, STD ? 120 : 60, STD ? 48 : 24), mat);
    surface.rotation.x = -Math.PI / 2; surface.position.y = WL; surface.renderOrder = 3; scene.add(surface);
    return res;
  }
  let surfRes;

  // ---------- light shafts ----------
  // Sunlight under the surface shows as soft shafts, a little steeper than the sun (refraction at the surface), that
  // drift and brighten and fade as the waves pass. Each shaft is a ribbon turned toward the camera about its own axis
  // (so it never shows edge-on), fading with depth and when seen end-on from above; added to what is behind it,
  // without writing depth, so fish and wood in front hide it.
  function buildShafts() {
    const n = STD ? 14 : 7, aC = [], aS = [], aV = [], aSeed = [], aWid = [], idx = [];
    let seed = 11; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;   // same shafts every time
    for (let k = 0; k < n; k++) {
      const x = (rnd() - 0.5) * (W - 0.24), z = (rnd() - 0.5) * (D - 0.2), w = 0.05 + 0.1 * rnd(), sd = rnd();
      for (const [side, v] of [[-1, 0], [1, 0], [-1, 1], [1, 1]]) { aC.push(x, WL - 0.003, z); aS.push(side); aV.push(v); aSeed.push(sd); aWid.push(w); }
      const b = k * 4; idx.push(b, b + 1, b + 2, b + 1, b + 3, b + 2);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(n * 12), 3));
    g.setAttribute('aC', new THREE.Float32BufferAttribute(aC, 3)); g.setAttribute('aS', new THREE.Float32BufferAttribute(aS, 1));
    g.setAttribute('aV', new THREE.Float32BufferAttribute(aV, 1)); g.setAttribute('aSeed', new THREE.Float32BufferAttribute(aSeed, 1));
    g.setAttribute('aWid', new THREE.Float32BufferAttribute(aWid, 1)); g.setIndex(idx);
    const m = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
      uniforms: { uBox: waterU.uBox, uSunDir: waterU.uSunDir, uTime: uniformsCommon.uTime, uShaft: { value: 0.07 } },
      vertexShader: `
        attribute vec3 aC; attribute float aS; attribute float aV; attribute float aSeed; attribute float aWid;
        uniform vec3 uBox; uniform vec3 uSunDir; uniform float uTime;
        varying float vS; varying float vV; varying float vSeed; varying float vFace;
        void main(){
          vec3 axis = -normalize(vec3(uSunDir.x * 0.75, uSunDir.y, uSunDir.z * 0.75));
          vec3 top = aC + vec3(0.012 * sin(uTime * 0.21 + aSeed * 17.), 0., 0.01 * sin(uTime * 0.17 + aSeed * 29.));
          vec3 c = top + axis * aV * (uBox.y - 0.02) / -axis.y * (0.7 + 0.3 * aSeed);
          vec3 toCam = normalize(cameraPosition - c), side = cross(axis, toCam);
          float sl = length(side); side = sl > 1e-4 ? side / sl : vec3(1., 0., 0.);
          vec3 p = c + side * aS * aWid * (0.5 + 0.35 * aV);              // a little wider with depth
          p.x = clamp(p.x, -uBox.x + 0.003, uBox.x - 0.003); p.z = clamp(p.z, -uBox.z + 0.003, uBox.z - 0.003);
          vS = aS; vV = aV; vSeed = aSeed; vFace = sl;
          gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.);
        }`,
      fragmentShader: `
        uniform float uTime; uniform float uShaft;
        varying float vS; varying float vV; varying float vSeed; varying float vFace;
        void main(){
          float across = 1. - vS * vS; across *= across;
          float streak = 0.55 + 0.45 * sin(vS * 7.3 + vSeed * 40. + uTime * 0.37) * sin(vS * 3.1 - uTime * 0.23 + vSeed * 9.);
          float breathe = 0.5 + 0.5 * sin(uTime * (0.35 + 0.3 * vSeed) + vSeed * 31.);
          float along = smoothstep(0., 0.08, vV) * (1. - smoothstep(0.3, 1., vV));
          float a = uShaft * across * streak * (0.3 + 0.7 * breathe) * along * smoothstep(0.1, 0.5, vFace);
          gl_FragColor = vec4(vec3(0.85, 0.97, 1.) * a, 1.);
        }`,
    });
    const mesh = new THREE.Mesh(g, m); mesh.frustumCulled = false; mesh.renderOrder = 1; scene.add(mesh);
    return mesh;
  }

  // ---------- camera & views ----------
  const controls = new THREE.OrbitControls(camera, canvas);
  controls.enableDamping = true; controls.minDistance = 0.5; controls.maxDistance = 6;
  controls.maxPolarAngle = Math.PI * 0.62; controls.target.set(0, 0.3, 0);
  function fitDistance(margin = 1.08) {
    const vFov = THREE.MathUtils.degToRad(camera.fov), hFov = 2 * Math.atan(Math.tan(vFov / 2) * camera.aspect);
    return Math.max((W / 2 * margin) / Math.tan(hFov / 2) + D / 2, (H / 2 * margin) / Math.tan(vFov / 2) + D / 2);
  }
  const VIEWS = {
    front: () => [[0, 0.32, fitDistance()], [0, 0.29, 0]],
    oblique: () => { const d = fitDistance(1.0); return [[-d * 0.55, 0.3 + d * 0.32, d * 0.76], [0, 0.24, 0]]; },
    top: () => [[0, fitDistance(1.1) + WL, 0.001], [0, 0, 0]],
  };
  function setView(n) { endWatch(); const [p, t] = VIEWS[n](); camera.position.set(...p); controls.target.set(...t); controls.update(); }
  document.querySelectorAll('[data-view]').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));

  function resize() {
    const r = stage.getBoundingClientRect();
    const size = LIB.aquariumDrawingSize(quality, r.width, r.height, devicePixelRatio);
    renderer.setPixelRatio(size.pixelRatio); renderer.setSize(size.cssWidth, size.cssHeight, false);
    camera.aspect = size.cssWidth / size.cssHeight; camera.fov = camera.aspect < 1 ? 50 : 34; camera.updateProjectionMatrix();
    const dw = size.drawingWidth, dh = size.drawingHeight;
    if (rtRefr) { rtRefr.setSize(dw >> 1, dh >> 1); rtRefl.setSize(dw >> 1, dh >> 1); }
    surfRes?.set(dw, dh);
    stage.style.setProperty('--bar-h', $('bar').getBoundingClientRect().height + 'px');
  }

  // ---------- watch one fish ----------
  let watching = null, lastFishPos = null;
  const INFO = L.info;
  function startWatch(id) {
    const F = fishes.find(f => f.id === id); if (!F) return;
    if (mode === 'edit') setMode('view');
    watching = id; document.body.dataset.watching = '1';
    const p = F.root.position.toArray();
    const s = LIB.watchStart(p, F.yaw ?? 0, { aspect: camera.aspect, distance: camera.aspect < 1 ? 1.35 : 0.72, lift: 0.02 });
    camera.position.set(...LIB.clampWatchCamera(s.camera, { w: W, d: D }, { margin: 0.03, floorY: 0.1 }));
    controls.target.set(...s.target); controls.minDistance = 0.25; controls.update();
    lastFishPos = p;
    renderer.setClearColor(WATER_CLEAR, 1);
    $('watch-bar').hidden = false; $('watch-select').value = id;
    F.held = false; $('watch-stop').setAttribute('aria-pressed', 'false'); $('watch-stop').textContent = '止める';
    const info = INFO[F.id] || INFO.default;
    $('info-name').textContent = info[0]; $('info-sci').textContent = info[1]; $('info-text').textContent = info[2];
    $('act-select').value = F.b.want || ''; shownAct = '';
    $('info').hidden = false; $('info-box').open = true;
    // keep the fish clear of the info panel: move the camera and its target up or down together (same direction of
    // view) so the fish sits in the free space above the panel (phones: panel low) or just below it (panel top right)
    const cv = renderer.domElement.getBoundingClientRect(), r = $('info').getBoundingClientRect();
    const top = (r.top - cv.top) / cv.height, bottom = (r.bottom - cv.top) / cv.height;
    camera.updateMatrixWorld(); const fy = (1 - F.root.position.clone().project(camera).y) / 2;
    const vis = 2 * camera.position.distanceTo(controls.target) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const dy = top > 0.3 ? Math.max(0, fy - Math.max(0.22, top * 0.56)) * vis : -Math.max(0, Math.min(0.62, bottom + 0.09 / vis + 0.02) - fy) * vis;
    if (dy) {
      camera.position.y -= dy; controls.target.y -= dy;
      camera.position.set(...LIB.clampWatchCamera(camera.position.toArray(), { w: W, d: D }, { margin: 0.03, floorY: 0.1 }));
      controls.update();
    }
  }
  function endWatch() {
    if (!watching) return;
    const F = fishes.find(f => f.id === watching); if (F) { F.held = false; setWant(F, ''); }
    watching = null; delete document.body.dataset.watching;
    renderer.setClearColor(CLEAR, 1); controls.minDistance = 0.5;
    $('watch-bar').hidden = true; $('info').hidden = true; $('watch-select').value = ''; $('act-select').value = '';
  }
  $('watch-stop').addEventListener('click', () => {
    const F = fishes.find(f => f.id === watching); if (!F) return;
    F.held = !F.held; $('watch-stop').setAttribute('aria-pressed', String(F.held)); $('watch-stop').textContent = F.held ? '泳がせる' : '止める';
  });
  $('act-select').addEventListener('change', e => { const F = fishes.find(f => f.id === watching); if (F) setWant(F, e.target.value); });
  let shownAct = '';
  function showAct(F) { const s = actLabel(F); if (s !== shownAct) { $('info-act').textContent = 'いま：' + s; shownAct = s; } }
  $('watch-next').addEventListener('click', () => startWatch(LIB.nextWatchId(fishes.map(f => f.id), watching)));
  $('watch-all').addEventListener('click', () => setView('front'));
  $('watch-select').addEventListener('change', e => e.target.value ? startWatch(e.target.value) : setView('front'));
  function followWatch() {
    const F = fishes.find(f => f.id === watching); if (!F) return;
    showAct(F);
    const p = F.root.position.toArray(), d = LIB.followDelta(lastFishPos, p); lastFishPos = p;
    camera.position.x += d[0]; camera.position.y += d[1]; camera.position.z += d[2];
    controls.target.x += d[0]; controls.target.y += d[1]; controls.target.z += d[2];
    camera.position.set(...LIB.clampWatchCamera(camera.position.toArray(), { w: W, d: D }, { margin: 0.03, floorY: 0.1 }));
  }

  // ---------- editing ----------
  let mode = 'view', selected = null, drag = null;
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), hit = new THREE.Vector3();
  const ring = new THREE.Mesh(new THREE.RingGeometry(1, 1.06, 64), new THREE.MeshBasicMaterial({ color: 0xd9b36c, transparent: true, opacity: .8, depthTest: false }));
  ring.rotation.x = -Math.PI / 2; ring.renderOrder = 5; ring.visible = false; scene.add(ring);
  function setMode(m) {
    mode = m; document.body.dataset.mode = m;
    $('mode-view').setAttribute('aria-pressed', m === 'view'); $('mode-edit').setAttribute('aria-pressed', m === 'edit');
    $('edit-panel').hidden = m !== 'edit';
    if (m === 'edit') endWatch();
    if (m === 'view') select(null); else if (!selected) select(approved[0].id);
    resize();
  }
  $('mode-view').addEventListener('click', () => setMode('view'));
  $('mode-edit').addEventListener('click', () => setMode('edit'));
  function select(id) {
    selected = id; ring.visible = !!id; $('obj-select').value = id || '';
    updatePanel();
  }
  function updatePanel() {
    if (!selected) { $('obj-controls').hidden = true; return; }
    const e = editables.get(selected), o = state.snapshot().objects.find(o => o.id === selected);
    $('obj-controls').hidden = false;
    $('pos-x').value = (o.position[0] / cm).toFixed(1); $('pos-z').value = (o.position[2] / cm).toFixed(1);
    $('rot-y').value = Math.round(((THREE.MathUtils.radToDeg(o.rotation[1]) + 540) % 360) - 180);
    document.querySelectorAll('[data-color]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.color === woodColors[selected])));
    ring.scale.setScalar(e.radius * 0.8); ring.position.set(e.root.position.x, e.root.position.y + 0.03, e.root.position.z);
  }
  function setTransform(id, x, z, ry) {
    const [cx, cz] = clampPos(id, x, z, ry);
    state.setTransform(id, { position: [cx, 0, cz], rotation: [0, ry, 0] }); applyState(); save();
  }
  const current = id => state.snapshot().objects.find(o => o.id === id);
  $('obj-select').addEventListener('change', e => select(e.target.value || null));
  for (const [inp, f] of [['pos-x', (o, v) => [v * cm, o.position[2], o.rotation[1]]], ['pos-z', (o, v) => [o.position[0], v * cm, o.rotation[1]]],
    ['rot-y', (o, v) => [o.position[0], o.position[2], THREE.MathUtils.degToRad(v)]]]) {
    $(inp).addEventListener('input', e => { if (!selected) return; const o = current(selected); setTransform(selected, ...f(o, Number(e.target.value))); });
  }
  document.querySelectorAll('[data-color]').forEach(b => b.addEventListener('click', () => {
    if (!selected) return; woodColors[selected] = b.dataset.color; applyState(); save();
  }));
  document.querySelectorAll('[data-all-color]').forEach(b => b.addEventListener('click', () => {
    for (const id of Object.keys(woodColors)) woodColors[id] = b.dataset.allColor; applyState(); save();
  }));
  $('reset').addEventListener('click', () => { state.restoreDefault(); woodColors = { ...DEFAULT_COLORS }; applyState(); save(); flash('承認した配置と色に戻しました'); });
  function flash(text) { const n = $('toast'); n.textContent = text; n.hidden = false; clearTimeout(flash.t); flash.t = setTimeout(() => n.hidden = true, 2200); }

  function setRay(ev) {
    const r = canvas.getBoundingClientRect();
    ndc.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
  }
  function pickWood(ev) {
    setRay(ev);
    const hits = ray.intersectObjects([...editables.values()].map(e => e.root), true);
    for (const h of hits) { let o = h.object; while (o && !o.userData.id) o = o.parent; if (o) return { id: o.userData.id, point: h.point }; }
    return null;
  }
  function pickFish(ev) {             // the nearest thing hit must be a fish (wood in front blocks the pick)
    setRay(ev);
    const targets = [...fishes.map(f => f.root), ...[...editables.values()].map(e => e.root)];
    const hits = ray.intersectObjects(targets, true);
    if (!hits.length) return null;
    let o = hits[0].object; while (o && !o.userData.fishId) o = o.parent;
    return o ? o.userData.fishId : null;
  }
  let down = null;
  canvas.addEventListener('pointerdown', ev => {
    down = { x: ev.clientX, y: ev.clientY, id: ev.pointerId };
    if (mode !== 'edit') return;
    const p = pickWood(ev);
    if (!p) return;
    select(p.id);
    const e = editables.get(p.id);
    plane.constant = -e.root.position.y;
    ray.ray.intersectPlane(plane, hit);
    drag = { id: p.id, dx: e.root.position.x - hit.x, dz: e.root.position.z - hit.z, pointer: ev.pointerId };
    controls.enabled = false; canvas.setPointerCapture(ev.pointerId);
  });
  canvas.addEventListener('pointermove', ev => {
    if (!drag || ev.pointerId !== drag.pointer) return;
    setRay(ev);
    if (!ray.ray.intersectPlane(plane, hit)) return;
    const o = current(drag.id);
    const [cx, cz] = clampPos(drag.id, hit.x + drag.dx, hit.z + drag.dz, o.rotation[1]);
    state.setTransform(drag.id, { position: [cx, 0, cz], rotation: o.rotation }); applyState();
  });
  const endDrag = ev => { if (!drag) return; if (ev.pointerId === drag.pointer) { drag = null; controls.enabled = true; save(); } };
  canvas.addEventListener('pointerup', ev => {
    endDrag(ev);
    if (mode === 'view' && down && down.id === ev.pointerId && LIB.isTap(down, { x: ev.clientX, y: ev.clientY })) {
      const id = pickFish(ev); if (id) startWatch(id);
    }
    down = null;
  });
  canvas.addEventListener('pointercancel', ev => { endDrag(ev); down = null; });

  // ---------- loop ----------
  const clock = new THREE.Clock(); let acc = 0, t = 0;
  const frameMin = 1 / quality.fps;
  const tmpTarget = new THREE.Vector3();
  function renderWaterPasses() {
    surface.visible = false; const rv = ring.visible; ring.visible = false;
    renderer.setRenderTarget(rtRefr); renderer.render(scene, camera);
    reflCam.copy(camera);
    reflCam.position.set(camera.position.x, 2 * WL - camera.position.y, camera.position.z);
    tmpTarget.copy(controls.target); tmpTarget.y = 2 * WL - tmpTarget.y;
    reflCam.up.set(0, 1, 0); reflCam.lookAt(tmpTarget); reflCam.updateMatrixWorld();
    surface.material.uniforms.uReflVP.value.multiplyMatrices(reflCam.projectionMatrix, reflCam.matrixWorldInverse);
    renderer.setRenderTarget(rtRefl); renderer.render(scene, reflCam);
    renderer.setRenderTarget(null); surface.visible = true; ring.visible = rv;
  }
  function frame(dt) {
    t += dt; uniformsCommon.uTime.value = t;
    for (const F of fishes) updateFish(F, dt, t);
    if (watching) followWatch();
    controls.update();
    if (STD && surface) renderWaterPasses();
    renderer.render(scene, camera);
  }
  let paused = false;   // test hook: stop the loop so a still frame can be inspected
  function loop() {
    requestAnimationFrame(loop);
    if (paused || document.hidden) { clock.getDelta(); return; }
    const d = Math.min(clock.getDelta(), 0.1); acc += d;
    if (acc < frameMin * 0.95) return;
    const dt = Math.min(acc, 0.1); acc = 0;
    frame(dt);
  }
  window.__aquarium = { frame, pause: v => { paused = v; }, scene, setTransform, PATH, pathAt, SURF_Y, ACTS, behave: (w, id) => setWant(fishes.find(f => f.id === id) || fishes[0], w), actLabel, ringU, setView, startWatch, endWatch, setMode, fishes, state, renderer, camera, controls, quality, get woodColors() { return woodColors; } };

  // ---------- start ----------
  (async () => {
    try {
      say('水槽を準備しています…');
      const [darkT, greyT] = await Promise.all([tex(A.textures.wood), tex(A.textures.woodWeathered)]);
      const woodMat = map => {
        const m = new THREE.MeshStandardMaterial({ map, roughness: 0.86 });
        m.userData.isWood = true;
        m.onBeforeCompile = sh => {
          addWater(sh, 1);
          sh.vertexShader = 'varying vec3 vObjP; varying vec3 vObjN;\n' + sh.vertexShader
            .replace('#include <uv_vertex>', '#include <uv_vertex>\nvObjP = position; vObjN = normal;');
          sh.fragmentShader = 'varying vec3 vObjP; varying vec3 vObjN;\n' + sh.fragmentShader.replace('#include <map_fragment>', `
            vec3 bw = pow(abs(normalize(vObjN)), vec3(4.)); bw /= (bw.x + bw.y + bw.z);
            vec3 P = vObjP / 0.16;
            vec4 tri = texture2D(map, P.zy) * bw.x + texture2D(map, P.xz) * bw.y + texture2D(map, P.xy) * bw.z;
            diffuseColor *= tri;`);
        };
        m.customProgramCacheKey = () => 'wood-triplanar-water';
        return m;
      };
      woodMats = { dark: woodMat(darkT), weathered: woodMat(greyT) };
      const fernRes = await fetch(A.models.microsorum.geometry);
      if (!fernRes.ok) throw new Error('水草のモデルを読み込めませんでした');
      fernData = await fernRes.json();
      const fernT = await tex(A.models.microsorum.texture); fernT.flipY = false; fernT.wrapS = fernT.wrapT = THREE.ClampToEdgeWrapping;
      fernMat = new THREE.MeshStandardMaterial({ map: fernT, roughness: 0.75, side: THREE.DoubleSide });
      fernMat.onBeforeCompile = sh => {
        addWater(sh, 0.8);
        // thin leaves: some sunlight comes through when the sun is behind them (as seen from here)
        sh.fragmentShader = sh.fragmentShader.replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
          reflectedLight.directDiffuse += diffuseColor.rgb * directionalLights[0].color * max(-dot(normal, directionalLights[0].direction), 0.) * 0.45 * RECIPROCAL_PI;`);
        sh.vertexShader = 'uniform float uTime;\n' + sh.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
          vec4 wp0 = modelMatrix * vec4(0., 0., 0., 1.);
          float k = smoothstep(0.08, 0.75, position.y); k *= k;
          float ph = wp0.x * 41. + wp0.z * 23.;
          transformed.x += k * 0.035 * sin(uTime * 0.8 + ph + position.y * 2.5);
          transformed.z += k * 0.025 * sin(uTime * 0.63 + ph * 1.3 + position.x * 3.);`);
      };
      fernMat.customProgramCacheKey = () => 'fern-sway-water';
      await buildTank();
      for (const o of woods) await makeWood(o);
      const sel = $('obj-select');
      for (const o of approved) sel.append(new Option(editables.get(o.id).label, o.id));
      if (loadSaved()) flash('前回の配置を読み込みました');
      applyState();
      surfRes = buildWater(); buildShafts();
      resize(); setView('front');
      addEventListener('resize', resize);
      say('アロワナを呼んでいます…');
      for (const [i, f] of L.fish.entries()) await loadFish(f, i);
      for (const f of L.fish) $('watch-select').append(new Option('観察：' + (L.info[f.id] || L.info.default)[0], f.id));
      status.hidden = true;
      loop();
    } catch (e) {
      console.error(e);
      say('読み込みに失敗しました。通信状態を確かめて再読み込みしてください。（' + (e.message || e) + '）', true);
    }
  })();
  setMode('view');
})();
