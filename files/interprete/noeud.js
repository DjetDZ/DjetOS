// Pour les processeurs sans AVX, que JavaScriptCore ne sert pas : le même moteur dans Node.
const fs = require("fs"), z = require("zlib"), d = __dirname + "/"; globalThis.octets = z.gunzipSync(fs.readFileSync(d + "bergamot.wasm.gz"));
const vm = require("vm"); globalThis.require = require; globalThis.__dirname = __dirname; globalThis.__filename = __filename; vm.runInThisContext(fs.readFileSync(d + "moteur.js", "utf8")); vm.runInThisContext(z.gunzipSync(fs.readFileSync(d + "bergamot.js.gz")).toString());
require("readline").createInterface({input: process.stdin}).on("line", l => {
  const q = JSON.parse(l); let r;
  try {
    if (q.charge) { const f = q.fichiers.map(x => fs.readFileSync(x)); charge(q.charge, f[0], f[1], f.slice(2)); r = true; }
    else if (q.oublie) { oublie(q.oublie); r = true; }
    else r = JSON.parse(traduit(q.cle, q.textes, q.html));
    process.stdout.write(JSON.stringify({r}) + "\n");
  } catch (e) { process.stdout.write(JSON.stringify({erreur: String(e) + " " + journal.slice(-3).join(" ")}) + "\n"); process.exit(3); }
});
