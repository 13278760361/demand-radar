#!/usr/bin/env node
/** Manifest, packaging, theme-token, locale, and runtime-entry checks. */
import { constants as fsConstants, promises as fs } from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const failures = [];

function check(condition, message) {
  if (!condition) failures.push(message);
}

async function exists(file) {
  try {
    await fs.access(path.join(root, file), fsConstants.F_OK);
    return true;
  } catch {
    return false;
  }
}

async function readText(relativePath) {
  return fs.readFile(path.join(root, relativePath), 'utf8');
}

function globToRegExp(pattern) {
  const escaped = pattern
    .replace(/[.+^${}()|[\]\\]/g, '\\$&')
    .replace(/\*/g, '[^/]*');
  return new RegExp(`^${escaped}$`);
}

function matchesFilesEntry(relativePath, entry) {
  if (entry.includes('*')) return globToRegExp(entry).test(relativePath);
  return relativePath === entry || relativePath.startsWith(`${entry}/`);
}

const pkg = JSON.parse(await readText('package.json'));
const expectedName = 'dsh-plugin-demand-radar-workbench';
const repositoryRoot = path.resolve(root, '..');
const rootPkg = JSON.parse(await fs.readFile(path.join(repositoryRoot, 'package.json'), 'utf8'));

check(pkg.name === expectedName, 'package.json name must be the exact reserved package name');
check(pkg.version === '1.2.1', 'package.json version must be 1.2.1');
check(pkg.engines && pkg.engines.dsh === '^0.4.0-rc.2', 'package.json must declare the tested DSH engine range');
check(pkg.private === true, 'workbench/package.json must stay private; publish the repository root package');
check(pkg.type === 'module', 'package.json must declare type=module');
check(pkg.dsh && pkg.dsh.bundle && pkg.dsh.bundle.patch === './cordis.patch.yml', 'dsh.bundle.patch must be ./cordis.patch.yml');
check(pkg.dsh && pkg.dsh.client && pkg.dsh.client.platform === 'web', 'dsh.client.platform must be web');
check(pkg.dsh && pkg.dsh.client && pkg.dsh.client.immediately === true, 'dsh.client.immediately must be true');
check(Array.isArray(pkg.dependencies) === false || Object.keys(pkg.dependencies).length === 0, 'package must not have runtime dependencies');
check(!pkg.scripts || !Object.values(pkg.scripts).some(script => /pnpm|npm install|yarn/.test(script)), 'scripts must not install packages');

const expectedExports = {
  '.': './index.js',
  './client': './client.js',
  './locale/*.json': './locale/*.json',
  './icon': './icon.svg',
  './package.json': './package.json',
};
check(pkg.exports && JSON.stringify(pkg.exports) === JSON.stringify(expectedExports), 'exports must expose the Host, Client, locale, icon, and manifest entries');

for (const [subpath, target] of Object.entries(pkg.exports || {})) {
  if (!target.includes('*')) {
    check(await exists(target.replace(/^\.\//, '')), `export ${subpath} points to missing file ${target}`);
  }
}
check(await exists('locale/zh.json') && await exists('locale/en.json'), 'both locale JSON files must exist');

const runtimeFiles = [
  'index.js',
  'host/leads-store.js',
  'host/http.js',
  'host/skill.js',
  'host/acquisition.js',
  'client.js',
  'cordis.patch.yml',
  'icon.svg',
  'locale/zh.json',
  'locale/en.json',
];
for (const file of runtimeFiles) {
  check(await exists(file), `missing runtime file ${file}`);
  if (Array.isArray(pkg.files)) {
    check(pkg.files.some(entry => matchesFilesEntry(file, entry)), `runtime file ${file} is not included by package.json files`);
  }
}

const patch = await readText('cordis.patch.yml');
const topLevel = patch.split(/\r?\n/).filter(line => /^-\s/.test(line));
check(topLevel.length === 1 && /^-\s+insert:\s*$/.test(topLevel[0] || ''), 'cordis.patch.yml must contain exactly one top-level insert operation');
check(!/^\s*(groups?|includes?|aliases?|anchors?|defaults?)\s*:/m.test(patch), 'cordis.patch.yml must not declare groups, includes, aliases, anchors, or defaults');
check(!/!!|&[A-Za-z]|<<:|^\s*-\s*\*/m.test(patch), 'cordis.patch.yml must not use custom tags, aliases, or anchors');
const idMatch = patch.match(/^\s*-\s+id:\s+["']?([^"'\r\n]+)["']?\s*$/m);
const nameMatch = patch.match(/^\s+name:\s+["']?([^"'\r\n]+)["']?\s*$/m);
const insertedId = idMatch ? idMatch[1].trim() : '';
const moduleName = nameMatch ? nameMatch[1].trim() : '';
check(insertedId.startsWith(`${expectedName}:`), 'inserted row id must start with the package name plus a colon');
check(moduleName === expectedName || moduleName.startsWith(`${expectedName}/`), 'inserted row name must be this package or one of its exports');
check(!/\$\{|!cfg/.test(patch), 'cordis.patch.yml must not contain executable YAML expressions');

for (const localeFile of ['locale/zh.json', 'locale/en.json']) {
  const locale = JSON.parse(await readText(localeFile));
  check(locale && locale.meta && typeof locale.meta.title === 'string' && locale.meta.title.trim().length > 0, `${localeFile} needs meta.title`);
  check(locale && locale.meta && typeof locale.meta.description === 'string' && locale.meta.description.trim().length > 0, `${localeFile} needs meta.description`);
  check(!locale.meta.detail, `${localeFile} must not declare a missing detail document`);
}

const icon = await readText('icon.svg');
check(/<svg\b[^>]*\bwidth="36"[^>]*\bheight="36"[^>]*\bviewBox="0 0 36 36"/.test(icon), 'icon.svg must use a 36x36 viewBox');
check(!/<(script|image|foreignObject|style)\b/i.test(icon), 'icon.svg must be self-contained');
check(!/\son[a-z]+\s*=|javascript:/i.test(icon), 'icon.svg must not contain scripts or event handlers');
check(pkg.icon === undefined || await exists(String(pkg.icon).replace(/^\.\//, '')), 'manifest icon path must exist');
const iconSize = (await fs.stat(path.join(root, 'icon.svg'))).size;
check(iconSize <= 256 * 1024, 'icon.svg must be at most 256 KiB');

const sourceClient = await readText('src/client.js');
const builtClient = await readText('client.js');
const css = await readText('src/client.css');

check(
  sourceClient.split('__DEMAND_RADAR_CSS__').length - 1 === 1,
  'client source must contain exactly one CSS build marker',
);
check(!builtClient.includes('__DEMAND_RADAR_CSS__'), 'client build marker must be replaced in client.js');
check(builtClient.startsWith('window.__ModuleLoader__.load({'), 'client.js must register through window.__ModuleLoader__.load');
check(builtClient.includes(`id: '${expectedName}',`), 'client module id must equal the package name');
check(sourceClient.includes(`id: '${expectedName}',`), 'client source id must equal the package name');
check(sourceClient.includes(`name: 'sidebar.panellist'`) && sourceClient.includes(`name: 'main'`), 'client must register both the sidebar launcher and main target');
check(sourceClient.includes(`key: PANEL_ID`) && sourceClient.includes(`id: PANEL_ID`), 'sidebar launcher and main target must share one identity');

const requires = [...sourceClient.matchAll(/\brequire\(\s*(['"])([^'"]+)\1\s*\)/g)].map(match => match[2]);
check(requires.length === 1 && requires[0] === 'react', 'client may require only the browser-provided react module');
check(!/from\s+['"]@deepseek-ai\//.test(sourceClient) && !builtClient.includes("require('@deepseek-ai/"), 'client must not import Harness Client packages');

const allowedThemeTokens = new Set([
  '--dsw-alias-bg-base',
  '--dsw-alias-bg-layer-1',
  '--dsw-alias-bg-layer-2',
  '--dsw-alias-bg-overlay',
  '--dsw-alias-border-l1',
  '--dsw-alias-border-l2',
  '--dsw-alias-brand-primary',
  '--dsw-alias-label-primary',
  '--dsw-alias-label-secondary',
  '--dsw-alias-state-error-primary',
  '--dsw-alias-state-idle-primary',
  '--dsw-alias-state-success-primary',
  '--dsw-alias-state-warn-primary',
  '--dsw-specific-sidebar-fill',
]);
const usedThemeTokens = [...css.matchAll(/var\((--dsw-[a-z0-9-]+)/g)].map(match => match[1]);
for (const token of new Set(usedThemeTokens)) {
  check(allowedThemeTokens.has(token), `stylesheet uses a theme token that was not found in the live Theme list: ${token}`);
}
check(!/#[0-9a-fA-F]{3,8}\b/.test(css), 'stylesheet must not use literal hex colors');
check(!/\brgba?\(|\bhsla?\(/i.test(css), 'stylesheet must not use literal rgb/hsl colors');
check(!/url\(\s*['"]?https?:/i.test(css) && !/@import\b/i.test(css), 'stylesheet must not load external resources');
check((css.match(/{/g) || []).length === (css.match(/}/g) || []).length, 'stylesheet braces must balance');

function extractDictionary(source, name) {
  const start = source.indexOf(`const ${name} = {`);
  if (start === -1) return null;
  const open = source.indexOf('{', start);
  let depth = 0;
  let quote = null;
  let escaped = false;
  for (let index = open; index < source.length; index += 1) {
    const char = source[index];
    if (quote) {
      if (escaped) escaped = false;
      else if (char === '\\') escaped = true;
      else if (char === quote) quote = null;
      continue;
    }
    if (char === "'" || char === '"') {
      quote = char;
      continue;
    }
    if (char === '{') depth += 1;
    if (char === '}') {
      depth -= 1;
      if (depth === 0) {
        const literal = source.slice(open, index + 1);
        return Function(`"use strict"; return (${literal});`)();
      }
    }
  }
  return null;
}

const zhDict = extractDictionary(sourceClient, 'zh');
const enDict = extractDictionary(sourceClient, 'en');
check(zhDict && enDict, 'client must define both zh and en dictionaries');
if (zhDict && enDict) {
  const zhKeys = Object.keys(zhDict).sort();
  const enKeys = Object.keys(enDict).sort();
  check(JSON.stringify(zhKeys) === JSON.stringify(enKeys), 'zh and en dictionary key sets must match');
  for (const key of zhKeys) {
    check(typeof zhDict[key] === 'string' && zhDict[key].length > 0, `zh dictionary value must be a non-empty string: ${key}`);
    check(typeof enDict[key] === 'string' && enDict[key].length > 0, `en dictionary value must be a non-empty string: ${key}`);
  }
  const staticKeys = new Set(
    [...sourceClient.matchAll(/\bt\(\s*'([a-zA-Z0-9_.]+)'/g)].map(match => match[1]),
  );
  for (const key of staticKeys) {
    check(Object.hasOwn(zhDict, key), `client uses a localization key missing from the dictionary: ${key}`);
  }
  for (const field of ['productName', 'productDesc', 'valueProp', 'customerProfile', 'keywords', 'regions']) {
    for (const prefix of ['acq.field', 'acq.placeholder']) {
      const key = `${prefix}.${field}`;
      check(Object.hasOwn(zhDict, key), `acquisition field localization missing: ${key}`);
      check(Object.hasOwn(enDict, key), `acquisition field localization missing: ${key}`);
    }
  }
}

check(!/demo|演示/i.test(await readText('index.js')) && !/\.demandradar-(demo|campus|zhuangxiu)/.test(await readText('index.js')), 'Host entry must not reference demo or other lead stores');

for (const relative of ['index.js', 'host/leads-store.js', 'host/http.js', 'host/skill.js', 'host/acquisition.js', 'client.js']) {
  if (!(await exists(relative))) continue;
  const result = spawnSync(process.execPath, ['--check', path.join(root, relative)], {
    encoding: 'utf8',
  });
  check(result.status === 0, `syntax check failed for ${relative}: ${(result.stderr || '').trim()}`);
}

async function walk(directory, relative = '') {
  for (const entry of await fs.readdir(directory, { withFileTypes: true })) {
    const currentRelative = relative ? `${relative}/${entry.name}` : entry.name;
    const absolute = path.join(directory, entry.name);
    if (entry.isSymbolicLink()) {
      const target = await fs.readlink(absolute);
      check(!path.isAbsolute(target), `symlink ${currentRelative} must use a relative target`);
      const resolved = path.resolve(path.dirname(absolute), target);
      const realRoot = await fs.realpath(root);
      check(resolved === realRoot || resolved.startsWith(realRoot + path.sep), `symlink ${currentRelative} must remain inside the package`);
    } else if (entry.isDirectory()) {
      if (entry.name !== 'node_modules' && entry.name !== '.git') {
        await walk(absolute, currentRelative);
      }
    }
  }
}
await walk(root);

check(rootPkg.name === expectedName, 'repository-root package.json name must be the exact reserved package name');
check(rootPkg.version === pkg.version, 'repository-root and workbench package versions must match');
check(rootPkg.private === false, 'repository-root package.json must be publishable (private=false)');
check(rootPkg.type === 'module', 'repository-root package.json must declare type=module');
check(
  rootPkg.publishConfig && rootPkg.publishConfig.registry === 'https://registry.npmjs.org/'
    && rootPkg.publishConfig.access === 'public',
  'repository-root package must publish publicly to registry.npmjs.org',
);
check(
  rootPkg.dsh && rootPkg.dsh.bundle && rootPkg.dsh.bundle.patch === './workbench/cordis.patch.yml',
  'repository-root dsh.bundle.patch must point to ./workbench/cordis.patch.yml',
);
check(
  rootPkg.exports && rootPkg.exports['.'] === './workbench/index.js'
    && rootPkg.exports['./client'] === './workbench/client.js',
  'repository-root exports must expose the workbench Host and Client entries',
);
check(
  Array.isArray(rootPkg.files)
    && rootPkg.files.some(entry => matchesFilesEntry('workbench/index.js', entry))
    && rootPkg.files.some(entry => matchesFilesEntry('demand-radar/SKILL.md', entry)),
  'repository-root files must include both workbench and demand-radar',
);
for (const relative of [
  'package.json',
  'workbench/index.js',
  'workbench/host/acquisition.js',
  'workbench/host/skill.js',
  'workbench/client.js',
  'workbench/cordis.patch.yml',
  'demand-radar/SKILL.md',
  'demand-radar/scripts/demandradar.py',
  'demand-radar/references/query-playbook.md',
]) {
  check(await fsAccess(path.join(repositoryRoot, relative)), `published payload is missing ${relative}`);
  check(
    relative === 'package.json' || rootPkg.files.some(entry => matchesFilesEntry(relative, entry)),
    `published root files does not include ${relative}`,
  );
}
for (const [subpath, target] of Object.entries(rootPkg.exports || {})) {
  if (target.includes('*')) continue;
  const resolved = path.resolve(repositoryRoot, target);
  check(
    resolved === repositoryRoot || resolved.startsWith(repositoryRoot + path.sep),
    `repository-root export ${subpath} must stay inside the package`,
  );
  check(await fsAccess(resolved), `repository-root export ${subpath} points to missing file ${target}`);
}
check(
  JSON.stringify(rootPkg.dsh && rootPkg.dsh.client) === JSON.stringify(pkg.dsh && pkg.dsh.client),
  'repository-root and workbench Client manifests must match',
);

if (failures.length > 0) {
  console.error(`Package checks failed (${failures.length}):`);
  for (const failure of failures) console.error(` - ${failure}`);
  process.exit(1);
}

console.log('Package checks passed: root/workbench manifests, bundled skill payload, patch, exports, runtime files, icon, locale keys, theme tokens, client boundary, and syntax.');

async function fsAccess(absolutePath) {
  try {
    await fs.access(absolutePath, fsConstants.F_OK);
    return true;
  } catch {
    return false;
  }
}
