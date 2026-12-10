// Decode the user's driftwood GLBs (gltfpack: EXT_meshopt_compression + KHR_mesh_quantization) into plain JSON
// geometry {p, n, i} with the meshopt decoder that ships with three.js (dev/node_modules/three). Originals are kept.
// usage: node aquarium/tools/decode_driftwood.mjs <in.glb> <out.json>
import fs from 'fs';
import { MeshoptDecoder } from '../../../../dev/node_modules/three/examples/jsm/libs/meshopt_decoder.module.js';
const [, , src, out] = process.argv;
const raw = fs.readFileSync(src);
const jl = raw.readUInt32LE(12), doc = JSON.parse(raw.subarray(20, 20 + jl).toString());
const bin = raw.subarray(28 + jl);
await MeshoptDecoder.ready;
const views = doc.bufferViews.map(v => {
  const e = v.extensions?.EXT_meshopt_compression;
  if (!e) return new Uint8Array(bin.buffer, bin.byteOffset + (v.byteOffset || 0), v.byteLength);
  const dst = new Uint8Array(e.count * e.byteStride);
  const s = new Uint8Array(bin.buffer, bin.byteOffset + (e.byteOffset || 0), e.byteLength);
  MeshoptDecoder.decodeGltfBuffer(dst, e.count, e.byteStride, s, e.mode, e.filter);
  return dst;
});
function acc(i) {
  const a = doc.accessors[i], v = doc.bufferViews[a.bufferView], u8 = views[a.bufferView];
  const n = { SCALAR: 1, VEC3: 3, VEC4: 4, VEC2: 2 }[a.type];
  const T = { 5126: Float32Array, 5120: Int8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5121: Uint8Array }[a.componentType];
  const stride = (v.extensions?.EXT_meshopt_compression?.byteStride) || v.byteStride || T.BYTES_PER_ELEMENT * n;
  const res = [];
  const dv = new DataView(u8.buffer, u8.byteOffset, u8.byteLength);
  for (let k = 0; k < a.count; k++) for (let c = 0; c < n; c++) {
    const off = (a.byteOffset || 0) + k * stride + c * T.BYTES_PER_ELEMENT;
    let x = T === Float32Array ? dv.getFloat32(off, true) : T === Int8Array ? dv.getInt8(off) : T === Int16Array ? dv.getInt16(off, true) : T === Uint16Array ? dv.getUint16(off, true) : T === Uint32Array ? dv.getUint32(off, true) : dv.getUint8(off);
    if (a.normalized) x = T === Int8Array ? Math.max(x / 127, -1) : T === Int16Array ? Math.max(x / 32767, -1) : x;
    res.push(x);
  }
  return res;
}
const pr = doc.meshes[0].primitives[0];
const node = doc.nodes[0];
if (node.translation || node.rotation || node.scale || node.matrix) throw new Error('node transform not handled');
const p = acc(pr.attributes.POSITION), n = acc(pr.attributes.NORMAL), i = acc(pr.indices);
for (let k = 0; k < n.length; k += 3) { const l = Math.hypot(n[k], n[k + 1], n[k + 2]) || 1; n[k] /= l; n[k + 1] /= l; n[k + 2] /= l; }
fs.writeFileSync(out, JSON.stringify({ p: p.map(x => +x.toFixed(5)), n: n.map(x => +x.toFixed(3)), i }));
console.log(out, 'verts', p.length / 3, 'tris', i.length / 3);
