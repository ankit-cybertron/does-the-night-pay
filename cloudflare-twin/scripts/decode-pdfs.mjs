// PDFs ship as base64 text (snapshot pushes are UTF-8 only); decode before build.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
for (const name of ['report.pdf', 'cfo_memo.pdf']) {
  const src = new URL(`../public/${name}.b64`, import.meta.url);
  if (existsSync(src)) writeFileSync(new URL(`../public/${name}`, import.meta.url), Buffer.from(readFileSync(src, 'utf8').replace(/\s/g, ''), 'base64'));
}
