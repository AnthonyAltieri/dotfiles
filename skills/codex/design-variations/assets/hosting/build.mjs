import { mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { extname } from "node:path";

// Embed this project's prototype files in one Sites Worker. Only board/ is served.
const mime = { ".html":"text/html", ".js":"text/javascript", ".css":"text/css", ".svg":"image/svg+xml",
  ".png":"image/png", ".jpg":"image/jpeg", ".webp":"image/webp", ".woff2":"font/woff2" };
const files = {};
for (const entry of readdirSync("board", { recursive:true, withFileTypes:true })) {
  const type = mime[extname(entry.name)];
  if (!entry.isFile() || !type) continue;
  const path = entry.parentPath + "/" + entry.name;
  files[path.slice("board".length)] = [type, readFileSync(path,"base64")];
}
mkdirSync("dist/server", {recursive:true});
writeFileSync("dist/server/index.js", "const files = "+JSON.stringify(files)+";\n"+readFileSync("worker.js","utf8"));
