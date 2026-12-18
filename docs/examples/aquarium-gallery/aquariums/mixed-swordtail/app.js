/* ミックスソードテール水槽 — three.js r170 (window.THREE) + AquariumLib (aquarium-state / mobile-quality / fish-watch).
   Assets come from window.AQUARIUM_ASSETS: relative URLs (published page) or data: URIs (offline file).
   Units: metres. Tank centre on the floor at the origin, front glass +z, left -x.
   Fish: swordtails whose shapes are built from side-view photos (fish/*.json grids) and textured with the same photos.
   Tank, stones, plants and water are carried over from the earlier oranda tank. */
(() => {
  'use strict';
  const A = window.AQUARIUM_ASSETS, LIB = window.AquariumLib;
  const $ = id => document.getElementById(id);
  const status = $('status');
  const say = (text, retry) => {
    status.hidden = false; status.querySelector('p').textContent = text;
    status.querySelector('button').hidden = !retry;
    $('to-light').hidden = !retry;                    // whenever something failed, offer the light mode
  };
  status.querySelector('button').addEventListener('click', () => location.reload());

  // ---------- quality ----------
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* storage unavailable: keep running */ } },
  };
  const QUALITY_KEY = 'mixed-swordtail:quality', TRY_KEY = 'mixed-swordtail:quality-trying';
  let requested = store.get(QUALITY_KEY) || 'auto';
  // A standard-quality start that never finished (the phone ran out of GPU memory and the tab crashed or froze) leaves
  // TRY_KEY behind: the next visit starts in light mode instead of failing again.
  let fellBack = false;
  if (store.get(TRY_KEY) === 'standard' && requested !== 'light') { requested = 'light'; store.set(QUALITY_KEY, 'light'); fellBack = true; }
  store.set(TRY_KEY, '');
  const goLight = () => { store.set(QUALITY_KEY, 'light'); store.set(TRY_KEY, ''); location.reload(); };
  $('to-light').addEventListener('click', goLight);
  const quality = LIB.chooseAquariumQuality({
    userAgent: navigator.userAgent, userAgentMobile: navigator.userAgentData?.mobile,
    maxTouchPoints: navigator.maxTouchPoints, coarsePointer: matchMedia('(pointer:coarse)').matches,
    requestedQuality: requested,
  });
  $('quality').value = requested;
  $('quality').addEventListener('change', e => { store.set(QUALITY_KEY, e.target.value); store.set(TRY_KEY, ''); location.reload(); });
  $('quality-now').textContent = quality.name === 'light' ? '軽量で表示中' : '標準で表示中';
  const STD = quality.name === 'standard';
  if (STD) store.set(TRY_KEY, 'standard');            // cleared once the tank has drawn a few seconds without trouble
  // a standard start that is still not ready after 25 s: offer the light mode right away
  const slowTimer = STD ? setTimeout(() => { if (!status.hidden) { say('標準表示の準備に時間がかかっています。この端末では軽量表示をおすすめします。', true); } }, 25000) : 0;

  // ---------- renderer ----------
  const canvas = $('view'), stage = $('stage');
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  } catch (e) {
    say('この端末・ブラウザでは3D表示（WebGL）を開始できませんでした。別のブラウザで開くか、ほかのアプリを閉じてから再読み込みしてください。', true);
    return;
  }
  canvas.addEventListener('webglcontextlost', e => {
    e.preventDefault();
    if (STD) { store.set(QUALITY_KEY, 'light'); store.set(TRY_KEY, ''); }   // next start is light even if the user just reloads
    say(STD ? '標準表示では描画が中断されました（メモリー不足など）。次回から軽量表示で開きます。' : '画面の描画が中断されました（メモリー不足など）。再読み込みしてください。', true);
  });
  const ROOM = 0x10222a, WATER = 0x2f6070;
  renderer.setClearColor(ROOM, 1);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.18;
  if (STD) { renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; }
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(34, 1, 0.01, 10);
  scene.add(new THREE.HemisphereLight(0xeaf6ff, 0x6a5c48, 1.75));
  const fill = new THREE.DirectionalLight(0xcfe6ff, 0.75); fill.position.set(0, 0.3, 1); scene.add(fill);   // room light through the front glass
  const sun = new THREE.DirectionalLight(0xfffbf2, 3.4);       // aquarium LED above the water
  sun.position.set(0.05, 0.9, 0.12); sun.target.position.set(0, 0, 0); scene.add(sun, sun.target);
  if (STD) {
    sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 5; sun.shadow.bias = -0.0008;
    Object.assign(sun.shadow.camera, { left: -0.34, right: 0.34, top: 0.2, bottom: -0.2, near: 0.3, far: 1.2 });
  }

  // ---------- tank ----------
  const L = A.layout, cm = 0.01;
  const W = L.tank.w * cm, D = L.tank.d * cm, H = L.tank.h * cm, WL = L.tank.water * cm;
  const ground = (x, z) => { const t = (D / 2 - z) / D; return 0.03 + 0.03 * t * t; };

  const uniformsCommon = { uTime: { value: 0 }, uCaustic: { value: STD ? 0.9 : 0.6 } };
  const loader = new THREE.TextureLoader();
  const tex = (url, { repeat, srgb = true } = {}) => new Promise((ok, fail) => loader.load(url, t => {
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); }
    t.anisotropy = STD ? 8 : 2; ok(t);
  }, undefined, () => fail(new Error('画像を読み込めませんでした: ' + url))));

  // Caustics: bright wandering network from the rippled surface, fading with depth.
  const CAUSTIC = `
    uniform float uTime; uniform float uCaustic; varying vec3 vWorldC;
    float causticAt(vec2 p, float t){
      vec2 q = p * 150.; vec2 i = q; float c = 1.; const float inten = .005;
      for (int n = 0; n < 4; n++) {
        float tt = t * 0.32 * (1. - (3.5 / float(n + 1)));
        i = q + vec2(cos(tt - i.x) + sin(tt + i.y), sin(tt - i.y) + cos(tt + i.x));
        c += 1. / length(vec2(q.x / (sin(i.x + tt) / inten), q.y / (cos(i.y + tt) / inten)));
      }
      c /= 4.; c = 1.17 - pow(c, 1.4);
      return clamp(pow(abs(c), 8.), 0., 1.6);
    }
`
  function injectCaustics(sh, mapChunk = '#include <map_fragment>') {
    Object.assign(sh.uniforms, uniformsCommon);
    sh.vertexShader = 'varying vec3 vWorldC;\n' + sh.vertexShader.replace('#include <worldpos_vertex>',
      '#include <worldpos_vertex>\nvWorldC = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = CAUSTIC + sh.fragmentShader.replace(mapChunk, `${mapChunk}
      float cDepth = clamp((${WL.toFixed(4)} - vWorldC.y) / ${WL.toFixed(4)}, 0., 1.);
      diffuseColor.rgb *= 1. + uCaustic * causticAt(vWorldC.xz, uTime) * (1. - 0.45*cDepth);`);
  }
  const withCaustics = (material, key) => { material.onBeforeCompile = sh => injectCaustics(sh); material.customProgramCacheKey = () => key; return material; };

  async function buildTank() {
    const [gravelT, gravelN] = await Promise.all([
      tex(A.textures['gravel-oiso'], { repeat: [3.2, 1.6] }), tex(A.textures['gravel-oiso-n'], { repeat: [3.2, 1.6], srgb: false })]);
    const [gravelH, sideT] = await Promise.all([tex(A.textures['gravel-oiso-h'], { repeat: [3.2, 1.6], srgb: false }), tex(A.textures['gravel-side'], { repeat: [2, 1] })]);
    // back screen: plain black, one-sided, facing the front (seen through the back glass from behind: hidden)
    const bg = new THREE.Mesh(new THREE.PlaneGeometry(W, H), new THREE.MeshBasicMaterial({ color: 0x000000, side: THREE.FrontSide, toneMapped: false }));
    bg.position.set(0, H / 2, -D / 2 - 0.003); scene.add(bg);
    // gravel bed: top surface + sides + bottom (closed, opaque)
    const gm = new THREE.MeshStandardMaterial({ map: gravelT, normalMap: gravelN, normalScale: new THREE.Vector2(1.4, 1.4), roughness: 0.8 });
    // parallax (pebbles stand out when seen at a slant) + large-scale colour drift so the tile repeat does not show
    gm.onBeforeCompile = sh => {
      injectCaustics(sh);
      sh.fragmentShader = sh.fragmentShader.replace('diffuseColor.rgb *= 1. + uCaustic *', 'diffuseColor.rgb *= 1. + 0.6 * uCaustic *');
      sh.uniforms.uHeight = { value: gravelH };
      const PUV = `vec2 pUv = vMapUv;
        {
          vec3 Vw = normalize(cameraPosition - vWorldC);
          vec2 dir = vec2(Vw.x, -Vw.z) / max(Vw.y, 0.25);
          for (int i = 0; i < ${STD ? 4 : 2}; i++) { float hh = texture2D(uHeight, pUv).r; pUv = vMapUv + dir * (hh - 0.55) * 0.006; }
        }`;
      sh.fragmentShader = 'uniform sampler2D uHeight;\n' + sh.fragmentShader
        .replace('#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>\n' + PUV)
        .replace('#include <map_fragment>', THREE.ShaderChunk.map_fragment.replace(/vMapUv/g, 'pUv') + `
          float drift = 0.5 + 0.5 * sin(vWorldC.x * 13. + 1.7) * sin(vWorldC.z * 17. + 0.4) * sin((vWorldC.x - vWorldC.z) * 7.);
          diffuseColor.rgb *= 0.86 + 0.28 * drift;`)
        .replace('#include <normal_fragment_maps>', THREE.ShaderChunk.normal_fragment_maps.replace(/vNormalMapUv/g, 'pUv'));
      // caustics already applied above; injectCaustics added its own after map_fragment, which we replaced
    };
    gm.customProgramCacheKey = () => 'gravel-pom';
    const g = new THREE.PlaneGeometry(W - 0.001, D - 0.001, 120, 60); g.rotateX(-Math.PI / 2);
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), z = p.getZ(i);
      p.setY(i, ground(x, z) + 0.0012 * Math.sin(x * 83 + 1.3) * Math.cos(z * 97) + 0.0008 * Math.sin(x * 211 + z * 173));
    }
    g.computeVertexNormals();
    const floor = new THREE.Mesh(g, gm); floor.receiveShadow = STD; scene.add(floor);
    const sideMat = { map: sideT };     // photo of the gravel layer seen through the front glass
    const skirt = (x0, z0, x1, z1) => {               // vertical strip from the floor of the tank up to the bed surface
      const n = 60, pos = [], uv = [], idx = [];
      for (let i = 0; i <= n; i++) {
        const t = i / n, x = x0 + (x1 - x0) * t, z = z0 + (z1 - z0) * t;
        pos.push(x, 0, z, x, ground(x, z), z); uv.push(t * (Math.abs(x1 - x0) + Math.abs(z1 - z0)) / W, 0, t * (Math.abs(x1 - x0) + Math.abs(z1 - z0)) / W, ground(x, z) / 0.06);
        if (i < n) { const a = i * 2; idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); }
      }
      const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      sg.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); sg.setIndex(idx); sg.computeVertexNormals();
      scene.add(new THREE.Mesh(sg, new THREE.MeshStandardMaterial({ map: sideMat.map, roughness: 0.9, side: THREE.DoubleSide })));
    };
    const hx = W / 2 - 0.0005, hz = D / 2 - 0.0005;
    skirt(-hx, hz, hx, hz); skirt(hx, -hz, -hx, -hz); skirt(-hx, -hz, -hx, hz); skirt(hx, hz, hx, -hz);
    const bottom = new THREE.Mesh(new THREE.PlaneGeometry(W, D), new THREE.MeshStandardMaterial({ color: 0x1c1b19, roughness: 1 }));
    bottom.rotation.x = Math.PI / 2; bottom.position.y = 0.0002; scene.add(bottom);
    // glass panes, black trim at top and bottom (frame), cabinet below
    const glassMat = new THREE.MeshPhysicalMaterial({ color: 0xdff2f2, transparent: true, opacity: 0.07, roughness: 0.05, depthWrite: false, side: THREE.DoubleSide });
    for (const [w, h, x, y, z, ry] of [[W, H, 0, H / 2, D / 2, 0], [D, H, -W / 2, H / 2, 0, Math.PI / 2], [D, H, W / 2, H / 2, 0, Math.PI / 2]]) {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), glassMat); m.position.set(x, y, z); m.rotation.y = ry; m.renderOrder = 4; scene.add(m);
    }
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(W, H, D)), new THREE.LineBasicMaterial({ color: 0x6f8c93, transparent: true, opacity: 0.7 }));
    edges.position.y = H / 2; scene.add(edges);
    const trim = new THREE.MeshStandardMaterial({ color: 0x0d0f11, roughness: 0.5 });
    for (const y of [0.006, H - 0.004]) {
      for (const [w, d, x, z] of [[W + 0.004, 0.004, 0, D / 2], [W + 0.004, 0.004, 0, -D / 2], [0.004, D, -W / 2, 0], [0.004, D, W / 2, 0]]) {
        const b = new THREE.Mesh(new THREE.BoxGeometry(w, y < 0.01 ? 0.012 : 0.008, d), trim); b.position.set(x, y, z); scene.add(b);
      }
    }
    const cab = new THREE.Mesh(new THREE.BoxGeometry(W + 0.06, 0.05, D + 0.06), new THREE.MeshStandardMaterial({ color: 0x24201c, roughness: 0.7 }));
    cab.position.y = -0.025; scene.add(cab);
    for (const o of [edges, cab]) o.material.fog = false;
    trim.fog = false; glassMat.fog = false;
    buildWaterLife();
    if (STD) scatterPebbles(gravelT);
  }

  // ---------- loose 3D pebbles on the bed (standard quality): colours picked from the gravel photo ----------
  function scatterPebbles(gravelT) {
    const img = gravelT.image, c = document.createElement('canvas'); c.width = c.height = 64;
    const g = c.getContext('2d'); g.drawImage(img, 0, 0, 64, 64); const px = g.getImageData(0, 0, 64, 64).data;
    const geo = new THREE.IcosahedronGeometry(1, 2);
    const p = geo.attributes.position, v = new THREE.Vector3();
    for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); v.y *= 0.62; v.multiplyScalar(1 + 0.06 * Math.sin(v.x * 5 + v.z * 3)); p.setXYZ(i, v.x, v.y, v.z); }
    geo.computeVertexNormals();
    const mat = new THREE.MeshStandardMaterial({ roughness: 0.55, metalness: 0 });
    mat.onBeforeCompile = sh => { injectCaustics(sh, '#include <color_fragment>'); sh.fragmentShader = sh.fragmentShader.replace('diffuseColor.rgb *= 1. + uCaustic *', 'diffuseColor.rgb *= 1. + 0.45 * uCaustic *'); };
    mat.customProgramCacheKey = () => 'pebble';
    const N = 5200, mesh = new THREE.InstancedMesh(geo, mat, N), m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), col = new THREE.Color();
    const rnd = seeded('pebbles');
    for (let i = 0; i < N; i++) {
      const front = i < 2600;                    // half of them along the front glass, where you look closest
      const x = (rnd() - 0.5) * (W - 0.006), z = front ? D / 2 - 0.003 - rnd() * 0.07 : (rnd() - 0.5) * (D - 0.006);
      const r = 0.0011 + rnd() * rnd() * 0.0014;
      q.setFromEuler(new THREE.Euler(rnd() * 0.5, rnd() * 6.3, rnd() * 0.5));
      m4.compose(new THREE.Vector3(x, ground(x, z) + r * 0.15, z), q, new THREE.Vector3(r * (0.8 + rnd() * 0.5), r, r * (0.8 + rnd() * 0.5)));
      mesh.setMatrixAt(i, m4);
      const k = ((rnd() * 64) | 0) * 4 + ((rnd() * 64) | 0) * 256;
      col.setRGB(px[k] / 255, px[k + 1] / 255, px[k + 2] / 255, THREE.SRGBColorSpace).multiplyScalar(0.8); mesh.setColorAt(i, col);
    }
    mesh.receiveShadow = true; scene.add(mesh);
  }

  // ---------- in-water atmosphere: haze, suspended specks, light shafts ----------
  scene.fog = new THREE.FogExp2(0x6fa3b2, 0.2);          // slight blue-green haze: the back of the tank recedes
  let specks, shafts = []; const shaftSide = { value: 1 }, _camDir = new THREE.Vector3();   // shafts fade out when seen from above
  function buildWaterLife() {
    const c = document.createElement('canvas'); c.width = c.height = 32; const g = c.getContext('2d');
    const gr = g.createRadialGradient(16, 16, 0, 16, 16, 16); gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr; g.fillRect(0, 0, 32, 32);
    const n = STD ? 600 : 260, pos = new Float32Array(n * 3), seed = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const x = (Math.random() - .5) * (W - 0.02), z = (Math.random() - .5) * (D - 0.02);
      pos.set([x, ground(x, z) + 0.01 + Math.random() * (WL - ground(x, z) - 0.02), z], i * 3); seed[i] = Math.random() * 100;
    }
    const g2 = new THREE.BufferGeometry(); g2.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    specks = new THREE.Points(g2, new THREE.PointsMaterial({ size: 0.0016, map: new THREE.CanvasTexture(c), transparent: true, opacity: 0.55, depthWrite: false, color: 0xe6f4f2, fog: false }));
    specks.userData.seed = seed; specks.frustumCulled = false; scene.add(specks);
    // god rays: additive soft planes hanging from the surface, slowly drifting and flickering
    const rayMat = seed => new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
      uniforms: { uTime: uniformsCommon.uTime, uSeed: { value: seed }, uI: { value: STD ? 0.085 : 0.06 }, uSide: shaftSide },
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }',
      fragmentShader: `uniform float uTime; uniform float uSeed; uniform float uI; uniform float uSide; varying vec2 vUv;
        void main(){
          float x = vUv.x;
          float band = 0.5 + 0.5 * sin(x * 9. + uTime * 0.23 + uSeed) * sin(x * 23. - uTime * 0.17 + uSeed * 2.);
          float edge = smoothstep(0., .35, x) * smoothstep(1., .65, x);
          float flick = 0.65 + 0.35 * sin(uTime * 0.4 + uSeed * 3.1);
          float a = uI * uSide * band * edge * flick * pow(vUv.y, 1.6);
          gl_FragColor = vec4(vec3(0.85, 0.95, 1.0) * a, 1.);
        }`,
    });
    for (let k = 0; k < 9; k++) {
      const w = 0.05 + Math.random() * 0.06, h = WL - 0.03;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), rayMat(k * 1.7));
      m.position.set(-0.26 + k * 0.065 + (Math.random() - .5) * 0.02, WL - h / 2, (Math.random() - .5) * 0.16);
      m.rotation.set(0, (Math.random() - .5) * 0.8, 0.12 + (Math.random() - .5) * 0.1); m.renderOrder = 6; m.frustumCulled = false;
      scene.add(m); shafts.push(m);
    }
  }
  function updateWaterLife(t) {
    if (!specks) return;
    const p = specks.geometry.attributes.position, s = specks.userData.seed;
    for (let i = 0; i < p.count; i++) {
      const k = s[i];
      p.setX(i, p.getX(i) + 0.00003 * Math.sin(t * 0.3 + k));
      p.setY(i, p.getY(i) + 0.00002 * Math.sin(t * 0.21 + k * 1.3) - 0.000004);
      p.setZ(i, p.getZ(i) + 0.00002 * Math.cos(t * 0.27 + k));
      if (p.getY(i) < ground(p.getX(i), p.getZ(i)) + 0.004) p.setY(i, WL - 0.01);
    }
    p.needsUpdate = true;
  }

  // ---------- stones & plants (editable) ----------
  const editables = new Map();      // id -> {root, kind, radius, label, sink}
  let stoneMats;
  function seeded(id) { let h = 2166136261; for (const c of id) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return () => ((h = Math.imul(h ^ (h >>> 15), 2246822507) >>> 0) / 4294967296); }
  function stoneMaterial(map) {
    const m = new THREE.MeshStandardMaterial({ map, roughness: 0.82, color: 0xffffff });
    m.onBeforeCompile = sh => {
      Object.assign(sh.uniforms, uniformsCommon);
      sh.vertexShader = 'varying vec3 vObjP; varying vec3 vObjN; varying vec3 vWorldC;\n' + sh.vertexShader
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvObjP = position; vObjN = normal;')
        .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\nvWorldC = (modelMatrix * vec4(transformed, 1.0)).xyz;');
      // triplanar in object space: the stone skin stays put when the stone is moved or recoloured
      sh.fragmentShader = 'varying vec3 vObjP; varying vec3 vObjN;\n' + CAUSTIC + sh.fragmentShader.replace('#include <map_fragment>', `
        vec3 bw = pow(abs(normalize(vObjN)), vec3(4.)); bw /= (bw.x + bw.y + bw.z);
        vec3 P = vObjP * 0.75;
        vec4 tri = texture2D(map, P.zy) * bw.x + texture2D(map, P.xz) * bw.y + texture2D(map, P.xy) * bw.z;
        diffuseColor *= tri;
        diffuseColor.rgb *= 0.86 + 0.28 * smoothstep(-0.6, 0.9, normalize(vObjN).y);      // weathered tops lighter
        diffuseColor.rgb *= 1. + uCaustic * causticAt(vWorldC.xz, uTime) * smoothstep(-0.2, 0.6, normalize(vObjN).y);`);
    };
    m.customProgramCacheKey = () => 'stone-triplanar';
    return m;
  }
  // Angular mountain stone (same recipe as the approved layout image): a sphere cut by random planes, softened edges.
  function stoneGeometry(o) {
    const rnd = seeded(o.id), geo = new THREE.IcosahedronGeometry(1, STD ? 6 : 4), p = geo.attributes.position, v = new THREE.Vector3();
    const planes = [];
    for (let i = 0; i < 9; i++) planes.push([new THREE.Vector3(rnd() - 0.5, (rnd() - 0.5) * 0.6, rnd() - 0.5).normalize(), 0.72 + rnd() * 0.2]);
    const k = [rnd() * 9, rnd() * 9, rnd() * 9];
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i);
      for (const [n, d] of planes) { const t = v.dot(n); if (t > d) v.addScaledVector(n, -(t - d) * 0.85); }
      v.multiplyScalar(1 + 0.03 * Math.sin(v.x * 7 + k[0]) * Math.sin(v.y * 6 + k[1]) * Math.sin(v.z * 8 + k[2]) + 0.012 * Math.sin(v.x * 23 + v.z * 19 + k[0]));
      if (v.y < -0.55) v.y = -0.55 + (v.y + 0.55) * 0.2;
      p.setXYZ(i, v.x, v.y, v.z);
    }
    geo.deleteAttribute('uv');
    const merged = mergeByPosition(geo); merged.computeVertexNormals();
    return merged;
  }
  function mergeByPosition(geo) {               // weld the icosahedron's duplicated vertices so the normals are smooth
    const p = geo.attributes.position, map = new Map(), pos = [], idx = [];
    for (let i = 0; i < p.count; i++) {
      const key = `${p.getX(i).toFixed(5)},${p.getY(i).toFixed(5)},${p.getZ(i).toFixed(5)}`;
      let j = map.get(key); if (j === undefined) { j = pos.length / 3; map.set(key, j); pos.push(p.getX(i), p.getY(i), p.getZ(i)); }
      idx.push(j);
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); return g;
  }
  // Stones: four shapes the user made with Tripo in one generation (tall / crouch / mound / slab), cut apart and
  // simplified offline (tools/make_stones.py). Each layout stone uses one shape, scaled uniformly to its approved size.
  const STONE_SHAPE = { 'stone-1': 'tall', 'stone-2': 'crouch', 'stone-3': 'mound', 'stone-4': 'crouch', 'stone-5': 'mound', 'stone-6': 'slab', 'stone-7': 'slab' };
  let stoneShapes = {};
  async function loadStoneShapes() {
    const res = await fetch(A.stones); if (!res.ok) throw new Error('石のモデルを読み込めませんでした');
    const d = await res.json();
    for (const [k, v] of Object.entries(d.shapes)) {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(v.p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(v.n, 3));
      g.setAttribute('uv', new THREE.Float32BufferAttribute(v.uv, 2)); g.setIndex(v.i); g.computeBoundingSphere();
      stoneShapes[k] = { geo: g, size: v.size };
    }
  }
  function tripoStoneMaterial(map, normalMap, rmMap, warm) {
    const m = new THREE.MeshStandardMaterial({ map, normalMap, roughnessMap: rmMap, roughness: 1, metalness: 0 });
    m.onBeforeCompile = sh => {
      injectCaustics(sh);
      sh.fragmentShader = sh.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
        { float l = dot(diffuseColor.rgb, vec3(.3,.59,.11));
          diffuseColor.rgb = ${warm ? 'mix(vec3(l), diffuseColor.rgb, 0.12) * (0.32 + 0.35 * l)' : 'mix(vec3(l), diffuseColor.rgb, 0.42) * vec3(0.95, 0.98, 1.0)'}; }`);
    };
    m.customProgramCacheKey = () => 'stone-tripo-' + (warm ? 'black' : 'blue');
    return m;
  }
  function makeStone(o) {
    const shape = stoneShapes[STONE_SHAPE[o.id] || 'crouch'];
    const mesh = new THREE.Mesh(shape.geo, stoneMats[o.color === 'black' ? 'black' : 'blue']);
    const want = o.size.map(v => v * cm), sc = Math.cbrt(want[0] / shape.size[0] * want[1] / shape.size[1] * want[2] / shape.size[2]);
    mesh.scale.setScalar(sc);
    mesh.rotation.y = THREE.MathUtils.degToRad(o.tilt?.[1] || 0);
    mesh.position.y = -0.004;                   // bedded a few millimetres into the gravel
    mesh.castShadow = mesh.receiveShadow = STD;
    const root = new THREE.Group(); root.add(mesh); root.userData.id = o.id; scene.add(root);
    const r = Math.max(shape.size[0], shape.size[2]) * sc / 2;
    editables.set(o.id, { root, mesh, kind: 'stone', radius: r, label: '石' + o.id.split('-')[1] + '（' + (o.role || '石') + '）', sink: 0 });
  }

  // Plants: procedural geometry, merged per clump; aSway (0 at the base .. 1 at the tip) drives a slow sway in the vertex shader.
  // aLeaf = (across the blade 0..1, along the blade 0..1) for the vein pattern of Vallisneria.
  const plantMats = [];
  function plantMaterial(key, veins) {
    const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9, side: THREE.DoubleSide });
    m.onBeforeCompile = sh => {
      injectCaustics(sh, '#include <color_fragment>');
      sh.fragmentShader = sh.fragmentShader.replace('diffuseColor.rgb *= 1. + uCaustic *', 'diffuseColor.rgb *= 1. + 0.3 * uCaustic *');
      sh.vertexShader = 'attribute float aSway; attribute vec2 aLeaf; varying vec2 vLeaf; uniform float uTime;\n' + sh.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
        vLeaf = aLeaf;
        vec4 wp0 = modelMatrix * vec4(position, 1.);
        float k = aSway * aSway;
        transformed.x += k * 0.010 * sin(uTime * 0.75 + wp0.x * 23. + wp0.z * 17.);
        transformed.z += k * 0.006 * sin(uTime * 0.55 + wp0.x * 11. + 1.3);`);
      sh.fragmentShader = 'varying vec2 vLeaf;\n' + sh.fragmentShader.replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        totalEmissiveRadiance += diffuseColor.rgb * 0.1;          // thin leaves glow when the light passes through`);
      if (veins) sh.fragmentShader = sh.fragmentShader.replace('#include <color_fragment>', `#include <color_fragment>
        {
          float u = vLeaf.x, v = vLeaf.y;
          float mid = 1. - smoothstep(0.0, 0.03, abs(u - 0.5));                       // midrib
          float lat = 0.;                                                              // parallel side veins
          for (int i = 0; i < 4; i++) { float c = (i < 2) ? 0.14 + 0.16 * float(i) : 0.7 + 0.16 * float(i - 2); lat = max(lat, 1. - smoothstep(0.0, 0.018, abs(u - c))); }
          float xv = 1. - smoothstep(0.0, 0.12, abs(fract(v * 160. + u * 0.6) - 0.5) * 2.);  // fine cross veins
          float edge = smoothstep(0.4, 0.5, abs(u - 0.5));
          float cell = 0.5 + 0.5 * sin(v * 2100.) * sin(u * 70.);
          diffuseColor.rgb *= 0.92 + 0.08 * cell;
          diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * 1.45 + vec3(0.03, 0.05, 0.0), mid * 0.75 + lat * 0.45);
          diffuseColor.rgb *= 1. - 0.12 * xv * (1. - mid) - 0.2 * edge;
        }`);
    };
    m.customProgramCacheKey = () => 'plant-' + key;
    plantMats.push(m); return m;
  }
  function geometryFrom(pos, col, sway, idx, leaf) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    g.setAttribute('aSway', new THREE.Float32BufferAttribute(sway, 1));
    g.setAttribute('aLeaf', new THREE.Float32BufferAttribute(leaf, 2));
    g.setIndex(idx); g.computeVertexNormals(); return g;
  }
  // Vallisneria: a rosette plant. Each plant is a crown at the gravel from which ribbon leaves rise (young leaves in the
  // centre, shorter and upright; older ones outside, longer and leaning out); plants stand in short rows along runners.
  function vallisneria(o) {
    const rnd = seeded(o.id), pos = [], col = [], sway = [], idx = [], leaf = [], c = new THREE.Color();
    const nPlants = Math.max(6, Math.round(o.count / 1.8)), plants = [];
    let rx = (rnd() - 0.5) * 0.02, rz = (rnd() - 0.5) * 0.02, ra = rnd() * Math.PI * 2;
    for (let k = 0; k < nPlants; k++) {                  // walk along a wandering runner, 1.5-3 cm per daughter plant
      plants.push([rx, rz, 0.65 + 0.4 * rnd() * (k === 0 ? 0 : 1) + (k === 0 ? 0.4 : 0)]);
      ra += (rnd() - 0.5) * 1.6; const step = 0.015 + rnd() * 0.015;
      rx = THREE.MathUtils.clamp(rx + Math.cos(ra) * step, -0.035, 0.035); rz = THREE.MathUtils.clamp(rz + Math.sin(ra) * step, -0.028, 0.028);
    }
    const strip = (pts, w, color, t0) => {               // flat ribbon through pts (used for runners)
      const base = pos.length / 3;
      pts.forEach((q, i) => { for (const sd of [-0.5, 0.5]) { pos.push(q[0], q[1], q[2] + sd * w); col.push(color.r, color.g, color.b); sway.push(t0); leaf.push(sd + 0.5, 0); } if (i) { const a2 = base + (i - 1) * 2; idx.push(a2, a2 + 2, a2 + 1, a2 + 1, a2 + 2, a2 + 3); } });
    };
    const runC = new THREE.Color().setHSL(0.2, 0.35, 0.42);
    for (let k = 1; k < plants.length; k++) strip([[plants[k - 1][0], -0.001, plants[k - 1][1]], [plants[k][0], -0.0005, plants[k][1]]], 0.0012, runC, 0);
    for (const [px, pz, vigor] of plants) {
      const nLeaves = 6 + Math.floor(rnd() * 4 + vigor * 3), spin = rnd() * Math.PI * 2;
      for (let lf = 0; lf < nLeaves; lf++) {
        const age = (lf + 0.5) / nLeaves;               // 0 = youngest (centre) .. 1 = oldest (outside)
        const h = Math.min(o.height * cm * vigor * (0.45 + 0.6 * age) * (0.85 + 0.25 * rnd()), o.maxH ?? 1);
        const w = (0.0055 + 0.004 * age) * (0.9 + 0.2 * rnd());
        const dirA = spin + lf * 2.4;                    // leaves spiral out of the crown (golden angle)
        const lean = 0.04 + 0.16 * age * (0.6 + 0.6 * rnd());
        const droop = age > 0.7 ? (rnd() * 0.25) * (age - 0.7) / 0.3 : 0;
        const twist = rnd() * 2, segs = STD ? 36 : 24;
        c.setHSL(0.24 + rnd() * 0.05, 0.55 + rnd() * 0.15, 0.2 + 0.08 * (1 - age) + rnd() * 0.05);
        let dx = Math.cos(dirA), dz = Math.sin(dirA);
        if (o.wall) {                                    // near the glass: lean back into the tank, not through it
          const wx = o.wall[0], wz = o.wall[1];          // unit vector pointing at the nearest walls (0 if far)
          const into = dx * wx + dz * wz;
          if (into > 0) { dx -= 1.6 * into * wx; dz -= 1.6 * into * wz; const l = Math.hypot(dx, dz) || 1; dx /= l; dz /= l; }
        }
        let leanK = o.wall && (o.wall[0] || o.wall[1]) ? 0.55 : 1;   // by the glass the leaves stand more upright
        for (const st of o.stones || []) {               // and they never grow into a stone of the approved layout
          for (const tt of [0.25, 0.5, 0.8, 1]) {
            const ox = px + dx * lean * leanK * h * Math.pow(tt, 1.6), oz = pz + dz * lean * leanK * h * Math.pow(tt, 1.6);
            const wx2 = o.at[0] + ox - st[0], wz2 = o.at[1] + oz - st[1];
            if (Math.hypot(wx2, wz2) < st[2] + 0.008 && tt * h < st[3] + 0.01) {
              const l = Math.hypot(wx2, wz2) || 1; dx = wx2 / l; dz = wz2 / l; leanK *= 0.4; break;
            }
          }
        }
        const base = pos.length / 3;
        for (let si = 0; si <= segs; si++) {
          const t = si / segs, y = t * h - 0.006;
          const out = lean * leanK * h * Math.pow(t, 1.6) + droop * h * Math.pow(t, 3);
          const yy = y - droop * h * 0.6 * Math.pow(t, 3);
          const tipW = t < 0.94 ? 1 : Math.sqrt(Math.max(0, (1 - t) / 0.06)) * 0.85 + 0.15;
          const ww = w * tipW * (t < 0.06 ? 0.55 + 7.5 * t : 1) * (si % 2 && t > 0.85 ? 1.06 : 1);
          const tw = Math.sin(t * 3 + twist) * 1.2 + dirA + Math.PI / 2;
          for (const sd of [-0.5, 0.5]) {
            pos.push(px + dx * out + Math.cos(tw) * sd * ww, yy, pz + dz * out + Math.sin(tw) * sd * ww);
            const sh = 0.7 + 0.42 * t; col.push(c.r * sh, c.g * sh, c.b * sh); sway.push(t * Math.min(1, h / 0.15)); leaf.push(sd + 0.5, t);
          }
          if (si < segs) { const a2 = base + si * 2; idx.push(a2, a2 + 2, a2 + 1, a2 + 1, a2 + 2, a2 + 3); }
        }
      }
      // pale crown at the gravel
      const crown = new THREE.Color().setHSL(0.17, 0.3, 0.55);
      strip([[px - 0.003, 0.0005, pz], [px + 0.003, 0.0005, pz]], 0.004, crown, 0);
    }
    return geometryFrom(pos, col, sway, idx, leaf);
  }
  // Cabomba: opposite pairs of fan-shaped leaves, each split into forked threads; nodes crowd and leaves shrink toward
  // the tip, which ends in a small closed apical bud.
  function cabomba(o) {
    const rnd = seeded(o.id), pos = [], col = [], sway = [], idx = [], leaf = [], c = new THREE.Color();
    const quad = (a, b, w, nrm, t0, t1, color) => {   // thin strip from a to b, width w, facing roughly nrm
      const d = new THREE.Vector3().subVectors(b, a), side = new THREE.Vector3().crossVectors(d, nrm).normalize().multiplyScalar(w / 2);
      const i = pos.length / 3;
      for (const [p, t] of [[a.clone().sub(side), t0], [a.clone().add(side), t0], [b.clone().sub(side), t1], [b.clone().add(side), t1]]) { pos.push(p.x, p.y, p.z); col.push(color.r, color.g, color.b); sway.push(t); leaf.push(0.5, t); }
      idx.push(i, i + 2, i + 1, i + 1, i + 2, i + 3);
    };
    const up = new THREE.Vector3(0, 1, 0), PRI = STD ? 6 : 3, LEVELS = STD ? 3 : 2;
    const fork = (from, ang, dy, len, level, nrm, t, color) => {   // recursive dichotomous fork, threads curve slightly
      const d = new THREE.Vector3(Math.cos(ang), dy, Math.sin(ang)).normalize();
      const to = from.clone().addScaledVector(d, len);
      quad(from, to, 0.0009 - level * 0.0001, nrm, t, t + 0.004, color);
      if (level + 1 < LEVELS) for (const k of [-1, 1]) fork(to, ang + k * (0.24 - level * 0.07) + (rnd() - 0.5) * 0.08, dy + 0.1 + (rnd() - 0.5) * 0.12, len * (0.85 + rnd() * 0.15), level + 1, nrm, t + 0.004, color);
    };
    for (let s = 0; s < o.count; s++) {
      const spr = Math.sqrt(o.count / 9), h = o.height * cm * (0.7 + rnd() * 0.35), x0 = (rnd() - 0.5) * 0.055 * spr, z0 = (rnd() - 0.5) * 0.035 * Math.min(spr, 1.25);
      const lean = new THREE.Vector3((rnd() - 0.5) * 0.12, 1, (rnd() - 0.5) * 0.12).normalize();
      const stemC = new THREE.Color().setHSL(0.27, 0.45, 0.24);
      const at = y => new THREE.Vector3(x0, -0.01, z0).addScaledVector(lean, y + 0.01);
      let y0 = 0, rot = rnd() * Math.PI;
      while (y0 < h) {
        const r = y0 / h;
        const gap = 0.0125 * (1 - 0.62 * THREE.MathUtils.smoothstep(r, 0.45, 1)) + 0.0006;   // nodes crowd toward the tip
        const a = at(y0), b = at(Math.min(h, y0 + gap)), ta = (y0 + 0.01) / (h + 0.01), tb = Math.min(1, (y0 + gap + 0.01) / (h + 0.01));
        quad(a, b, 0.0014, new THREE.Vector3(0, 0, 1), ta, tb, stemC);
        quad(a, b, 0.0014, new THREE.Vector3(1, 0, 0), ta, tb, stemC);
        if (r > 0.05) {                                // lowest stem bare (old leaves lost)
          const size = 0.026 * (1 - 0.32 * THREE.MathUtils.smoothstep(r, 0.45, 1)) * (0.9 + 0.2 * rnd());   // big fans below, smaller up top
          const lift = -0.1 + 0.14 * rnd() + 0.95 * Math.pow(THREE.MathUtils.smoothstep(r, 0.35, 1), 1.1);   // lower fans open flat; upper ones tilt up into a cup
          c.setHSL(0.24 + rnd() * 0.025, 0.7, 0.26 + 0.1 * r);
          rot += Math.PI / 2 + (rnd() - 0.5) * 0.2;
          for (const half of [0, Math.PI]) {           // opposite leaves
            const ang = rot + half;
            const dir = new THREE.Vector3(Math.cos(ang), lift, Math.sin(ang)).normalize();
            const nrm = new THREE.Vector3().crossVectors(dir, up).normalize().cross(dir);
            if (nrm.y < 0) nrm.negate();
            const pet = a.clone().addScaledVector(dir, size * 0.25);
            quad(a, pet, 0.0009, nrm, ta, ta + 0.004, c);
            const spread = 1.45 - 0.2 * THREE.MathUtils.smoothstep(r, 0.6, 1);            // two half-disc fans close the circle; narrower when young
            for (let f = -PRI; f <= PRI; f++) fork(pet, ang + f * (spread / PRI) + (rnd() - 0.5) * 0.1, lift + 0.06 * Math.abs(f) + (rnd() - 0.5) * 0.2, size * 0.34 * (1 - 0.04 * Math.abs(f)), 0, nrm, ta + 0.004, c);
          }
        }
        y0 += gap;
      }
      // apical bud: tiny folded leaves packed at the tip, opening outward from the centre
      const tip = at(h);
      for (let k = 0; k < 4; k++) {
        const budC = new THREE.Color().setHSL(0.22, 0.6, 0.44 - k * 0.03);
        const ang = rot + k * Math.PI / 2 + 0.4;
        const dir = new THREE.Vector3(Math.cos(ang), 2.4 - k * 0.35, Math.sin(ang)).normalize();
        const nrm = new THREE.Vector3().crossVectors(dir, up).normalize().cross(dir); if (nrm.y < 0) nrm.negate();
        const base = tip.clone().addScaledVector(lean, -0.0012 * k);
        for (let f = -2; f <= 2; f++) fork(base, ang + f * 0.32, 2.2 - k * 0.3, 0.0016 + 0.0009 * k, 1, nrm, 1, budC);
      }
    }
    return geometryFrom(pos, col, sway, idx, leaf);
  }
  // American sprite (Ceratopteris): a rosette of finely cut fronds from a short crown. Young fronds stand in the centre,
  // older ones lean out and arch; each frond is a bare petiole, then alternate pinnae cut into narrow pointed lobes.
  // A few fiddleheads (coiled young fronds) rise from the middle.
  function sprite(o) {
    const rnd = seeded(o.id), pos = [], col = [], sway = [], idx = [], leaf = [], c = new THREE.Color();
    const LOBES = STD ? 3 : 1;
    const put = (p, color, t) => { pos.push(p.x, p.y, p.z); col.push(color.r, color.g, color.b); sway.push(t); leaf.push(0.5, Math.min(1, t)); return pos.length / 3 - 1; };
    const quad = (a, b, w, nrm, t0, t1, color) => {   // thin strip from a to b
      const d = new THREE.Vector3().subVectors(b, a), side = new THREE.Vector3().crossVectors(d, nrm).normalize().multiplyScalar(w / 2);
      const i0 = put(a.clone().sub(side), color, t0), i1 = put(a.clone().add(side), color, t0);
      const i2 = put(b.clone().sub(side), color, t1), i3 = put(b.clone().add(side), color, t1);
      idx.push(i0, i2, i1, i1, i2, i3);
    };
    const lobe = (a, dir, len, w, nrm, t, color) => {  // lance-shaped leaf segment: base, two pairs of shoulders, pointed tip
      const side = new THREE.Vector3().crossVectors(dir, nrm).normalize().multiplyScalar(w / 2);
      const m1 = a.clone().addScaledVector(dir, len * 0.3), m2 = a.clone().addScaledVector(dir, len * 0.66);
      const i0 = put(a, color, t), i1 = put(m1.clone().sub(side), color, t + 0.01), i2 = put(m1.clone().add(side), color, t + 0.01);
      const i3 = put(m2.clone().addScaledVector(side, -0.72), color, t + 0.015), i4 = put(m2.clone().addScaledVector(side, 0.72), color, t + 0.015);
      const i5 = put(a.clone().addScaledVector(dir, len), color, t + 0.02);
      idx.push(i0, i1, i2, i1, i3, i2, i2, i3, i4, i3, i5, i4);
    };
    const turn = (v, axis, ang) => v.clone().applyAxisAngle(axis, ang);
    const nPlants = Math.max(1, o.count | 0), H = Math.min(o.height * cm, o.maxH ?? 1);
    for (let pl = 0; pl < nPlants; pl++) {
      const px = pl ? (rnd() - 0.5) * 0.05 : 0, pz = pl ? (rnd() - 0.5) * 0.03 : 0, vigor = pl ? 0.7 + 0.25 * rnd() : 1;
      const nFr = 11 + Math.floor(rnd() * 5), spin = rnd() * Math.PI * 2;
      for (let f = 0; f < nFr; f++) {
        const age = (f + 0.5) / nFr;
        const dirA = spin + f * 2.4;
        let dx = Math.cos(dirA), dz = Math.sin(dirA);
        if (o.wall) {                                    // near the glass: fronds lean back into the tank
          const into = dx * o.wall[0] + dz * o.wall[1];
          if (into > 0) { dx -= 1.6 * into * o.wall[0]; dz -= 1.6 * into * o.wall[1]; const l = Math.hypot(dx, dz) || 1; dx /= l; dz /= l; }
        }
        const lean = 0.06 + 0.42 * age * (0.75 + 0.35 * rnd()), arch = 0.12 + 0.3 * age;
        let Lf = H * vigor * (0.5 + 0.55 * age) * (0.85 + 0.3 * rnd());
        Lf = Math.min(Lf, (o.maxH ?? 1) / Math.max(0.35, Math.cos(lean + arch * 0.5)) * 0.95);
        const out = new THREE.Vector3(dx, 0, dz), S = new THREE.Vector3(-dz, 0, dx);   // S: across the frond, horizontal
        c.setHSL(0.245 + rnd() * 0.03, 0.55 + rnd() * 0.12, 0.30 + 0.08 * (1 - age) + rnd() * 0.04);
        const stemC = new THREE.Color().setHSL(0.22, 0.42, 0.42 + 0.05 * (1 - age));
        // rachis
        const SEG = 12, pts = [], tans = [];
        let p = new THREE.Vector3(px, -0.004, pz);
        for (let i = 0; i <= SEG; i++) {
          const t = i / SEG, th = lean + arch * t * t;
          const T = new THREE.Vector3(0, Math.cos(th), 0).addScaledVector(out, Math.sin(th));
          pts.push(p.clone()); tans.push(T);
          p = p.clone().addScaledVector(T, Lf / SEG);
        }
        const swayT = t => t * Math.min(1, Lf / 0.12);
        for (let i = 0; i < SEG; i++) {
          const t0 = i / SEG, w = 0.0024 * (1 - 0.6 * t0) * vigor;
          const nrm = new THREE.Vector3().crossVectors(tans[i], S);
          quad(pts[i], pts[i + 1], w, S, swayT(t0), swayT((i + 1) / SEG), t0 < 0.25 ? stemC : c);
          quad(pts[i], pts[i + 1], w, nrm, swayT(t0), swayT((i + 1) / SEG), t0 < 0.25 ? stemC : c);
        }
        const at = t => { const k = Math.min(SEG - 1e-6, t * SEG), i = Math.floor(k), fr = k - i; return [pts[i].clone().lerp(pts[i + 1], fr), tans[i].clone().lerp(tans[i + 1], fr).normalize()]; };
        // pinnae: alternate, the frond outline is a long triangle widest a third of the way up the blade
        const nP = 9 + Math.floor(rnd() * 4);
        for (let k = 0; k < nP; k++) {
          const t = 0.26 + 0.72 * k / (nP - 1), side = k % 2 ? 1 : -1;
          const [a, T] = at(t), N = new THREE.Vector3().crossVectors(T, S).normalize();
          const bl = (t - 0.26) / 0.74, shape = Math.pow(Math.sin(Math.PI * Math.min(1, 0.18 + bl * 0.95)), 0.7) * (1 - 0.45 * bl);
          const pLen = Lf * 0.4 * shape + 0.005;
          const ang = (0.95 - 0.3 * bl) * side;
          let pd = turn(T, N, ang); pd.addScaledVector(N, 0.12 + 0.1 * rnd()).normalize();   // pinnae curl a little upward
          const pe = a.clone().addScaledVector(pd, pLen), tA = swayT(t);
          quad(a, pe, 0.0011, N, tA, tA + 0.03, c);
          // pinnules along the pinna, alternate, shrinking to the tip, each cut into narrow pointed lobes
          const nQ = Math.max(2, Math.round(2 + 4 * shape));
          for (let q = 0; q < nQ; q++) {
            const s = (q + 0.6) / (nQ + 0.4), sd = q % 2 ? 1 : -1;
            const b = a.clone().addScaledVector(pd, pLen * s);
            const qLen = pLen * 0.48 * (1 - 0.55 * s) + 0.004;
            const qd = turn(pd, N, sd * 0.85).addScaledVector(N, 0.05).normalize();
            const tq = tA + 0.03 * s;
            lobe(b, qd, qLen, 0.0062 * (0.75 + 0.25 * shape), N, tq, c);
            if (LOBES > 1) for (const k2 of [-1, 1]) {
              const mid = b.clone().addScaledVector(qd, qLen * 0.45);
              lobe(mid, turn(qd, N, k2 * 0.75), qLen * 0.45, 0.0048, N, tq + 0.01, c);
            }
          }
          lobe(pe, pd, pLen * 0.3 + 0.004, 0.0065, N, tA + 0.03, c);   // terminal segment
        }
        lobe(pts[SEG], tans[SEG], Lf * 0.1, 0.008, new THREE.Vector3().crossVectors(tans[SEG], S).normalize(), swayT(1), c);
      }
      // fiddleheads: young fronds unrolling from the centre
      const nFid = 2 + Math.floor(rnd() * 2);
      for (let k = 0; k < nFid; k++) {
        const fa = rnd() * Math.PI * 2, fo = new THREE.Vector3(Math.cos(fa), 0, Math.sin(fa)), fS = new THREE.Vector3(-fo.z, 0, fo.x);
        const fH = H * vigor * (0.25 + 0.2 * rnd()), fc = new THREE.Color().setHSL(0.23, 0.55, 0.42);
        let p = new THREE.Vector3(px + fo.x * 0.003, -0.004, pz + fo.z * 0.003), dir = new THREE.Vector3(0, 1, 0).addScaledVector(fo, 0.15).normalize();
        const n = 24, R0 = 0.0055 * vigor;
        for (let i = 0; i < n; i++) {
          const t = i / n;
          let step, bend;
          if (t < 0.55) { step = fH / (0.55 * n); bend = 0.02; }           // straight stalk
          else { const u = (t - 0.55) / 0.45; step = R0 * (1 - 0.65 * u) * (2 * Math.PI * 1.2) / (0.45 * n); bend = (2 * Math.PI * 1.2) / (0.45 * n); }
          const q = p.clone().addScaledVector(dir, step), tt = Math.min(1, (p.y + 0.004) / 0.12);
          quad(p, q, 0.0026 * (t < 0.55 ? 1 : 1.25 - 0.6 * (t - 0.55) / 0.45), fS, tt, tt, fc);
          p = q; dir = turn(dir, fS, bend);
        }
      }
    }
    // by the glass the fronds press against it: squeeze whatever reaches toward a nearby wall into the last few cm
    if (o.wall && (o.wall[0] || o.wall[1])) {
      const lim = 0.035, squeeze = v => lim * Math.tanh(v / lim);
      for (let k = 0; k < pos.length; k += 3) {
        if (o.wall[0] && pos[k] * o.wall[0] > 0) pos[k] = o.wall[0] * squeeze(pos[k] * o.wall[0]);
        if (o.wall[1] && pos[k + 2] * o.wall[1] > 0) pos[k + 2] = o.wall[1] * squeeze(pos[k + 2] * o.wall[1]);
      }
    }
    return geometryFrom(pos, col, sway, idx, leaf);
  }
  function makePlant(o) {
    const sp = o.species.startsWith('バリス') ? 'val' : o.species.startsWith('アメリカンスプライト') ? 'spr' : 'cab';
    // leaves stop 1 cm under the water surface wherever the clump stands (the bed is higher at the back)
    const px = o.pos[0] * cm, pz = o.pos[2] * cm, near = 0.09;
    const wall = [px < -W / 2 + near ? -1 : px > W / 2 - near ? 1 : 0, pz < -D / 2 + near ? -1 : pz > D / 2 - near ? 1 : 0];
    const stones = L.objects.filter(s2 => s2.kind === 'stone').map(s2 => [s2.pos[0] * cm, s2.pos[2] * cm, Math.max(s2.size[0], s2.size[2]) * cm * 0.55, s2.size[1] * cm]);
    const maxH = WL - ground(px, pz) - 0.012;
    const geo = sp === 'val' ? vallisneria({ ...o, maxH, wall, stones, at: [px, pz] }) : sp === 'spr' ? sprite({ ...o, maxH, wall }) : cabomba(o);
    geo.computeBoundingBox();
    const bb = geo.boundingBox, reach = Math.max(-bb.min.x, bb.max.x, -bb.min.z, bb.max.z);   // real horizontal spread
    const ext = [-bb.min.x, bb.max.x, -bb.min.z, bb.max.z];                                  // spread toward -x, +x, -z, +z
    const mat = makePlant[sp] ??= plantMaterial(sp, sp === 'val');
    const mesh = new THREE.Mesh(geo, mat); mesh.castShadow = STD; mesh.frustumCulled = false;
    const root = new THREE.Group(); root.add(mesh); root.userData.id = o.id; scene.add(root);
    const name = { val: 'バリスネリア', cab: 'カボンバ', spr: 'アメリカンスプライト' }[sp];
    editables.set(o.id, { root, mesh, kind: 'plant', radius: reach, ext, label: name + '（' + (o.role || o.id.replace('plant-', '')) + '）', sink: 0 });
  }

  // ---------- layout state (approved layout -> aquarium-state) ----------
  const approved = L.objects.filter(o => o.kind === 'stone' || o.kind === 'plant').map(o => ({
    id: o.id, kind: o.kind, position: [o.pos[0] * cm, 0, o.pos[2] * cm], rotation: [0, 0, 0],
    ...(o.kind === 'stone' ? { colorId: o.color === 'black' ? 'black' : 'blue' } : {}),
  }));
  const REVISION = 'layout-v' + L.version;
  const SAVE_KEY = 'mixed-swordtail:aquarium:' + REVISION;
  const state = LIB.createAquariumState(approved, { palette: ['blue', 'black'], revision: REVISION });
  function clampPos(id, x, z) {
    const e = editables.get(id), m = 0.004;
    const rot = state.snapshot().objects.find(o => o.id === id)?.rotation[1] || 0;
    // plants keep inside the glass by their spread in each direction (when not turned); others by their radius
    const [ax, bx, az, bz] = e.ext && Math.abs(Math.sin(rot)) < 1e-3 && Math.cos(rot) > 0 ? e.ext : [e.radius, e.radius, e.radius, e.radius];
    return [Math.min(W / 2 - bx - m, Math.max(-W / 2 + ax + m, x)), Math.min(D / 2 - bz - m, Math.max(-D / 2 + az + m, z))];
  }
  function applyState() {
    for (const o of state.snapshot().objects) {
      const e = editables.get(o.id); if (!e) continue;
      const [x, z] = clampPos(o.id, o.position[0], o.position[2]);
      e.root.position.set(x, ground(x, z) - e.sink, z); e.root.rotation.y = o.rotation[1];
      if (e.kind === 'stone') e.mesh.material = stoneMats[o.colorId];
    }
    updatePanel();
  }
  const save = () => store.set(SAVE_KEY, JSON.stringify(state.snapshot()));
  function loadSaved() {
    const raw = store.get(SAVE_KEY); if (!raw) return false;
    try { return state.load(JSON.parse(raw)); } catch { return false; }
  }

  // ---------- fish ----------
  // Swordtails (Xiphophorus hellerii). Each fish shape is built in the page from a side-view photo: a height field over the
  // photo's silhouette (elliptic body cross-section, thin fins), both sides textured with the photo itself.
  // Shape files: grid of half thicknesses + which grid cells are filled, fin kind (1 caudal, 2 dorsal, 3 ventral) and the
  // distance of each fin point from the body. Model frame: metres, head -x, dorsal +y, origin at mid standard length.
  const SCI = 'Xiphophorus hellerii Heckel, 1848';
  const VARIETIES = A.varieties;          // key -> { name, male: {shape, tex, light}, female: {...}, text: {male, female} }
  const SEX = { male: 'オス', female: 'メス' };
  const INFO = {};
  const DEFAULT_VARIETY = {};
  for (const f of L.fish) DEFAULT_VARIETY[f.id] = f.variety;
  const VARIETY_KEY = 'mixed-swordtail:varieties';
  let chosenVariety = {};
  try { chosenVariety = JSON.parse(store.get(VARIETY_KEY) || '{}') || {}; } catch { chosenVariety = {}; }
  const infoFor = (key, sex) => { const V = VARIETIES[key]; return [V.name + '（' + SEX[sex] + '）', V.sci || SCI, V.text[sex]]; };

  const fishes = [];
  const shapes = new Map();
  const b64 = (s, T) => { const bin = atob(s), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return new T(u.buffer); };
  async function loadShape(url) {
    if (shapes.has(url)) return shapes.get(url);
    const res = await fetch(url);
    if (!res.ok) throw new Error('魚の形を読み込めませんでした: ' + url);
    const d = await res.json();
    const hw = b64(d.hw, Uint16Array), quad = b64(d.quad, Uint8Array), kind = b64(d.kind, Uint8Array), root = b64(d.root, Uint16Array);
    const { R, C } = d, id = new Int32Array(R * C).fill(-1); let n = 0;
    for (let r = 0; r < R - 1; r++) for (let q = 0; q < C - 1; q++) if (quad[r * C + q])
      for (const k of [r * C + q, r * C + q + 1, (r + 1) * C + q, (r + 1) * C + q + 1]) if (id[k] < 0) id[k] = n++;
    const pos = new Float32Array(n * 6), uv = new Float32Array(n * 4), aS = new Float32Array(n * 2), aK = new Float32Array(n * 2), aR = new Float32Array(n * 2);
    for (let k = 0; k < R * C; k++) {
      const i = id[k]; if (i < 0) continue;
      const r = (k / C) | 0, q = k % C;
      const x = d.x0 + q * d.step, y = d.y0 - r * d.step, z = hw[k] * 1e-6, s = (x - d.snoutX) / (d.cbX - d.snoutX);
      for (const [j, sg] of [[i, 1], [i + n, -1]]) {
        pos[j * 3] = x; pos[j * 3 + 1] = y; pos[j * 3 + 2] = sg * z;
        uv[j * 2] = d.u0 + q * d.du; uv[j * 2 + 1] = 1 - (d.v0 + r * d.dv);
        aS[j] = s; aK[j] = kind[k]; aR[j] = root[k] * 1e-6;
      }
    }
    const triBody = [], triFin = [];          // body drawn opaque, fins (any quad touching a fin point) see-through
    for (let r = 0; r < R - 1; r++) for (let q = 0; q < C - 1; q++) {
      if (!quad[r * C + q]) continue;
      const k4 = [r * C + q, r * C + q + 1, (r + 1) * C + q, (r + 1) * C + q + 1];
      const [a, b, c, e] = k4.map(k => id[k]);
      (k4.some(k => kind[k] > 0) ? triFin : triBody).push(a, c, b, b, c, e, a + n, b + n, c + n, b + n, e + n, c + n);   // right side faces +z, left side -z
    }
    const tri = triBody.concat(triFin);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    g.setAttribute('aS', new THREE.BufferAttribute(aS, 1)); g.setAttribute('aKind', new THREE.BufferAttribute(aK, 1)); g.setAttribute('aRoot', new THREE.BufferAttribute(aR, 1));
    g.setIndex(tri); g.computeVertexNormals(); g.computeBoundingSphere();
    // where the two sides meet along the back and belly, give both the same outward normal so no lit crease shows
    const nr = g.attributes.normal.array, fade = 0.0006;
    for (let i = 0; i < n; i++) {
      const z = pos[i * 3 + 2]; if (z >= fade || aK[i] > 0.5) continue;
      const w = 1 - z / fade, j = i + n;
      let x = (nr[i * 3] + nr[j * 3]) / 2, y = (nr[i * 3 + 1] + nr[j * 3 + 1]) / 2;
      const l = Math.hypot(x, y); if (l < 0.35) continue;      // flat strip right at the outline: keep each side's own normal
      x /= l; y /= l;
      for (const [k, sg] of [[i, 1], [j, -1]]) {
        let a = nr[k * 3] * (1 - w) + x * w, b = nr[k * 3 + 1] * (1 - w) + y * w, c = nr[k * 3 + 2] * (1 - w);
        const m = Math.hypot(a, b, c) || 1; nr[k * 3] = a / m; nr[k * 3 + 1] = b / m; nr[k * 3 + 2] = c / m;
      }
    }
    g.addGroup(0, triBody.length, 0); g.addGroup(triBody.length, triFin.length, 1);
    const shape = { geo: g, sl: d.sl, snoutX: d.snoutX, cbX: d.cbX, eye: d.eye, pec: d.pec };
    shapes.set(url, shape); return shape;
  }
  const FISH_VERT = `
    attribute float aS; attribute float aKind; attribute float aRoot;
    uniform float uSwimPhase; uniform float uSwimAmp; uniform float uFinPhase; uniform float uFinAmp; uniform float uCurve; uniform float uQuiver;
    varying float vRoot;
`;
  const FISH_BEGIN = `#include <begin_vertex>
    float ss = clamp(aS, 0., 1.7);                                   // 0 snout .. 1 caudal base .. sword tip
    vRoot = aRoot;
    // body: arcs into turns and sends a wave toward the tail, stronger behind the head
    float lat = uCurve * (ss - 0.4) * (ss - 0.4);
    lat += uSwimAmp * pow(smoothstep(0.15, 1.25, ss), 1.35) * sin(uSwimPhase - ss * 5.2);
    // fins: a ripple running out from the root; the sword and caudal lobes trail behind the beat
    float fw = min(aRoot / 0.003, 1.);
    if (aKind > 0.5 && aKind < 1.5) lat += fw * aRoot * uFinAmp * sin(uFinPhase - aRoot * 140.);
    else if (aKind > 1.5) lat += fw * aRoot * uFinAmp * 0.6 * sin(uFinPhase * 1.15 - aRoot * 220. - transformed.x * 90.);
    // courtship quiver: a fast small shiver of the whole body
    lat += uQuiver * 0.0006 * sin(uFinPhase * 5.3 + ss * 3.);
    transformed.z += lat;`;
  function fishMaterial(kind, map, u) {
    const fin = kind === 'fin';
    const opt = fin ? { map, transparent: true, depthWrite: false, alphaTest: 0.02, side: THREE.FrontSide }
                    : { map, alphaTest: 0.5, side: THREE.FrontSide };   // the shell is closed at the outline, so no inside to show
    const m = STD && !fin ? new THREE.MeshPhysicalMaterial({ ...opt, roughness: 0.4, clearcoat: 0.4, clearcoatRoughness: 0.3 })
                          : new THREE.MeshStandardMaterial({ ...opt, roughness: fin ? 0.5 : 0.45 });
    m.onBeforeCompile = sh => {
      Object.assign(sh.uniforms, u, uniformsCommon);
      sh.vertexShader = FISH_VERT + 'varying vec3 vWorldC; varying float vUp;\n' + sh.vertexShader
        .replace('#include <begin_vertex>', FISH_BEGIN)
        .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\nvWorldC = (modelMatrix * vec4(transformed, 1.0)).xyz; vUp = normalize(mat3(modelMatrix) * objectNormal).y;');
      sh.fragmentShader = 'varying float vUp; varying float vRoot;\n' + CAUSTIC + sh.fragmentShader.replace('#include <color_fragment>',
        '#include <color_fragment>\n float dorsal = smoothstep(0.45, 0.95, vUp);\n'
        + ' diffuseColor.rgb *= (1. - 0.28 * dorsal) * (1. + uCaustic * 0.5 * causticAt(vWorldC.xz, uTime) * smoothstep(0.0, 0.8, vUp) * (1. - 0.6 * dorsal));')
        // the back is darker and matte, like a real fish's, so the light from above leaves no bright stripe along it
        .replace('#include <lights_physical_fragment>', `#include <lights_physical_fragment>
        material.roughness = max(material.roughness, 0.85 * dorsal);
        material.specularColor *= 1. - 0.8 * dorsal; material.specularF90 *= 1. - 0.8 * dorsal;
        #ifdef USE_CLEARCOAT
        material.clearcoat *= 1. - dorsal;
        #endif`);
      if (fin) sh.fragmentShader = sh.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
        // membrane lets the water through; dark rays, spots and the sword's black edges stay dense; solid at the root
        float lum = dot(diffuseColor.rgb, vec3(.299, .587, .114));
        float dens = mix(0.3, 0.92, clamp((0.45 - lum) / 0.42, 0., 1.));
        diffuseColor.a *= mix(0.97, dens, smoothstep(0.0006, 0.005, vRoot));`);
    };
    m.customProgramCacheKey = () => 'swordtail-' + kind + (STD ? '-std' : '-light');
    return m;
  }
  const texUrl = P => P[quality.name === 'light' ? 'light' : 'tex'];
  // Pectoral fins: in a side photo they lie flat over the body, so they are added as separate fans on both sides,
  // hinged just behind the gill cover. Membrane and ray colours come from the photo (shape file 'pec').
  const pecTex = new Map();
  function pectoralTexture(pec) {
    const key = pec.memb.join() + '/' + pec.ray.join(); if (pecTex.has(key)) return pecTex.get(key);
    const S = 128, c = document.createElement('canvas'); c.width = c.height = S; const g = c.getContext('2d');
    const [mr, mg, mb] = pec.memb, [rr, rg, rb] = pec.ray;
    // u (x) runs from the base to the fin edge, v (y) across the fan
    const grad = g.createLinearGradient(0, 0, S, 0);
    grad.addColorStop(0, `rgba(${mr},${mg},${mb},0.75)`); grad.addColorStop(0.35, `rgba(${mr},${mg},${mb},0.32)`);
    grad.addColorStop(0.92, `rgba(${mr},${mg},${mb},0.22)`); grad.addColorStop(1, `rgba(${mr},${mg},${mb},0)`);
    g.fillStyle = grad; g.fillRect(0, 0, S, S);
    const rays = 12;
    for (let i = 0; i < rays; i++) {
      const y = (i + 0.5) / rays * S;
      const rg2 = g.createLinearGradient(0, 0, S, 0);
      rg2.addColorStop(0, `rgba(${rr},${rg},${rb},0.85)`); rg2.addColorStop(0.85, `rgba(${rr},${rg},${rb},0.5)`); rg2.addColorStop(1, `rgba(${rr},${rg},${rb},0)`);
      g.strokeStyle = rg2; g.lineWidth = 1.6; g.beginPath(); g.moveTo(0, y); g.lineTo(S, y); g.stroke();
    }
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; pecTex.set(key, t); return t;
  }
  function pectoralGeometry(pec) {
    // fan in the z = 0 plane: base at the origin, rays fanning backward (+x), drooping below horizontal
    const NR = 8, NA = 10, pos = [], uv = [], idx = [];
    for (let j = 0; j <= NA; j++) {
      const f = j / NA - 0.5;                                        // -0.5 lowest ray .. 0.5 highest
      const a = pec.droop - f * pec.spread;
      const L = pec.len * (0.62 + 0.38 * Math.cos(Math.PI * (f - 0.2) / 1.4));   // upper-middle rays longest
      const by = f * pec.len * 0.2;                                  // rays leave a short base line
      for (let i = 0; i <= NR; i++) {
        const r = i / NR; pos.push(r * L * Math.cos(a), by - r * L * Math.sin(a), 0); uv.push(r, f + 0.5);
      }
    }
    for (let j = 0; j < NA; j++) for (let i = 0; i < NR; i++) {
      const a = j * (NR + 1) + i, b = a + 1, c = a + NR + 1, e = c + 1; idx.push(a, b, c, b, e, c);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    g.setIndex(idx); g.computeVertexNormals(); return g;
  }
  function attachPectorals(F) {
    for (const p of F.pecs || []) { F.mesh.remove(p.pivot); p.mesh.geometry.dispose(); p.mesh.material.dispose(); }
    F.pecs = [];
    const pec = F.shape.pec; if (!pec) return;
    const geo = pectoralGeometry(pec), map = pectoralTexture(pec);
    for (const side of [1, -1]) {
      const mat = new THREE.MeshStandardMaterial({ map, transparent: true, depthWrite: false, side: THREE.DoubleSide, roughness: 0.5 });
      const mesh = new THREE.Mesh(side > 0 ? geo : geo.clone(), mat); mesh.userData.fishId = F.id;
      const pivot = new THREE.Group(); pivot.position.set(pec.x, pec.y, side * (pec.z - 0.0002)); pivot.add(mesh);
      F.mesh.add(pivot); F.pecs.push({ side, pivot, mesh });
    }
  }
  async function loadFishGeometry() { /* shapes load per fish */ }
  async function loadFish(f, i) {
    const key = (chosenVariety[f.id] && VARIETIES[chosenVariety[f.id]]) ? chosenVariety[f.id] : f.variety;
    const P = VARIETIES[key][f.sex];
    const [shape, map] = await Promise.all([loadShape(P.shape), tex(texUrl(P))]);
    const u = { uSwimPhase: { value: i * 2.1 }, uSwimAmp: { value: 0.002 }, uFinPhase: { value: i * 1.3 }, uFinAmp: { value: 0.2 }, uCurve: { value: 0 }, uQuiver: { value: 0 } };
    const mat = [fishMaterial('body', map, u), fishMaterial('fin', map, u)];
    const mesh = new THREE.Mesh(shape.geo, mat);
    mesh.frustumCulled = false; mesh.userData.fishId = f.id; mesh.castShadow = STD;
    const root = new THREE.Group(); root.add(mesh); root.rotation.order = 'YZX'; root.userData.fishId = f.id;
    root.position.set(...f.pos.map(v => v * cm)); scene.add(root);
    const yaw = THREE.MathUtils.degToRad(f.heading_deg || 0);
    const F = { id: f.id, sex: f.sex, variety: key, mesh, mat, map, shape, root, u, len: shape.sl,
      pos: root.position.clone(), vel: new THREE.Vector3(-Math.cos(yaw), 0, Math.sin(yaw)).multiplyScalar(0.02),
      yawS: yaw, pitch: 0, turn: 0, mode: 'cruise', clock: i * 3, t: 0, paused: false, seed: Math.random() * 100 };
    INFO[f.id] = infoFor(key, f.sex);
    attachPectorals(F);
    fishes.push(F);
    refreshObstacles(); pickTarget(F);
  }
  async function setVariety(id, key, remember = true) {
    const F = fishes.find(f => f.id === id), V = VARIETIES[key]; if (!F || !V) return;
    const P = V[F.sex];
    const [shape, map] = await Promise.all([loadShape(P.shape), tex(texUrl(P))]);
    F.mesh.geometry = shape.geo; F.shape = shape; F.len = shape.sl;
    for (const m of F.mat) { m.map = map; m.needsUpdate = true; }
    attachPectorals(F);
    if (F.map && F.map !== map) F.map.dispose();
    F.map = map; F.variety = key; INFO[id] = infoFor(key, F.sex);
    const opt = [...$('watch-select').options].find(o => o.value === id); if (opt) opt.text = '観察：' + INFO[id][0];
    if (watchId === id) { $('info-name').textContent = INFO[id][0]; $('info-sci').textContent = INFO[id][1]; $('info-text').textContent = INFO[id][2]; }
    if (remember) { chosenVariety[id] = key; store.set(VARIETY_KEY, JSON.stringify(chosenVariety)); }
  }

  // ---- movement: steering toward wander targets; males court a female now and then ----
  // Swordtails cruise in midwater. A courting male follows a female and, in bouts, swims ahead of her and turns his flank
  // to her with fins spread and a quivering body (the "sigmoid"/lateral display), then drops back.
  const _v = new THREE.Vector3(), _w = new THREE.Vector3(), _box = new THREE.Box3();
  const angDiff = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b));
  const ease = x => x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x);
  const SWIM = { x: W / 2 - 0.07, zBack: -D / 2 + 0.06, zFront: D / 2 - 0.05, yTop: WL - 0.03 };
  const HARD = { x: W / 2 - 0.06, zBack: -D / 2 + 0.05, zFront: D / 2 - 0.045, yTop: WL - 0.02 };   // never past these (glass, surface)
  const yLow = (x, z) => ground(x, z) + 0.05;
  let obstacles = [], obstacleClock = 0;
  function refreshObstacles() {   // stones and plants as boxes (grown a little), re-read as the layout changes
    obstacles = [...editables.values()].map(e => {
      _box.setFromObject(e.root);
      const b = _box.clone();
      if (e.kind === 'plant') {                     // fish swim in among the outer leaves: only the dense middle counts
        const c = b.getCenter(new THREE.Vector3()), h = b.getSize(new THREE.Vector3()).multiplyScalar(0.5);
        b.min.x = c.x - h.x * 0.55; b.max.x = c.x + h.x * 0.55; b.min.z = c.z - h.z * 0.55; b.max.z = c.z + h.z * 0.55;
      }
      return { box: b.expandByScalar(e.kind === 'stone' ? 0.03 : 0.012), kind: e.kind };
    });
  }
  const blocked = p => obstacles.some(o => o.box.containsPoint(p));
  // A new place to swim to: of a few free spots, the one farthest from the other fish and from where they are heading,
  // so the school spreads through the tank instead of bunching up.
  function pickTarget(F) {
    let best = null, bestS = -1;
    for (let k = 0, found = 0; k < 60 && found < 6; k++) {
      const x = (Math.random() * 2 - 1) * SWIM.x, z = SWIM.zBack + Math.random() * (SWIM.zFront - SWIM.zBack);
      const y = yLow(x, z) + 0.02 + Math.random() * (SWIM.yTop - yLow(x, z) - 0.02);
      _v.set(x, y, z);
      if (blocked(_v)) continue;
      if (Math.hypot(x - F.pos.x, z - F.pos.z) < 0.08) continue;
      found++;
      let near = Infinity;
      for (const o of fishes) {
        if (o === F) continue;
        near = Math.min(near, o.pos.distanceTo(_v));
        if (o.target) near = Math.min(near, o.target.distanceTo(_v) * 1.3);
      }
      if (near > bestS) { bestS = near; best = _v.clone(); }
    }
    if (best) { F.target = best; F.speed = 0.03 + Math.random() * 0.03; F.hold = 0; return; }
    F.target = new THREE.Vector3(0, 0.18, 0.02); F.speed = 0.03;
  }
  // Males court in bouts: most of the time they cruise on their own, then pick a female (one few other males are
  // after, nearer ones first), follow and display to her a few times, and swim off again.
  function courtPartner(F, dt) {
    F.court ??= { mode: 'roam', t: 0, next: 3 + Math.random() * 25, side: 1 };
    const Cc = F.court;
    if (Cc.mode !== 'roam') return Cc.partner;
    Cc.t += dt;
    if (Cc.t < Cc.next) return null;
    let best = null, bs = Infinity;
    for (const o of fishes) {
      if (o.sex !== 'female') continue;
      const n = fishes.filter(m => m !== F && m.court && m.court.mode !== 'roam' && m.court.partner === o).length;
      const sc = o.pos.distanceTo(F.pos) + n * 0.3;
      if (sc < bs) { bs = sc; best = o; }
    }
    if (!best) { Cc.t = 0; return null; }
    Object.assign(Cc, { mode: 'follow', partner: best, t: 0, next: 4 + Math.random() * 6, bouts: 1 + Math.floor(Math.random() * 3) });
    return best;
  }
  function steer(F, dt) {
    let want = null, speed = F.speed ?? 0.04, faceYaw = null, quiver = 0, hover = 0;
    const female = F.sex === 'male' ? courtPartner(F, dt) : null;
    if (F.sex === 'male' && female) {
      const Cc = F.court; Cc.t += dt;
      const fy = female.yawS, fwd = _w.set(-Math.cos(fy), 0, Math.sin(fy));
      const side = _v.set(fwd.z, 0, -fwd.x).multiplyScalar(Cc.side);
      if (Cc.mode === 'follow') {
        // a little behind and to one side of her, at her depth
        want = female.pos.clone().addScaledVector(fwd, -0.06).addScaledVector(side, 0.035);
        want.y += 0.008 * Math.sin(Cc.t * 0.7);
        const d = want.distanceTo(F.pos);
        speed = THREE.MathUtils.clamp(d * 1.6, 0.01, 0.11);
        if (Cc.t > Cc.next) { Cc.mode = 'display'; Cc.t = 0; Cc.dur = 2.5 + Math.random() * 2; Cc.side = Math.random() < 0.5 ? 1 : -1; }
      } else if (Cc.mode === 'display') {
        // in front of her head, broadside on, quivering; she keeps cruising so he keeps re-placing himself
        want = female.pos.clone().addScaledVector(fwd, 0.055).addScaledVector(side, 0.012);
        const d = want.distanceTo(F.pos);
        speed = THREE.MathUtils.clamp(d * 2.4, 0.004, 0.12);
        if (d < 0.03) { faceYaw = fy + Cc.side * Math.PI / 2; quiver = ease(Cc.t / 0.6); hover = 1; }
        if (Cc.t > Cc.dur) {
          if (--Cc.bouts > 0) { Cc.mode = 'follow'; Cc.t = 0; Cc.next = 6 + Math.random() * 10; }
          else { Object.assign(Cc, { mode: 'roam', partner: null, t: 0, next: 15 + Math.random() * 30 }); pickTarget(F); }
        }
      }
    } else {
      F.hold = (F.hold ?? 0);
      if (!F.target || F.pos.distanceTo(F.target) < 0.025) {
        // sometimes hang in place for a moment before moving on
        if (F.hold <= 0 && Math.random() < 0.35) F.hold = 1.5 + Math.random() * 3; else if (F.hold <= 0) pickTarget(F);
      }
      if (F.hold > 0) { F.hold -= dt; hover = 1; speed = 0.004; if (F.hold <= 0) pickTarget(F); }
      want = F.target;
      // females slow down while a male displays in front of them
      if (fishes.some(o => o.sex === 'male' && o.court?.mode === 'display' && o.pos.distanceTo(F.pos) < 0.09)) speed *= 0.45;
    }
    // desired velocity
    const dv = _v.copy(want).sub(F.pos); const dist = dv.length();
    if (dist > 1e-5) dv.multiplyScalar(Math.min(speed, dist * 1.5) / dist); else dv.set(0, 0, 0);
    dv.y *= 0.6;
    // keep inside the swimming space and clear of stones/plants and of each other
    const p = F.pos;
    const push = (d, k) => d < -0.02 ? 0 : Math.min(d + 0.02, 0.05) * k;   // starts 2 cm before the limit
    dv.x += push(p.x - SWIM.x, -3) + push(-SWIM.x - p.x, 3);
    dv.z += push(p.z - SWIM.zFront, -3) + push(SWIM.zBack - p.z, 3);
    dv.y += push(p.y - SWIM.yTop, -3) + push(yLow(p.x, p.z) - p.y, 3);
    for (const o of obstacles) {
      if (!o.box.containsPoint(p)) continue;
      const c = o.box.getCenter(_w); const ax = p.x - c.x, az = p.z - c.z, l = Math.hypot(ax, az) || 1;
      dv.x += ax / l * 0.05; dv.z += az / l * 0.05; if (o.kind === 'stone') dv.y += 0.02;
    }
    for (const o of fishes) {
      if (o === F) continue;
      const dx = p.x - o.pos.x, dy = p.y - o.pos.y, dz = p.z - o.pos.z, d = Math.hypot(dx, dy * 1.5, dz), r = 0.08;
      if (d < r && d > 1e-5 && !(F.court?.partner === o || o.court?.partner === F) || d < 0.05 && d > 1e-5) { const q = Math.max(0, (0.05 - d) / 0.05), k = ((r - d) / r * 0.05 + 0.3 * q * q) / d; dv.x += dx * k; dv.y += dy * k; dv.z += dz * k; }
    }
    // accelerate toward the desired velocity (fish can't stop or turn on the spot)
    F.vel.addScaledVector(dv.sub(F.vel), Math.min(1, dt * 1.6));
    return { faceYaw, quiver, hover };
  }

  function updateFish(F, dt) {
    if (F.paused) dt = 0;
    F.clock += dt;
    obstacleClock -= dt; if (obstacleClock <= 0) { refreshObstacles(); obstacleClock = 1; }
    const st = dt > 0 ? steer(F, dt) : (F.lastSt ?? { faceYaw: null, quiver: 0, hover: 1 });
    F.lastSt = st;
    F.pos.addScaledVector(F.vel, dt);
    const p = F.pos, v = F.vel, yMin = ground(p.x, p.z) + 0.03;
    if (p.x > HARD.x) { p.x = HARD.x; v.x = Math.min(v.x, 0); } else if (p.x < -HARD.x) { p.x = -HARD.x; v.x = Math.max(v.x, 0); }
    if (p.z > HARD.zFront) { p.z = HARD.zFront; v.z = Math.min(v.z, 0); } else if (p.z < HARD.zBack) { p.z = HARD.zBack; v.z = Math.max(v.z, 0); }
    if (p.y > HARD.yTop) { p.y = HARD.yTop; v.y = Math.min(v.y, 0); } else if (p.y < yMin) { p.y = yMin; v.y = Math.max(v.y, 0); }
    F.root.position.copy(F.pos);
    const hs = Math.hypot(F.vel.x, F.vel.z), sp = F.vel.length();
    // heading: along the motion when moving; when nearly still, held (or turned broadside while displaying)
    let wantYaw = hs > 0.006 ? Math.atan2(F.vel.z, -F.vel.x) : F.yawS;
    if (st.faceYaw !== null) wantYaw = st.faceYaw;
    const prev = F.yawS;
    F.yawS += THREE.MathUtils.clamp(angDiff(wantYaw, F.yawS) * Math.min(1, dt * 3), -1.6 * dt, 1.6 * dt);
    const rate = dt > 0 ? angDiff(F.yawS, prev) / dt : 0;
    F.turn += (rate - F.turn) * Math.min(1, dt * 4);
    const wantPitch = THREE.MathUtils.clamp(-Math.atan2(F.vel.y, Math.max(hs, 0.01)) * 0.7, -0.45, 0.45);
    F.pitch += (wantPitch - F.pitch) * Math.min(1, dt * 2);
    F.root.rotation.set(0, F.yawS, F.pitch);
    F.u.uCurve.value = THREE.MathUtils.clamp(F.turn * 0.006, -0.008, 0.008);
    // tail beat: faster and wider with speed; a sculling beat even when hanging still
    const hover = THREE.MathUtils.clamp(st.hover, 0, 1);
    F.u.uSwimPhase.value += dt * (9 + 170 * sp + 5 * Math.abs(F.turn));
    F.u.uSwimAmp.value = F.len * (0.012 + 0.45 * Math.min(sp, 0.12) + 0.06 * Math.min(Math.abs(F.turn), 0.6)) * (1 - 0.4 * hover);
    F.u.uFinPhase.value += dt * (7 + 60 * sp);
    F.u.uFinAmp.value = 0.08 + 0.8 * Math.min(sp, 0.1);
    F.u.uQuiver.value += ((st.quiver || 0) - F.u.uQuiver.value) * Math.min(1, dt * 4);
    const slow = 1 - Math.min(sp / 0.06, 1);
    F.pecPhase = (F.pecPhase || 0) + dt * (8 + 6 * slow);
    for (const p of F.pecs) {
      const abd = 0.22 + 0.3 * slow + (0.08 + 0.3 * slow) * Math.sin(F.pecPhase + (p.side > 0 ? 0 : Math.PI * slow));
      p.pivot.rotation.set(0, -p.side * abd, 0);
    }
  }
  // ripples on the water surface (none are made by swordtails, the surface shader still reads them)
  const ripples = Array.from({ length: 6 }, () => new THREE.Vector4(0, 0, -100, 0));
  const updateGrit = () => {}, updateBubbles = () => {};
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
        uRip: { value: ripples }, uTime: uniformsCommon.uTime, uRefr: { value: STD ? rtRefr.texture : null }, uRefl: { value: STD ? rtRefl.texture : null },
        uReflVP: { value: new THREE.Matrix4() }, uRes: { value: res }, uUseRT: { value: STD ? 1 : 0 },
        uTint: { value: new THREE.Color(0x9cc9d3) }, uSky: { value: new THREE.Color(0x46525d) }, uHalf: { value: new THREE.Vector2(W / 2, D / 2) },
      },
      vertexShader: `
        uniform float uTime; uniform mat4 uReflVP; varying vec3 vW; varying vec4 vReflClip; varying vec3 vN;
        float wave(vec2 p, float t){ return 0.0006*sin(p.x*31.+t*1.1) + 0.0004*sin(p.y*43.-t*0.9+p.x*9.) + 0.0002*sin((p.x+p.y)*71.+t*1.8) + 0.0001*sin(p.x*131.-p.y*97.+t*2.3); }
        void main(){
          vec4 w = modelMatrix * vec4(position,1.);
          float e = 0.0006;
          float h = wave(w.xz,uTime), hx = wave(w.xz+vec2(e,0.),uTime), hz = wave(w.xz+vec2(0.,e),uTime);
          w.y += h; vN = normalize(vec3(-(hx-h)/e, 1., -(hz-h)/e));
          vW = w.xyz; vReflClip = uReflVP * w;
          gl_Position = projectionMatrix * viewMatrix * w;
        }`,
      fragmentShader: `
        uniform vec4 uRip[6]; uniform float uTime;
        float ripple(vec2 p, float t){
          float h = 0.;
          for (int i = 0; i < 6; i++) {
            float age = t - uRip[i].z; if (age < 0. || age > 3.) continue;
            float r = length(p - uRip[i].xy), front = age * 0.09;
            float env = exp(-pow((r - front) / 0.012, 2.)) * exp(-age * 1.3) * uRip[i].w;
            h += 0.00011 * env * cos((r - front) * 420.);
          }
          return h;
        }
        uniform sampler2D uRefr; uniform sampler2D uRefl; uniform vec2 uRes; uniform float uUseRT;
        uniform vec3 uTint; uniform vec3 uSky; uniform vec2 uHalf;
        varying vec3 vW; varying vec4 vReflClip; varying vec3 vN;
        void main(){
          vec3 nW = vN;
          { float e = 0.0005, r0 = ripple(vW.xz, uTime);                       // expanding rings from gulps and bubbles, per pixel
            nW = normalize(nW + vec3(-(ripple(vW.xz + vec2(e, 0.), uTime) - r0) / e, 0., -(ripple(vW.xz + vec2(0., e), uTime) - r0) / e)); }
          vec3 V = normalize(cameraPosition - vW);
          bool above = cameraPosition.y > vW.y;
          vec3 N = above ? nW : -nW;
          float cosT = clamp(abs(dot(V, N)), 0., 1.);
          vec2 sUV = gl_FragCoord.xy / uRes;
          vec2 off = nW.xz * 0.12;
          vec3 refr = uUseRT > .5 ? texture2D(uRefr, clamp(sUV + off, 0.001, .999)).rgb : uTint;
          vec3 col;
          if (above) {
            float fres = 0.03 + 0.55 * pow(1. - cosT, 5.);
            col = mix(refr * mix(vec3(1.), uTint, .12), uSky, fres * mix(1., 0.4, smoothstep(0.55, 0.95, abs(V.y))));
          } else {
            vec2 rUV = vReflClip.xy / vReflClip.w * .5 + .5;
            vec3 refl = uUseRT > .5 ? texture2D(uRefl, clamp(rUV + off, 0.001, .999)).rgb : uTint * .7;
            float tir = 1. - smoothstep(0.6, 0.72, cosT);          // total internal reflection past ~48.6 deg
            col = mix(refr * 0.85 + uTint * 0.15, max(refl, uTint * 0.8), max(tir, 0.3) * 0.8);
          }
          vec3 L = normalize(vec3(0.05, 1., 0.12));
          // glare: full at grazing angles, faint when looking straight down so the fish stay visible from above
          float topView = smoothstep(0.55, 0.95, abs(V.y));
          float spec = pow(max(dot(reflect(-L, nW), V), 0.), 120.);
          col += (spec * 0.6 + pow(max(dot(reflect(-L, nW), V), 0.), 900.) * 1.4) * mix(1., 0.15, topView);
          vec2 edge = uHalf - abs(vW.xz);                          // meniscus along the glass
          col += 0.14 * (1. - smoothstep(0.0, 0.004, min(edge.x, edge.y)));
          gl_FragColor = vec4(col, uUseRT > .5 ? 1. : 0.25 + 0.4 * (1. - cosT));
          #include <colorspace_fragment>
        }`,
    });
    surface = new THREE.Mesh(new THREE.PlaneGeometry(W - 0.0004, D - 0.0004, STD ? 96 : 48, STD ? 48 : 24), mat);
    surface.rotation.x = -Math.PI / 2; surface.position.y = WL; surface.renderOrder = 3; scene.add(surface);
    return res;
  }
  let surfRes;

  // ---------- camera & views ----------
  const controls = new THREE.OrbitControls(camera, canvas);
  controls.enableDamping = true; controls.minDistance = 0.2; controls.maxDistance = 2.2;
  controls.maxPolarAngle = Math.PI * 0.62; controls.target.set(0, 0.16, 0);
  // The header, the fish card (on phones) and the control bar cover parts of the canvas. The view is shifted so the
  // tank (or the watched fish) sits in the middle of the part left free, and sized to fit that part.
  let freeFrac = 1;
  function frameFreeArea() {
    const r = stage.getBoundingClientRect(), H0 = r.height;
    if (!H0) return;
    let top = document.querySelector('header').getBoundingClientRect().bottom - r.top + 4;
    const info = $('info');
    if (!info.hidden && r.width <= 600) top = Math.max(top, info.getBoundingClientRect().bottom - r.top + 4);
    const bottom = document.querySelector('.bar').getBoundingClientRect().top - r.top - 4;
    const t = Math.max(0, Math.min(top, H0 * 0.45)), b = Math.max(t + H0 * 0.3, Math.min(bottom, H0));
    freeFrac = (b - t) / H0;
    const shift = H0 / 2 - (t + b) / 2;                       // >0: centre moves up
    if (Math.abs(shift) < 1) camera.clearViewOffset();
    else camera.setViewOffset(r.width, H0, 0, shift, r.width, H0);
    camera.updateProjectionMatrix();
  }
  function fitDistance(margin = 1.08) {
    const vFov = 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) * freeFrac), hFov = 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) * camera.aspect);
    return Math.max((W / 2 * margin) / Math.tan(hFov / 2) + D / 2, (H / 2 * margin) / Math.tan(vFov / 2) + D / 2);
  }
  const VIEWS = {
    front: () => [[0, 0.18, fitDistance()], [0, 0.165, 0]],
    oblique: () => { const d = fitDistance(1.02); return [[-d * 0.5, 0.18 + d * 0.3, d * 0.8], [0, 0.13, 0]]; },
    top: () => [[0, fitDistance(1.15) + WL, 0.001], [0, 0, 0]],
  };
  function setView(n) { stopWatching(); const [p, t] = VIEWS[n](); camera.position.set(...p); controls.target.set(...t); controls.update(); }
  document.querySelectorAll('[data-view]').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));

  // ---------- watch one fish ----------
  let watchId = null; const watchPrev = new THREE.Vector3(), watchNow = new THREE.Vector3();
  function watchDistance() {           // fit the whole fish (about 0.10-0.13 m with the sword) across the narrower side
    const vFov = 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) * freeFrac), hFov = 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) * camera.aspect);
    return Math.max(0.13, 0.07 / Math.tan(Math.min(hFov, vFov) / 2));
  }
  function startWatching(id) {
    const F = fishes.find(f => f.id === id); if (!F) return;
    if (mode === 'edit') setMode('view');
    for (const f of fishes) f.paused = false;
    watchId = id;
    // show the card and the watch controls first, so the view can be framed in the space they leave
    const [name, sci, text] = INFO[id];
    $('info-name').textContent = name; $('info-sci').textContent = sci; $('info-text').textContent = text;
    $('info').hidden = false; $('info').classList.remove('open'); document.body.classList.add('watching');
    $('variety-select').value = F.variety; $('watch-select').value = id; $('watch-bar').hidden = false; $('views').hidden = true;
    $('watch-pause').setAttribute('aria-pressed', 'false'); $('watch-pause').textContent = '止める';
    for (const m of plantMats) { m.transparent = true; m.opacity = 0.22; m.depthWrite = false; m.needsUpdate = true; }
    renderer.setClearColor(WATER, 1); resize();
    F.root.getWorldPosition(watchNow);
    const s = LIB.watchStart([watchNow.x, watchNow.y, watchNow.z], F.yawS ?? 0, { aspect: camera.aspect, distance: watchDistance() });
    camera.position.set(...LIB.clampWatchCamera(s.camera, { w: W, d: D }, { floorY: 0.07 })); controls.target.set(...s.target);
    controls.minDistance = 0.06; controls.update(); watchPrev.copy(watchNow);
  }
  function stopWatching() {
    if (!watchId) return;
    for (const f of fishes) f.paused = false;
    watchId = null; $('info').hidden = true; document.body.classList.remove('watching'); $('watch-select').value = ''; $('watch-bar').hidden = true; $('views').hidden = false;
    controls.minDistance = 0.2;
    for (const m of plantMats) { m.transparent = false; m.opacity = 1; m.depthWrite = true; m.needsUpdate = true; }
    renderer.setClearColor(ROOM, 1); resize();
  }
  function followWatched() {
    if (!watchId) return;
    const F = fishes.find(f => f.id === watchId);
    F.root.getWorldPosition(watchNow);
    const d = LIB.followDelta([watchPrev.x, watchPrev.y, watchPrev.z], [watchNow.x, watchNow.y, watchNow.z]);
    camera.position.x += d[0]; camera.position.y += d[1]; camera.position.z += d[2];
    controls.target.x += d[0]; controls.target.y += d[1]; controls.target.z += d[2];
    camera.position.set(...LIB.clampWatchCamera([camera.position.x, camera.position.y, camera.position.z], { w: W, d: D }, { floorY: 0.07 }));
    watchPrev.copy(watchNow);
  }
  $('variety-select').addEventListener('change', async e => {
    if (!watchId) return; const id = watchId, sel = e.target; sel.disabled = true;
    try { await setVariety(id, sel.value); flash(VARIETIES[sel.value].name + 'に切り替えました'); }
    catch (err) { console.error(err); flash('模様を読み込めませんでした'); sel.value = fishes.find(f => f.id === id).variety; }
    finally { sel.disabled = false; }
  });
  $('watch-select').addEventListener('change', e => { if (e.target.value) startWatching(e.target.value); else setView('front'); });
  $('watch-next').addEventListener('click', () => startWatching(LIB.nextWatchId(fishes.map(f => f.id), watchId)));
  $('watch-end').addEventListener('click', () => setView('front'));
  $('watch-pause').addEventListener('click', () => {
    const F = fishes.find(f => f.id === watchId); if (!F) return;
    F.paused = !F.paused; $('watch-pause').setAttribute('aria-pressed', F.paused); $('watch-pause').textContent = F.paused ? '泳がせる' : '止める';
  });
  $('info-text').addEventListener('click', () => { $('info').classList.toggle('open'); frameFreeArea(); });

  function resize() {
    const r = stage.getBoundingClientRect();
    const size = LIB.aquariumDrawingSize(quality, r.width, r.height, devicePixelRatio);
    renderer.setPixelRatio(size.pixelRatio); renderer.setSize(size.cssWidth, size.cssHeight, false);
    camera.aspect = size.cssWidth / size.cssHeight; camera.fov = camera.aspect < 1 ? 48 : 34; camera.updateProjectionMatrix();
    const dw = size.drawingWidth, dh = size.drawingHeight;
    if (rtRefr) { rtRefr.setSize(dw >> 1, dh >> 1); rtRefl.setSize(dw >> 1, dh >> 1); }
    surfRes?.set(dw, dh);
    // panels sit just above the control bar, which wraps to several rows on narrow screens
    const bh = document.querySelector('.bar').offsetHeight;
    $('edit-panel').style.bottom = bh + 6 + 'px';
    // on phones the fish card sits right under the title, above the tank
    $('info').style.top = r.width <= 600 ? document.querySelector('header').getBoundingClientRect().bottom - r.top + 6 + 'px' : '';
    frameFreeArea();
  }

  // ---------- editing ----------
  let mode = 'view', selected = null, drag = null;
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), hit = new THREE.Vector3();
  const ring = new THREE.Mesh(new THREE.RingGeometry(1, 1.08, 64), new THREE.MeshBasicMaterial({ color: 0xff8a4c, transparent: true, opacity: .85, depthTest: false }));
  ring.rotation.x = -Math.PI / 2; ring.renderOrder = 5; ring.visible = false; scene.add(ring);
  function setMode(m) {
    mode = m; document.body.dataset.mode = m;
    $('mode-view').setAttribute('aria-pressed', m === 'view'); $('mode-edit').setAttribute('aria-pressed', m === 'edit');
    $('edit-panel').hidden = m !== 'edit';
    if (m === 'view') select(null); else { stopWatching(); if (!selected) select(approved[0].id); }
    resize();
  }
  $('mode-view').addEventListener('click', () => setMode('view'));
  $('mode-edit').addEventListener('click', () => setMode('edit'));
  function select(id) { selected = id; ring.visible = !!id; $('obj-select').value = id || ''; updatePanel(); }
  function updatePanel() {
    if (!selected) { $('obj-controls').hidden = true; return; }
    const e = editables.get(selected), o = state.snapshot().objects.find(o => o.id === selected);
    $('obj-controls').hidden = false;
    $('pos-x').value = (o.position[0] / cm).toFixed(1); $('pos-z').value = (o.position[2] / cm).toFixed(1);
    $('rot-y').value = Math.round(THREE.MathUtils.radToDeg(o.rotation[1]) % 360);
    $('stone-color').hidden = e.kind !== 'stone';
    if (e.kind === 'stone') document.querySelectorAll('[data-color]').forEach(b => b.setAttribute('aria-pressed', b.dataset.color === o.colorId));
    ring.scale.setScalar(e.radius + 0.008); ring.position.set(e.root.position.x, e.root.position.y + 0.002, e.root.position.z);
  }
  function setTransform(id, x, z, ry) { const [cx, cz] = clampPos(id, x, z); state.setTransform(id, { position: [cx, 0, cz], rotation: [0, ry, 0] }); applyState(); save(); }
  const current = id => state.snapshot().objects.find(o => o.id === id);
  $('obj-select').addEventListener('change', e => select(e.target.value || null));
  for (const [inp, f] of [['pos-x', (o, v) => [v * cm, o.position[2], o.rotation[1]]], ['pos-z', (o, v) => [o.position[0], v * cm, o.rotation[1]]],
    ['rot-y', (o, v) => [o.position[0], o.position[2], THREE.MathUtils.degToRad(v)]]]) {
    $(inp).addEventListener('input', e => { if (!selected) return; const o = current(selected); setTransform(selected, ...f(o, Number(e.target.value))); });
  }
  document.querySelectorAll('[data-color]').forEach(b => b.addEventListener('click', () => {
    if (!selected || editables.get(selected).kind !== 'stone') return;
    state.setStoneColor(selected, b.dataset.color); applyState(); save();
  }));
  document.querySelectorAll('[data-all-color]').forEach(b => b.addEventListener('click', () => { state.setAllStoneColors(b.dataset.allColor); applyState(); save(); }));
  $('reset').addEventListener('click', () => { state.restoreDefault(); applyState(); save(); flash('承認した配置と色に戻しました'); });
  function flash(text) { const n = $('toast'); n.textContent = text; n.hidden = false; clearTimeout(flash.t); flash.t = setTimeout(() => n.hidden = true, 2200); }

  function setRay(ev) {
    const r = canvas.getBoundingClientRect();
    ndc.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
  }
  function pickEditable(ev) {
    setRay(ev);
    const hits = ray.intersectObjects([...editables.values()].map(e => e.root), true);
    for (const h of hits) { let o = h.object; while (o && !o.userData.id) o = o.parent; if (o) return { id: o.userData.id, point: h.point }; }
    return null;
  }
  function pickFish(ev) {               // the first thing hit must be a fish (not a stone in front of it)
    setRay(ev);
    const targets = [...fishes.map(f => f.root), ...[...editables.values()].filter(e => e.kind === 'stone').map(e => e.root)];
    const h = ray.intersectObjects(targets, true)[0];
    return h?.object.userData.fishId || null;
  }
  let down = null;
  canvas.addEventListener('pointerdown', ev => {
    down = { x: ev.clientX, y: ev.clientY };
    if (mode !== 'edit') return;
    const p = pickEditable(ev);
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
    const [cx, cz] = clampPos(drag.id, hit.x + drag.dx, hit.z + drag.dz);
    state.setTransform(drag.id, { position: [cx, 0, cz], rotation: o.rotation }); applyState();
  });
  const endDrag = ev => {
    if (mode === 'view' && down && LIB.isTap(down, { x: ev.clientX, y: ev.clientY })) { const id = pickFish(ev); if (id) startWatching(id); }
    down = null;
    if (!drag) return; if (ev.pointerId === drag.pointer) { drag = null; controls.enabled = true; save(); }
  };
  canvas.addEventListener('pointerup', endDrag); canvas.addEventListener('pointercancel', () => { down = null; if (drag) { drag = null; controls.enabled = true; save(); } });

  // ---------- BGM: starts only from the button (browsers block autoplay); loops; remembers the choice per browser ----------
  const bgm = new Audio(A.audio?.bgm || ''); bgm.loop = true; bgm.volume = 0.45; bgm.preload = 'none';
  const BGM_KEY = 'mixed-swordtail:bgm';
  const setBgm = on => {
    $('bgm').setAttribute('aria-pressed', on); $('bgm').textContent = on ? '♪ BGM 停止' : '♪ BGM';
    if (on) bgm.play().catch(() => { $('bgm').setAttribute('aria-pressed', false); $('bgm').textContent = '♪ BGM'; flash('BGMを再生できませんでした'); });
    else bgm.pause();
    store.set(BGM_KEY, on ? '1' : '0');
  };
  $('bgm').addEventListener('click', () => setBgm(bgm.paused));
  document.addEventListener('visibilitychange', () => { if (document.hidden && !bgm.paused) { bgm.pause(); bgm.dataset.resume = '1'; } else if (!document.hidden && bgm.dataset.resume) { delete bgm.dataset.resume; bgm.play().catch(() => {}); } });

  // ---------- loop ----------
  const clock = new THREE.Clock(); let acc = 0, t = 0;
  const frameMin = 1 / quality.fps;
  const tmpTarget = new THREE.Vector3();
  function renderWaterPasses() {
    surface.visible = false; ring.visible = false;
    renderer.setRenderTarget(rtRefr); renderer.render(scene, camera);
    reflCam.copy(camera);
    reflCam.position.set(camera.position.x, 2 * WL - camera.position.y, camera.position.z);
    tmpTarget.copy(controls.target); tmpTarget.y = 2 * WL - tmpTarget.y;
    reflCam.up.set(0, 1, 0); reflCam.lookAt(tmpTarget); reflCam.updateMatrixWorld();
    surface.material.uniforms.uReflVP.value.multiplyMatrices(reflCam.projectionMatrix, reflCam.matrixWorldInverse);
    renderer.setRenderTarget(rtRefl); renderer.render(scene, reflCam);
    renderer.setRenderTarget(null); surface.visible = true; ring.visible = !!selected;
  }
  function step(dt) {
    t += dt; uniformsCommon.uTime.value = t;
    for (const F of fishes) updateFish(F, dt);
    updateGrit(dt); updateBubbles(dt, t);
    updateWaterLife(t);
    followWatched();
  }
  function draw() { controls.update(); camera.getWorldDirection(_camDir); shaftSide.value = 1 - THREE.MathUtils.smoothstep(-_camDir.y, 0.45, 0.85); if (STD && surface) renderWaterPasses(); renderer.render(scene, camera); }
  function loop() {
    requestAnimationFrame(loop);
    if (document.hidden) { clock.getDelta(); return; }
    const d = Math.min(clock.getDelta(), 0.1); acc += d;
    if (acc < frameMin * 0.95) return;
    const dt = Math.min(acc, 0.1); acc = 0;
    step(dt); draw();
  }

  // ---------- start ----------
  (async () => {
    try {
      say('水槽を準備しています…');
      const hasStones = L.objects.some(o => o.kind === 'stone');
      if (hasStones) {
        const [sT, sN, sR] = await Promise.all([tex(A.textures['stone-tripo']), tex(A.textures['stone-tripo-n'], { srgb: false }), tex(A.textures['stone-tripo-rm'], { srgb: false })]);
        for (const t of [sT, sN, sR]) t.flipY = false;       // glTF UVs
        stoneMats = { blue: tripoStoneMaterial(sT, sN, sR, false), black: tripoStoneMaterial(sT, sN, sR, true) };
        await loadStoneShapes();
      }
      $('all-stones').hidden = !hasStones;
      await buildTank();
      for (const o of L.objects) { if (o.kind === 'stone') makeStone(o); if (o.kind === 'plant') makePlant(o); }
      const sel = $('obj-select');
      for (const o of approved) sel.append(new Option(editables.get(o.id).label, o.id));
      if (loadSaved()) flash('前回の配置を読み込みました');
      applyState();
      surfRes = buildWater();
      resize(); setView('front');
      addEventListener('resize', resize);
      say('ソードテールを呼んでいます…');
      await loadFishGeometry();
      for (const [i, f] of L.fish.entries()) await loadFish(f, i);   // one at a time: lower peak memory on phones
      for (const [k, V] of Object.entries(VARIETIES)) $('variety-select').append(new Option(V.name, k));
      $('variety-select').hidden = Object.keys(VARIETIES).length < 2;
      for (const f of L.fish) $('watch-select').append(new Option('観察：' + INFO[f.id][0], f.id));
      status.hidden = true; clearTimeout(slowTimer);
      step(0.016); loop();
      if (STD) setTimeout(() => store.set(TRY_KEY, ''), 6000);         // survived the first seconds: standard works here
      if (fellBack) flash('前回、標準表示を開けなかったため軽量表示で開きました');
      window.__aquarium = {                    // for automated checks
        advance(sec) { for (let k = 0; k < Math.round(sec * 30); k++) step(1 / 30); draw(); },
        watch: startWatching, view: setView, mode: setMode, state, fishes, select, camera, controls, scene,
      };
    } catch (e) {
      console.error(e);
      say('読み込みに失敗しました。通信状態を確かめて再読み込みしてください。（' + (e.message || e) + '）', true);
    }
  })();
  setMode('view');
})();
