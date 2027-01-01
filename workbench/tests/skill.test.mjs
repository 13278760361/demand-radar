import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import {
  findBundledSkillDirectory,
  loadBundledSkill,
  parseSkillMarkdown,
} from '../host/skill.js';

const PACKAGE_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SKILL_ROOT = path.resolve(PACKAGE_ROOT, '..', 'demand-radar');

test('bundled Demand Radar skill resolves with its metadata and instruction body', () => {
  const skill = loadBundledSkill(PACKAGE_ROOT);
  assert.equal(skill.directory, SKILL_ROOT);
  assert.equal(skill.path, path.join(SKILL_ROOT, 'SKILL.md'));
  assert.equal(skill.registration.name, 'demand-radar');
  assert.equal(skill.registration.source, 'bundled');
  assert.ok(skill.registration.description.includes('全网获客与需求雷达'));
  assert.ok(skill.registration.description.includes('lead generation'));
  assert.ok(skill.registration.whenToUse.includes('潜在客户'));
  assert.deepEqual(skill.registration.resourceBase, { kind: 'directory', path: SKILL_ROOT });
  assert.ok(skill.registration.content.startsWith('# 需求雷达'));
  assert.ok(skill.registration.content.includes('永不自动发送'));
  assert.ok(!skill.registration.content.startsWith('---'));
});

test('every resource referenced by the bundled skill is present in the package payload', () => {
  for (const relative of [
    'references/query-playbook.md',
    'references/data-and-cli.md',
    'references/quality-and-safety.md',
    'scripts/demandradar.py',
    'examples/import-example.json',
    'templates/search-results.template.json',
  ]) {
    assert.ok(existsSync(path.join(SKILL_ROOT, relative)), `missing bundled skill resource ${relative}`);
  }
});

test('frontmatter parser returns the same metadata and body as the source SKILL.md', () => {
  const raw = readFileSync(path.join(SKILL_ROOT, 'SKILL.md'), 'utf8');
  const parsed = parseSkillMarkdown(raw);
  const skill = loadBundledSkill(PACKAGE_ROOT).registration;
  assert.equal(parsed.name, skill.name);
  assert.equal(parsed.description, skill.description);
  assert.equal(parsed.whenToUse, skill.whenToUse);
  assert.equal(parsed.content, skill.content);
  assert.equal(parsed.name, findBundledSkillDirectory(PACKAGE_ROOT).split(path.sep).at(-1));
});

test('frontmatter parser rejects malformed or incomplete skill files', () => {
  assert.throws(
    () => parseSkillMarkdown('# no frontmatter\n'),
    /no YAML frontmatter/,
  );
  assert.throws(
    () => parseSkillMarkdown('---\nname: not-demand-radar\ndescription: sample\n---\nbody\n'),
    /must declare name: demand-radar/,
  );
  assert.throws(
    () => parseSkillMarkdown('---\nname: demand-radar\ndescription: ""\n---\nbody\n'),
    /has no description/,
  );
  assert.throws(
    () => parseSkillMarkdown('---\nname: demand-radar\ndescription: sample\n---\n'),
    /has no instructions/,
  );
  assert.throws(
    () => parseSkillMarkdown('---\nname: demand-radar\ndescription: >\n  folded\n---\nbody\n'),
    /single-line scalar/,
  );
});
