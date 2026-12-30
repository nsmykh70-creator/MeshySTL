// decrypt.mjs — Decrypt a Meshy .meshy file to GLB using Meshy's own mesh_loader.wasm.
// Usage: node decrypt.mjs <input.meshy> <output.glb> [--js <mesh_loader.js>] [--wasm <mesh_loader.wasm>]
//
// Why hostname "www.meshy.ai": the WASM module requires authorize(hostname, timestamp,
// signature) where signature = keyed-hash(hostname:timestamp, "Meshy_Crypto_Key") — the same
// scheme as Meshy's web viewer (see chunk 1f9wm4cuw-mb6.js in their Next.js build). We call
// the WASM directly, so no browser/domain check applies; the hostname is just the credential.
import fs from 'node:fs';

function signature(hostname, timestamp) {
  function inner(e, t) {
    let r = BigInt('14695981039346656037');
    const n = BigInt('1099511628211');
    const o = BigInt('0xFFFFFFFFFFFFFFFF');
    for (let i = 0; i < t.length; i++) { r ^= BigInt(t.charCodeAt(i)); r = (r * n) & o; }
    for (let i = 0; i < e.length; i++) { r ^= BigInt(e.charCodeAt(i)); r = (r * n) & o; }
    r ^= r >> BigInt(33); r = (r * BigInt('0xff51afd7ed558ccd')) & o;
    r ^= r >> BigInt(33); r = (r * BigInt('0xc4ceb9fe1a85ec53')) & o;
    r ^= r >> BigInt(33);
    return r;
  }
  return inner(hostname + ':' + timestamp, 'Meshy_Crypto_Key').toString(16).padStart(16, '0');
}

function arg(name) {
  const i = process.argv.indexOf(name);
  return i >= 0 && i + 1 < process.argv.length ? process.argv[i + 1] : null;
}

const input = process.argv[2];
const output = process.argv[3];
if (!input || !output || input.startsWith('-')) {
  console.error('Usage: node decrypt.mjs <input.meshy> <output.glb> [--js <mesh_loader.js>] [--wasm <mesh_loader.wasm>]');
  process.exit(2);
}
const jsPath = arg('--js') || process.env.MESHY_LOADER_JS || new URL('./mesh_loader.js', import.meta.url).pathname;
const wasmPath = arg('--wasm') || process.env.MESHY_LOADER_WASM || new URL('./mesh_loader.wasm', import.meta.url).pathname;

const hostname = 'www.meshy.ai';
const timestamp = Date.now();
const { default: init } = await import(jsPath);
const mod = await init({ locateFile: (p) => (p.endsWith('.wasm') ? wasmPath : p) });
if (!mod.authorize(hostname, timestamp, signature(hostname, timestamp))) {
  console.error('WASM authorize() rejected credentials');
  process.exit(1);
}
const buf = fs.readFileSync(input);
if (buf.subarray(0, 8).toString() !== 'MESHY.AI') {
  console.error('Input is not a .meshy file (missing MESHY.AI magic)');
  process.exit(1);
}
const res = mod.processMeshyFile(new Uint8Array(buf));
if (!res || !res.success || !res.data) {
  console.error('processMeshyFile failed:', res && res.error);
  process.exit(1);
}
fs.writeFileSync(output, Buffer.from(res.data.buffer, res.data.byteOffset, res.data.byteLength));
console.log('wrote ' + output + ' (' + res.data.length + ' bytes)');
