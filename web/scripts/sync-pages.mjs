import { cpSync, mkdirSync, rmSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const srcPages = resolve(here, "../../pages");
const dstPages = resolve(here, "../public/pages");

rmSync(dstPages, { recursive: true, force: true });
mkdirSync(dstPages, { recursive: true });
cpSync(srcPages, dstPages, { recursive: true });
console.log(`Synced VBIT2 /pages -> ${dstPages}`);
