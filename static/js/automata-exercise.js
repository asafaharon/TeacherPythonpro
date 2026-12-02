/* automata-exercise.js – one exercise card of the automata track, shared by the unit page
 * (/automata/module/N, exercises tab) and the all-exercises page (/automata/exercises).
 * A card has: kind and level badges, the question (course HTML), up to 3 hints revealed one
 * at a time, a DFA/NFA editor checked by the server when the exercise has automaton_check,
 * and the full solution on demand.
 * Status (progress.js): "טרם התחיל" until the first check, "בתהליך" after it, "✓ נפתר" once
 * the checker says ✅. Changes are announced with a "tp:progress" event on document.
 * Pure helpers (labels, filtering, search) are exported for Node tests.
 */
(function (root) {
  'use strict';

  const KIND_LABELS = {
    build: 'בנה אוטומט',
    accept: 'קבע אם מילה מתקבלת',
    find_language: 'מצא את השפה',
    complete_table: 'השלם טבלת מעברים',
    fix: 'תקן אוטומט שגוי',
    proof: 'הוכחה',
  };
  const LEVEL_LABELS = { high_school: 'תיכון', university: 'תואר ראשון' };
  const STATUS_LABELS = { new: 'טרם התחיל', started: 'בתהליך', solved: '✓ נפתר' };

  function stripTags(html) {
    return String(html || '').replace(/<[^>]*>/g, ' ');
  }

  function normalize(text) {
    return String(text || '').toLowerCase().replace(/\s+/g, ' ').trim();
  }

  /**
   * items: [{ex, unitId, unitTitle}]; filters: {unit, level, kind, query} ('all' or '' = no filter).
   * The query matches the question text, the unit title, the exercise id and the kind label.
   */
  function filterExercises(items, { unit = 'all', level = 'all', kind = 'all', query = '' } = {}) {
    const q = normalize(query);
    return items.filter(({ ex, unitId, unitTitle }) => {
      if (unit !== 'all' && String(unitId) !== String(unit)) return false;
      if (level !== 'all' && ex.level !== level) return false;
      if (kind !== 'all' && ex.kind !== kind) return false;
      if (!q) return true;
      const haystack = normalize([stripTags(ex.question), unitTitle, ex.id, KIND_LABELS[ex.kind]].join(' '));
      return q.split(' ').every(part => haystack.includes(part));
    });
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

  /** Hint button: each click shows the next hint; disabled once all are shown. */
  function hintsBlock(ex) {
    const hints = Array.isArray(ex.hints) ? ex.hints : [];
    if (!hints.length) return null;
    const list = el('ol', { class: 'tp-hints', 'aria-live': 'polite' });
    const btn = el('button', { class: 'tp-btn tp-btn--small show-hint', type: 'button' });
    let shown = 0;
    const label = () => {
      btn.textContent = shown < hints.length ? `💡 רמז ${shown + 1} מתוך ${hints.length}` : 'אין עוד רמזים';
      btn.disabled = shown >= hints.length;
    };
    btn.addEventListener('click', () => {
      if (shown >= hints.length) return;
      const item = el('li', { class: 'tp-hint-item', text: hints[shown] });
      list.append(item);
      if (root.FormulaDir) root.FormulaDir.wrapFormulas(item);
      shown += 1;
      label();
    });
    label();
    return el('div', { class: 'tp-hints-block' }, btn, list);
  }

  function solutionBlock(ex) {
    const id = `solution-${ex.id}`;
    const pre = el('pre', { class: 'tp-solution', id });
    pre.hidden = true;
    pre.textContent = ex.solution || 'אין פתרון זמין';
    const btn = el('button', {
      class: 'tp-btn tp-btn--small show-solution', type: 'button', 'aria-expanded': 'false', 'aria-controls': id,
      text: 'הצג פתרון',
    });
    btn.dataset.ex = ex.id;
    btn.addEventListener('click', () => {
      pre.hidden = !pre.hidden;
      btn.setAttribute('aria-expanded', String(!pre.hidden));
      btn.textContent = pre.hidden ? 'הצג פתרון' : 'הסתר פתרון';
    });
    return [btn, pre];
  }

  function checkWithServer(moduleId, exerciseId) {
    return async (automaton) => {
      const res = await fetch('/automata/check', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ module_id: Number(moduleId), exercise_id: exerciseId, automaton }),
      });
      return res.json();
    };
  }

  /**
   * Fill `card` (an empty element) with the exercise.
   * opts: {moduleId, unitTitle?, number?, headingLevel?, lazyEditor?}
   * headingLevel keeps the page outline valid: 2 under the unit page's h1, 3 under an h2.
   * lazyEditor: show a "פתח עורך" button and build the editor only when it is pressed
   * (the all-exercises page has dozens of cards).
   */
  function render(card, ex, { moduleId, unitTitle = '', number = null, headingLevel = 3, lazyEditor = false }) {
    card.classList.add('tp-exercise');
    card.id = `ex-${ex.id}`;
    card.dataset.kind = ex.kind || '';
    card.dataset.level = ex.level || '';

    const progress = root.TPProgress;
    const status = () => (progress && progress.exerciseStatus ? progress.exerciseStatus(ex.id)
      : (progress && progress.isSolved(ex.id) ? 'solved' : 'new'));
    const solved = status() === 'solved';
    const badges = el('div', { class: 'tp-ex-badges' });
    if (unitTitle) badges.append(el('span', { class: 'tp-badge', text: unitTitle }));
    if (ex.kind) badges.append(el('span', { class: 'tp-kind-badge', text: KIND_LABELS[ex.kind] || ex.kind }));
    if (ex.level === 'university') badges.append(el('span', { class: 'tp-ext-badge', text: 'הרחבה לתואר ראשון' }));
    else if (ex.level) badges.append(el('span', { class: 'tp-hs-badge', text: LEVEL_LABELS[ex.level] || ex.level }));
    const solvedBadge = el('span', { class: 'tp-solved-badge', text: STATUS_LABELS.solved });
    solvedBadge.hidden = !solved;
    badges.append(solvedBadge);
    // not started / in progress: only for exercises the checker can mark as solved
    const statusBadge = el('span', { class: 'tp-status-badge' });
    const showStatus = () => {
      const st = status();
      card.dataset.status = st;
      solvedBadge.hidden = st !== 'solved';
      statusBadge.hidden = st === 'solved';
      statusBadge.dataset.status = st;
      statusBadge.textContent = STATUS_LABELS[st];
    };
    if (ex.automaton_check) {
      badges.append(statusBadge);
      showStatus();
    }

    const title = el(`h${Number(headingLevel) === 2 ? 2 : 3}`, { class: 'tp-ex-title', text: number ? `תרגיל ${number}` : `תרגיל ${ex.id}` });
    const question = el('div', { class: 'tp-ex-question' });
    question.innerHTML = ex.question;  // course content (static/content), not user or model text

    card.replaceChildren(title, badges, question);

    const hints = hintsBlock(ex);
    if (hints) card.append(hints);

    if (ex.automaton_check && root.DfaEditor) {
      const check = ex.automaton_check;
      const host = el('div', {
        class: 'tp-dfa-editor', id: `dfa-editor-${ex.id}`,
        'aria-label': `עורך ${check.type === 'NFA' ? 'NFA' : 'DFA'} לתרגיל ${number || ex.id}`,
      });
      const ask = checkWithServer(moduleId, ex.id);
      const mountEditor = () => root.DfaEditor.mount(host, {
        alphabet: check.alphabet,
        kind: check.type === 'NFA' ? 'NFA' : 'DFA',
        epsilon: Boolean(check.epsilon),
        initial: check.initial || null,
        onCheck: async (automaton) => {
          const res = await ask(automaton);
          if (res && res.ok && root.TPProgress) {
            if (root.TPProgress.markStarted) root.TPProgress.markStarted(ex.id);
            if (res.correct) root.TPProgress.markSolved(ex.id);
            showStatus();
            if (typeof root.CustomEvent === 'function') {
              root.document.dispatchEvent(new root.CustomEvent('tp:progress', { detail: { id: ex.id, status: status() } }));
            }
          }
          return res;
        },
      });
      if (lazyEditor) {
        const open = el('button', {
          class: 'tp-btn tp-btn--primary open-editor', type: 'button', 'aria-controls': host.id,
          text: `✏️ פתח עורך ${check.type === 'NFA' ? 'NFA' : 'DFA'}`,
        });
        host.hidden = true;
        open.addEventListener('click', () => {
          host.hidden = false;
          mountEditor();
          open.remove();
          const first = host.querySelector('input, button, select');
          if (first) first.focus();
        });
        card.append(open, host);
      } else {
        card.append(host);
        mountEditor();
      }
    }

    card.append(...solutionBlock(ex));
    if (root.FormulaDir) root.FormulaDir.wrapFormulas(card);  // formulas read left-to-right (formula-dir.js)
    return card;
  }

  const api = { KIND_LABELS, LEVEL_LABELS, STATUS_LABELS, filterExercises, stripTags, render };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.AutomataExercise = api;
  }
})(this);
