#!/usr/bin/env node
/** Verify the exact npm payload carries both the workbench and its runtime skill. */
import { spawnSync } from 'node:child_process';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const manifest = JSON.parse(await readFile(path.join(root, 'package.json'), 'utf8'));
const npmExtra = process.env.npm_execpath;
const npm = npmExtra
  ? [process.execPath, [npmExtra]]
  : [process.platform === 'win32' ? 'npm.cmd' : 'npm', []];
const result = spawnSync(npm[0], [
  ...npm[1],
  'pack',
  '--dry-run',
  '--json',
  '--ignore-scripts',
], {
  cwd: root,
  encoding: 'utf8',
  maxBuffer: 16 * 1024 * 1024,
});
if (result.status !== 0) {
  process.stderr.write(result.stderr || result.stdout || 'npm pack --dry-run failed\n');
  process.exit(result.status || 1);
}

let packed;
try {
  packed = JSON.parse(result.stdout);
} catch {
  process.stderr.write(`npm pack did not return JSON:\n${result.stdout}\n`);
  process.exit(1);
}
const entry = Array.isArray(packed) ? packed[0] : undefined;
if (!entry || entry.name !== manifest.name || entry.version !== manifest.version) {
  process.stderr.write('npm pack returned an unexpected name or version\n');
  process.exit(1);
}
const files = new Set((entry.files || []).map(file => file.path));
for (const required of [
  'package.json',
  'README.md',
  'workbench/index.js',
  'workbench/client.js',
  'workbench/cordis.patch.yml',
  'workbench/host/acquisition.js',
  'workbench/host/skill.js',
  'demand-radar/SKILL.md',
  'demand-radar/scripts/demandradar.py',
  'demand-radar/references/query-playbook.md',
  'demand-radar/templates/search-results.template.json',
]) {
  if (!files.has(required)) {
    process.stderr.write(`npm payload is missing ${required}\n`);
    process.exit(1);
  }
}
for (const file of files) {
  if (/(^|\/)(node_modules|__pycache__|\.pytest_cache|\.git|\.dsh|dist|\.tmp)(\/|$)/.test(file)
    || /\.py[cod]$/.test(file)) {
    process.stderr.write(`npm payload contains a local artifact: ${file}\n`);
    process.exit(1);
  }
}

console.log(
  `npm payload OK: ${entry.name}@${entry.version} carries the workbench and demand-radar skill `
  + `(${files.size} files, ${entry.size} bytes packed).`,
);
