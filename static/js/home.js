/* home.js – the landing page (/): track cards with progress, "continue where you stopped",
 * and a small read-only automaton drawn by automaton-graph.js.
 * Progress comes from progress.js (this browser only). For an automata unit the learner has
 * touched, its module.json is fetched so the percentage matches the bar inside the unit.
 * Pure helpers are exported for Node tests.
 */
(function (root) {
  'use strict';

  /** "3" -> /module/3, "automata-2" -> /automata/module/2, anything else -> null */
  function moduleUrlFromKey(key) {
    const m = /^(automata-)?(\d+)$/.exec(String(key || ''));
    if (!m) return null;
    return m[1] ? `/automata/module/${m[2]}` : `/module/${m[2]}`;
  }

  /** Average module percent of a track: modules = [{key, exerciseIds?}]. */
  function trackPercent(progress, modules) {
    if (!modules.length) return 0;
    const sum = modules.reduce((acc, m) => acc + progress.moduleProgress(m.key, { exerciseIds: m.exerciseIds || [] }).percent, 0);
    return Math.round(sum / modules.length);
  }

  function openedCount(progress, keys) {
    return keys.filter(k => progress.isVisited(k)).length;
  }

  // the automaton of the "how it works" panel: binary words that end with 1 (unit 1, example 1)
  const SAMPLE = {
    type: 'DFA', alphabet: ['0', '1'], states: ['q0', 'q1'], start_state: 'q0', accept_states: ['q1'],
    transitions: { q0: { 0: 'q0', 1: 'q1' }, q1: { 0: 'q0', 1: 'q1' } },
  };

  async function getJson(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  }

  function showProgress(card, percent, text) {
    const box = card.querySelector('.tp-track-progress');
    if (!box) return;
    const bar = box.querySelector('[role="progressbar"]');
    bar.setAttribute('aria-valuenow', String(percent));
    bar.setAttribute('aria-valuetext', `${percent}%`);
    box.querySelector('.tp-progress__fill').style.width = `${percent}%`;
    box.querySelector('.tp-progress__value').textContent = `${percent}%`;
    box.querySelector('.tp-track-progress__text').textContent = text;
    box.hidden = false;
  }

  async function fillTracks(progress) {
    const python = document.getElementById('track-python');
    const automata = document.getElementById('track-automata');
    try {
      const modules = await getJson('/static/content/index.json');
      const list = Array.isArray(modules) ? modules : modules.modules;
      python.querySelector('.tp-track-count').textContent = `${list.length} מודולים`;
      const keys = list.map(m => String(m.id));
      const opened = openedCount(progress, keys);
      if (opened) showProgress(python, trackPercent(progress, keys.map(key => ({ key }))), `נפתחו ${opened} מתוך ${list.length} מודולים`);
    } catch (e) { /* the card still links to the modules */ }
    try {
      const units = await getJson('/static/content/automata/index.json');
      // the lab count follows the lab links listed on the card (DFA, NFA, PDA, TM), so it cannot go stale
      const labs = automata.querySelectorAll('.tp-track__labs li').length;
      automata.querySelector('.tp-track-count').textContent = `${units.length} יחידות לימוד · ${labs} מעבדות`;
      const touched = units.filter(u => progress.isVisited(`automata-${u.id}`) || progress.solvedWithPrefix(`a${u.id}-`));
      if (touched.length) {
        const withIds = await Promise.all(units.map(async (u) => {
          const key = `automata-${u.id}`;
          if (!touched.includes(u)) return { key };
          try {
            const m = await getJson(`/static/content/automata/module-${u.id}/module.json`);
            return { key, exerciseIds: (m.exercises || []).filter(ex => ex && ex.automaton_check).map(ex => ex.id) };
          } catch (e) { return { key }; }
        }));
        showProgress(automata, trackPercent(progress, withIds), `נפתחו ${touched.length} מתוך ${units.length} יחידות`);
      }
    } catch (e) { /* idem */ }
  }

  async function fillContinue(progress) {
    const last = progress.lastVisited();
    const url = last && moduleUrlFromKey(last.key);
    if (!url) return;
    const box = document.getElementById('continue');
    const link = document.getElementById('continue-link');
    let title = '';
    try {
      const automata = last.key.startsWith('automata-');
      const id = Number(last.key.replace('automata-', ''));
      const index = await getJson(automata ? '/static/content/automata/index.json' : '/static/content/index.json');
      const list = Array.isArray(index) ? index : index.modules;
      const item = list.find(m => Number(m.id) === id);
      if (item) title = item.title;
    } catch (e) { /* the link works without a title */ }
    link.href = url;
    link.querySelector('.tp-continue__title').textContent = title || 'המודול האחרון שפתחת';
    box.hidden = false;
  }

  function drawSample() {
    const box = document.getElementById('home-graph');
    if (!box || !root.AutomatonGraph || !root.cytoscape) return;
    root.AutomatonGraph.render(box, SAMPLE, { layout: 'ltr', showStart: true, interactive: false, padding: 24 });
  }

  const api = { moduleUrlFromKey, trackPercent, openedCount, SAMPLE };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.TPHome = api;
    root.document.addEventListener('DOMContentLoaded', () => {
      const progress = root.TPProgress;
      drawSample();
      if (!progress) return;
      fillTracks(progress);
      fillContinue(progress);
    });
  }
})(this);
