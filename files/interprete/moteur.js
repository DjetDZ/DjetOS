// L'interprète : pilote le moteur Bergamot (MPL 2.0, le traducteur de Firefox) hors d'un navigateur.
// `octets` contient le programme WebAssembly ; le même code tourne dans JavaScriptCore et dans Node.
var journal = [], pret = false;
if (typeof performance === "undefined") globalThis.performance = {now: () => Date.now()};
if (typeof process === "undefined") { globalThis.console = {log: (...a) => journal.push(a.join(" ")), warn: (...a) => journal.push(a.join(" ")), error: (...a) => journal.push(a.join(" "))}; globalThis.self = globalThis; self.location = {href: "file:///x/"}; globalThis.importScripts = () => 0; globalThis.setTimeout = f => f(); }
if (typeof crypto === "undefined") globalThis.crypto = {getRandomValues: a => { for (let i = 0; i < a.length; i++) a[i] = Math.random() * 256; return a; }};
globalThis.Module = {print: x => journal.push(x), printErr: x => journal.push(x), onRuntimeInitialized: () => { pret = true; }, instantiateWasm: (info, ok) => {
  const N = {int8_prepare_a: "int8PrepareAFallback", int8_prepare_b: "int8PrepareBFallback", int8_prepare_b_from_transposed: "int8PrepareBFromTransposedFallback", int8_prepare_b_from_quantized_transposed: "int8PrepareBFromQuantizedTransposedFallback", int8_prepare_bias: "int8PrepareBiasFallback", int8_multiply_and_add_bias: "int8MultiplyAndAddBiasFallback", int8_select_columns_of_b: "int8SelectColumnsOfBFallback"}, g = {};
  for (const k in N) g[k] = (...a) => Module.asm[N[k]](...a);
  const i = new WebAssembly.Instance(new WebAssembly.Module(octets), {...info, wasm_gemm: g}); ok(i); return i.exports; }};
var service = null, modeles = {};
function memoire(b, n) { const m = new Module.AlignedMemory(b.byteLength, n); m.getByteArrayView().set(new Int8Array(b.buffer, b.byteOffset, b.byteLength)); return m; }
function charge(cle, modele, liste, mots) {
  service = service || new Module.BlockingService({cacheSize: 0}); const v = new Module.AlignedMemoryList(); mots.forEach(m => v.push_back(memoire(m, 64)));
  modeles[cle] = new Module.TranslationModel(["beam-size: 1", "normalize: 1.0", "word-penalty: 0", "cpu-threads: 0", "gemm-precision: int8shiftAlphaAll", "skip-cost: true", "alignment: soft", "quiet: true", "quiet-translation: true", "max-length-break: 128", "mini-batch-words: 1024", "workspace: 128", "max-length-factor: 2.0", ""].join("\n"), memoire(modele, 256), memoire(liste, 64), v, null);
}
function oublie(cle) { modeles[cle].delete(); delete modeles[cle]; }
function traduit(cle, textes, html) {
  const e = new Module.VectorString(), o = new Module.VectorResponseOptions(); textes.forEach(t => { e.push_back(t); o.push_back({alignment: false, html, qualityScores: false}); });
  const r = service.translate(modeles[cle], e, o), s = textes.map((_, i) => r.get(i).getTranslatedText()); r.delete(); e.delete(); o.delete(); return JSON.stringify(s);
}
