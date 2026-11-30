/* automata-exercises-page.js – /automata/exercises: every exercise of every unit in one place,
 * filtered by unit, level and kind, with free-text search. Cards come from automata-exercise.js.
 * ?unit=N&level=…&kind=…&q=… preset the filters (links from the unit pages).
 */
(function () {
  'use strict';

  const $ = (sel) => document.querySelector(sel);

  function option(value, text) {
    const o = document.createElement('option');
    o.value = value;
    o.textContent = text;
    return o;
  }

  async function loadAll() {
    const index = await (await fetch('/static/content/automata/index.json?ts=' + Date.now(), { cache: 'no-store' })).json();
    const modules = await Promise.all(index.map(async (u) => {
      const res = await fetch(`/static/content/automata/module-${Number(u.id)}/module.json?ts=${Date.now()}`, { cache: 'no-store' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json();
    }));
    const items = [];
    modules.forEach((m, k) => (m.exercises || []).forEach((ex, idx) => items.push({
      ex, unitId: index[k].id, unitTitle: `A${Number(index[k].id)} · ${index[k].title}`, number: idx + 1,
    })));
    return { index, items };
  }

  async function init() {
    const list = $('#exercises-list');
    const count = $('#results-count');
    const controls = { unit: $('#filter-unit'), level: $('#filter-level'), kind: $('#filter-kind'), query: $('#filter-search') };
    try {
      const { index, items } = await loadAll();
      index.forEach(u => controls.unit.append(option(String(u.id), `A${Number(u.id)} · ${u.title}`)));
      Object.entries(AutomataExercise.KIND_LABELS).forEach(([k, label]) => controls.kind.append(option(k, label)));

      const params = new URLSearchParams(location.search);
      for (const [name, ctl] of Object.entries(controls)) {
        const v = params.get(name === 'query' ? 'q' : name);
        if (v && (name === 'query' || [...ctl.options].some(o => o.value === v))) ctl.value = v;
      }

      const update = () => {
        const shown = AutomataExercise.filterExercises(items, {
          unit: controls.unit.value, level: controls.level.value, kind: controls.kind.value, query: controls.query.value,
        });
        count.textContent = `נמצאו ${shown.length} תרגילים מתוך ${items.length}`;
        if (!shown.length) {
          const p = document.createElement('p');
          p.className = 'tp-muted';
          p.textContent = 'לא נמצאו תרגילים. נסו לשנות את הסינון או את החיפוש.';
          list.replaceChildren(p);
          return;
        }
        list.replaceChildren(...shown.map(({ ex, unitId, unitTitle, number }) =>
          AutomataExercise.render(document.createElement('article'), ex, { moduleId: unitId, unitTitle, number, lazyEditor: true })));
      };
      ['unit', 'level', 'kind'].forEach(n => controls[n].addEventListener('change', update));
      controls.query.addEventListener('input', update);
      update();
    } catch (e) {
      list.textContent = `❌ לא הצלחתי לטעון את התרגילים (${e.message})`;
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();
