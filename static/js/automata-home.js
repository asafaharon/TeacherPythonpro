/* automata-home.js – /automata: units of the automata track, level filter and progress.
 * Data: static/content/automata/index.json. Progress: TPProgress (localStorage) – unit
 * opened, last quiz scores, and how many of the unit's exercises were solved in the editor.
 */
(function (root) {
  'use strict';

  const LEVEL_LABELS = { high_school: 'תיכון', university: 'תואר ראשון' };

  /** Units that have exercises at this level ('all' = every unit). */
  function unitsForLevel(units, level) {
    if (level === 'all') return units;
    return units.filter(u => (u.levels || []).includes(level) && ((u.exercises || {})[level] || 0) > 0);
  }

  function unitKey(id) {
    return `automata-${Number(id)}`;
  }

  /** "✓ נפתחה · שאלון 8/10 · 3 תרגילים נפתרו" from TPProgress, or '' when nothing yet. */
  function progressText(progress, unit) {
    const key = unitKey(unit.id);
    const parts = [];
    if (progress.isVisited(key)) parts.push('✓ נפתחה');
    progress.quizScores(key).forEach(s => parts.push(`שאלון ${Number(s.score)}/${Number(s.total)}`));
    const solved = progress.solvedWithPrefix(`a${Number(unit.id)}-`);
    if (solved) parts.push(solved === 1 ? 'תרגיל אחד נפתר' : `${solved} תרגילים נפתרו`);
    return parts.join(' · ');
  }

  function el(tag, props = {}, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (k === 'class') node.className = v;
      else if (k === 'text') node.textContent = v;
      else node.setAttribute(k, v);
    }
    children.forEach(c => node.append(c));
    return node;
  }

  function unitCard(unit, level) {
    const counts = unit.exercises || {};
    const countText = level === 'all'
      ? `${Number(counts.high_school || 0)} תרגילי תיכון · ${Number(counts.university || 0)} תרגילי תואר ראשון`
      : `${Number(counts[level] || 0)} תרגילים ברמת ${LEVEL_LABELS[level]}`;
    const progress = progressText(root.TPProgress, unit);
    const link = el('a', { class: 'tp-card-link', href: `/automata/module/${Number(unit.id)}` },
      el('span', { class: 'tp-badge', text: `A${Number(unit.id)}` }),
      el('span', { class: 'tp-module-title', text: unit.title }));
    if (progress) link.append(el('span', { class: 'tp-progress-badge', text: progress }));
    return el('li', { class: 'tp-list-item tp-unit', 'data-unit': String(unit.id) },
      link,
      el('p', { class: 'tp-muted tp-track-note', text: unit.summary || '' }),
      el('p', { class: 'tp-track-note tp-unit-counts', text: countText }));
  }

  function render(listEl, units, level) {
    const shown = unitsForLevel(units, level);
    if (!shown.length) {
      listEl.replaceChildren(el('p', { class: 'tp-muted', text: 'אין יחידות ברמה הזו עדיין.' }));
      return;
    }
    listEl.replaceChildren(el('ul', { class: 'tp-list' }, ...shown.map(u => unitCard(u, level))));
  }

  async function init() {
    const listEl = document.getElementById('units-list');
    const buttons = Array.from(document.querySelectorAll('#level-filters button'));
    try {
      const res = await fetch('/static/content/automata/index.json?ts=' + Date.now(), { cache: 'no-store' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const units = await res.json();
      let level = 'all';
      render(listEl, units, level);
      buttons.forEach(btn => btn.addEventListener('click', () => {
        level = btn.dataset.level;
        buttons.forEach(b => {
          const active = b === btn;
          b.classList.toggle('tp-btn--active', active);
          b.setAttribute('aria-pressed', String(active));
        });
        render(listEl, units, level);
      }));
    } catch (e) {
      listEl.replaceChildren(el('p', { class: 'tp-error', text: `❌ לא הצלחתי לטעון את היחידות (${e.message})` }));
    }
  }

  const api = { unitsForLevel, progressText, LEVEL_LABELS };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.AutomataHome = api;
    document.addEventListener('DOMContentLoaded', init);
  }
})(this);
