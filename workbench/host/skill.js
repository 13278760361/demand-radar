/**
 * Load the Demand Radar skill that ships with the plugin.
 *
 * The skill directory is read from the package rather than from a user or
 * project skill directory. Registering it at runtime makes one npm install
 * provide both the workbench and the `/demand-radar` skill.
 */
import { readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const SKILL_NAME = 'demand-radar';
const SKILL_FILE = 'SKILL.md';

/**
 * Locate the bundled skill directory.
 *
 * Published from the repository root, the skill is a sibling of workbench/.
 * The workbench/skill location is also accepted for packages that embed it.
 *
 * @param {string} workbenchRoot Absolute path to the workbench directory.
 * @returns {string} Absolute skill directory containing SKILL.md.
 */
export function findBundledSkillDirectory(workbenchRoot) {
  const candidates = [
    path.join(workbenchRoot, 'skill'),
    path.resolve(workbenchRoot, '..', 'demand-radar'),
  ];
  for (const candidate of candidates) {
    try {
      if (statSync(path.join(candidate, SKILL_FILE)).isFile()) return candidate;
    } catch {
      // Try the next supported package layout.
    }
  }
  throw new Error(
    `demand-radar: bundled skill not found (looked in ${candidates.join(', ')}). `
    + 'Install the complete dsh-plugin-demand-radar-workbench package.',
  );
}

function parseYamlScalar(raw, field, filePath) {
  const value = raw.trim();
  if (/^[|>][+-]?$/.test(value)) {
    throw new Error(`demand-radar: ${filePath} field "${field}" must be a single-line scalar`);
  }
  if (value.startsWith('"')) {
    if (!value.endsWith('"') || value.length < 2) {
      throw new Error(`demand-radar: ${filePath} field "${field}" has an unterminated quoted value`);
    }
    try {
      return JSON.parse(value);
    } catch {
      throw new Error(`demand-radar: ${filePath} field "${field}" has an invalid quoted value`);
    }
  }
  if (value.startsWith("'")) {
    if (!value.endsWith("'") || value.length < 2) {
      throw new Error(`demand-radar: ${filePath} field "${field}" has an unterminated quoted value`);
    }
    return value.slice(1, -1).replaceAll("''", "'");
  }
  return value;
}

/**
 * Split the bundled SKILL.md into its catalog metadata and instruction body.
 * It intentionally accepts the single-line YAML scalar form used by this
 * package, keeping the plugin free of third-party runtime dependencies.
 *
 * @param {string} raw SKILL.md text.
 * @param {string} [filePath] Source path quoted in errors.
 * @returns {{ name: string, description: string, whenToUse?: string, content: string }}
 */
export function parseSkillMarkdown(raw, filePath = SKILL_FILE) {
  const frontmatter = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/u.exec(raw);
  if (!frontmatter) {
    throw new Error(`demand-radar: ${filePath} has no YAML frontmatter`);
  }
  const metadata = {};
  for (const line of frontmatter[1].split(/\r?\n/)) {
    if (!line.trim() || line.trimStart().startsWith('#')) continue;
    const pair = /^([A-Za-z0-9_-]+):\s*(.*)$/u.exec(line);
    if (!pair) {
      throw new Error(`demand-radar: ${filePath} frontmatter must use single-line key: value fields`);
    }
    metadata[pair[1]] = parseYamlScalar(pair[2], pair[1], filePath);
  }
  if (metadata.name !== SKILL_NAME) {
    throw new Error(`demand-radar: ${filePath} must declare name: ${SKILL_NAME}`);
  }
  if (typeof metadata.description !== 'string' || metadata.description.length === 0) {
    throw new Error(`demand-radar: ${filePath} has no description`);
  }
  if (metadata.whenToUse !== undefined && typeof metadata.whenToUse !== 'string') {
    throw new Error(`demand-radar: ${filePath} field "whenToUse" must be a string`);
  }
  const content = raw.slice(frontmatter[0].length).trim();
  if (!content) throw new Error(`demand-radar: ${filePath} has no instructions`);
  return {
    name: metadata.name,
    description: metadata.description,
    ...metadata.whenToUse === undefined ? {} : { whenToUse: metadata.whenToUse },
    content,
  };
}

/**
 * Build the runtime skill contribution for this plugin.
 *
 * @param {string} workbenchRoot Absolute path to the workbench directory.
 * @returns {{ directory: string, path: string, registration: object }}
 */
export function loadBundledSkill(workbenchRoot) {
  const directory = findBundledSkillDirectory(workbenchRoot);
  const skillPath = path.join(directory, SKILL_FILE);
  const parsed = parseSkillMarkdown(readFileSync(skillPath, 'utf8'), skillPath);
  return {
    directory,
    path: skillPath,
    registration: {
      name: parsed.name,
      description: parsed.description,
      ...parsed.whenToUse === undefined ? {} : { whenToUse: parsed.whenToUse },
      source: 'bundled',
      path: skillPath,
      resourceBase: { kind: 'directory', path: directory },
      content: parsed.content,
    },
  };
}

/** Resolve the workbench directory from the Host entry's module URL. */
export function workbenchDirectory(moduleUrl) {
  return path.dirname(fileURLToPath(moduleUrl));
}
