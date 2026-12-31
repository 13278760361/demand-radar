#!/usr/bin/env node
/**
 * Build the browser entry by inlining the package-owned stylesheet into the
 * single-module factory expected by the DSH Client module loader.
 */
import { promises as fs } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const sourcePath = path.join(root, 'src', 'client.js');
const cssPath = path.join(root, 'src', 'client.css');
const outputPath = path.join(root, 'client.js');
const marker = 'const CSS = __DEMAND_RADAR_CSS__;';

const [source, css] = await Promise.all([
  fs.readFile(sourcePath, 'utf8'),
  fs.readFile(cssPath, 'utf8'),
]);

const markerCount = source.split(marker).length - 1;
if (markerCount !== 1) {
  throw new Error(`Expected exactly one ${marker} marker in src/client.js, found ${markerCount}`);
}

const output = source.replace(marker, `const CSS = ${JSON.stringify(css)};`);
await fs.writeFile(outputPath, output, 'utf8');

const stat = await fs.stat(outputPath);
console.log(`Built client.js (${stat.size} bytes) with ${css.split('\n').length} stylesheet lines.`);
