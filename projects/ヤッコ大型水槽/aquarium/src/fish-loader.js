/* Rebuilds a rigged fish glTF from <name>.json (made by convert_fish.py) and loads it with THREE.GLTFLoader.
   window.loadFishModel(jsonUrl, imageUrls) -> Promise<gltf>. imageUrls maps the file names in the JSON
   to the URLs to use (relative URLs on the published page, data: URIs in the offline file). */
(() => {
  'use strict';
  const TYPED = { 5126: Float32Array, 5125: Uint32Array, 5123: Uint16Array, 5121: Uint8Array };
  const NC = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
  function decode(acc, ent, all, built) {
    const n = NC[acc.type] * acc.count, T = TYPED[acc.componentType];
    if (acc._derive) {
      const src = built(acc._derive.from), out = new T(src.length);
      if (acc._derive.op === 'mirrorZ') { for (let i = 0; i < src.length; i++) out[i] = (i % 3 === 2) ? -src[i] : src[i]; }
      else if (acc._derive.op === 'jmap') { const m = acc._derive.map; for (let i = 0; i < src.length; i++) { const k = m[src[i]]; out[i] = k === undefined ? src[i] : k; } }
      else if (acc._derive.op === 'flip') { for (let i = 0; i < src.length; i += 3) { out[i] = src[i]; out[i + 1] = src[i + 2]; out[i + 2] = src[i + 1]; } }
      return out;
    }
    const out = new T(n), d = ent.d;
    if (ent.grid) {                                   // regular body grid + the extra (irregular) triangles
      const { cols, rows, flip, mask } = ent.grid; let o = 0;
      for (let i = 0; i < rows - 1; i++) for (let j = 0; j < cols - 1; j++) {
        if (mask.charCodeAt(i * (cols - 1) + j) !== 49) continue;
        const a = i * cols + j, b = a + 1, c = a + cols, e = c + 1;
        if (flip) { out[o++] = a; out[o++] = b; out[o++] = c; out[o++] = b; out[o++] = e; out[o++] = c; }
        else { out[o++] = a; out[o++] = c; out[o++] = b; out[o++] = b; out[o++] = c; out[o++] = e; }
      }
      for (let i = 0; i < d.length; i++) out[o++] = d[i];
      return out;
    }
    if (ent.s) { const s = 1 / ent.s; for (let i = 0; i < n; i++) out[i] = d[i] * s; }
    else if (ent.delta) { let v = 0; for (let i = 0; i < n; i++) { v += d[i]; out[i] = v; } }
    else out.set(d);
    if (acc.type === 'VEC4' && acc.componentType === 5126 && ent.s === 255) {   // weights: renormalise after quantising
      for (let i = 0; i < n; i += 4) { const t = out[i] + out[i + 1] + out[i + 2] + out[i + 3] || 1; for (let k = 0; k < 4; k++) out[i + k] /= t; }
    }
    return out;
  }
  window.loadFishModel = async function (jsonUrl, imageUrls) {
    const res = await fetch(jsonUrl); if (!res.ok) throw new Error('model ' + res.status);
    const { gltf, data } = await res.json();
    const cache = new Map();
    const built = i => { if (!cache.has(i)) cache.set(i, decode(gltf.accessors[i], data[gltf.accessors[i]._data], data, built)); return cache.get(i); };
    const parts = []; let size = 0; gltf.bufferViews = [];
    gltf.accessors.forEach((acc, i) => {
      const arr = built(i); const bytes = new Uint8Array(arr.buffer, arr.byteOffset, arr.byteLength);
      const pad = (4 - (size % 4)) % 4; if (pad) { parts.push(new Uint8Array(pad)); size += pad; }
      gltf.bufferViews.push({ buffer: 0, byteOffset: size, byteLength: bytes.byteLength });
      parts.push(bytes); size += bytes.byteLength;
      acc.bufferView = i; delete acc._data; delete acc._derive; delete acc._target;
    });
    const buf = new Uint8Array(size); let o = 0; for (const p of parts) { buf.set(p, o); o += p.byteLength; }
    const url = URL.createObjectURL(new Blob([buf]));
    gltf.buffers = [{ byteLength: size, uri: url }];
    for (const im of gltf.images || []) im.uri = imageUrls[im.uri] || im.uri;
    try {
      return await new Promise((ok, fail) => new THREE.GLTFLoader().parse(JSON.stringify(gltf), '', ok, fail));
    } finally { URL.revokeObjectURL(url); }
  };
})();
