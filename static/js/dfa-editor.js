/* dfa-editor.js – minimal DFA / NFA editor for the automata track exercises.
 * The student lists states, picks the start state and the accepting states, and fills a
 * transition table. "בדיקה" sends the automaton to the server, which compares it with the
 * exercise's reference on all words up to a fixed length.
 * DFA mode: one target per cell (select). NFA mode: any number of targets per cell
 * (typed, separated by spaces or commas), and an ε column when the exercise allows it.
 * `initial` pre-fills the editor ("fix this automaton", "complete the table").
 * DOM is built with createElement/textContent only (state names are typed by the student).
 * Pure helpers are exported for Node tests.
 */
(function (root) {
  'use strict';

  const MAX_STATES = 20;

  /** "q0, q1  q2" -> ["q0", "q1", "q2"] (trimmed, unique, non-empty) */
  function parseStates(text) {
    const seen = new Set();
    return String(text || '')
      .split(/[,\s]+/)
      .map(s => s.trim())
      .filter(s => s && !seen.has(s) && seen.add(s));
  }

  /** Editor model -> DFA JSON for the server. Empty transitions are left out (= trap). */
  function buildDfa(model) {
    const transitions = {};
    for (const s of model.states) {
      const row = {};
      for (const [sym, dst] of Object.entries((model.transitions || {})[s] || {})) {
        if (dst && model.states.includes(dst)) row[sym] = dst;
      }
      transitions[s] = row;
    }
    return {
      states: [...model.states],
      start_state: model.states.includes(model.start) ? model.start : null,
      accept_states: model.states.filter(s => (model.accept || []).includes(s)),
      transitions,
    };
  }

  const EPSILON = 'ε';

  /** Editor model -> NFA JSON. Each cell is text ("q0 q1"); empty cells are left out. */
  function buildNfa(model) {
    const transitions = {};
    for (const s of model.states) {
      const row = {};
      for (const [sym, text] of Object.entries((model.transitions || {})[s] || {})) {
        const targets = parseStates(text);
        if (targets.length) row[sym] = targets;
      }
      transitions[s] = row;
    }
    return {
      states: [...model.states],
      start_state: model.states.includes(model.start) ? model.start : null,
      accept_states: model.states.filter(s => (model.accept || []).includes(s)),
      transitions,
    };
  }

  /** automaton_check.initial -> editor model (NFA target lists become "q0 q1" text). */
  function modelFrom(initial, kind) {
    const transitions = {};
    for (const [s, row] of Object.entries(initial.transitions || {})) {
      transitions[s] = {};
      for (const [sym, dst] of Object.entries(row || {})) {
        transitions[s][sym] = kind === 'NFA' ? [].concat(dst).join(' ') : String(dst);
      }
    }
    return {
      states: [...(initial.states || [])],
      start: initial.start_state || null,
      accept: [...(initial.accept_states || [])],
      transitions,
    };
  }

  function showWord(w) {
    return w === '' ? 'ε (המילה הריקה)' : `"${w}"`;
  }

  /** Server response -> Hebrew message. A wrong answer names a word that separates the two languages. */
  function describeResult(res) {
    if (!res || res.ok === false) return '⚠️ ' + ((res && res.message) || 'הבדיקה נכשלה. נסו שוב.');
    if (res.correct) {
      return '✅ נכון! האוטומט שלך מקבל בדיוק את אותה שפה כמו הפתרון.';
    }
    const { word, expected } = res.counterexample;
    return expected === 'accept'
      ? `❌ עדיין לא: המילה ${showWord(word)} צריכה להתקבל, אבל האוטומט שלך דוחה אותה.`
      : `❌ עדיין לא: המילה ${showWord(word)} צריכה להידחות, אבל האוטומט שלך מקבל אותה.`;
  }

  function el(tag, props = {}, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (k === 'class') node.className = v;
      else if (k === 'text') node.textContent = v;
      else if (k.startsWith('aria-') || k === 'for' || k === 'name' || k === 'type' || k === 'value') node.setAttribute(k, v);
      else node[k] = v;
    }
    children.forEach(c => node.append(c));
    return node;
  }

  let editorCounter = 0;

  /**
   * @param {HTMLElement} container
   * @param {{alphabet: string[], onCheck: (automaton) => Promise<object>, initialStates?: string,
   *          kind?: 'DFA'|'NFA', epsilon?: boolean, initial?: object}} opts
   */
  function mount(container, { alphabet, onCheck, initialStates = 'q0, q1', kind = 'DFA', epsilon = false, initial = null }) {
    const uid = `dfa${++editorCounter}`;
    const isNfa = kind === 'NFA';
    const symbols = isNfa && epsilon ? [...alphabet, EPSILON] : [...alphabet];
    const model = initial ? modelFrom(initial, kind) : { states: [], start: null, accept: [], transitions: {} };
    const startText = initial ? model.states.join(', ') : initialStates;

    const statesInput = el('input', { class: 'tp-input dfa-states', id: `${uid}-states`, value: startText, dir: 'ltr' });
    const applyBtn = el('button', { class: 'tp-btn tp-btn--small dfa-apply', type: 'button', text: 'עדכן טבלה' });
    const table = el('table', { class: 'tp-dfa-table dfa-edit-table' });
    const checkBtn = el('button', { class: 'tp-btn tp-btn--primary dfa-check', type: 'button', text: 'בדיקה' });
    const result = el('p', { class: 'tp-dfa-result', 'aria-live': 'polite' });

    container.replaceChildren(
      el('p', { class: 'tp-editor-kind', text: isNfa ? `עורך NFA${epsilon ? ' (מותרים מעברי ε)' : ''}` : 'עורך DFA' }),
      el('label', { for: `${uid}-states`, text: `מצבים (מופרדים בפסיקים), אלפבית: {${alphabet.join(',')}}` }),
      el('div', { class: 'tp-dfa-row' }, statesInput, applyBtn),
      el('div', { class: 'tp-dfa-scroll' }, table),
      el('p', { class: 'tp-muted', text: isNfa
        ? 'בכל תא כותבים את מצבי היעד מופרדים ברווח (למשל: q0 q1). תא ריק = אין מעבר.'
        : 'מעבר שנשאר ריק (—) נחשב מעבר לבור: מצב לא מקבל שאי אפשר לצאת ממנו.' }),
      el('div', { class: 'tp-dfa-row' }, checkBtn),
      result,
    );

    function renderTable() {
      const head = el('tr', {},
        el('th', { scope: 'col', text: 'מצב' }),
        el('th', { scope: 'col', text: 'התחלה' }),
        el('th', { scope: 'col', text: 'מקבל' }),
        ...symbols.map(a => el('th', { scope: 'col', text: `עם ${a}` })));
      const rows = model.states.map(s => {
        const start = el('input', { type: 'radio', name: `${uid}-start`, 'aria-label': `מצב התחלה: ${s}` });
        start.checked = model.start === s;
        start.addEventListener('change', () => { model.start = s; });
        const acc = el('input', { type: 'checkbox', 'aria-label': `מצב מקבל: ${s}` });
        acc.checked = model.accept.includes(s);
        acc.addEventListener('change', () => {
          model.accept = acc.checked ? [...model.accept, s] : model.accept.filter(x => x !== s);
        });
        const cells = symbols.map(a => {
          if (isNfa) {
            const inp = el('input', { class: 'tp-input nfa-targets', dir: 'ltr', 'aria-label': `מעברים מ-${s} עם ${a} (אפשר כמה מצבים)` });
            inp.dataset.from = s;
            inp.dataset.symbol = a;
            inp.value = (model.transitions[s] || {})[a] || '';
            inp.addEventListener('input', () => {
              model.transitions[s] = { ...(model.transitions[s] || {}), [a]: inp.value };
            });
            return el('td', {}, inp);
          }
          const sel = el('select', { class: 'tp-select dfa-target', 'aria-label': `מעבר מ-${s} עם ${a}` });
          sel.dataset.from = s;
          sel.dataset.symbol = a;
          sel.append(el('option', { value: '', text: '—' }), ...model.states.map(t => el('option', { value: t, text: t })));
          sel.value = (model.transitions[s] || {})[a] || '';
          sel.addEventListener('change', () => {
            model.transitions[s] = { ...(model.transitions[s] || {}), [a]: sel.value };
          });
          return el('td', {}, sel);
        });
        const row = el('tr', {}, el('th', { scope: 'row', text: s }), el('td', {}, start), el('td', {}, acc), ...cells);
        row.dataset.state = s;
        return row;
      });
      table.replaceChildren(el('thead', {}, head), el('tbody', {}, ...rows));
    }

    function applyStates() {
      const states = parseStates(statesInput.value).slice(0, MAX_STATES);
      model.states = states;
      if (!states.includes(model.start)) model.start = states[0] || null;
      model.accept = model.accept.filter(s => states.includes(s));
      result.textContent = '';
      renderTable();
    }

    applyBtn.addEventListener('click', applyStates);
    statesInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); applyStates(); } });
    checkBtn.addEventListener('click', async () => {
      checkBtn.disabled = true;
      result.textContent = '⏳ בודק…';
      try {
        result.textContent = describeResult(await onCheck(isNfa ? buildNfa(model) : buildDfa(model)));
      } catch (e) {
        result.textContent = describeResult({ ok: false, message: 'שגיאה בתקשורת עם השרת.' });
      } finally {
        checkBtn.disabled = false;
      }
    });

    applyStates();
    return { model, applyStates };
  }

  const api = { parseStates, buildDfa, buildNfa, modelFrom, describeResult, mount };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.DfaEditor = api;
  }
})(this);
