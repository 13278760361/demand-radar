import assert from 'node:assert/strict';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { apply as applyHost, inject as hostInject } from '../index.js';

const PACKAGE_NAME = 'dsh-plugin-demand-radar-workbench';
const PANEL_ID = 'dsh-view-demandradar-workbench';
const ROUTE_PATH = '/api/dsh-demand-radar-workbench/leads';
const PACKAGE_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

test('Host entry registers both routes and the bundled skill, and removes them on disposal', () => {
  assert.deepEqual(hostInject, ['webServer', 'skills']);
  const effects = [];
  const routes = [];
  const skills = [];
  const ctx = {
    webServer: {
      register(route) {
        routes.push(route);
        return () => { routes.splice(routes.indexOf(route), 1); };
      },
    },
    skills: {
      register(skill) {
        skills.push(skill);
        return () => { skills.splice(skills.indexOf(skill), 1); };
      },
    },
    effect(factory, label) {
      const dispose = factory();
      effects.push({ label, dispose });
      return dispose;
    },
  };
  applyHost(ctx);
  assert.equal(routes.length, 2);
  assert.equal(routes[0].kind, 'exact');
  assert.equal(routes[0].path, ROUTE_PATH);
  assert.equal(routes[0].auth, 'required');
  assert.equal(typeof routes[0].handler, 'function');
  assert.equal(routes[1].kind, 'exact');
  assert.equal(routes[1].path, '/api/dsh-demand-radar-workbench/acquisition');
  assert.equal(routes[1].auth, 'required');
  assert.equal(typeof routes[1].handler, 'function');
  assert.equal(skills.length, 1);
  assert.equal(skills[0].name, 'demand-radar');
  assert.equal(skills[0].source, 'bundled');
  assert.equal(skills[0].resourceBase.kind, 'directory');
  assert.equal(skills[0].resourceBase.path, path.resolve(PACKAGE_ROOT, '..', 'demand-radar'));
  assert.equal(skills[0].path, path.join(skills[0].resourceBase.path, 'SKILL.md'));
  assert.ok(skills[0].description.includes('需求雷达'));
  assert.ok(skills[0].content.startsWith('# 需求雷达'));
  assert.ok(!skills[0].content.startsWith('---'));
  assert.equal(effects.length, 4);
  for (const effect of [...effects].reverse()) effect.dispose();
  assert.equal(routes.length, 0);
  assert.equal(skills.length, 0);
});

async function loadClientPlugin(t) {
  let definition = null;
  const previousWindow = globalThis.window;
  globalThis.window = {
    __ModuleLoader__: {
      load(value) {
        definition = value;
      },
    },
  };
  t.after(() => {
    if (previousWindow === undefined) delete globalThis.window;
    else globalThis.window = previousWindow;
  });
  const moduleUrl = `${pathToFileURL(path.join(PACKAGE_ROOT, 'client.js')).href}?lifecycle=${Date.now()}-${Math.random()}`;
  await import(moduleUrl);
  assert.ok(definition, 'client.js must call window.__ModuleLoader__.load');
  assert.equal(definition.id, PACKAGE_NAME);
  const fakeReact = {
    Fragment: Symbol('fragment'),
    createElement() { return null; },
    useCallback(fn) { return fn; },
    useEffect() {},
    useId() { return 'id'; },
    useMemo(fn) { return fn(); },
    useRef(value) { return { current: value }; },
    useState(value) { return [value, () => {}]; },
  };
  const plugin = definition.factory(name => {
    assert.equal(name, 'react');
    return fakeReact;
  });
  return plugin;
}

function makeClientContext(activePanelId) {
  const effects = [];
  const slots = [];
  const injectedSlots = [];
  const localeRegistrations = [];
  let selectedPanel = undefined;
  const ctx = {
    effect(factory, label) {
      const dispose = factory();
      if (typeof dispose === 'function') effects.push({ label, dispose });
      return dispose;
    },
    slots: {
      inject(slot, factory) {
        injectedSlots.push(slot);
        return factory();
      },
      register(options, component) {
        slots.push({ options, component });
        return () => {
          const index = slots.findIndex(entry => entry.options === options);
          if (index !== -1) slots.splice(index, 1);
        };
      },
    },
    layout: {
      panelInfo: {
        getSnapshot: () => ({ activePanelId }),
      },
      selectPanel(panelId) {
        selectedPanel = panelId;
      },
    },
    locale: {
      register(namespace, dictionaries) {
        localeRegistrations.push({ namespace, dictionaries });
        return () => {};
      },
      bind(namespace) {
        return (key, vars) => {
          const entry = localeRegistrations.find(item => item.namespace === namespace);
          const template = entry && entry.dictionaries.zh[key] ? entry.dictionaries.zh[key] : key;
          if (!vars) return template;
          return template.replace(/\{(\w+)\}/g, (match, name) => (
            Object.hasOwn(vars, name) ? String(vars[name]) : match
          ));
        };
      },
    },
  };
  return {
    ctx,
    effects,
    slots,
    injectedSlots,
    localeRegistrations,
    selectedPanel: () => selectedPanel,
  };
}

test('Client entry registers the sidebar launcher, matching main target, and both locales', async (t) => {
  const plugin = await loadClientPlugin(t);
  assert.deepEqual(plugin.inject, ['slots', 'layout', 'locale']);
  const harness = makeClientContext(PANEL_ID);
  plugin.apply(harness.ctx);

  assert.deepEqual(harness.injectedSlots, ['main', 'sidebar.panellist']);
  assert.equal(harness.slots.length, 2);
  const main = harness.slots.find(entry => entry.options.name === 'main');
  const sidebar = harness.slots.find(entry => entry.options.name === 'sidebar.panellist');
  assert.ok(main);
  assert.ok(sidebar);
  assert.equal(main.options.key, PANEL_ID);
  assert.equal(sidebar.options.id, PANEL_ID);
  assert.equal(sidebar.options.order, 20);
  assert.equal(typeof main.component, 'function');
  assert.equal(typeof sidebar.component, 'function');
  assert.equal(main.options.locale, 'demandradar.workbench');
  assert.equal(sidebar.options.locale, 'demandradar.workbench');
  assert.equal(sidebar.options.label(), '需求雷达');
  assert.equal(harness.localeRegistrations.length, 1);
  const dictionaries = harness.localeRegistrations[0].dictionaries;
  assert.ok(dictionaries.zh['page.title']);
  assert.ok(dictionaries.en['page.title']);
});

test('Client disposal leaves the owned panel only when it is the one currently selected', async (t) => {
  const plugin = await loadClientPlugin(t);

  const owned = makeClientContext(PANEL_ID);
  plugin.apply(owned.ctx);
  for (const effect of [...owned.effects].reverse()) effect.dispose();
  assert.equal(owned.selectedPanel(), null);

  const unrelated = makeClientContext('plugins');
  plugin.apply(unrelated.ctx);
  for (const effect of [...unrelated.effects].reverse()) effect.dispose();
  assert.equal(unrelated.selectedPanel(), undefined);
});
