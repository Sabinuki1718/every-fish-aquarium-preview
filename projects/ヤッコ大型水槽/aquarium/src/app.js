/* 大型ヤッコ水槽 — three.js r170 (window.THREE) + AquariumLib (aquarium-state, mobile-quality) + loadFishModel.
   Assets come from window.AQUARIUM_ASSETS: relative URLs (published page) or data: URIs (offline file).
   Units: metres. Tank floor centre at the origin, +y up, front glass +z, left -x. Approved layout v2. */
(() => {
  'use strict';
  const A = window.AQUARIUM_ASSETS, LIB = window.AquariumLib, L = A.layout;
  const $ = id => document.getElementById(id);
  const status = $('status');
  const say = (text, retry) => { status.hidden = false; status.querySelector('p').textContent = text; status.querySelector('button').hidden = !retry; };
  status.querySelector('button').addEventListener('click', () => location.reload());
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* storage unavailable: keep running */ } },
  };

  // ---------- quality ----------
  const QUALITY_KEY = 'yakko-reef:quality';
  const requested = store.get(QUALITY_KEY) || 'auto';
  const quality = LIB.chooseAquariumQuality({
    userAgent: navigator.userAgent, userAgentMobile: navigator.userAgentData?.mobile,
    maxTouchPoints: navigator.maxTouchPoints, coarsePointer: matchMedia('(pointer:coarse)').matches, requestedQuality: requested,
  });
  $('quality').value = requested;
  $('quality').addEventListener('change', e => { store.set(QUALITY_KEY, e.target.value); location.reload(); });
  $('quality-now').textContent = quality.name === 'light' ? '軽量で表示中' : '標準で表示中';
  const STD = quality.name === 'standard';

  // ---------- renderer ----------
  const canvas = $('view'), stage = $('stage');
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: quality.antialias, powerPreference: 'high-performance' }); }
  catch (e) { say('この端末・ブラウザでは3D表示（WebGL）を開始できませんでした。別のブラウザで開くか、ほかのアプリを閉じてから再読み込みしてください。', true); return; }
  canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); say('画面の描画が中断されました（メモリー不足など）。再読み込みしてください。軽量表示にすると安定することがあります。', true); });
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
  renderer.setClearColor(0x05080c, 1);
  if (STD) { renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; }
  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x1c5f8c, 0.075);
  const camera = new THREE.PerspectiveCamera(34, 1, 0.02, 60);
  const uTime = { value: 0 };

  // daylight-white reef lamps from above (cast the shadows), a soft blue fill, a dim blue ambient
  scene.add(new THREE.HemisphereLight(0xcfe6ff, 0x24384a, 1.0));
  const sun = new THREE.DirectionalLight(0xf4f9ff, 2.7); sun.position.set(0.8, 6, 2.2); scene.add(sun); scene.add(sun.target);
  const fill = new THREE.DirectionalLight(0x6fa6ff, 0.7); fill.position.set(-3, 2.5, 4); scene.add(fill);
  if (STD) {
    sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
    const c = sun.shadow.camera; c.left = -2.4; c.right = 2.4; c.top = 1.5; c.bottom = -1.5; c.near = 1; c.far = 10;
    sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.02; sun.shadow.radius = 3;
  }

  // ---------- tank ----------
  const T = L.tank, W = T.w, D = T.d, H = T.h, WL = T.water, SAND = T.sand;
  const ground = (x, z) => SAND + (-z) * T.sand_slope + 0.01 * Math.sin(x * 5) * Math.cos(z * 7);
  function seeded(id) { let h = 2166136261; for (const c of id) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return () => ((h = Math.imul(h ^ (h >>> 15), 2246822507) >>> 0) / 4294967296); }
  const texLoader = new THREE.TextureLoader();
  async function tex(url, { repeat, srgb = true } = {}) {
    const t = await texLoader.loadAsync(url);
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = t.wrapT = THREE.RepeatWrapping; if (repeat) t.repeat.set(...repeat);
    t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    return t;
  }

  // Caustics: the moving net of light the rippling surface throws below, strongest on up-facing surfaces.
  const CAUSTIC_VERT_HEAD = 'varying vec3 vCWorld; varying vec3 vCNormal;\n';
  const CAUSTIC_VERT = `#include <project_vertex>
    vCWorld = (modelMatrix * vec4(transformed, 1.)).xyz; vCNormal = normalize(mat3(modelMatrix) * objectNormal);`;
  const CAUSTIC_FRAG_HEAD = `uniform float uTime; uniform float uCaustic; varying vec3 vCWorld; varying vec3 vCNormal;
    float cnet(vec2 p, float t){
      float a = sin(p.x + t * 0.9 + sin(p.y * 0.7 + t * 0.5) * 1.8) * sin(p.y * 1.13 - t * 0.7 + sin(p.x * 0.8 - t * 0.4) * 1.8);
      return pow(1. - abs(a), 7.);
    }
    float caustic(vec3 w, float t){ vec2 p = w.xz * 9. + w.y * 1.4; return 0.55 * cnet(p, t) + 0.45 * cnet(p * 1.63 + 3.1, t * 1.25); }\n`;
  const CAUSTIC_FRAG = `float cUp = smoothstep(0.05, 0.85, normalize(vCNormal).y);
    float cDepth = smoothstep(${(WL + 0.2).toFixed(2)}, 0.0, vCWorld.y) * 0.35 + 0.65;
    outgoingLight *= 1. + uCaustic * cUp * cDepth * caustic(vCWorld, uTime);
    #include <opaque_fragment>`;
  function addCaustics(sh, strength) {
    sh.uniforms.uTime = uTime; sh.uniforms.uCaustic = { value: strength };
    sh.vertexShader = CAUSTIC_VERT_HEAD + sh.vertexShader.replace('#include <project_vertex>', CAUSTIC_VERT);
    sh.fragmentShader = CAUSTIC_FRAG_HEAD + sh.fragmentShader.replace('#include <opaque_fragment>', CAUSTIC_FRAG);
  }

  let specks, rays = [], back;
  async function buildTank() {
    const tile = T.sand_tile;
    const [sandT, sandN] = await Promise.all([
      tex(STD ? A.textures.sand : A.textures.sandLight, { repeat: [W / tile, D / tile] }),
      STD ? tex(A.textures.sandNormal, { repeat: [W / tile, D / tile], srgb: false }) : Promise.resolve(null)]);
    const sandGeo = new THREE.PlaneGeometry(W - 0.004, D - 0.004, STD ? 200 : 100, STD ? 60 : 30); sandGeo.rotateX(-Math.PI / 2);
    const p = sandGeo.attributes.position;
    for (let i = 0; i < p.count; i++) p.setY(i, ground(p.getX(i), p.getZ(i)));
    sandGeo.computeVertexNormals();
    const sandMat = new THREE.MeshStandardMaterial({ color: 0xfff4e4, map: sandT, normalMap: sandN, normalScale: new THREE.Vector2(0.8, 0.8), roughness: 0.93, metalness: 0 });
    sandMat.onBeforeCompile = sh => addCaustics(sh, STD ? 0.75 : 0.55);
    sandMat.customProgramCacheKey = () => 'sand';
    const sand = new THREE.Mesh(sandGeo, sandMat); sand.receiveShadow = true; sand.name = 'sand'; scene.add(sand);
    // the bed is a solid layer: cut faces down to the tank floor and an opaque underside
    const cutT = sandT.clone(); cutT.repeat.set(1, 1); cutT.needsUpdate = true;
    const cutMat = new THREE.MeshStandardMaterial({ map: cutT, color: 0xf1e7d4, roughness: 1, side: THREE.DoubleSide });
    const NS = 120;
    const skirt = (x0, z0, x1, z1) => {
      const P = [], UV = [], I = [];
      for (let i = 0; i <= NS; i++) {
        const k = i / NS, x = x0 + (x1 - x0) * k, z = z0 + (z1 - z0) * k, top = ground(x, z), d = Math.hypot(x - x0, z - z0);
        P.push(x, top, z, x, 0.001, z); UV.push(d / tile, top / tile, d / tile, 0);
        if (i) { const a = (i - 1) * 2; I.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
      }
      const sg = new THREE.BufferGeometry();
      sg.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); sg.setAttribute('uv', new THREE.Float32BufferAttribute(UV, 2));
      sg.setIndex(I); sg.computeVertexNormals(); scene.add(new THREE.Mesh(sg, cutMat));
    };
    const hw = W / 2 - 0.002, hd = D / 2 - 0.002;
    skirt(-hw, hd, hw, hd); skirt(-hw, -hd, hw, -hd); skirt(-hw, -hd, -hw, hd); skirt(hw, -hd, hw, hd);
    const base = new THREE.Mesh(new THREE.PlaneGeometry(W, D), new THREE.MeshStandardMaterial({ color: 0x8f8778, roughness: 1, side: THREE.DoubleSide }));
    base.rotation.x = -Math.PI / 2; base.position.y = 0.0005; scene.add(base);

    // back screen (approved: deep blue gradient of the open sea), single-sided so it vanishes from behind
    const cv = document.createElement('canvas'); cv.width = 64; cv.height = 512;
    const g = cv.getContext('2d'); const gr = g.createLinearGradient(0, 0, 0, 512);
    gr.addColorStop(0, '#2a8fd0'); gr.addColorStop(0.45, '#13609a'); gr.addColorStop(1, '#08263f');
    g.fillStyle = gr; g.fillRect(0, 0, 64, 512);
    const bt = new THREE.CanvasTexture(cv); bt.colorSpace = THREE.SRGBColorSpace;
    back = new THREE.Mesh(new THREE.PlaneGeometry(W, H), new THREE.MeshBasicMaterial({ map: bt, fog: false, side: THREE.FrontSide }));
    back.position.set(0, H / 2, -D / 2 - 0.01); scene.add(back);
    for (const sx of [-1, 1]) {
      const side = new THREE.Mesh(new THREE.PlaneGeometry(D, H), new THREE.MeshBasicMaterial({ map: bt, color: 0x8a97a5, fog: false, side: THREE.FrontSide }));
      side.position.set(sx * (W / 2 + 0.01), H / 2, 0); side.rotation.y = -sx * Math.PI / 2; scene.add(side);
    }
    // glass: faint panes, green-tinted edges, dark frame and a cabinet underneath
    const glassMat = new THREE.MeshBasicMaterial({ color: 0xcfe8ef, transparent: true, opacity: 0.03, depthWrite: false, side: THREE.DoubleSide, fog: false });
    for (const [w, h, x, y, z, ry] of [[W, H, 0, H / 2, D / 2, 0], [D, H, -W / 2, H / 2, 0, Math.PI / 2], [D, H, W / 2, H / 2, 0, Math.PI / 2], [W, H, 0, H / 2, -D / 2, 0]]) {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), glassMat); m.position.set(x, y, z); m.rotation.y = ry; m.renderOrder = 4; scene.add(m);
    }
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(W, H, D)), new THREE.LineBasicMaterial({ color: 0x7fb9a8, transparent: true, opacity: 0.5, fog: false }));
    edges.position.y = H / 2; scene.add(edges);
    const frame = new THREE.MeshStandardMaterial({ color: 0x101317, roughness: 0.5, metalness: 0.2 });
    for (const [w, h, d, x, y, z] of [[W + 0.06, 0.06, 0.06, 0, H + 0.03, D / 2 + 0.03], [W + 0.06, 0.06, 0.06, 0, H + 0.03, -D / 2 - 0.03]]) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), frame); m.position.set(x, y, z); scene.add(m);
    }
    const stand = new THREE.Mesh(new THREE.BoxGeometry(W + 0.12, 0.8, D + 0.12), new THREE.MeshStandardMaterial({ color: 0x15171a, roughness: 0.55, metalness: 0.1 }));
    stand.position.y = -0.4 - 0.01; stand.receiveShadow = true; scene.add(stand);

    // suspended specks drifting in the current (one draw call)
    const n = STD ? 1600 : 700, pos = new Float32Array(n * 3), seed = new Float32Array(n);
    const rr = seeded('specks');
    for (let i = 0; i < n; i++) { pos[i * 3] = (rr() - .5) * W; pos[i * 3 + 1] = 0.1 + rr() * (WL - 0.1); pos[i * 3 + 2] = (rr() - .5) * D; seed[i] = rr(); }
    const sg = new THREE.BufferGeometry();
    sg.setAttribute('position', new THREE.BufferAttribute(pos, 3)); sg.setAttribute('aSeed', new THREE.BufferAttribute(seed, 1));
    specks = new THREE.Points(sg, new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: { uTime, uW: { value: W }, uScale: { value: 1 } },
      vertexShader: `uniform float uTime, uW, uScale; attribute float aSeed; varying float vA;
        void main(){
          vec3 p = position;
          p.x = mod(p.x + uW * .5 + uTime * (0.01 + 0.03 * aSeed), uW) - uW * .5;
          p.y += 0.05 * sin(uTime * 0.3 + aSeed * 40.); p.z += 0.03 * cos(uTime * 0.25 + aSeed * 23.);
          vec4 mv = modelViewMatrix * vec4(p, 1.);
          gl_Position = projectionMatrix * mv;
          gl_PointSize = uScale * (2.5 + 5. * aSeed) / -mv.z;
          vA = 0.10 + 0.22 * aSeed;
        }`,
      fragmentShader: `varying float vA; void main(){ float d = length(gl_PointCoord - .5); gl_FragColor = vec4(vec3(.85,.93,1.), vA * smoothstep(.5, .05, d)); }`,
    }));
    specks.frustumCulled = false; scene.add(specks);

    // light shafts from the lamps: a few soft, slowly shifting columns (additive, no depth write)
    const shaftMat = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
      uniforms: { uTime, uStrength: { value: STD ? 0.06 : 0.045 }, uSide: { value: 1 } },
      vertexShader: `varying vec2 vUv; varying vec3 vW; void main(){ vUv = uv; vW = (modelMatrix*vec4(position,1.)).xyz; gl_Position = projectionMatrix*viewMatrix*vec4(vW,1.); }`,
      fragmentShader: `uniform float uTime, uStrength, uSide; varying vec2 vUv; varying vec3 vW;
        void main(){
          float edge = smoothstep(0., .35, vUv.x) * smoothstep(1., .65, vUv.x);
          float fall = pow(vUv.y, 1.4);
          float flick = 0.6 + 0.4 * sin(vW.x * 7. + uTime * 0.5) * sin(vW.z * 6. - uTime * 0.4);
          gl_FragColor = vec4(vec3(.62,.82,1.) * uStrength * uSide * edge * fall * flick, 1.);
        }`,
    });
    const rs = seeded('shafts');
    for (let i = 0; i < (STD ? 9 : 5); i++) {
      const w = 0.18 + rs() * 0.3, h = WL - 0.2;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), shaftMat);
      m.position.set((rs() - 0.5) * (W - 0.5), 0.2 + h / 2, (rs() - 0.5) * (D - 0.3));
      m.rotation.z = (rs() - 0.5) * 0.2; m.userData.lean = m.rotation.z; m.renderOrder = 5; scene.add(m); rays.push(m);
    }
  }

  // ---------- live rock ----------
  // Each stone is a displaced sphere: the same seeded noise as the approved layout render (layout/v2/scene.html),
  // so the shapes match the approved image. The same function also answers "is this point inside the rock?".
  function rng(s) { return () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; }; }
  function noise3(seed) {
    const R = rng(seed * 7919 + 13); const P = []; for (let i = 0; i < 512; i++) P.push(R());
    const h = (x, y, z) => P[((x * 73856093) ^ (y * 19349663) ^ (z * 83492791)) & 511];
    const f = t => t * t * (3 - 2 * t);
    const n = (x, y, z) => {
      const xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z), xf = f(x - xi), yf = f(y - yi), zf = f(z - zi); let v = 0;
      for (let a = 0; a < 2; a++) for (let b = 0; b < 2; b++) for (let c = 0; c < 2; c++) v += h(xi + a, yi + b, zi + c) * (a ? xf : 1 - xf) * (b ? yf : 1 - yf) * (c ? zf : 1 - zf);
      return v;
    };
    return (x, y, z) => { let s = 0, a = 0.5, fr = 1; for (let o = 0; o < 5; o++) { s += a * n(x * fr, y * fr, z * fr); a *= 0.5; fr *= 2.1; } return s; };
  }
  function stoneShape(o) {
    const N = noise3(o.seed), N2 = noise3(o.seed + 50), R = rng(o.seed * 101 + 7);
    const off = [R() * 50, R() * 50, R() * 50], ry = R() * 6;
    const k = (x, y, z) => {                 // radius factor along the unit direction (x,y,z)
      const d = N(x * 1.3 + off[0], y * 1.3 + off[1], z * 1.3 + off[2]); const fine = N2(x * 6 + off[0], y * 6, z * 6 + off[2]); const pit = N2(x * 3.5, y * 3.5 + off[1], z * 3.5);
      return { k: 0.62 + 0.75 * d + 0.18 * (fine - 0.5) - 0.35 * Math.max(0, pit - 0.6) * 3, fine, pit };
    };
    return { k, ry, off };
  }
  function stoneGeometry(shape) {
    const geo = new THREE.IcosahedronGeometry(1, STD ? 5 : 4); const p = geo.attributes.position; const c = new Float32Array(p.count * 3);
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), y = p.getY(i), z = p.getZ(i), s = shape.k(x, y, z);
      p.setXYZ(i, x * s.k, y * s.k, z * s.k);
      const ao = THREE.MathUtils.clamp(0.62 + 0.55 * s.fine - 0.45 * Math.max(0, s.pit - 0.62) * 3, 0.35, 1.05);   // darker in pits and holes
      c[i * 3] = c[i * 3 + 1] = c[i * 3 + 2] = ao;
    }
    geo.setAttribute('color', new THREE.BufferAttribute(c, 3)); geo.computeVertexNormals(); geo.computeBoundingSphere();
    return geo;
  }
  // rock skin: the colour image projected from three directions in the stone's own frame (moves with the stone)
  const rockMats = {};
  async function buildRockMaterials() {
    for (const id of Object.keys(L.palette)) {
      const src = A.textures.rock[id];
      const [map, nrm] = await Promise.all([tex(STD ? src.map : src.mapLight), STD ? tex(src.normal, { srgb: false }) : Promise.resolve(null)]);
      const m = new THREE.MeshStandardMaterial({ map, vertexColors: true, roughness: 0.92, metalness: 0 });
      m.userData.nrm = nrm;
      m.onBeforeCompile = sh => {
        sh.uniforms.uTri = { value: 2.2 }; sh.uniforms.uNrm = { value: nrm }; sh.uniforms.uUseN = { value: nrm ? 1 : 0 };
        sh.vertexShader = 'varying vec3 vTriP; varying vec3 vTriN;\n' + sh.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
          vTriP = mat3(modelMatrix) * position; vTriN = normalize(mat3(modelMatrix) * normal);`);
        sh.fragmentShader = 'uniform float uTri; uniform sampler2D uNrm; uniform float uUseN; varying vec3 vTriP; varying vec3 vTriN;\n' + sh.fragmentShader
          .replace('#include <map_fragment>', `
            vec3 tb = pow(abs(vTriN), vec3(4.)); tb /= (tb.x + tb.y + tb.z);
            vec3 tp = vTriP * uTri;
            vec4 tc = texture2D(map, tp.zy) * tb.x + texture2D(map, tp.xz) * tb.y + texture2D(map, tp.xy) * tb.z;
            diffuseColor *= tc;`)
          .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
            if (uUseN > .5) {
              vec3 nx = texture2D(uNrm, tp.zy).xyz * 2. - 1., ny = texture2D(uNrm, tp.xz).xyz * 2. - 1., nz = texture2D(uNrm, tp.xy).xyz * 2. - 1.;
              vec3 wn = normalize(vTriN);
              vec3 bumpW = normalize(vec3(0., nx.y, nx.x) * tb.x + vec3(ny.x, 0., ny.y) * tb.y + vec3(nz.x, nz.y, 0.) * tb.z);
              vec3 bn = normalize(wn + 0.55 * (bumpW - wn * dot(bumpW, wn)));
              normal = normalize((viewMatrix * vec4(bn, 0.)).xyz);
            }`);
        addCaustics(sh, STD ? 0.6 : 0.45);
      };
      m.customProgramCacheKey = () => 'rock-tri';
      rockMats[id] = m;
    }
  }
  const stones = new Map();        // id -> {o, mesh, shape, radii}
  function makeStone(o) {
    const shape = stoneShape(o);
    const mesh = new THREE.Mesh(stoneGeometry(shape), rockMats[o.color]);
    mesh.castShadow = STD; mesh.receiveShadow = STD; mesh.userData.id = o.id;
    scene.add(mesh);
    stones.set(o.id, { o, mesh, shape, radii: [o.rx * 0.85, o.ry * 0.85, o.rz * 0.85], inv: new THREE.Matrix4() });
    return shape.ry;
  }

  // ---------- layout state (approved positions, per-stone colour, saved in this browser) ----------
  const SAVE_KEY = 'yakko-reef:layout:v3';
  let state;
  function initState() {
    const objs = L.stones.map(o => ({ id: o.id, kind: 'stone', position: [o.x, o.y, o.z], rotation: [0, stones.get(o.id).shape.ry, 0], colorId: o.color }));
    state = LIB.createAquariumState(objs, { palette: Object.keys(L.palette), revision: 'yakko-v3' });
    const raw = store.get(SAVE_KEY);
    if (raw) { try { if (state.load(JSON.parse(raw))) return true; } catch { /* ignore broken data */ } }
    return false;
  }
  const save = () => store.set(SAVE_KEY, JSON.stringify(state.snapshot()));
  const objOf = id => state.snapshot().objects.find(o => o.id === id);
  function applyLayout() {
    for (const o of state.snapshot().objects) {
      const s = stones.get(o.id); const m = s.mesh;
      m.position.set(o.position[0], SAND + o.position[1], o.position[2]);
      m.rotation.set(0, o.rotation[1], 0); m.scale.set(...s.radii);
      m.material = rockMats[o.colorId]; m.updateMatrixWorld(true); s.inv.copy(m.matrixWorld).invert();
    }
    fishes.forEach(f => f.layoutChanged?.());
  }

  // inside the live rock? (exact for the displaced sphere: compare the radius with the noise radius in that direction)
  const tmpV = new THREE.Vector3();
  function rockAt(x, y, z, margin = 0) {
    for (const s of stones.values()) {
      const m = s.mesh, dx = x - m.position.x, dy = y - m.position.y, dz = z - m.position.z, rr = Math.max(...s.radii) * 1.25 + margin;
      if (dx * dx + dy * dy + dz * dz > rr * rr) continue;
      tmpV.set(x, y, z).applyMatrix4(s.inv);
      const r = tmpV.length(); if (r < 1e-6) return s;
      const k = s.shape.k(tmpV.x / r, tmpV.y / r, tmpV.z / r).k;
      const mr = margin / Math.min(...s.radii);
      if (r < k + mr) return s;
    }
    return null;
  }
  // a point on a stone's surface (world), facing roughly the given direction
  function stoneSurface(s, dir) {
    const d = dir.clone().normalize(); const k = s.shape.k(d.x, d.y, d.z).k;
    return new THREE.Vector3(d.x * k, d.y * k, d.z * k).applyMatrix4(s.mesh.matrixWorld);
  }

  // ---------- fish ----------
  const fishes = [];
  const imagesFor = m => Object.fromEntries(m.images.map(([name, url]) => [name, url]));
  const UP = new THREE.Vector3(0, 1, 0);
  async function addFish(cfg, idx) {
    const asset = A.models[cfg.model];
    const pick = STD && asset.standard ? asset.standard : asset.light;
    const gltf = await window.loadFishModel(pick.json, imagesFor(pick));
    const model = gltf.scene;                       // head at -x, 0.1 units long
    model.rotation.y = Math.PI;                       // head to +x
    const scale = cfg.tl / 0.1; model.scale.setScalar(scale);
    model.traverse(o => { if (o.isMesh) { o.castShadow = STD; o.frustumCulled = false; if (o.material.transparent) o.material.depthWrite = false; } });
    const root = new THREE.Group(); root.add(model); root.userData.fish = cfg.id; scene.add(root);
    const mixer = new THREE.AnimationMixer(model);
    const clip = n => gltf.animations.find(a => a.name === n);
    const swim = mixer.clipAction(clip('Swim')), rest = mixer.clipAction(clip('Breathe'));
    const rnd = seeded(cfg.id);
    swim.play(); rest.play(); swim.time = rnd() * 6; rest.time = rnd() * 6;
    const F = {
      cfg, id: cfg.id, root, mixer, swim, rest, rnd, len: cfg.tl, hgt: cfg.tl * 0.7,
      pos: new THREE.Vector3(...cfg.start), yaw: cfg.dir > 0 ? 0 : Math.PI, pitch: 0, roll: 0, speed: cfg.behavior.speed * 0.6,
      target: null, state: 'swim', t: 0, paused: false, idx,
    };
    F.layoutChanged = () => { F.target = null; if (cfg.behavior.mode === 'home') findHome(F); };
    if (cfg.behavior.mode === 'home') findHome(F);
    // start in the hiding place, or somewhere free if the start point is now inside a (moved or enlarged) stone
    if (F.home) { F.pos.copy(F.home); F.yaw = F.homeYaw; F.state = 'home'; F.t = 4 + rnd() * 6; }
    else if (!fits(F, F.pos, F.yaw, 0, 0)) { const q = pickTarget(F); if (q) F.pos.copy(q); }
    fishes.push(F); place(F);
    return F;
  }
  const dirOf = (yaw, pitch) => new THREE.Vector3(Math.cos(yaw) * Math.cos(pitch), Math.sin(pitch), -Math.sin(yaw) * Math.cos(pitch));
  // the fish's body fits here (snout, middle and tail, plus the back and belly), inside the glass and water
  function fits(F, p, yaw, pitch = 0, margin = 0.025) {
    const d = dirOf(yaw, pitch), half = F.len * 0.5, hh = F.hgt * 0.5;
    if (Math.abs(p.x) > W / 2 - half - 0.04 || Math.abs(p.z) > D / 2 - 0.1 || p.y > WL - hh - 0.06 || p.y < ground(p.x, p.z) + hh + 0.03) return false;
    for (const s of [-0.45, 0, 0.45]) {
      const x = p.x + d.x * half * s * 2, y = p.y + d.y * half * s * 2, z = p.z + d.z * half * s * 2;
      if (rockAt(x, y, z, margin) || rockAt(x, y + hh * 0.8, z, margin * 0.5) || rockAt(x, y - hh * 0.8, z, margin * 0.5)) return false;
      if (y - hh < ground(x, z) + 0.02) return false;
    }
    return true;
  }
  function freePoint(F, gen, tries = 40) {
    for (let i = 0; i < tries; i++) { const p = gen(); if (p && fits(F, p, F.rnd() * 6.28, 0, 0.06)) return p; }
    return null;
  }
  function pickTarget(F) {
    const b = F.cfg.behavior, r = F.rnd;
    if (b.mode === 'cruise') {
      return freePoint(F, () => new THREE.Vector3(b.x[0] + r() * (b.x[1] - b.x[0]), b.y[0] + r() * (b.y[1] - b.y[0]), (r() - 0.5) * (D - 0.35)));
    }
    if (b.mode === 'rock') {
      const list = [...stones.values()].filter(s => b.groups.includes(s.o.group));
      return freePoint(F, () => {
        const s = list[Math.floor(r() * list.length)];
        const dir = new THREE.Vector3(r() - 0.5, r() * 0.9 - 0.2, 0.3 + r() * 0.8);       // the front and upper faces
        const q = stoneSurface(s, dir.applyAxisAngle(UP, -s.mesh.rotation.y));
        const out = q.clone().sub(s.mesh.position).normalize();
        const p = q.addScaledVector(out, F.hgt * 0.5 + 0.1 + r() * 0.12);
        if (b.ymin && p.y < b.ymin) return null;
        return p;
      }, 60);
    }
    if (b.mode === 'home') {
      if (!F.home) return null;
      return freePoint(F, () => {
        const a = r() * Math.PI * 2, rad = 0.3 + r() * b.range;
        return new THREE.Vector3(F.home.x + Math.cos(a) * rad - 0.2, F.home.y + 0.1 + r() * 0.5, F.home.z + 0.15 + Math.abs(Math.sin(a)) * 0.35);
      }, 60);
    }
    return null;
  }
  // the hiding place: under the cave's lintel stone; the deepest spot the body fits, facing out of the opening
  const doorOf = p => new THREE.Vector3(p.x, p.y + 0.05, Math.min(p.z + 0.4, D / 2 - 0.12));
  function findHome(F) {
    const cave = [...stones.values()].filter(s => s.o.group === F.cfg.behavior.home_group);
    if (!cave.length) { F.home = null; return; }
    const c = new THREE.Vector3(); cave.forEach(s => c.add(s.mesh.position)); c.divideScalar(cave.length);
    let best = null;
    for (let dz = -0.3; dz <= 0.45; dz += 0.025) for (let dx = -0.25; dx <= 0.25; dx += 0.025) for (const yaw of [-Math.PI / 2, -Math.PI / 2 + 0.5, -Math.PI / 2 - 0.5, 0, Math.PI]) {
      const p = new THREE.Vector3(c.x + dx, 0, c.z + dz); p.y = ground(p.x, p.z) + F.hgt * 0.5 + 0.05;
      if (!fits(F, p, yaw, 0, 0.02)) continue;
      // the straight way out to the front must be clear too (the fish leaves and returns along it)
      const door = doorOf(p), out = Math.atan2(-(door.z - p.z), door.x - p.x);
      let clear = true;
      for (let k = 1; k <= 10 && clear; k++) clear = fits(F, p.clone().lerp(door, k / 10), out, 0, 0.0);
      if (!clear) continue;
      const cover = [0.15, 0.3, 0.45].filter(h => rockAt(p.x, p.y + F.hgt * 0.5 + h, p.z)).length;     // rock overhead
      const score = cover * 1.0 - dz * 1.5 - Math.abs(dx) * 0.5;
      if (!best || score > best.score) best = { p, yaw, score };
    }
    if (best) { F.home = best.p; F.homeYaw = best.yaw; F.door = doorOf(best.p); }
    else F.home = null;
  }
  const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
  function steer(F, goal, want, dt) {
    const to = goal.clone().sub(F.pos), dist = to.length();
    let yawT = Math.atan2(-to.z, to.x), pitchT = THREE.MathUtils.clamp(Math.atan2(to.y, Math.hypot(to.x, to.z)), -0.4, 0.4);
    // look ahead: if the way is blocked, take the nearest free heading (left/right, up/down)
    const look = (yw, pt) => { for (const s of [0.6, 1.2, 2.0]) { const q = F.pos.clone().addScaledVector(dirOf(yw, pt), F.len * s); if (!fits(F, q, yw, pt, 0.02)) return false; } return true; };
    if (!look(yawT, pitchT)) {
      let found = false;
      for (const dy of [0.35, -0.35, 0.7, -0.7, 1.1, -1.1, 1.6, -1.6, 2.2, -2.2, Math.PI]) {
        for (const dp of [0, 0.3, -0.3]) {
          const yw = F.yaw + dy, pt = THREE.MathUtils.clamp(F.pitch + dp, -0.45, 0.45);
          if (look(yw, pt)) { yawT = yw; pitchT = pt; found = true; break; }
        }
        if (found) break;
      }
      if (!found) F.target = null;
      want *= 0.6;
    }
    const turnRate = 0.9 + 1.2 * (F.speed / F.len);
    const dyaw = wrap(yawT - F.yaw);
    const step = THREE.MathUtils.clamp(dyaw, -turnRate * dt, turnRate * dt);
    F.yaw += step; F.pitch += THREE.MathUtils.clamp(pitchT - F.pitch, -0.6 * dt, 0.6 * dt);
    F.roll += (THREE.MathUtils.clamp(-step / dt * 0.12, -0.25, 0.25) - F.roll) * Math.min(1, dt * 3);
    const turnSlow = 1 - Math.min(0.6, Math.abs(dyaw) / Math.PI);
    F.speed += (want * turnSlow - F.speed) * Math.min(1, dt * 1.2);
    const next = F.pos.clone().addScaledVector(dirOf(F.yaw, F.pitch), F.speed * dt);
    if (fits(F, next, F.yaw, F.pitch, 0.0)) F.pos.copy(next);
    else { F.speed *= 0.5; F.target = null; }
    return dist;
  }
  function updateFish(F, dt) {
    const b = F.cfg.behavior;
    if (F.paused) { F.speed += (0 - F.speed) * Math.min(1, dt * 2); }
    else if (b.mode === 'home' && F.home) {
      F.t -= dt;
      if (F.state === 'home') {
        // stay in the cave: hover, turning slowly to face out, a little drift
        const g = F.home.clone().add(new THREE.Vector3(0.02 * Math.sin(uTime.value * 0.4 + F.idx), 0.015 * Math.sin(uTime.value * 0.7), 0));
        F.pos.lerp(g, Math.min(1, dt * 0.8)); F.speed += (0.01 - F.speed) * Math.min(1, dt);
        F.yaw += wrap(F.homeYaw - F.yaw) * Math.min(1, dt * 0.8); F.pitch *= 1 - Math.min(1, dt); F.roll *= 1 - Math.min(1, dt);
        if (F.t <= 0) { F.state = 'leave'; F.goal = F.door.clone(); }
      } else if (F.state === 'leave') {
        // out of the cave along the checked straight way, then free swimming
        const to = F.door.clone().sub(F.pos), dist = to.length();
        F.yaw += wrap(Math.atan2(-to.z, to.x) - F.yaw) * Math.min(1, dt * 1.5); F.pitch *= 1 - Math.min(1, dt);
        F.speed += (b.speed * 0.6 - F.speed) * Math.min(1, dt * 1.5);
        F.pos.addScaledVector(to.normalize(), Math.min(dist, F.speed * dt));
        if (dist < 0.03) { F.state = 'out'; F.t = 10 + F.rnd() * 12; F.target = null; }
      } else if (F.state === 'out') {
        if (!F.target) F.target = pickTarget(F) || F.door.clone();
        if (steer(F, F.target, b.speed, dt) < 0.15) F.target = null;
        if (F.t <= 0) { F.state = 'back'; F.goal = F.door.clone(); F.t = 0; }
      } else if (F.state === 'back') {
        // home again; near the mouth (or after a while of trying) it lines up and goes in
        const d = steer(F, F.goal, b.speed * 0.8, dt);
        if (d < 0.12 || (F.t < -12 && d < 0.35)) { F.state = 'enter'; F.atDoor = false; }
      } else if (F.state === 'enter') {
        // first to the cave mouth, then straight in along the checked way (no look-ahead: the way is known to fit)
        if (!F.atDoor && F.pos.distanceTo(F.door) < 0.02) F.atDoor = true;
        const goal = F.atDoor ? F.home : F.door;
        const to = goal.clone().sub(F.pos), len = to.length(), dist = F.atDoor ? len : 1;
        F.yaw += wrap(Math.atan2(-to.z, to.x) - F.yaw) * Math.min(1, dt * 1.5);
        F.pos.addScaledVector(to.normalize(), Math.min(len, b.speed * 0.5 * dt)); F.speed = b.speed * 0.4;
        if (dist < 0.03) { F.state = 'home'; F.t = 8 + F.rnd() * 10; }
      } else { F.state = 'home'; F.t = 4 + F.rnd() * 6; }
    } else {
      if (!F.target) { F.target = pickTarget(F); F.dwell = b.mode === 'rock' ? 1.5 + F.rnd() * 3 : 0; }
      if (F.target) {
        const dist = steer(F, F.target, b.speed * (0.8 + 0.4 * Math.sin(uTime.value * 0.1 + F.idx)), dt);
        if (dist < Math.max(0.12, F.len * 0.5)) {
          // the rock pickers stop for a moment at the rock (as if nibbling sponge), then go on
          if (F.dwell > 0) { F.dwell -= dt; F.speed *= 1 - Math.min(1, dt * 2); }
          else F.target = null;
        }
      }
    }
    place(F);
    // animation: Swim when moving, Breathe (hover) when slow; the clock advances by speed (no phase jumps)
    const rel = F.speed / F.len;
    const w = THREE.MathUtils.smoothstep(rel, 0.12, 0.5);
    F.swim.setEffectiveWeight(w); F.rest.setEffectiveWeight(1 - w);
    F.swim.setEffectiveTimeScale(0.55 + 1.1 * Math.min(rel, 1)); F.rest.setEffectiveTimeScale(F.paused ? 0.6 : 0.9);
    F.mixer.update(dt);
  }
  function place(F) {
    F.root.position.copy(F.pos);
    F.root.rotation.set(F.roll, F.yaw, F.pitch, 'YZX');
  }

  // ---------- water surface (reflection / refraction in standard mode) ----------
  let surface, rtRefr, rtRefl, reflCam, surfRes;
  function buildWater() {
    const res = new THREE.Vector2();
    if (STD) { rtRefr = new THREE.WebGLRenderTarget(2, 2, { depthBuffer: true, type: THREE.HalfFloatType }); rtRefl = new THREE.WebGLRenderTarget(2, 2, { depthBuffer: true, type: THREE.HalfFloatType }); reflCam = camera.clone(); }
    const mat = new THREE.ShaderMaterial({
      transparent: !STD, side: THREE.DoubleSide, depthWrite: true,
      uniforms: { uTime, uRefr: { value: STD ? rtRefr.texture : null }, uRefl: { value: STD ? rtRefl.texture : null },
        uReflVP: { value: new THREE.Matrix4() }, uRes: { value: res }, uUseRT: { value: STD ? 1 : 0 },
        uTint: { value: new THREE.Color(0x2a86c0) }, uSky: { value: new THREE.Color(0xc0e2ff) }, uHalf: { value: new THREE.Vector2(W / 2, D / 2) } },
      vertexShader: `
        uniform float uTime; uniform mat4 uReflVP; uniform vec2 uHalf; varying vec3 vW; varying vec4 vReflClip; varying vec3 vN;
        float wave(vec2 p, float t){ return 0.004*sin(p.x*6.5+t*1.1) + 0.0035*sin(p.y*7.6-t*0.95+p.x*1.4) + 0.002*sin((p.x+p.y)*15.+t*1.7) + 0.001*sin(p.x*29.-p.y*23.+t*2.5); }
        void main(){
          vec4 w = modelMatrix * vec4(position,1.); float e = 0.004;
          float fadeE = smoothstep(0.0, 0.08, min(uHalf.x - abs(w.x), uHalf.y - abs(w.z)));
          float h = fadeE*wave(w.xz,uTime), hx = fadeE*wave(w.xz+vec2(e,0.),uTime), hz = fadeE*wave(w.xz+vec2(0.,e),uTime);
          w.y += h; vN = normalize(vec3(-(hx-h)/e, 1., -(hz-h)/e));
          vW = w.xyz; vReflClip = uReflVP * w; gl_Position = projectionMatrix * viewMatrix * w;
        }`,
      fragmentShader: `
        uniform sampler2D uRefr; uniform sampler2D uRefl; uniform vec2 uRes; uniform float uUseRT;
        uniform vec3 uTint; uniform vec3 uSky; uniform vec2 uHalf;
        varying vec3 vW; varying vec4 vReflClip; varying vec3 vN;
        void main(){
          vec3 V = normalize(cameraPosition - vW); bool above = cameraPosition.y > vW.y; vec3 N = above ? vN : -vN;
          float cosT = clamp(abs(dot(V, N)), 0., 1.);
          vec2 sUV = gl_FragCoord.xy / uRes; vec2 off = vN.xz * 0.03;
          vec3 refr = uUseRT > .5 ? texture2D(uRefr, clamp(sUV + off, 0.001, .999)).rgb : uTint;
          vec3 col;
          if (above) { float fres = 0.02 + 0.6 * pow(1. - cosT, 5.); col = mix(refr * mix(vec3(1.), uTint, .2), uSky * 0.35, fres); }
          else {
            vec2 rUV = vReflClip.xy / vReflClip.w * .5 + .5;
            vec3 refl = uUseRT > .5 ? texture2D(uRefl, clamp(rUV + off, 0.001, .999)).rgb : uTint * 0.6;
            float tir = 1. - smoothstep(0.6, 0.72, cosT);
            col = mix(mix(refr, uSky, .25), refl * .95, max(tir, 0.25));
          }
          vec3 Ld = normalize(vec3(0.1, 1., 0.2)); float spec = pow(max(dot(reflect(-Ld, vN), V), 0.), 220.);
          col += spec * mix(0.5, 0.06, cosT);
          vec2 edge = uHalf - abs(vW.xz); col += 0.18 * (1. - smoothstep(0.0, 0.02, min(edge.x, edge.y)));
          gl_FragColor = vec4(col, uUseRT > .5 ? 1. : 0.35 + 0.45 * (1. - cosT));
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    });
    surface = new THREE.Mesh(new THREE.PlaneGeometry(W - 0.004, D - 0.004, STD ? 200 : 100, STD ? 60 : 30), mat);
    surface.rotation.x = -Math.PI / 2; surface.position.y = WL; surface.renderOrder = 3; scene.add(surface);
    return res;
  }

  // ---------- camera & views ----------
  const controls = new THREE.OrbitControls(camera, canvas);
  controls.enableDamping = true; controls.minDistance = 0.6; controls.maxDistance = 16;
  controls.maxPolarAngle = Math.PI * 0.64; controls.target.set(0, 0.95, 0);
  function fitDistance(margin = 1.04) {
    const vFov = THREE.MathUtils.degToRad(camera.fov), hFov = 2 * Math.atan(Math.tan(vFov / 2) * camera.aspect);
    return Math.max((W / 2 * margin) / Math.tan(hFov / 2) + D / 2, (H / 2 * margin) / Math.tan(vFov / 2) + D / 2);
  }
  const VIEWS = {
    front: () => [[0, H * 0.5, fitDistance()], [0, H * 0.47, 0]],
    oblique: () => { const d = fitDistance(1.05); return [[-d * 0.55, H * 0.5 + d * 0.3, d * 0.8], [0.15, H * 0.35, -0.1]]; },
    top: () => [[0, fitDistance(1.05) * 0.85 + WL, 0.01], [0, 0, 0]],
  };
  function setView(n) { stopWatching(); const [p, t] = VIEWS[n](); camera.position.set(...p); controls.target.set(...t); controls.update(); }

  // ---------- watch one fish ----------
  let watch = null;
  function startWatching(id) {
    const F = fishes.find(f => f.id === id); if (!F) return;
    if (mode === 'edit') setMode('view');
    const portrait = Math.max(1, 0.9 / camera.aspect), dist = Math.max(0.7, F.len * 3.4) * portrait;
    // from the front glass side of the fish, a little above and to the side
    const p = F.pos.clone();
    camera.position.set(p.x + dist * 0.25, p.y + dist * 0.12, Math.min(p.z + dist, D / 2 + dist)); controls.target.copy(p); controls.update();
    watch = F; F.paused = false; $('info-pause').setAttribute('aria-pressed', 'false'); $('info-pause').textContent = '止める';
    const I = F.cfg.info;
    $('info-name').textContent = I[0]; $('info-sci').textContent = I[1]; $('info-text').textContent = I[2];
    $('info').hidden = false; $('info').classList.remove('open'); $('watch-select').value = id;
    controls.minDistance = 0.2;
  }
  function stopWatching() {
    if (watch) watch.paused = false;
    watch = null; $('info').hidden = true; $('watch-select').value = ''; controls.minDistance = 0.6;
  }
  function followWatched() {
    if (!watch) return;
    const d = watch.pos.clone().sub(controls.target).multiplyScalar(0.1);
    camera.position.add(d); controls.target.add(d);
    camera.position.y = Math.max(camera.position.y, 0.15);
  }
  $('watch-select').addEventListener('change', e => { if (e.target.value) startWatching(e.target.value); else setView('front'); });
  $('info-close').addEventListener('click', () => setView('front'));
  $('info-next').addEventListener('click', () => { const i = fishes.indexOf(watch); startWatching(fishes[(i + 1) % fishes.length].id); });
  $('info-pause').addEventListener('click', e => { if (!watch) return; watch.paused = !watch.paused; e.target.setAttribute('aria-pressed', String(watch.paused)); e.target.textContent = watch.paused ? '動かす' : '止める'; });
  $('info-text').addEventListener('click', () => $('info').classList.toggle('open'));
  document.querySelectorAll('[data-view]').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));

  function resize() {
    const r = stage.getBoundingClientRect();
    const size = LIB.aquariumDrawingSize(quality, r.width, r.height, devicePixelRatio);
    renderer.setPixelRatio(size.pixelRatio); renderer.setSize(size.cssWidth, size.cssHeight, false);
    camera.aspect = size.cssWidth / size.cssHeight; camera.fov = camera.aspect < 1 ? 50 : 34; camera.updateProjectionMatrix();
    if (rtRefr) { rtRefr.setSize(size.drawingWidth >> 1, size.drawingHeight >> 1); rtRefl.setSize(size.drawingWidth >> 1, size.drawingHeight >> 1); }
    surfRes?.set(size.drawingWidth, size.drawingHeight);
    if (specks) specks.material.uniforms.uScale.value = size.drawingHeight * 0.0011;
  }

  // ---------- editing ----------
  let mode = 'view', selected = null, drag = null;
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), hit = new THREE.Vector3();
  const ring = new THREE.Mesh(new THREE.RingGeometry(1, 1.04, 64), new THREE.MeshBasicMaterial({ color: 0x7cc6ef, transparent: true, opacity: .9, depthTest: false, fog: false }));
  ring.rotation.x = -Math.PI / 2; ring.renderOrder = 6; ring.visible = false; scene.add(ring);
  function setMode(m) {
    mode = m; document.body.dataset.mode = m;
    $('mode-view').setAttribute('aria-pressed', m === 'view'); $('mode-edit').setAttribute('aria-pressed', m === 'edit');
    $('edit-panel').hidden = m !== 'edit';
    if (m === 'view') select(null); else { stopWatching(); updateAllButtons(); }
  }
  $('mode-view').addEventListener('click', () => setMode('view'));
  $('mode-edit').addEventListener('click', () => setMode('edit'));
  function select(id) { selected = id; ring.visible = !!id; $('obj-select').value = id || ''; updatePanel(); }
  function updateAllButtons() {
    if (!state) return;
    const cols = new Set(state.snapshot().objects.map(o => o.colorId));
    document.querySelectorAll('[data-all]').forEach(b => b.setAttribute('aria-pressed', String(cols.size === 1 && cols.has(b.dataset.all))));
  }
  function updatePanel() {
    updateAllButtons();
    if (!selected || !state) { $('obj-controls').hidden = true; return; }
    const o = objOf(selected), s = stones.get(selected);
    $('obj-controls').hidden = false;
    $('pos-x').value = Math.round(o.position[0] * 100); $('pos-z').value = Math.round(o.position[2] * 100); $('pos-y').value = Math.round(o.position[1] * 100);
    $('rot-y').value = Math.round(THREE.MathUtils.radToDeg(wrap(o.rotation[1])));
    document.querySelectorAll('[data-color]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.color === o.colorId)));
    ring.scale.setScalar(Math.max(s.radii[0], s.radii[2]) * 1.2 + 0.03); ring.position.set(o.position[0], ground(o.position[0], o.position[2]) + 0.01, o.position[2]);
  }
  const clampX = (v, s) => THREE.MathUtils.clamp(v, -W / 2 + s.radii[0] * 0.8, W / 2 - s.radii[0] * 0.8);
  const clampZ = (v, s) => THREE.MathUtils.clamp(v, -D / 2 + s.radii[2] * 0.8, D / 2 - s.radii[2] * 0.8);
  function setTransform(id, x, y, z, ry) {
    const s = stones.get(id);
    state.setTransform(id, { position: [clampX(x, s), THREE.MathUtils.clamp(y, 0, WL - SAND - s.radii[1]), clampZ(z, s)], rotation: [0, ry, 0] });
    applyLayout(); updatePanel();
  }
  $('obj-select').addEventListener('change', e => select(e.target.value || null));
  for (const [inp, f] of [['pos-x', (o, v) => [v / 100, o.position[1], o.position[2], o.rotation[1]]], ['pos-z', (o, v) => [o.position[0], o.position[1], v / 100, o.rotation[1]]],
    ['pos-y', (o, v) => [o.position[0], v / 100, o.position[2], o.rotation[1]]], ['rot-y', (o, v) => [o.position[0], o.position[1], o.position[2], THREE.MathUtils.degToRad(v)]]])
    $(inp).addEventListener('input', e => { if (!selected) return; setTransform(selected, ...f(objOf(selected), Number(e.target.value))); save(); });
  document.querySelectorAll('[data-color]').forEach(b => b.addEventListener('click', () => { if (!selected) return; state.setStoneColor(selected, b.dataset.color); applyLayout(); updatePanel(); save(); }));
  document.querySelectorAll('[data-all]').forEach(b => b.addEventListener('click', () => { state.setAllStoneColors(b.dataset.all); applyLayout(); updatePanel(); save(); flash('すべての石を「' + L.palette[b.dataset.all] + '」にしました'); }));
  $('reset').addEventListener('click', () => { state.restoreDefault(); applyLayout(); updatePanel(); save(); flash('最初の配置と石灰藻に戻しました'); });
  function flash(text) { const n = $('toast'); n.textContent = text; n.hidden = false; clearTimeout(flash.t); flash.t = setTimeout(() => n.hidden = true, 2200); }

  function setNdc(ev) { const r = canvas.getBoundingClientRect(); ndc.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1); ray.setFromCamera(ndc, camera); }
  function pickStone() {
    const h = ray.intersectObjects([...stones.values()].map(s => s.mesh), false)[0];
    return h ? { id: h.object.userData.id, point: h.point } : null;
  }
  function pickFish() {
    // nearest fish whose body (a sphere around the root) the ray passes, unless a stone is in front of it
    const rockHit = ray.intersectObjects([...stones.values()].map(s => s.mesh), false)[0];
    let best = null;
    for (const F of fishes) {
      const d = ray.ray.distanceSqToPoint(F.pos), r = F.len * 0.5;
      if (d > r * r) continue;
      const along = F.pos.clone().sub(ray.ray.origin).dot(ray.ray.direction);
      if (rockHit && rockHit.distance < along - r) continue;
      if (!best || along < best.along) best = { F, along };
    }
    return best ? best.F.id : null;
  }
  let downAt = null;
  canvas.addEventListener('pointerdown', ev => {
    downAt = { x: ev.clientX, y: ev.clientY, t: performance.now() };
    if (mode !== 'edit') return;
    setNdc(ev); const p = pickStone(); if (!p) return;
    select(p.id);
    const o = objOf(p.id);
    plane.constant = -p.point.y; ray.ray.intersectPlane(plane, hit);
    drag = { id: p.id, dx: o.position[0] - hit.x, dz: o.position[2] - hit.z, pointer: ev.pointerId };
    controls.enabled = false; canvas.setPointerCapture(ev.pointerId);
  });
  canvas.addEventListener('pointermove', ev => {
    if (!drag || ev.pointerId !== drag.pointer) return;
    setNdc(ev); if (!ray.ray.intersectPlane(plane, hit)) return;
    const o = objOf(drag.id); setTransform(drag.id, hit.x + drag.dx, o.position[1], hit.z + drag.dz, o.rotation[1]);
  });
  const endDrag = ev => {
    if (drag && ev.pointerId === drag.pointer) { drag = null; controls.enabled = true; save(); }
    if (mode === 'view' && downAt && Math.hypot(ev.clientX - downAt.x, ev.clientY - downAt.y) < 8 && performance.now() - downAt.t < 500) {
      setNdc(ev); const k = pickFish(); if (k) startWatching(k);
    }
    downAt = null;
  };
  canvas.addEventListener('pointerup', endDrag); canvas.addEventListener('pointercancel', () => { drag = null; controls.enabled = true; downAt = null; });

  // ---------- loop ----------
  const clock = new THREE.Clock(); let acc = 0, t = 0;
  const frameMin = 1 / quality.fps, tmpTarget = new THREE.Vector3();
  const underWater = [new THREE.Plane(new THREE.Vector3(0, -1, 0), WL)];
  function renderWaterPasses() {
    surface.visible = false; ring.visible = false;
    renderer.setRenderTarget(rtRefr); renderer.render(scene, camera);
    reflCam.copy(camera); reflCam.position.set(camera.position.x, 2 * WL - camera.position.y, camera.position.z);
    tmpTarget.copy(controls.target); tmpTarget.y = 2 * WL - tmpTarget.y;
    reflCam.up.set(0, 1, 0); reflCam.lookAt(tmpTarget); reflCam.updateMatrixWorld();
    surface.material.uniforms.uReflVP.value.multiplyMatrices(reflCam.projectionMatrix, reflCam.matrixWorldInverse);
    // only what is under water can be reflected by the underside of the surface
    renderer.clippingPlanes = underWater;
    renderer.setRenderTarget(rtRefl); renderer.render(scene, reflCam);
    renderer.clippingPlanes = [];
    renderer.setRenderTarget(null); surface.visible = true; ring.visible = !!selected;
  }
  let paused = false;
  function step(dt) {
    t += dt; uTime.value = t;
    for (const F of fishes) updateFish(F, dt);
    if (rays.length) { const v = camera.position.clone().sub(controls.target).normalize(); rays[0].material.uniforms.uSide.value = THREE.MathUtils.smoothstep(1 - Math.abs(v.y), 0.25, 0.75); }
    for (const r of rays) { r.rotation.y = Math.atan2(camera.position.x - r.position.x, camera.position.z - r.position.z); r.rotation.z = r.userData.lean + 0.04 * Math.sin(t * 0.2 + r.position.x * 3); }
  }
  function frame(dt) {
    step(dt); followWatched(); controls.update();
    if (STD && surface) renderWaterPasses();
    renderer.render(scene, camera);
  }
  function loop() {
    requestAnimationFrame(loop);
    if (document.hidden || paused) { clock.getDelta(); return; }
    const d = Math.min(clock.getDelta(), 0.1); acc += d;
    if (acc < frameMin * 0.95) return;
    const dt = Math.min(acc, 0.1); acc = 0; frame(dt);
  }
  window.__aquarium = {
    setView, scene, fishes, stones, rockAt, fits, get state() { return state; },
    pause(on) { paused = on; }, watch: startWatching, setMode, select, setTransform,
    cam(p, tgt) { camera.position.set(...p); controls.target.set(...tgt); controls.update(); },
    tick(n) { for (let k = 0; k < n; k++) step(1 / 30); },
    advance(sec) { for (let k = 0; k < Math.round(sec * 30); k++) step(1 / 30); followWatched(); controls.update(); if (STD && surface) renderWaterPasses(); renderer.render(scene, camera); },
    render() { controls.update(); if (STD && surface) renderWaterPasses(); renderer.render(scene, camera); },
  };

  // ---------- start ----------
  (async () => {
    try {
      say('水槽を準備しています…');
      await buildTank();
      await buildRockMaterials();
      for (const o of L.stones) makeStone(o);
      const restored = initState();
      const sel = $('obj-select');
      for (const o of L.stones) sel.append(new Option(o.label, o.id));
      applyLayout();
      if (restored) flash('前回の配置を読み込みました');
      surfRes = buildWater();
      resize(); setView('front'); addEventListener('resize', resize);
      const ws = $('watch-select');
      for (const [i, f] of L.fish.entries()) {
        say(`魚を呼んでいます…（${i + 1}/${L.fish.length}）`);
        await addFish(f, i);
        ws.append(new Option(f.info[0], f.id));
      }
      status.hidden = true; window.__aquarium.ready = true;
      loop();
    } catch (e) {
      console.error(e);
      say('読み込みに失敗しました。通信状態を確かめて再読み込みしてください。（' + (e.message || e) + '）', true);
    }
  })();
  setMode('view');
})();
