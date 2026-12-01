/* 共生ハゼの水槽 — three.js r170 (window.THREE) + AquariumLib (mobile-quality).
   Assets come from window.AQUARIUM_ASSETS: relative URLs (published page) or data: URIs (offline file).
   Units: metres. Tank floor centre at the origin, +y up, front glass +z, left -x. Approved layout v3. */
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
  const QUALITY_KEY = 'goby-shrimp-reef:quality';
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
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.08;
  renderer.setClearColor(0x05080c, 1);
  if (STD) { renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; }
  const scene = new THREE.Scene();
  const WATER_FOG = new THREE.Color(0x0a2a66);
  scene.fog = new THREE.FogExp2(WATER_FOG, 0.55);
  const camera = new THREE.PerspectiveCamera(34, 1, 0.005, 10);

  // reef LEDs: a cool-white main light from above (casts the shadows), an actinic-blue fill, a dim blue ambient
  scene.add(new THREE.HemisphereLight(0x8aa8ff, 0x1c2040, 0.7));
  const sun = new THREE.DirectionalLight(0xe4ecff, 2.5); sun.position.set(0.06, 0.6, 0.12); scene.add(sun); scene.add(sun.target);
  const actinic = new THREE.DirectionalLight(0x3a52ff, 2.0); actinic.position.set(-0.12, 0.6, 0.02); scene.add(actinic);
  const rim = new THREE.DirectionalLight(0x6f7dff, 0.6); rim.position.set(0, 0.2, -0.5); scene.add(rim);
  if (STD) {
    sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
    const c = sun.shadow.camera; c.left = -0.2; c.right = 0.2; c.top = 0.2; c.bottom = -0.2; c.near = 0.1; c.far = 1.2;
    sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.0008; sun.shadow.radius = 3;
  }

  // ---------- tank geometry ----------
  const T = L.tank, W = T.w, D = T.d, H = T.h, WL = T.water;
  let burrowE = { x: L.burrow.x, z: L.burrow.z, out: L.burrow.out_deg * Math.PI / 180 };
  const baseGround = (x, z) => L.sand.front + (L.sand.back - L.sand.front) * (0.5 - z / D)
    + 0.0016 * Math.sin(x * 47.0 + z * 21.0) + 0.0009 * Math.sin(x * 113.0 - z * 79.0) + 0.0006 * Math.sin(x * 211.0 + z * 167.0);
  // the burrow: a dish in front of the entrance with the sand the shrimp pushed out heaped around its open side
  function crater(x, z) {
    const dx = x - burrowE.x, dz = z - burrowE.z;
    const ox = Math.sin(burrowE.out), oz = Math.cos(burrowE.out);
    const along = dx * ox + dz * oz, across = -dx * oz + dz * ox;
    const r = Math.hypot(along * 0.85, across);
    let h = -0.011 * Math.exp(-(r * r) / 0.00011);                                      // the entrance dish
    const fan = Math.max(0, along) / 0.05;                                                // the spoil heap opens to the front
    h += 0.0055 * Math.exp(-((r - 0.026) ** 2) / 0.00009) * (0.35 + 0.65 * Math.min(1, fan * 1.4));
    return h;
  }
  const ground = (x, z) => baseGround(x, z) + crater(x, z);

  const uTime = { value: 0 };
  const loader = new THREE.TextureLoader();
  const tex = (url, { repeat, srgb = true } = {}) => new Promise((ok, fail) => loader.load(url, t => {
    t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); }
    t.anisotropy = STD ? 8 : 2; ok(t);
  }, undefined, () => fail(new Error('画像を読み込めませんでした: ' + String(url).slice(0, 60)))));
  function seeded(id) { let h = 2166136261; for (const c of id) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return () => ((h = Math.imul(h ^ (h >>> 15), 2246822507) >>> 0) / 4294967296); }

  // Caustics: the moving net of light the rippling surface throws below, strongest on up-facing surfaces.
  // Shared GLSL; strength is a uniform so all materials of one kind share one program.
  const CAUSTIC_VERT_HEAD = 'varying vec3 vCWorld; varying vec3 vCNormal;\n';
  const CAUSTIC_VERT = `#include <project_vertex>
    vCWorld = (modelMatrix * vec4(transformed, 1.)).xyz; vCNormal = normalize(mat3(modelMatrix) * objectNormal);`;
  const CAUSTIC_FRAG_HEAD = `uniform float uTime; uniform float uCaustic; varying vec3 vCWorld; varying vec3 vCNormal;
    float cnet(vec2 p, float t){
      float a = sin(p.x + t * 0.9 + sin(p.y * 0.7 + t * 0.5) * 1.8) * sin(p.y * 1.13 - t * 0.7 + sin(p.x * 0.8 - t * 0.4) * 1.8);
      return pow(1. - abs(a), 7.);
    }
    float caustic(vec3 w, float t){ vec2 p = w.xz * 72. + w.y * 9.; return 0.55 * cnet(p, t) + 0.45 * cnet(p * 1.63 + 3.1, t * 1.25); }\n`;
  const CAUSTIC_FRAG = `float cUp = smoothstep(0.05, 0.85, normalize(vCNormal).y);
    float cDepth = smoothstep(${(WL + 0.02).toFixed(3)}, 0.0, vCWorld.y) * 0.4 + 0.6;
    outgoingLight *= 1. + uCaustic * cUp * cDepth * caustic(vCWorld, uTime);
    #include <opaque_fragment>`;
  function addCaustics(sh, strength) {
    sh.uniforms.uTime = uTime; sh.uniforms.uCaustic = { value: strength };
    sh.vertexShader = CAUSTIC_VERT_HEAD + sh.vertexShader.replace('#include <project_vertex>', CAUSTIC_VERT);
    sh.fragmentShader = CAUSTIC_FRAG_HEAD + sh.fragmentShader.replace('#include <opaque_fragment>', CAUSTIC_FRAG);
  }

  // ---------- sand bed ----------
  let sandGeo, specks, rays = [];
  async function buildTank() {
    const tile = L.sand.tile_m;
    const [sandT, sandN] = await Promise.all([
      tex(STD ? A.textures.sand : A.textures.sandLight, { repeat: [W / tile, D / tile] }),
      STD ? tex(A.textures.sandNormal, { repeat: [W / tile, D / tile], srgb: false }) : Promise.resolve(null)]);
    const N = STD ? 220 : 130;
    sandGeo = new THREE.PlaneGeometry(W - 0.0008, D - 0.0008, N, N); sandGeo.rotateX(-Math.PI / 2);
    const sandMat = new THREE.MeshStandardMaterial({ color: 0xfff2dc, map: sandT, normalMap: sandN, normalScale: new THREE.Vector2(0.9, 0.9), roughness: 0.92, metalness: 0 });
    sandMat.onBeforeCompile = sh => addCaustics(sh, STD ? 0.85 : 0.6);
    sandMat.customProgramCacheKey = () => 'sand';
    const sand = new THREE.Mesh(sandGeo, sandMat); sand.receiveShadow = true; sand.name = 'sand'; scene.add(sand);
    updateSand();
    // the bed is a solid layer: cut faces down to the tank floor and the underside, all opaque
    const cutT = sandT.clone(); cutT.repeat.set(1, 1); cutT.offset.set(0.3, 0.1); cutT.needsUpdate = true;
    const cutMat = new THREE.MeshStandardMaterial({ map: cutT, color: 0xf3e9d6, roughness: 1, side: THREE.DoubleSide });
    const NS = 160, TILE = tile;
    const skirt = (x0, z0, x1, z1) => {
      const P = [], UV = [], I = [];
      for (let i = 0; i <= NS; i++) {
        const k = i / NS, x = x0 + (x1 - x0) * k, z = z0 + (z1 - z0) * k, top = baseGround(x, z), d = Math.hypot(x - x0, z - z0);
        P.push(x, top, z, x, 0.0002, z); UV.push(d / TILE, top / TILE, d / TILE, 0);
        if (i) { const a = (i - 1) * 2; I.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
      }
      const sg = new THREE.BufferGeometry();
      sg.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); sg.setAttribute('uv', new THREE.Float32BufferAttribute(UV, 2));
      sg.setIndex(I); sg.computeVertexNormals(); scene.add(new THREE.Mesh(sg, cutMat));
    };
    const hw = W / 2 - 0.0004, hd = D / 2 - 0.0004;
    skirt(-hw, hd, hw, hd); skirt(-hw, -hd, hw, -hd); skirt(-hw, -hd, -hw, hd); skirt(hw, -hd, hw, hd);
    const base = new THREE.Mesh(new THREE.PlaneGeometry(W, D), new THREE.MeshStandardMaterial({ color: 0x8f8778, roughness: 1, side: THREE.DoubleSide }));
    base.rotation.x = -Math.PI / 2; base.position.y = 0.0001; scene.add(base);

    // back screen: a deep reef-blue backdrop, single-sided so it disappears when the camera is behind the tank
    const cv = document.createElement('canvas'); cv.width = 64; cv.height = 512;
    const g = cv.getContext('2d'); const gr = g.createLinearGradient(0, 0, 0, 512);
    gr.addColorStop(0, '#1a3fa8'); gr.addColorStop(0.45, '#0e2470'); gr.addColorStop(1, '#050c2c');
    g.fillStyle = gr; g.fillRect(0, 0, 64, 512);
    const bt = new THREE.CanvasTexture(cv); bt.colorSpace = THREE.SRGBColorSpace;
    const back = new THREE.Mesh(new THREE.PlaneGeometry(W, H), new THREE.MeshBasicMaterial({ map: bt, fog: false, side: THREE.FrontSide }));
    back.position.set(0, H / 2, -D / 2 - 0.003); scene.add(back);
    // the side panes: what shows through them is the blue-lit room, a little darker than the back screen
    for (const sx of [-1, 1]) {
      const side = new THREE.Mesh(new THREE.PlaneGeometry(D, H), new THREE.MeshBasicMaterial({ map: bt, color: 0x9aa7b5, fog: false, side: THREE.FrontSide }));
      side.position.set(sx * (W / 2 + 0.003), H / 2, 0); side.rotation.y = -sx * Math.PI / 2; scene.add(side);
    }

    // glass: faint panes, green-tinted edges, black silicone in the corners, a dark stand underneath
    const glassMat = new THREE.MeshBasicMaterial({ color: 0xcfe8ef, transparent: true, opacity: 0.035, depthWrite: false, side: THREE.DoubleSide, fog: false });
    for (const [w, h, x, y, z, ry] of [[W, H, 0, H / 2, D / 2, 0], [D, H, -W / 2, H / 2, 0, Math.PI / 2], [D, H, W / 2, H / 2, 0, Math.PI / 2], [W, H, 0, H / 2, -D / 2, 0]]) {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), glassMat); m.position.set(x, y, z); m.rotation.y = ry; m.renderOrder = 4; scene.add(m);
    }
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(W, H, D)), new THREE.LineBasicMaterial({ color: 0x7fb9a8, transparent: true, opacity: 0.55, fog: false }));
    edges.position.y = H / 2; scene.add(edges);
    const sil = new THREE.MeshStandardMaterial({ color: 0x0b0d10, roughness: 0.6 });
    for (const [x, z] of [[-W / 2, -D / 2], [W / 2, -D / 2], [-W / 2, D / 2], [W / 2, D / 2]]) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(0.004, H, 0.004), sil); m.position.set(x - Math.sign(x) * 0.002, H / 2, z - Math.sign(z) * 0.002); scene.add(m);
    }
    const stand = new THREE.Mesh(new THREE.BoxGeometry(W + 0.04, 0.5, D + 0.04), new THREE.MeshStandardMaterial({ color: 0x15171a, roughness: 0.55, metalness: 0.1 }));
    stand.position.y = -0.25 - 0.006; stand.receiveShadow = true; scene.add(stand);
    const mat = new THREE.Mesh(new THREE.BoxGeometry(W + 0.002, 0.006, D + 0.002), new THREE.MeshStandardMaterial({ color: 0x0a0b0d, roughness: 0.9 }));
    mat.position.y = -0.003; scene.add(mat);

    // suspended specks drifting in the current (one draw call)
    const n = STD ? 700 : 300, pos = new Float32Array(n * 3), seed = new Float32Array(n);
    const rr = seeded('specks');
    for (let i = 0; i < n; i++) { pos[i * 3] = (rr() - .5) * W; pos[i * 3 + 1] = 0.02 + rr() * (WL - 0.02); pos[i * 3 + 2] = (rr() - .5) * D; seed[i] = rr(); }
    const sg = new THREE.BufferGeometry();
    sg.setAttribute('position', new THREE.BufferAttribute(pos, 3)); sg.setAttribute('aSeed', new THREE.BufferAttribute(seed, 1));
    specks = new THREE.Points(sg, new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: { uTime, uW: { value: W }, uScale: { value: 1 } },
      vertexShader: `uniform float uTime, uW, uScale; attribute float aSeed; varying float vA;
        void main(){
          vec3 p = position;
          p.x = mod(p.x + uW * .5 + uTime * (0.002 + 0.006 * aSeed), uW) - uW * .5;
          p.y += 0.006 * sin(uTime * 0.35 + aSeed * 40.); p.z += 0.004 * cos(uTime * 0.3 + aSeed * 23.);
          vec4 mv = modelViewMatrix * vec4(p, 1.);
          gl_Position = projectionMatrix * mv;
          gl_PointSize = uScale * (0.35 + 0.8 * aSeed) / -mv.z;
          vA = 0.10 + 0.22 * aSeed;
        }`,
      fragmentShader: `varying float vA; void main(){ float d = length(gl_PointCoord - .5); gl_FragColor = vec4(vec3(.85,.93,1.), vA * smoothstep(.5, .05, d)); }`,
    }));
    specks.frustumCulled = false; scene.add(specks);

    // light shafts from the LEDs: a few soft, slowly shifting columns (additive, no depth write)
    const shaftMat = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
      uniforms: { uTime, uStrength: { value: STD ? 0.075 : 0.05 }, uSide: { value: 1 } },
      vertexShader: `varying vec2 vUv; varying vec3 vW; void main(){ vUv = uv; vW = (modelMatrix*vec4(position,1.)).xyz; gl_Position = projectionMatrix*viewMatrix*vec4(vW,1.); }`,
      fragmentShader: `uniform float uTime, uStrength, uSide; varying vec2 vUv; varying vec3 vW;
        void main(){
          float edge = smoothstep(0., .35, vUv.x) * smoothstep(1., .65, vUv.x);
          float fall = pow(vUv.y, 1.6);
          float flick = 0.6 + 0.4 * sin(vW.x * 60. + uTime * 0.6) * sin(vW.z * 47. - uTime * 0.45);
          gl_FragColor = vec4(vec3(.62,.8,1.) * uStrength * uSide * edge * fall * flick, 1.);
        }`,
    });
    const rs = seeded('shafts');
    for (let i = 0; i < (STD ? 7 : 4); i++) {
      const w = 0.018 + rs() * 0.03, h = WL - 0.03;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), shaftMat);
      m.position.set((rs() - 0.5) * (W - 0.06), 0.03 + h / 2, (rs() - 0.5) * (D - 0.08));
      m.rotation.z = (rs() - 0.5) * 0.22; m.userData.lean = m.rotation.z; m.renderOrder = 5; scene.add(m); rays.push(m);
    }
  }
  function updateSand() {
    const p = sandGeo.attributes.position;
    for (let i = 0; i < p.count; i++) p.setY(i, ground(p.getX(i), p.getZ(i)));
    p.needsUpdate = true; sandGeo.computeVertexNormals();
  }
  const tmpE = new THREE.Euler();
  // ---------- props: live rock, soft coral, bubble discs, Fungia (user's Tripo models) ----------
  const propData = {};
  async function loadProp(key) {
    if (propData[key]) return propData[key];
    const M = A.props[key];
    const res = await fetch(M.geometry); if (!res.ok) throw new Error('モデルを読み込めませんでした: ' + key);
    const d = await res.json();
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(d.p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(d.n, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(d.uv, 2)); g.setIndex(d.i); g.computeBoundingBox();
    g.setAttribute('aMark', new THREE.Float32BufferAttribute(d.mark || new Array(d.p.length / 3).fill(0), 1));
    const map = await tex(STD ? M['2048'] : M['1024']); map.flipY = false;
    const normal = M.normal && STD ? await tex(M.normal, { srgb: false }) : null; if (normal) normal.flipY = false;
    return (propData[key] = { g, map, normal, size: d.size });
  }
  const ROCK_TINT = { purple: [0, 1, 1], pink: [0.06, 1.08, 1.05], mauve: [-0.05, 0.8, 1.02] };   // hue shift (turns), saturation, value
  function propMaterial(key, P) {
    const opts = { map: P.map, roughness: 0.8, metalness: 0 };
    if (P.normal) opts.normalMap = P.normal;
    if (key === 'bubble' || key === 'kusabi') opts.roughness = 0.55;
    if (key === 'softcoral') { opts.roughness = 0.55; opts.color = new THREE.Color(1.0, 0.88, 0.86); }
    if (key === 'rock') opts.roughness = 0.93;
    const m = new THREE.MeshStandardMaterial(opts);
    const u = { uSway: { value: key === 'softcoral' ? 1 : 0 }, uPulse: { value: key === 'bubble' ? 1 : 0 }, uH: { value: P.size[1] }, uPhase: { value: 0 },
      uTint: { value: new THREE.Vector3(0, 1, 1) },
      // fluorescence under the actinic blue: strength per prop (corals glow, the coralline rock a little)
      uFluor: { value: { kusabi: 0.55, bubble: 0.45, softcoral: 0.12, rock: 0.12 }[key] },
      uTent: { value: { kusabi: 1, bubble: 0.5 }[key] || 0 }, uTentMap: { value: P.map },
      uPurple: { value: key === 'bubble' ? 1 : 0 } };
    m.userData.u = u;
    m.onBeforeCompile = sh => {
      Object.assign(sh.uniforms, u);
      sh.vertexShader = 'uniform float uSway, uPulse, uH, uPhase, uTent; uniform sampler2D uTentMap; attribute float aMark; varying float vMark;\n' + sh.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
        vMark = aMark;
        float hh = clamp(transformed.y / uH, 0., 1.);
        // tentacles (Fungia: the green tentacles on the blue disc; bubble disc: the vesicle tips) sway in the current,
        // each one a little out of step; the mask comes from the texture (blurred mip) so the tentacle base moves least
        if (uTent > 0.) {
          vec3 tc = textureLod(uTentMap, uv, 2.).rgb;
          float m = uTent > 0.75 ? smoothstep(0.02, 0.16, tc.g - tc.b * 0.85) : smoothstep(0.35, 0.9, hh);
          float a = uTent * m * m * 0.0011;
          float ph = uTime * 1.25 + uPhase + transformed.x * 420. + transformed.z * 310.;
          transformed.x += a * sin(ph) + a * 0.6 * sin(uTime * 0.55 + uPhase);
          transformed.z += a * cos(ph * 0.83 + 1.7) + a * 0.5 * cos(uTime * 0.47 + uPhase);
        }
        // soft coral: the branches lean with the surge, more toward the tips, each branch a little out of step
        float sw = uSway * hh * hh * 0.006;
        transformed.x += sw * sin(uTime * 0.9 + uPhase + transformed.z * 40.) + sw * 0.4 * sin(uTime * 2.3 + transformed.y * 90.);
        transformed.z += sw * 0.7 * cos(uTime * 0.75 + uPhase + transformed.x * 35.);
        // bubble disc: the vesicles swell and relax slowly
        transformed += uPulse * normal * 0.0006 * (0.5 + 0.5 * sin(uTime * 0.6 + uPhase + transformed.x * 300.)) * hh;`);
      if (key === 'rock') sh.fragmentShader = 'uniform vec3 uTint;\n' + sh.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
        { // coralline colour variants: rotate the hue of the pink/purple coralline, keep the bare rock grey
          vec3 c = diffuseColor.rgb; float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
          float sat = (mx - mn) / max(mx, 1e-4);
          float a = uTint.x * 6.2832, ca = cos(a), sa = sin(a);
          mat3 R = mat3(0.299+0.701*ca+0.168*sa, 0.299-0.299*ca-0.328*sa, 0.299-0.3*ca+1.25*sa,
                        0.587-0.587*ca+0.330*sa, 0.587+0.413*ca+0.035*sa, 0.587-0.588*ca-1.05*sa,
                        0.114-0.114*ca-0.497*sa, 0.114-0.114*ca+0.292*sa, 0.114+0.886*ca-0.203*sa);
          vec3 h = clamp(R * c, 0., 1.); float l = dot(h, vec3(.299,.587,.114));
          h = mix(vec3(l), h, uTint.y) * uTint.z;
          diffuseColor.rgb = mix(c, h, smoothstep(0.08, 0.3, sat));
        }`);
      sh.vertexShader = 'uniform float uTime;\n' + sh.vertexShader;
      sh.fragmentShader = 'uniform float uFluor, uPurple; varying float vMark;\n' + sh.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
        // bubble disc: the mouth and the tips of the vesicles are fluorescent purple
        float pm = uPurple * smoothstep(0.08, 0.5, vMark);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.30, 0.06, 0.80), pm);`).replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        totalEmissiveRadiance += vec3(0.38, 0.06, 1.0) * pm * 0.6;
        { // fluorescent pigments re-emit the blue light: saturated greens / cyans / blues / pinks glow, greys do not
          vec3 c = diffuseColor.rgb; float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
          float sat = (mx - mn) / max(mx, 1e-4);
          vec3 glow = c * vec3(0.85, 1.35, 1.15) * smoothstep(0.2, 0.6, sat);
          totalEmissiveRadiance += glow * uFluor * (1. - pm);
        }`);
      addCaustics(sh, key === 'rock' ? (STD ? 0.75 : 0.55) : (STD ? 0.45 : 0.35));
    };
    m.customProgramCacheKey = () => 'prop2-' + (key === 'rock' ? 'rock' : 'coral');
    return m;
  }

  const editables = new Map();     // id -> {root, mesh, o, kind}
  const DEFAULTS = L.objects.map(o => ({ id: o.id, x: o.x, z: o.z, ry: o.ry, color: 'purple' }));
  const SAVE_KEY = 'goby-shrimp-reef:layout-v' + L.version;
  let cur = JSON.parse(JSON.stringify(DEFAULTS));
  const curOf = id => cur.find(c => c.id === id);
  const downRay = new THREE.Raycaster(), rayFrom = new THREE.Vector3(), DOWN = new THREE.Vector3(0, -1, 0), UP = new THREE.Vector3(0, 1, 0);
  function rockHit(x, z) {
    const e = editables.get('rock'); if (!e) return null;
    e.root.updateMatrixWorld(true);
    rayFrom.set(x, 1, z); downRay.set(rayFrom, DOWN);
    const h = downRay.intersectObject(e.mesh, false)[0];
    return h || null;
  }
  // Soft coral polyps: small eight-tentacled crowns scattered over the outer branches (instanced, one draw call).
  // They sway with their branch (the same surge as the coral) and their tentacles open and close a little.
  function polypGeometry() {
    const P = [], N = [], I = [], C = [];
    const cone = (ax, ay, az, len, r0, sides, tip) => {      // a tapering tentacle from the crown centre
      const d = new THREE.Vector3(ax, ay, az).normalize(), u = new THREE.Vector3(0, 0, 1).cross(d); if (u.lengthSq() < 1e-6) u.set(1, 0, 0); u.normalize();
      const v = d.clone().cross(u), b = P.length / 3, base = d.clone().multiplyScalar(0.0002).add(new THREE.Vector3(0, 0.0012, 0));
      for (let k = 0; k < sides; k++) { const a = k / sides * 6.283, n = u.clone().multiplyScalar(Math.cos(a)).addScaledVector(v, Math.sin(a));
        const q = base.clone().addScaledVector(n, r0); P.push(q.x, q.y, q.z); N.push(n.x, n.y, n.z); C.push(0); }
      const t = base.clone().addScaledVector(d, len); P.push(t.x, t.y, t.z); N.push(d.x, d.y, d.z); C.push(1);
      for (let k = 0; k < sides; k++) I.push(b + k, b + (k + 1) % sides, b + sides);
    };
    // the stalk (calyx) and eight tentacles fanned up and out
    cone(0, 1, 0, 0.0014, 0.00045, 5);
    for (let k = 0; k < 8; k++) { const a = k / 8 * 6.283; cone(Math.cos(a), 0.75, Math.sin(a), 0.0021, 0.0002, 3); }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3));
    g.setAttribute('aTip', new THREE.Float32BufferAttribute(C, 1)); g.setIndex(I);
    return g;
  }
  function makePolyps(P, cu) {
    const g = P.g, pos = g.attributes.position, nor = g.attributes.normal, idx = g.index.array, H = P.size[1];
    // pick triangles on the outer part of the branches, by area
    const tris = [], cum = []; let total = 0;
    const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
    for (let t = 0; t < idx.length; t += 3) {
      a.fromBufferAttribute(pos, idx[t]); b.fromBufferAttribute(pos, idx[t + 1]); c.fromBufferAttribute(pos, idx[t + 2]);
      const hh = (a.y + b.y + c.y) / 3 / H; if (hh < 0.1) continue;            // all branches, not the base of the trunk
      const area = b.clone().sub(a).cross(c.clone().sub(a)).length() / 2 * (0.75 + 0.25 * hh);
      total += area; tris.push(t); cum.push(total);
    }
    const n = STD ? 11000 : 3500, r = seeded('polyps'), m = new THREE.InstancedMesh(polypGeometry(), null, n);
    const M = new THREE.Matrix4(), q = new THREE.Quaternion(), sc = new THREE.Vector3(), p = new THREE.Vector3(), nn = new THREE.Vector3(), UPV = new THREE.Vector3(0, 1, 0);
    for (let i = 0; i < n; i++) {
      const x = r() * total; let lo = 0, hi = cum.length - 1; while (lo < hi) { const mid = (lo + hi) >> 1; if (cum[mid] < x) lo = mid + 1; else hi = mid; }
      const t = tris[lo]; let u = r(), v = r(); if (u + v > 1) { u = 1 - u; v = 1 - v; }
      a.fromBufferAttribute(pos, idx[t]); b.fromBufferAttribute(pos, idx[t + 1]); c.fromBufferAttribute(pos, idx[t + 2]);
      p.copy(a).addScaledVector(b.clone().sub(a), u).addScaledVector(c.clone().sub(a), v);
      nn.fromBufferAttribute(nor, idx[t]).add(b.fromBufferAttribute(nor, idx[t + 1])).add(c.fromBufferAttribute(nor, idx[t + 2])).normalize();
      nn.lerp(UPV, 0.25).normalize();                                   // polyps reach a little toward the light
      q.setFromUnitVectors(UPV, nn).multiply(new THREE.Quaternion().setFromAxisAngle(UPV, r() * 6.283));
      const k = 1.0 + 0.8 * r();
      M.compose(p.addScaledVector(nn, -0.0003), q, sc.set(k, k, k)); m.setMatrixAt(i, M);
    }
    const mat = new THREE.MeshStandardMaterial({ color: 0xfbe9e4, roughness: 0.55, metalness: 0, side: THREE.DoubleSide, emissive: new THREE.Color(0xffb3c2), emissiveIntensity: 0.22 });
    mat.onBeforeCompile = sh => {
      Object.assign(sh.uniforms, { uTime, uH: cu.uH, uPhase: cu.uPhase });
      sh.vertexShader = 'uniform float uTime, uH, uPhase; attribute float aTip;\n' + sh.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
        // tentacles open and close slowly, each polyp out of step with its neighbours
        vec3 ic = instanceMatrix[3].xyz; float seed = fract(sin(dot(ic, vec3(127.1, 311.7, 74.7))) * 43758.5);
        float open = 0.75 + 0.25 * sin(uTime * (0.6 + 0.5 * seed) + seed * 40.);
        transformed.xz *= mix(1., open, aTip); transformed.y *= mix(1., 1.15 - 0.15 * open, aTip);`)
        .replace('#include <project_vertex>', `
        // the branch's surge, evaluated at the polyp's base, so the polyp rides on its branch
        vec4 wpos = instanceMatrix * vec4(transformed, 1.);
        float hh = clamp(ic.y / uH, 0., 1.), sw = hh * hh * 0.006;
        wpos.x += sw * sin(uTime * 0.9 + uPhase + ic.z * 40.) + sw * 0.4 * sin(uTime * 2.3 + ic.y * 90.);
        wpos.z += sw * 0.7 * cos(uTime * 0.75 + uPhase + ic.x * 35.);
        wpos.x += aTip * 0.00035 * sin(uTime * 2.1 + seed * 30.);
        vec4 mvPosition = modelViewMatrix * wpos;
        gl_Position = projectionMatrix * mvPosition;
        vCWorld = (modelMatrix * wpos).xyz; vCNormal = normalize(mat3(modelMatrix) * mat3(instanceMatrix) * objectNormal);`);
      addCaustics(sh, STD ? 0.3 : 0.2);
    };
    mat.customProgramCacheKey = () => 'polyp';
    m.material = mat; m.castShadow = false; m.receiveShadow = STD; m.frustumCulled = false;
    return m;
  }
  async function makeProp(o) {
    const P = await loadProp(o.prop);
    const mesh = new THREE.Mesh(P.g, propMaterial(o.prop, P));
    mesh.castShadow = STD; mesh.receiveShadow = STD;
    mesh.material.userData.u.uPhase.value = seeded(o.id)() * 6.28;
    if (o.scale && o.scale !== 1) mesh.scale.setScalar(o.scale);
    if (o.prop === 'softcoral') mesh.add(makePolyps(P, mesh.material.userData.u));
    const root = new THREE.Group(); root.add(mesh); root.userData.id = o.id; scene.add(root);
    editables.set(o.id, { root, mesh, o, kind: o.on ? 'on-rock' : 'floor', radius: Math.max(P.size[0], P.size[2]) * (o.scale || 1) / 2 });
  }
  // put every object where the current state says: floor objects on the sand, on-rock corals dropped onto the rock
  // surface (tilted toward its normal); the burrow follows the rock
  let rockFrame0 = null;            // rock pose of the approved layout (burrow & creatures are defined against it)
  function applyLayout() {
    for (const c of cur) {
      const e = editables.get(c.id); if (!e || e.kind !== 'floor') continue;
      e.root.position.set(c.x, ground(c.x, c.z) - (e.o.sink || 0), c.z); e.root.rotation.set(0, c.ry, 0); e.root.updateMatrixWorld(true);
      if (c.id === 'rock') e.mesh.material.userData.u.uTint.value.set(...ROCK_TINT[c.color || 'purple']);
    }
    for (const c of cur) {
      const e = editables.get(c.id); if (!e || e.kind !== 'on-rock') continue;
      const h = rockHit(c.x, c.z);
      const y = h ? h.point.y - (e.o.sink || 0) : ground(c.x, c.z);
      e.root.position.set(c.x, y, c.z); e.root.quaternion.setFromEuler(tmpE.set(0, c.ry, 0));
      if (h && e.o.tilt) {
        const n = h.face.normal.clone().transformDirection(h.object.matrixWorld);
        const q = new THREE.Quaternion().setFromUnitVectors(UP, n.lerp(UP, 1 - e.o.tilt).normalize());
        e.root.quaternion.premultiply(q);
      }
      e.root.updateMatrixWorld(true);
    }
    // burrow & creatures ride with the rock
    const r = curOf('rock');
    if (!rockFrame0) rockFrame0 = { x: DEFAULTS.find(d => d.id === 'rock').x, z: DEFAULTS.find(d => d.id === 'rock').z, ry: DEFAULTS.find(d => d.id === 'rock').ry };
    const dr = r.ry - rockFrame0.ry, ca = Math.cos(dr), sa = Math.sin(dr);
    const rel = (x, z) => { const dx = x - rockFrame0.x, dz = z - rockFrame0.z; return [r.x + dx * ca + dz * sa, r.z - dx * sa + dz * ca]; };
    const [bx, bz] = rel(L.burrow.x, L.burrow.z);
    burrowE = { x: bx, z: bz, out: L.burrow.out_deg * Math.PI / 180 - dr, dr, rel };
    if (sandGeo) { updateSand(); placeHole(); }
    buildRockGrid(); homeCache = null;
    updatePanel();
  }
  const save = () => store.set(SAVE_KEY, JSON.stringify(cur));
  function loadSaved() {
    try {
      const s = JSON.parse(store.get(SAVE_KEY) || 'null');
      if (!Array.isArray(s)) return false;
      for (const d of DEFAULTS) { const v = s.find(q => q && q.id === d.id); if (!v || !isFinite(v.x) || !isFinite(v.z) || !isFinite(v.ry)) return false; }
      cur = DEFAULTS.map(d => { const v = s.find(q => q.id === d.id); return { id: d.id, x: clampXZ(v.x), z: clampXZ(v.z), ry: v.ry, color: ROCK_TINT[v.color] ? v.color : 'purple' }; });
      return true;
    } catch { return false; }
  }
  const clampXZ = v => Math.max(-W / 2 + 0.02, Math.min(W / 2 - 0.02, v));

  // the burrow mouth: a dark opening that fades into the sand, facing out of the dish
  let hole;
  function buildHole() {
    const mat = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
      fog: false,
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }',
      fragmentShader: `varying vec2 vUv; void main(){ vec2 p = (vUv - .5) * 2.; float r = length(p * vec2(1., 1.35));
        float a = smoothstep(1., .55, r); vec3 c = mix(vec3(.02,.016,.012), vec3(.16,.13,.1), smoothstep(.2, .95, r));
        gl_FragColor = vec4(c, a); }`,
    });
    hole = new THREE.Mesh(new THREE.PlaneGeometry(0.03, 0.03), mat); hole.renderOrder = 1; scene.add(hole);
    placeHole();
  }
  function placeHole() {
    if (!hole) return;
    const ox = Math.sin(burrowE.out), oz = Math.cos(burrowE.out);
    const x = burrowE.x - ox * 0.002, z = burrowE.z - oz * 0.002;
    hole.position.set(x, ground(x, z) + 0.0012, z);
    hole.rotation.set(0, 0, 0);
    hole.rotateY(burrowE.out); hole.rotateX(-Math.PI / 2 + 0.75);     // lies in the dish, tipped to face out of the burrow
  }

  // ---------- creatures ----------
  // One vertex shader for every fish/shrimp part; the motion values are uniforms (per individual). Head at -x.
  const SWIM_VERT = `uniform float uSwimPhase, uSwimAmp, uX0, uLen, uBendStart, uWaves, uCurve;
    uniform float uIsPec, uPecX0, uPecOpen, uFlutter, uFlutterPhase, uIsShrimp, uLegs, uAnt;\n`;
  const SWIM_BEGIN = `#include <begin_vertex>
    float s = clamp((transformed.x - uX0) / uLen, 0., 1.);
    if (uIsPec > 0.5) {               // pectoral fan: swings out from its base line and ripples along the edge
      float d = max(transformed.x - uPecX0, 0.);
      float side = sign(transformed.z);
      transformed.z += side * d * sin(uPecOpen);
      transformed.x -= d * (1. - cos(uPecOpen));
      transformed.z += side * uFlutter * d * sin(uFlutterPhase - d * 260.);
    }
    if (uIsShrimp > 0.5) {
      // walking legs (under the middle of the body only) paddle; the claws at the front stay rigid
      float under = smoothstep(0.002, -0.003, transformed.y) * smoothstep(0.26, 0.34, s) * smoothstep(0.8, 0.7, s);
      transformed.x += uLegs * under * 0.0010 * sin(uFlutterPhase * 2.0 + sign(transformed.z) * 1.6 + s * 6.);
      // antennae (the thin feelers rising above the head) sway as a whole, bending more toward the tips
      float ant = smoothstep(0.0045, 0.008, transformed.y) * smoothstep(0.32, 0.2, s);
      float tip = ant * (0.3 + 0.7 * clamp(transformed.y / 0.0137, 0., 1.));
      transformed.z += uAnt * tip * 0.0018 * sin(uFlutterPhase * 0.7 + sign(transformed.z) * 0.8);
      transformed.x += uAnt * tip * 0.0008 * sin(uFlutterPhase * 0.5 + 1.3);
    } else {
      float bend = uSwimAmp * pow(smoothstep(uBendStart, 1., s), 1.35);
      transformed.z += bend * sin(uSwimPhase - s * uWaves);
      transformed.z += uCurve * uLen * (0.55 * s * s + 0.45 * s * s * s);   // C-bend: the head swings round, the tail lags behind
    }`;
  function creatureMaterial(kind, map, u, opacity, whiten = 0) {
    const fin = opacity < 1;
    const m = new THREE.MeshStandardMaterial({ map, roughness: kind === 'shrimp' ? 0.42 : 0.5, metalness: 0, transparent: fin, opacity: fin ? opacity : 1, side: THREE.DoubleSide, depthWrite: !fin,
      emissive: new THREE.Color(0xffffff), emissiveIntensity: whiten });
    m.onBeforeCompile = sh => {
      Object.assign(sh.uniforms, u);
      sh.vertexShader = SWIM_VERT + sh.vertexShader.replace('#include <begin_vertex>', SWIM_BEGIN);
      addCaustics(sh, STD ? 0.3 : 0.2);
    };
    m.customProgramCacheKey = () => 'creature-' + (fin ? 'fin' : 'solid');
    return m;
  }
  async function loadCreature(key) {
    const M = A.models[key];
    const res = await fetch(M.geometry); if (!res.ok) throw new Error('モデルを読み込めませんでした: ' + key);
    const data = await res.json();
    const map = await tex(M[STD ? 'standard' : 'light']); map.flipY = false;
    const parts = [], box = new THREE.Box3();
    for (const m of data.meshes) {
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(m.p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(m.n, 3));
      g.setAttribute('uv', new THREE.Float32BufferAttribute(m.uv, 2)); g.setIndex(m.i);
      g.computeBoundingBox(); box.union(g.boundingBox);
      parts.push({ name: m.name, g, opacity: m.opacity ?? 1 });
    }
    return { parts, map, box };
  }
  const creatures = {};
  async function addCreature(key, cfg) {
    const { parts, map, box } = await loadCreature(key);
    const len = box.max.x - box.min.x, k = cfg.length_m / len;
    const u = {
      uSwimPhase: { value: 0 }, uSwimAmp: { value: 0 }, uX0: { value: box.min.x }, uLen: { value: len }, uBendStart: { value: 0.25 }, uWaves: { value: 5.0 },
      uIsPec: { value: 0 }, uPecX0: { value: 0 }, uPecOpen: { value: 0.2 }, uFlutter: { value: 0.04 }, uFlutterPhase: { value: 0 },
      uIsShrimp: { value: key === 'shrimp' ? 1 : 0 }, uLegs: { value: 0 }, uAnt: { value: 1 }, uCurve: { value: 0 },
    };
    const model = new THREE.Group(); let pec = null;
    for (const P of parts) {
      let uu = u;
      if (/pectoral/.test(P.name)) { pec = { ...u, uIsPec: { value: 1 }, uPecX0: { value: P.g.boundingBox.min.x } }; uu = pec; }
      const isPec = /pectoral/.test(P.name);
      const mesh = new THREE.Mesh(P.g, creatureMaterial(key, map, uu, isPec ? 0.58 : P.opacity, isPec ? 0.16 : 0));
      mesh.frustumCulled = false; mesh.castShadow = STD; if (P.opacity < 1) mesh.renderOrder = 2;
      mesh.userData.creature = key; model.add(mesh);
    }
    model.scale.setScalar(k);
    if (cfg.pivot === 'head') model.position.x = -box.min.x * k;      // snout at the root: turns lead with the head
    const root = new THREE.Group(), tilt = new THREE.Group();
    tilt.add(model); root.add(tilt); root.userData.creature = key; scene.add(root);
    creatures[key] = { key, cfg, root, tilt, model, u, pec, len: len * k, minY: box.min.y * k, halfLen: len * k / 2, rnd: seeded(key + '-moves'), paused: false };
    return creatures[key];
  }
  const angDiff = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b));
  const headYaw = (dx, dz) => Math.atan2(dz, -dx);            // yaw that points the head (-x) along (dx, dz)
  const ease = s => s * s * (3 - 2 * s);
  // Where the live rock comes down close to the sand the goby cannot go. Rasterise the rock's triangles (world space)
  // into a 2.5 mm grid holding the lowest rock height over each cell; rebuilt when the rock is moved or turned.
  const GRID = 0.0025, GN = Math.ceil(W / GRID);
  const rockLow = new Float32Array(GN * GN);
  function buildRockGrid() {
    rockLow.fill(Infinity);
    const e = editables.get('rock'); if (!e) return;
    e.mesh.updateMatrixWorld(true);
    const pos = e.mesh.geometry.attributes.position, idx = e.mesh.geometry.index.array, mw = e.mesh.matrixWorld, v = new THREE.Vector3();
    const wp = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) { v.fromBufferAttribute(pos, i).applyMatrix4(mw); wp[i * 3] = v.x; wp[i * 3 + 1] = v.y; wp[i * 3 + 2] = v.z; }
    const cell = c => Math.floor((c + W / 2) / GRID);
    for (let t = 0; t < idx.length; t += 3) {
      const a = idx[t] * 3, b = idx[t + 1] * 3, c = idx[t + 2] * 3;
      const y = Math.min(wp[a + 1], wp[b + 1], wp[c + 1]);
      const i0 = Math.max(0, cell(Math.min(wp[a], wp[b], wp[c]))), i1 = Math.min(GN - 1, cell(Math.max(wp[a], wp[b], wp[c])));
      const j0 = Math.max(0, cell(Math.min(wp[a + 2], wp[b + 2], wp[c + 2]))), j1 = Math.min(GN - 1, cell(Math.max(wp[a + 2], wp[b + 2], wp[c + 2])));
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) { const k = j * GN + i; if (y < rockLow[k]) rockLow[k] = y; }
    }
  }
  // true where a goby body (about 3 cm tall with its fins) does not fit: under low rock, on the Fungia, outside the glass
  function blocked(x, z, extra = 0) {
    if (Math.abs(x) > W / 2 - 0.012 || Math.abs(z) > D / 2 - 0.012) return true;
    const ox = Math.sin(burrowE.out), oz = Math.cos(burrowE.out), dx = x - burrowE.x, dz = z - burrowE.z;
    const along = dx * ox + dz * oz, across = Math.abs(-dx * oz + dz * ox);
    const mouth = along > -0.07 && along < 0.03 && across < 0.016;              // the burrow mouth and the tunnel
    if (mouth && along < -0.004) return true;                                   // the tunnel itself is only for burrow states
    if (mouth && along < 0.004) return false;
    const k = curOf('kusabi'); if (Math.hypot(x - k.x, z - k.z) < 0.046) return true;
    const i = Math.floor((x + W / 2) / GRID), j = Math.floor((z + D / 2) / GRID);
    return rockLow[j * GN + i] < ground(x, z) + (mouth ? 0.022 : 0.03) + extra;        // the slim tail can tuck under the rim by the mouth
  }
  function bodyCost(x, z, yaw, len) {       // how many points along the body are where it cannot be (0 = fits)
    const [dx, dz] = [Math.cos(yaw), -Math.sin(yaw)]; let n = 0;
    for (const f of [0, 0.2, 0.4, 0.6, 0.8, 0.98]) if (blocked(x + dx * len * f, z + dz * len * f)) n += f === 0 ? 3 : 1;
    return n;
  }
  const bodyFree = (x, z, yaw, len) => bodyCost(x, z, yaw, len) === 0;
  let homeCache = null;
  // open sand: a spot with clear water all round it (the goby can turn there in any direction)
  function roomy(x, z, r = 0.055) {
    if (blocked(x, z)) return false;
    for (let k = 0; k < 12; k++) { const a = k / 12 * 6.283; if (blocked(x + Math.sin(a) * r, z + Math.cos(a) * r) || blocked(x + Math.sin(a) * r * 0.5, z + Math.cos(a) * r * 0.5)) return false; }
    return true;
  }
  const surfaceUnder = (x, z) => { const h = rockHit(x, z); const g = ground(x, z); return h && h.point.y < g + 0.06 ? Math.max(g, h.point.y) : g; };

  // the goby (root = snout). Behaviours: rest on guard at the entrance with its tail by the burrow, hover, dart out
  // to snap at food, patrol a loop around the burrow, flick the tail against the shrimp's antennae to warn it,
  // and dive head first into the burrow. Every move steers the head toward a target; the body follows it.
  const tailDir = yaw => [Math.cos(yaw), -Math.sin(yaw)];            // snout -> tail in world xz
  const headDir = yaw => [-Math.cos(yaw), Math.sin(yaw)];
  function gobyHome(G) {
    if (G && G.tempHome) return G.tempHome;
    if (homeCache) return homeCache;
    const o = burrowE.out, len = G.len;
    const tx = burrowE.x + Math.sin(o) * 0.028, tz = burrowE.z + Math.cos(o) * 0.028;   // tail tip just in front of the entrance
    let best = null;
    for (let da = -1.2; da <= 1.21; da += 0.1) {
      const a = o + da, x = tx + Math.sin(a) * len, z = tz + Math.cos(a) * len, yaw = headYaw(Math.sin(a), Math.cos(a));
      const c = bodyCost(x, z, yaw, len * 0.92);
      let room = 0; while (room < 0.08 && !blocked(x + Math.sin(a) * (room + 0.005), z + Math.cos(a) * (room + 0.005))) room += 0.005;
      const score = c * 10 - room * 20 + Math.abs(da) * 0.3;                 // fits, open water ahead, close to straight out
      if (!best || score < best.score) best = { x, z, yaw, tail: [tx, tz], c, score };
    }
    const [hx0, hz0] = headDir(best.yaw);
    let q = null, qd = Infinity;
    for (let dx = -0.06; dx <= 0.06; dx += 0.005) for (let dz = -0.06; dz <= 0.06; dz += 0.005) {
      const x = best.x + hx0 * 0.02 + dx, z = best.z + hz0 * 0.02 + dz, d = Math.hypot(dx, dz);
      if (d < qd && roomy(x, z, 0.05)) { q = { x, z }; qd = d; }
    }
    best.q = q || { x: best.x + hx0 * 0.02, z: best.z + hz0 * 0.02 };
    return (homeCache = best);
  }
  function initGoby(G) {
    const h = gobyHome(G);
    Object.assign(G, { x: h.x, z: h.z, y: gobyRestY({ ...G, yaw: h.yaw }, h.x, h.z), yaw: h.yaw, state: 'rest', t: 0, dur: 3, beat: 0, pitch: 0, hidden: false, curve: 0, flick: 0, lastYaw: h.yaw });
  }
  function gobyRestY(G, x, z) {
    const [dx, dz] = tailDir(G.yaw);
    let y = -1;
    for (const f of [0.08, 0.3, 0.55, 0.8]) y = Math.max(y, ground(x + dx * G.len * f, z + dz * G.len * f));
    return y - G.minY * 0.92;
  }
  const freeSpot = (x, z, G) => {
    if (Math.hypot(x - burrowE.x, z - burrowE.z) > 0.13) return false;          // short trips only
    return roomy(x, z);
    const [dx, dz] = tailDir(G.yaw);
    if (Math.abs(x) > W / 2 - 0.06 || Math.abs(z) > D / 2 - 0.06) return false;
    for (let a = 0; a < 6.28; a += 0.785) if (blocked(x + Math.sin(a) * 0.035, z + Math.cos(a) * 0.035)) return false;   // room to turn around
    return !blocked(x, z);
  };
  function pickAround(G, rMin, rMax, spread) {
    const h = gobyHome(G);
    for (let k = 0; k < 20; k++) {
      const q = h.q, a = Math.random() * 6.283, d = rMin + Math.random() * (rMax - rMin);
      const x = q.x + Math.sin(a) * d, z = q.z + Math.cos(a) * d;
      if (freeSpot(x, z, G)) return { x, z };
    }
    return { x: h.q.x, z: h.q.z };
  }
  // Swimming: the head steers (around obstacles, looking a little ahead) and the body is drawn along the path the head
  // has taken, so the tail never swings out through the glass or the rock; the angle between the head's heading and
  // the body gives the bend.
  function steer(G, tx, tz, speed, turn, dt) {
    const dist = Math.hypot(tx - G.x, tz - G.z), want = headYaw(tx - G.x, tz - G.z);
    if (G.hdg == null || G.yaw !== G.steerYaw) G.hdg = G.yaw;                      // the body was set by another behaviour
    const d = angDiff(want, G.hdg), base = G.hdg + THREE.MathUtils.clamp(d, -turn * dt, turn * dt), side = d >= 0 ? 1 : -1;
    const ex = G.liftNow || 0, wide = (x, z) => blocked(x, z, ex) || blocked(x + 0.012, z, ex) || blocked(x - 0.012, z, ex) || blocked(x, z + 0.012, ex) || blocked(x, z - 0.012, ex);
    const clear = h => { const [hx, hz] = headDir(h); for (const r of [0.006, 0.014, 0.024]) if (wide(G.x + hx * r, G.z + hz * r)) return false; return true; };
    // try headings from the wanted one outward; take the first whose move keeps the whole (dragged) body clear
    const now = bodyCost(G.x, G.z, G.yaw, G.len * 0.92), [ux, uz] = tailDir(G.yaw), tx0 = G.x + ux * G.len, tz0 = G.z + uz * G.len;
    for (const e of [0, 0.25, -0.25, 0.5, -0.5, 0.8, -0.8, 1.2, -1.2, 1.7, -1.7, 2.3, -2.3, 3.0]) {
      const c = base + side * e; if (!clear(c)) continue;
      let h = e === 0 ? c : G.hdg + THREE.MathUtils.clamp(angDiff(c, G.hdg), -turn * 1.6 * dt, turn * 1.6 * dt);
      if (Math.abs(angDiff(h, G.yaw)) > 2.2) h = G.yaw + Math.sign(angDiff(h, G.yaw)) * 2.2;     // the head can curl round, not fold back
      const v = Math.min(dist / Math.max(dt, 1e-3), speed * Math.max(0.3, Math.cos(Math.min(Math.abs(angDiff(want, h)), 1.3))));
      const [hx, hz] = headDir(h), nx = G.x + hx * v * dt, nz = G.z + hz * v * dt;
      if (blocked(nx, nz, G.liftNow || 0)) continue;
      const ddx = tx0 - nx, ddz = tz0 - nz, dl = Math.hypot(ddx, ddz) || 1;
      const ny = headYaw(nx - (nx + ddx / dl * G.len), nz - (nz + ddz / dl * G.len));
      if (bodyCost(nx, nz, ny, G.len * 0.92) > now) continue;
      G.hdg = h; G.x = nx; G.z = nz; G.yaw = ny; G.steerYaw = ny; G.stuck = 0;
      return dist;
    }
    // no move fits this frame: keep turning the head (the body stays put) and try again
    G.stuck = (G.stuck || 0) + dt; G.hdg = G.hdg + side * turn * dt;
    if (Math.abs(angDiff(G.hdg, G.yaw)) > 2.2) G.hdg = G.yaw + Math.sign(angDiff(G.hdg, G.yaw)) * 2.2;
    G.steerYaw = G.yaw;
    return dist;
  }
  function chooseNext(G) {
    const R = Math.random, S = creatures.shrimp;
    const shrimpOut = S && S.out > 0.12 && (S.state === 'peek' || S.state === 'forage');
    G.t = 0;
    if (shrimpOut && R() < 0.35) { G.state = 'alarm'; G.dur = 0.7 + R() * 0.5; return; }
    const r = R();
    if (r < 0.3) { G.state = 'hover'; G.dur = 2 + R() * 3; G.hoverH = 0.006 + R() * 0.01; }
    else if (r < 0.48) { G.state = 'dart'; G.to = pickAround(G, 0.0, 0.04, 0); }
    else if (r < 0.6) {
      G.state = 'patrol'; G.wp = [];
      const n = 3, dir = R() < 0.5 ? 1 : -1, a0 = R() * 6.283, q = gobyHome(G).q;
      for (let i = 0; i < n; i++) {
        const a = a0 + dir * i * 2.1, d = 0.025 + R() * 0.02, x = q.x + Math.sin(a) * d, z = q.z + Math.cos(a) * d;
        if (freeSpot(x, z, G)) G.wp.push({ x, z });
      }
      if (G.wp.length) G.wp.push({ x: q.x, z: q.z });
      if (!G.wp.length) { G.state = 'rest'; G.dur = 2; }
      G.lift0 = 0.008 + R() * 0.01;
    }
    else if (r < 0.7) { G.state = 'dive'; }
    else { G.state = 'rest'; G.dur = 5 + R() * 7; }
  }
  function updateGoby(G, dt, t) {
    if (G.paused) dt = 0;
    G.t += dt; const h = gobyHome(G), R = G.rnd;
    let beat = 0.05, pecOpen = 0.22 + 0.1 * Math.sin(t * 2.1), flutter = 0.05, pitchGoal = 0, lift = 0, flick = 0, inBurrow = false;
    if (G.state === 'rest') {
      // on guard: back to the spot by the entrance, then small turns of the head, pectorals fanning
      const far = Math.hypot(h.x - G.x, h.z - G.z);
      if (far > 0.004 && !(G.stuck > 0.6 && far < 0.03)) {
        if (far < 0.012 && Math.abs(angDiff(h.yaw, G.yaw)) < 0.3) { G.x += (h.x - G.x) * Math.min(1, dt * 3); G.z += (h.z - G.z) * Math.min(1, dt * 3); }
        else { G.state = 'return'; G.t = 0; G.stage = 0; G.q = null; }
      }
      else {
        if (far <= 0.004) { G.x += (h.x - G.x) * Math.min(1, dt * 2); G.z += (h.z - G.z) * Math.min(1, dt * 2); }
        if (R() < dt * 0.25) G.yawGoal = h.yaw + (R() - 0.5) * 0.5;
        const ny = G.yaw + angDiff(G.yawGoal ?? h.yaw, G.yaw) * Math.min(1, dt * 1.6);
        if (bodyFree(G.x, G.z, ny, G.len * 0.92)) G.yaw = ny; else G.yawGoal = h.yaw;
        beat = 0.04;
        if (G.t > G.dur) { G.stuck = 0; if (G.tempHome && Math.random() < 0.5) G.tempHome = null; chooseNext(G); }
      }
    } else if (G.state === 'return') {
      // back to the guard spot: swim to just in front of it, then settle back tail first (no turning round on the spot)
      let [tx, tz] = tailDir(G.yaw); tx = G.x + tx * G.len; tz = G.z + tz * G.len;
      const [ex, ez] = h.tail, dTail = Math.hypot(ex - tx, ez - tz);
      if (G.stage === 0) {
        const q = G.q || h.q;
        const d = steer(G, q.x, q.z, 0.07, 4, dt); beat = 0.45; lift = 0.006;
        if (d < 0.012 || dTail < 0.05) { G.stage = 1; G.q = null; }
      } else {
        const ny = G.yaw + THREE.MathUtils.clamp(angDiff(h.yaw, G.yaw), -2.5 * dt, 2.5 * dt);
        const st = Math.min(dTail, 0.06 * dt);
        if (dTail > 1e-5) { tx += (ex - tx) / dTail * st; tz += (ez - tz) / dTail * st; }
        const [ux, uz] = tailDir(ny), nx = tx - ux * G.len, nz = tz - uz * G.len;
        if (bodyCost(nx, nz, ny, G.len * 0.92) <= bodyCost(G.x, G.z, G.yaw, G.len * 0.92)) { G.x = nx; G.z = nz; G.yaw = ny; G.stuck = 0; }
        else {
          G.stuck = (G.stuck || 0) + dt;
          if (G.stuck > 0.8) { G.stage = 0; G.stuck = 0; G.q = null; }
        }
        beat = 0.25; pecOpen = 0.5; lift = 0.004;
        if (dTail < 0.004 && Math.abs(angDiff(h.yaw, G.yaw)) < 0.08) { G.state = 'rest'; G.t = 0; G.dur = 5 + R() * 7; }
      }
      // still not home after a while: duck into the burrow and come out at the guard spot
      if (G.t > 12) { G.t = 0; G.stuck = 0; G.state = 'dive'; }
    } else if (G.state === 'alarm') {
      // the shrimp keeps an antenna on the goby's tail; a fast shiver of the tail fin tells it to get back inside
      flick = 1; beat = 0.05; pecOpen = 0.5; pitchGoal = -0.05;
      if (G.t > G.dur * 0.35 && creatures.shrimp && !G.warned) { G.warned = true; warnShrimp(); }
      if (G.t > G.dur) { G.warned = false; G.t = 0; if (R() < 0.45) G.state = 'dive'; else { G.state = 'hover'; G.dur = 2 + R() * 2; G.hoverH = 0.012; } }
    } else if (G.state === 'hover') {
      const s = Math.min(G.t / G.dur, 1);
      lift = G.hoverH * Math.sin(Math.PI * s); beat = 0.22; pecOpen = 0.55 + 0.25 * Math.sin(t * 6.5); flutter = 0.1; pitchGoal = -0.12 * Math.sin(Math.PI * s);
      { const ny = G.yaw + angDiff(h.yaw + 0.3 * Math.sin(t * 0.8), G.yaw) * Math.min(1, dt * 1.2); if (bodyFree(G.x, G.z, ny, G.len * 0.92)) G.yaw = ny; }
      if (s >= 1) { G.state = 'rest'; G.t = 0; G.dur = 5 + R() * 7; }
    } else if (G.state === 'dart') {
      const d = steer(G, G.to.x, G.to.z, 0.16, 9, dt);
      lift = 0.012; beat = 0.9; pecOpen = 0.05; pitchGoal = -0.12;
      if (d < 0.006 || G.t > 2.5 || G.stuck > 0.5) { G.state = 'pick'; G.t = 0; G.dur = 0.6 + R() * 0.8; }
    } else if (G.state === 'pick') {
      const s = Math.min(G.t / G.dur, 1); lift = 0.012 + 0.004 * Math.sin(s * Math.PI * 3); beat = 0.25; pecOpen = 0.6; pitchGoal = -0.2;
      if (s >= 1) { G.state = 'rest'; G.t = 0; G.dur = 3 + R() * 5; }
    } else if (G.state === 'patrol') {
      // a slow loop around the burrow a little above the sand, then home
      const w = G.wp[0];
      const d = steer(G, w.x, w.z, 0.045, 2.6, dt);
      lift = G.lift0; beat = 0.45; pecOpen = 0.3 + 0.15 * Math.sin(t * 4); flutter = 0.08; pitchGoal = -0.05;
      if (d < 0.012 || G.stuck > 0.5) { G.wp.shift(); G.stuck = 0; }
      if (!G.wp.length || G.t > 25) { G.state = 'rest'; G.t = 0; G.dur = 3 + R() * 5; }
    } else if (G.state === 'dive') {
      // retreat tail first (as watchman gobies do): the tail tip slides to the mouth while the head swings round to face out
      const ox = Math.sin(burrowE.out), oz = Math.cos(burrowE.out), out = headYaw(ox, oz);
      const ny = G.yaw + THREE.MathUtils.clamp(angDiff(out, G.yaw), -3 * dt, 3 * dt);
      let [tx, tz] = tailDir(G.yaw); tx = G.x + tx * G.len; tz = G.z + tz * G.len;            // current tail tip
      const ex = burrowE.x, ez = burrowE.z, dd = Math.hypot(ex - tx, ez - tz), st = Math.min(dd, 0.09 * dt);
      if (dd > 1e-5) { tx += (ex - tx) / dd * st; tz += (ez - tz) / dd * st; }
      const [ux, uz] = tailDir(ny), hx = tx - ux * G.len, hz = tz - uz * G.len;
      if (bodyCost(hx, hz, ny, G.len * 0.92) <= bodyCost(G.x, G.z, G.yaw, G.len * 0.92)) { G.x = hx; G.z = hz; G.yaw = ny; G.stuck = 0; } else G.stuck = (G.stuck || 0) + dt;
      beat = 0.6; pecOpen = 0.5; lift = 0.004;
      if (dd < 0.005 && Math.abs(angDiff(out, G.yaw)) < 0.12) { G.state = 'sink'; G.t = 0; G.dur = 0.9; }
      else if (G.stuck > 1.5 || G.t > 8) { G.state = 'return'; G.stage = 0; G.t = 0; G.stuck = 0; G.q = null; }
    } else if (G.state === 'sink') {
      // backs down the tunnel; whatever is below the sand is hidden by the sand itself
      const s2 = Math.min(G.t / G.dur, 1), p = ease(s2), ox = Math.sin(burrowE.out), oz = Math.cos(burrowE.out);
      G.yaw = headYaw(ox, oz);
      G.tunnel = G.len + (-0.02 - G.len) * p;                                        // head position along the axis
      G.x = burrowE.x + ox * G.tunnel; G.z = burrowE.z + oz * G.tunnel;
      beat = 0.8; pecOpen = 0.4; inBurrow = true;
      if (s2 >= 1) { G.state = 'inside'; G.t = 0; G.dur = 3 + R() * 5; G.hidden = true; }
    } else if (G.state === 'inside') {
      inBurrow = true;
      if (G.t > G.dur) { G.tempHome = null; G.state = 'emerge'; G.t = 0; G.dur = 1.6; G.hidden = false; G.tunnel = -0.02; }
    } else if (G.state === 'emerge') {
      // gobies turn round inside and come out head first: the head leads up the tunnel
      const s2 = Math.min(G.t / G.dur, 1), p = ease(s2), ox = Math.sin(burrowE.out), oz = Math.cos(burrowE.out);
      G.yaw = headYaw(ox, oz);
      G.tunnel = -0.02 + (G.len + 0.024) * p;                                       // until the tail is out of the mouth
      G.x = burrowE.x + ox * G.tunnel; G.z = burrowE.z + oz * G.tunnel;
      beat = 0.5; pecOpen = 0.3; inBurrow = true;
      if (s2 >= 1) { G.state = 'rest'; G.t = 0; G.dur = 4 + R() * 5; G.tunnel = null; G.pitch = 0; G.y = gobyRestY(G, G.x, G.z); inBurrow = false; }
    }
    if (inBurrow && G.tunnel != null) {
      // head height and pitch from the tunnel line: sand outside the mouth, a 37 degree slope inside
      const ox = Math.sin(burrowE.out), oz = Math.cos(burrowE.out), gy = ground(burrowE.x, burrowE.z);
      const lineY = a => a >= 0 ? ground(burrowE.x + ox * a, burrowE.z + oz * a) : gy + a * 0.75;
      const aT = G.tunnel - G.len;                                                   // facing out: the tail is down the tunnel
      const yH = lineY(G.tunnel), yT = lineY(aT), yM = Math.max(lineY(G.tunnel - G.len * 0.5), (yH + yT) / 2);
      pitchGoal = Math.atan2(yT - yH, G.len);
      lift = Math.max(yH, yM - (yT - yH) * 0.0) - G.minY * 0.9;
      G.pitch = pitchGoal;
    }
    G.liftNow = inBurrow ? 0 : Math.max(0, lift);
    if (inBurrow) G.y = lift;
    else {
      const yr = gobyRestY(G, G.x, G.z); G.y += (yr + lift - G.y) * Math.min(1, dt * (G.state === 'rest' ? 5 : 12)); G.y = Math.max(G.y, yr - 0.0008);
      // under the rock: never higher than the rock overhead allows anywhere along the body
      const [ux, uz] = tailDir(G.yaw);
      for (const f of [0, 0.25, 0.5, 0.75, 0.95]) {
        const x = G.x + ux * G.len * f, z = G.z + uz * G.len * f, i = Math.floor((x + W / 2) / GRID), j = Math.floor((z + D / 2) / GRID);
        if (i < 0 || j < 0 || i >= GN || j >= GN) continue;
        const cap = rockLow[j * GN + i] - (f < 0.6 ? 0.014 : 0.008);
        if (G.y > cap) G.y = Math.max(cap, yr - 0.0008);
      }
    }
    G.pitch += (pitchGoal - G.pitch) * Math.min(1, dt * 6);
    // the body trails the head through turns (yaw rate -> bend toward the outside)
    const rate = dt > 0 ? angDiff(G.yaw, G.lastYaw) / dt : 0; G.lastYaw = G.yaw;
    // a turn starts with a quick C-bend of the body (the head swings, the tail lags), which springs back as the turn ends
    const lead = G.hdg != null && G.state !== 'rest' ? angDiff(G.hdg, G.yaw) : 0;
    const want = THREE.MathUtils.clamp(rate * 0.22 + lead * 0.6, -0.5, 0.5);
    if (Math.abs(want) > Math.abs(G.curve)) G.curve += (want - G.curve) * Math.min(1, dt * 22);
    else G.curve += (want - G.curve) * Math.min(1, dt * 6);
    G.u.uCurve.value = G.curve;
    if (!['dart', 'patrol', 'dive', 'return'].includes(G.state) || (G.state === 'return' && G.stage === 1)) { G.hdg = G.yaw; G.steerYaw = G.yaw; }
    G.root.position.set(G.x, G.y, G.z); G.root.rotation.y = G.yaw; G.tilt.rotation.z = G.pitch;
    G.root.visible = !G.hidden;
    // tail: normal beats, or the alarm shiver (fast, small, mostly at the tail fin)
    G.flick += (flick - G.flick) * Math.min(1, dt * 12);
    G.beat += (beat - G.beat) * Math.min(1, dt * 8);
    G.u.uSwimPhase.value = (G.u.uSwimPhase.value + dt * (2.2 + 24 * G.beat + 55 * G.flick)) % (Math.PI * 200);
    G.u.uSwimAmp.value = G.len * (0.004 + 0.06 * G.beat) * (1 - G.flick) + G.len * 0.022 * G.flick;
    G.u.uBendStart.value = 0.25 + 0.45 * G.flick;
    if (G.pec) { G.pec.uSwimPhase.value = G.u.uSwimPhase.value; G.pec.uSwimAmp.value = G.u.uSwimAmp.value; G.pec.uBendStart.value = G.u.uBendStart.value;
      G.pec.uPecOpen.value += (pecOpen - G.pec.uPecOpen.value) * Math.min(1, dt * 8); G.pec.uFlutter.value += (flutter - G.pec.uFlutter.value) * Math.min(1, dt * 4);
      G.pec.uFlutterPhase.value += dt * 7; }
  }
  function warnShrimp() {
    const S = creatures.shrimp; if (!S || S.state === 'inside') return;
    Object.assign(S, { state: 'down', t: 0, dur: 0.35, from: S.out });
  }

  // the shrimp: mostly inside; now and then its head and claws show at the entrance, it pushes out sand, backs in
  let puff;
  function initShrimp(S) { Object.assign(S, { state: 'inside', t: 0, dur: 1.5 + S.rnd() * 2, out: -1, look: 0 }); }
  function shrimpPose(S, out, dt, t) {
    // out: -1 deep inside .. 0 head at the mouth .. 0.9 mostly out. The body lies along the burrow axis: on the sand
    // outside the mouth, down the sloping tunnel inside it (so it never hangs in the water).
    const ox = Math.sin(burrowE.out), oz = Math.cos(burrowE.out), gy = ground(burrowE.x, burrowE.z);
    const lineY = a => a >= 0 ? ground(burrowE.x + ox * a, burrowE.z + oz * a) : gy + a * 0.75;     // tunnel slopes ~37 deg
    const aH = out * 0.05, aT = aH - S.len * 0.85;
    const yH = lineY(aH), yT = lineY(aT), aM = (aH + aT) / 2;
    const pitch = Math.atan2(yT - yH, S.len * 0.85);                                   // +: tail higher than head
    const yaw = headYaw(ox, oz) + S.look * Math.min(1, Math.max(0, out) / 0.25);
    const belly = -S.minY * Math.cos(pitch) + 0.0004;
    S.root.position.set(burrowE.x + ox * aM, (yH + yT) / 2 + belly, burrowE.z + oz * aM);
    S.root.rotation.y = yaw; S.tilt.rotation.z = pitch;
    S.root.visible = out > -0.9;
  }
  function updateShrimp(S, dt, t) {
    if (S.paused) dt = 0;
    S.t += dt; const R = S.rnd;
    let legs = 0, target = S.out;
    // which way to the goby's tail (the antenna stays on it while the shrimp works outside)
    const G = creatures.goby;
    if (G && !G.hidden) {
      const [dx, dz] = tailDir(G.yaw), tx = G.x + dx * G.len * 0.95, tz = G.z + dz * G.len * 0.95;
      const want = angDiff(headYaw(tx - burrowE.x, tz - burrowE.z), headYaw(Math.sin(burrowE.out), Math.cos(burrowE.out)));
      S.look += (THREE.MathUtils.clamp(want, -0.45, 0.45) - S.look) * Math.min(1, dt * 2);
    }
    if (S.state === 'inside') { target = -1; if (S.t > S.dur) { S.state = 'up'; S.t = 0; S.dur = 1.6 + R() * 1.0; S.peekTo = R() < 0.4 ? 0.7 + R() * 0.25 : 0.25 + R() * 0.3; } }
    else if (S.state === 'up') { const s = Math.min(S.t / S.dur, 1); target = -1 + (S.peekTo + 1) * ease(s); legs = 1; if (s >= 1) { S.state = 'peek'; S.t = 0; S.dur = 3 + R() * 6; S.pushes = S.peekTo > 0.6 || R() < 0.5 ? 1 + Math.floor(R() * 3) : 0; } }
    else if (S.state === 'peek') {
      // holds at the mouth, antennae feeling around; sometimes bulldozes a load of sand out with its claws
      target = S.peekTo + (S.pushes ? 0.15 * Math.max(0, Math.sin(S.t * 2.2)) : 0) + 0.015 * Math.sin(t * 1.7);
      legs = S.pushes ? 0.8 : 0.2;
      if (S.pushes && Math.sin(S.t * 2.2) > 0.98 && !S.puffed) { S.puffed = true; puffAt(); }
      if (Math.sin(S.t * 2.2) < 0) S.puffed = false;
      if (S.t > S.dur) { S.state = 'down'; S.t = 0; S.dur = 1.2 + R() * 0.8; S.from = S.out; }
    } else if (S.state === 'down') { const s = Math.min(S.t / S.dur, 1); target = S.from + (-1 - S.from) * ease(s); legs = 1; if (s >= 1) { S.state = 'inside'; S.t = 0; S.dur = 2 + R() * 5; } }
    S.out += (target - S.out) * Math.min(1, dt * 5);
    shrimpPose(S, S.out, dt, t);
    S.u.uLegs.value += (legs - S.u.uLegs.value) * Math.min(1, dt * 4);
    S.u.uFlutterPhase.value += dt * 6;
  }
  // grains of sand the shrimp pushes out of the entrance
  function buildPuff() {
    const n = 60, pos = new Float32Array(n * 3), vel = [], g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    puff = new THREE.Points(g, new THREE.PointsMaterial({ color: 0xe8e0cf, size: 0.0016, transparent: true, opacity: 0, depthWrite: false }));
    puff.userData = { vel, life: 0 }; puff.frustumCulled = false; scene.add(puff);
  }
  function puffAt() {
    const p = puff.geometry.attributes.position, ox = Math.sin(burrowE.out), oz = Math.cos(burrowE.out), r = seeded('puff' + uTime.value);
    const x0 = burrowE.x + ox * 0.012, z0 = burrowE.z + oz * 0.012, y0 = ground(x0, z0) + 0.002;
    puff.userData.vel = [];
    for (let i = 0; i < p.count; i++) {
      p.setXYZ(i, x0 + (r() - .5) * 0.006, y0 + r() * 0.003, z0 + (r() - .5) * 0.006);
      puff.userData.vel.push([ox * (0.015 + 0.03 * r()) + (r() - .5) * 0.02, 0.01 + 0.025 * r(), oz * (0.015 + 0.03 * r()) + (r() - .5) * 0.02]);
    }
    p.needsUpdate = true; puff.userData.life = 1.6;
  }
  function updatePuff(dt) {
    if (!puff || puff.userData.life <= 0) { if (puff) puff.material.opacity = 0; return; }
    const p = puff.geometry.attributes.position, V = puff.userData.vel;
    puff.userData.life -= dt; puff.material.opacity = Math.min(0.9, puff.userData.life);
    for (let i = 0; i < p.count; i++) {
      const v = V[i]; v[1] -= 0.04 * dt; v[0] *= 1 - dt * 2.5; v[2] *= 1 - dt * 2.5;
      let x = p.getX(i) + v[0] * dt, y = p.getY(i) + v[1] * dt, z = p.getZ(i) + v[2] * dt;
      const g = ground(x, z) + 0.0006; if (y < g) { y = g; v[0] = v[1] = v[2] = 0; }
      p.setXYZ(i, x, y, z);
    }
    p.needsUpdate = true;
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
        uTint: { value: new THREE.Color(0x2a7fb0) }, uSky: { value: new THREE.Color(0xb8dcff) }, uHalf: { value: new THREE.Vector2(W / 2, D / 2) } },
      vertexShader: `
        uniform float uTime; uniform mat4 uReflVP; varying vec3 vW; varying vec4 vReflClip; varying vec3 vN;
        float wave(vec2 p, float t){ return 0.0006*sin(p.x*52.+t*1.7) + 0.0005*sin(p.y*61.-t*1.5+p.x*11.) + 0.0003*sin((p.x+p.y)*119.+t*2.6) + 0.00015*sin(p.x*233.-p.y*187.+t*3.9); }
        void main(){
          vec4 w = modelMatrix * vec4(position,1.); float e = 0.0005;
          float fadeE = smoothstep(0.0, 0.012, min(0.15 - abs(w.x), 0.15 - abs(w.z)));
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
          vec2 sUV = gl_FragCoord.xy / uRes; vec2 off = vN.xz * 0.025;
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
          vec2 edge = uHalf - abs(vW.xz); col += 0.18 * (1. - smoothstep(0.0, 0.0025, min(edge.x, edge.y)));
          gl_FragColor = vec4(col, uUseRT > .5 ? 1. : 0.35 + 0.45 * (1. - cosT));
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    });
    surface = new THREE.Mesh(new THREE.PlaneGeometry(W - 0.0006, D - 0.0006, STD ? 140 : 70, STD ? 140 : 70), mat);
    surface.rotation.x = -Math.PI / 2; surface.position.y = WL; surface.renderOrder = 3; scene.add(surface);
    return res;
  }

  // ---------- camera & views ----------
  const controls = new THREE.OrbitControls(camera, canvas);
  controls.enableDamping = true; controls.minDistance = 0.06; controls.maxDistance = 2.0;
  controls.maxPolarAngle = Math.PI * 0.64; controls.target.set(0, 0.11, 0);
  function fitDistance(margin = 1.06) {
    const vFov = THREE.MathUtils.degToRad(camera.fov), hFov = 2 * Math.atan(Math.tan(vFov / 2) * camera.aspect);
    return Math.max((W / 2 * margin) / Math.tan(hFov / 2) + D / 2, (H / 2 * margin) / Math.tan(vFov / 2) + D / 2);
  }
  const VIEWS = {
    front: () => [[0, H * 0.48, fitDistance()], [0, H * 0.42, 0]],
    oblique: () => { const d = fitDistance(1.1); return [[-d * 0.5, H * 0.45 + d * 0.28, d * 0.8], [0, H * 0.3, -0.01]]; },
    top: () => [[0, fitDistance(1.12) + WL * 0.4, 0.001], [0, 0, 0]],
  };
  function setView(n) { stopWatching(); const [p, t] = VIEWS[n](); camera.position.set(...p); controls.target.set(...t); controls.update(); }

  // ---------- watch one creature ----------
  let watch = null; const watchTmp = new THREE.Vector3();
  const ORDER = ['goby', 'shrimp'];
  function startWatching(key) {
    const C = creatures[key]; if (!C) return;
    if (mode === 'edit') setMode('view');
    const portrait = Math.max(1, 0.8 / camera.aspect), dist = key === 'shrimp' ? 0.12 * portrait : Math.max(0.1, C.len * 2.0 * portrait);
    const p = key === 'shrimp' ? new THREE.Vector3(burrowE.x, ground(burrowE.x, burrowE.z), burrowE.z) : C.root.getWorldPosition(watchTmp).clone();
    const side = key === 'shrimp' ? burrowE.out - 0.95 : burrowE.out + 0.35;
    const dir = new THREE.Vector3(Math.sin(side), key === 'shrimp' ? 0.75 : 0.35, Math.cos(side)).normalize();
    camera.position.copy(p).addScaledVector(dir, dist); controls.target.copy(p); controls.update();
    watch = key; C.paused = false; $('info-pause').setAttribute('aria-pressed', 'false'); $('info-pause').textContent = '止める';
    const I = L.info[key];
    $('info-name').textContent = I[0]; $('info-sci').textContent = I[1]; $('info-text').textContent = I[2];
    $('info').hidden = false; $('info').classList.remove('open'); $('watch-select').value = key;
    controls.minDistance = 0.03;
  }
  function stopWatching() {
    if (watch && creatures[watch]) creatures[watch].paused = false;
    watch = null; $('info').hidden = true; $('watch-select').value = ''; controls.minDistance = 0.06;
  }
  let lastWatched = new THREE.Vector3();
  function followWatched() {
    if (!watch) return;
    const C = creatures[watch];
    const p = watch === 'shrimp' ? watchTmp.set(burrowE.x, ground(burrowE.x, burrowE.z), burrowE.z) : C.root.getWorldPosition(watchTmp);
    if (watch === 'goby' && C.hidden) p.set(burrowE.x, ground(burrowE.x, burrowE.z), burrowE.z);
    const d = p.clone().sub(controls.target).multiplyScalar(0.12);          // ease toward the creature (no jumps on a dive)
    camera.position.add(d); controls.target.add(d);
    // keep the camera inside the room in front of the glass and above the sand
    camera.position.y = Math.max(camera.position.y, 0.03);
  }
  $('watch-select').addEventListener('change', e => { if (e.target.value) startWatching(e.target.value); else setView('front'); });
  $('info-close').addEventListener('click', () => setView('front'));
  $('info-next').addEventListener('click', () => startWatching(ORDER[(ORDER.indexOf(watch) + 1) % ORDER.length]));
  $('info-pause').addEventListener('click', e => { if (!watch) return; const C = creatures[watch]; C.paused = !C.paused; e.target.setAttribute('aria-pressed', String(C.paused)); e.target.textContent = C.paused ? '動かす' : '止める'; });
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
  const ring = new THREE.Mesh(new THREE.RingGeometry(1, 1.05, 64), new THREE.MeshBasicMaterial({ color: 0x7cc6ef, transparent: true, opacity: .9, depthTest: false, fog: false }));
  ring.rotation.x = -Math.PI / 2; ring.renderOrder = 6; ring.visible = false; scene.add(ring);
  function setMode(m) {
    mode = m; document.body.dataset.mode = m;
    $('mode-view').setAttribute('aria-pressed', m === 'view'); $('mode-edit').setAttribute('aria-pressed', m === 'edit');
    $('edit-panel').hidden = m !== 'edit';
    if (m === 'view') select(null); else { stopWatching(); if (!selected) select('rock'); }
  }
  $('mode-view').addEventListener('click', () => setMode('view'));
  $('mode-edit').addEventListener('click', () => setMode('edit'));
  function select(id) { selected = id; ring.visible = !!id; $('obj-select').value = id || ''; updatePanel(); }
  function updatePanel() {
    if (!selected || !editables.get(selected)) { $('obj-controls').hidden = true; return; }
    const e = editables.get(selected), c = curOf(selected);
    $('obj-controls').hidden = false; $('rock-color').hidden = selected !== 'rock';
    $('pos-x').value = (c.x * 100).toFixed(1); $('pos-z').value = (c.z * 100).toFixed(1);
    $('rot-y').value = Math.round(THREE.MathUtils.radToDeg(c.ry));
    document.querySelectorAll('[data-color]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.color === (c.color || 'purple'))));
    ring.scale.setScalar(e.radius + 0.006); ring.position.set(c.x, e.root.position.y + 0.002, c.z);
  }
  function setTransform(id, x, z, ry) {
    const c = curOf(id), dx = clampXZ(x) - c.x, dz = clampXZ(z) - c.z, dry = ry - c.ry;
    if (id === 'rock') {        // the corals on the rock move and turn with it
      const ca = Math.cos(dry), sa = Math.sin(dry);
      for (const o of L.objects) if (o.on === 'rock') {
        const q = curOf(o.id), rx = q.x - c.x, rz = q.z - c.z;
        q.x = clampXZ(c.x + dx + rx * ca + rz * sa); q.z = clampXZ(c.z + dz - rx * sa + rz * ca); q.ry += dry;
      }
    }
    c.x = clampXZ(x); c.z = clampXZ(z); c.ry = ry; applyLayout(); save();
  }
  $('obj-select').addEventListener('change', e => select(e.target.value || null));
  for (const [inp, f] of [['pos-x', (c, v) => [v / 100, c.z, c.ry]], ['pos-z', (c, v) => [c.x, v / 100, c.ry]], ['rot-y', (c, v) => [c.x, c.z, THREE.MathUtils.degToRad(v)]]])
    $(inp).addEventListener('input', e => { if (!selected) return; setTransform(selected, ...f(curOf(selected), Number(e.target.value))); });
  document.querySelectorAll('[data-color]').forEach(b => b.addEventListener('click', () => { curOf('rock').color = b.dataset.color; applyLayout(); save(); }));
  $('reset').addEventListener('click', () => { cur = JSON.parse(JSON.stringify(DEFAULTS)); applyLayout(); save(); flash('承認した配置に戻しました'); });
  function flash(text) { const n = $('toast'); n.textContent = text; n.hidden = false; clearTimeout(flash.t); flash.t = setTimeout(() => n.hidden = true, 2200); }

  function setNdc(ev) { const r = canvas.getBoundingClientRect(); ndc.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1); ray.setFromCamera(ndc, camera); }
  function pickEditable() {
    const hits = ray.intersectObjects([...editables.values()].map(e => e.root), true);
    // the corals sit on the rock: prefer the coral when both are hit near the same depth
    for (const h of hits) { let o = h.object; while (o && !o.userData.id) o = o.parent; if (o) return { id: o.userData.id, point: h.point }; }
    return null;
  }
  function pickCreature() {
    const objs = [...Object.values(creatures).map(c => c.root), ...[...editables.values()].map(e => e.root)];
    const h = ray.intersectObjects(objs, true).find(h => h.object.visible);
    if (!h) return null; let o = h.object; while (o && !o.userData.creature) o = o.parent;
    return o ? o.userData.creature : null;        // a rock or coral in front blocks the pick
  }
  let downAt = null;
  canvas.addEventListener('pointerdown', ev => {
    downAt = { x: ev.clientX, y: ev.clientY, t: performance.now() };
    if (mode !== 'edit') return;
    setNdc(ev); const p = pickEditable(); if (!p) return;
    select(p.id); const e = editables.get(p.id);
    plane.constant = -p.point.y; ray.ray.intersectPlane(plane, hit);
    const c = curOf(p.id);
    drag = { id: p.id, dx: c.x - hit.x, dz: c.z - hit.z, pointer: ev.pointerId };
    controls.enabled = false; canvas.setPointerCapture(ev.pointerId);
  });
  canvas.addEventListener('pointermove', ev => {
    if (!drag || ev.pointerId !== drag.pointer) return;
    setNdc(ev); if (!ray.ray.intersectPlane(plane, hit)) return;
    const c = curOf(drag.id); setTransform(drag.id, hit.x + drag.dx, hit.z + drag.dz, c.ry);
  });
  const endDrag = ev => {
    if (drag && ev.pointerId === drag.pointer) { drag = null; controls.enabled = true; save(); }
    if (mode === 'view' && downAt && Math.hypot(ev.clientX - downAt.x, ev.clientY - downAt.y) < 8 && performance.now() - downAt.t < 500) {
      setNdc(ev); const k = pickCreature(); if (k) startWatching(k);
    }
    downAt = null;
  };
  canvas.addEventListener('pointerup', endDrag); canvas.addEventListener('pointercancel', () => { drag = null; controls.enabled = true; downAt = null; });

  // ---------- loop ----------
  const clock = new THREE.Clock(); let acc = 0, t = 0;
  const frameMin = 1 / quality.fps, tmpTarget = new THREE.Vector3();
  function renderWaterPasses() {
    surface.visible = false; ring.visible = false;
    renderer.setRenderTarget(rtRefr); renderer.render(scene, camera);
    reflCam.copy(camera); reflCam.position.set(camera.position.x, 2 * WL - camera.position.y, camera.position.z);
    tmpTarget.copy(controls.target); tmpTarget.y = 2 * WL - tmpTarget.y;
    reflCam.up.set(0, 1, 0); reflCam.lookAt(tmpTarget); reflCam.updateMatrixWorld();
    surface.material.uniforms.uReflVP.value.multiplyMatrices(reflCam.projectionMatrix, reflCam.matrixWorldInverse);
    renderer.setRenderTarget(rtRefl); renderer.render(scene, reflCam);
    renderer.setRenderTarget(null); surface.visible = true; ring.visible = !!selected;
  }
  let paused = false;
  function step(dt) {
    t += dt; uTime.value = t;
    if (creatures.goby) updateGoby(creatures.goby, dt, t);
    if (creatures.shrimp) updateShrimp(creatures.shrimp, dt, t);
    updatePuff(dt);
    if (rays.length) { const v = camera.position.clone().sub(controls.target).normalize(); rays[0].material.uniforms.uSide.value = THREE.MathUtils.smoothstep(1 - Math.abs(v.y), 0.25, 0.75); }
    for (const r of rays) { r.rotation.y = Math.atan2(camera.position.x - r.position.x, camera.position.z - r.position.z); r.rotation.z = r.userData.lean + 0.04 * Math.sin(t * 0.2 + r.position.x * 30); }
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
    setView, scene, get surface() { return surface; }, get rays() { return rays; }, get specks() { return specks; }, get creatures() { return creatures; }, burrow: () => burrowE, ground,
    pause(on) { paused = on; }, watch: startWatching, rockMesh: () => editables.get('rock').mesh, blocked, rockLowAt: (x, z) => rockLow[Math.floor((z + D / 2) / GRID) * GN + Math.floor((x + W / 2) / GRID)], home: () => gobyHome(creatures.goby), bodyCost,
    tick(n) { for (let k = 0; k < n; k++) step(1 / 30); },
    cam(p, tgt) { camera.position.set(...p); controls.target.set(...tgt); controls.update(); },
    advance(sec) { for (let k = 0; k < Math.round(sec * 30); k++) step(1 / 30); followWatched(); controls.update(); if (STD && surface) renderWaterPasses(); renderer.render(scene, camera); },
    force(key, state, extra) { const C = creatures[key]; Object.assign(C, { state, t: 0 }, extra || {}); },
  };

  // ---------- start ----------
  (async () => {
    try {
      say('水槽を準備しています…');
      await buildTank();
      for (const o of L.objects.filter(o => !o.on)) await makeProp(o);
      for (const o of L.objects.filter(o => o.on)) await makeProp(o);
      const sel = $('obj-select');
      for (const o of L.objects) sel.append(new Option(o.label + (o.id === 'rock' ? '（サンゴ・巣穴ごと）' : ''), o.id));
      if (loadSaved()) flash('前回の配置を読み込みました');
      applyLayout(); buildHole(); buildPuff();
      surfRes = buildWater();
      resize(); setView('front'); addEventListener('resize', resize);
      say('ハゼとエビを呼んでいます…');
      initGoby(await addCreature('goby', L.goby));
      initShrimp(await addCreature('shrimp', L.shrimp));
      status.hidden = true; window.__aquarium.ready = true;
      loop();
    } catch (e) {
      console.error(e);
      say('読み込みに失敗しました。通信状態を確かめて再読み込みしてください。（' + (e.message || e) + '）', true);
    }
  })();
  setMode('view');
})();
