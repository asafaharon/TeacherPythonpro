/* dfa-editor.js – minimal DFA / NFA editor for the automata track exercises.
 * The student lists states, picks the start state and the accepting states, and fills a
 * transition table. "בדיקה" sends the automaton to the server, which compares it with the
 * exercise's reference on all words up to a fixed length.
 * DFA mode: one target per cell (select). NFA mode: any number of targets per cell
 * (typed, separated by spaces or commas), and an ε column when the exercise allows it.
 * `initial` pre-fills the editor ("fix this automaton", "complete the table").
 * Under the table, a read-only preview graph (automaton-graph.js, when Cytoscape is loaded)
 * follows every change. Each state keeps the place it got when it first appeared, so the
 * picture does not jump while the student edits. The table stays the accessible control;
 * the canvas is aria-hidden.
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

  /**
   * Preview positions: states that already have a place keep it; a new state takes its
   * left-to-right place (AutomatonGraph.ltrPositions) unless that spot is taken, else the
   * next free column on the right. Places of removed states are dropped.
   */
  function stablePositions(states, prev, ltr, { dx = 150 } = {}) {
    const out = {};
    const key = p => `${p.x},${p.y}`;
    const taken = new Set();
    for (const s of states) {
      if (prev && prev[s]) { out[s] = prev[s]; taken.add(key(prev[s])); }
    }
    for (const s of states) {
      if (out[s]) continue;
      let p = (ltr && ltr[s]) || { x: 0, y: 0 };
      if (taken.has(key(p))) {
        const maxX = Math.max(0, ...Object.values(out).map(q => q.x));
        p = { x: maxX + dx, y: 0 };
        while (taken.has(key(p))) p = { x: p.x + dx, y: 0 };
      }
      out[s] = { x: p.x, y: p.y };
      taken.add(key(p));
    }
    return out;
  }

  /**
   * Automaton for the preview graph: targets that are not states (a typo in an NFA cell) are
   * left out, so the drawing never fails. The check still sends them – the server names them.
   */
  function previewAutomaton(a) {
    const known = new Set(a.states);
    const transitions = {};
    for (const [s, row] of Object.entries(a.transitions || {})) {
      transitions[s] = {};
      for (const [sym, dst] of Object.entries(row || {})) {
        if (Array.isArray(dst)) {
          const ok = dst.filter(t => known.has(t));
          if (ok.length) transitions[s][sym] = ok;
        } else if (known.has(dst)) {
          transitions[s][sym] = dst;
        }
      }
    }
    return Object.assign({}, a, { transitions });
  }

  /** NFA cells that name states which do not exist: [{from, symbol, missing: [...]}]. */
  function unknownTargets(model) {
    const known = new Set(model.states);
    const out = [];
    for (const s of model.states) {
      for (const [sym, text] of Object.entries((model.transitions || {})[s] || {})) {
        const missing = parseStates(text).filter(t => !known.has(t));
        if (missing.length) out.push({ from: s, symbol: sym, missing });
      }
    }
    return out;
  }

  /** DFA transitions that pointed at states which are no longer in the list: [{from, symbol, to}]. */
  function danglingTargets(model) {
    const known = new Set(model.states);
    const out = [];
    for (const s of model.states) {
      for (const [sym, dst] of Object.entries((model.transitions || {})[s] || {})) {
        if (dst && !known.has(dst)) out.push({ from: s, symbol: sym, to: dst });
      }
    }
    return out;
  }

  /** Hebrew messages for the editor: nothing is ever dropped silently. */
  function problemText(unknown, removed) {
    const lines = unknown.map(u => `בתא של ${u.from} עם ${u.symbol} כתוב מצב שלא קיים: ${u.missing.join(', ')}. ` +
      'הוסיפו אותו לרשימת המצבים, או תקנו את התא.');
    if (removed.length) {
      lines.push('המעברים האלה הפנו למצב שהוסר מהרשימה, ולכן נמחקו: ' +
        removed.map(r => `δ(${r.from}, ${r.symbol}) = ${r.to}`).join(', ') + '.');
    }
    return lines.join(' ');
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

  /** 'correct' | 'wrong' | 'error' – colors the result line (the text carries the same meaning). */
  function resultTone(res) {
    if (!res || res.ok === false) return 'error';
    return res.correct ? 'correct' : 'wrong';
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
   *          kind?: 'DFA'|'NFA', epsilon?: boolean, initial?: object,
   *          showCheck?: boolean, preview?: boolean, onChange?: (automaton) => void}} opts
   * The NFA lab (/nfa) mounts it without the check button and the preview (it draws its own
   * graph) and listens to every change with onChange.
   */
  function mount(container, { alphabet, onCheck, initialStates = 'q0, q1', kind = 'DFA', epsilon = false, initial = null,
                              showCheck = true, preview: withPreview = true, onChange = null }) {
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
    const problems = el('p', { class: 'tp-error dfa-problems', role: 'alert' });
    problems.hidden = true;
    let removedNote = [];
    const Graph = root.AutomatonGraph;
    const canPreview = withPreview && Boolean(Graph && root.cytoscape);
    const graphBox = el('div', { class: 'tp-graph tp-graph--preview', 'aria-hidden': 'true' });
    const preview = canPreview
      ? el('figure', { class: 'tp-graph-editor' },
          el('figcaption', { class: 'tp-graph-caption', text: 'תצוגה מקדימה של האוטומט (מתעדכנת לפי הטבלה)' }),
          graphBox,
          ...(root.AutomatonView && root.AutomatonView.legend ? [root.AutomatonView.legend(false)] : []))
      : null;
    let positions = {};

    container.replaceChildren(
      el('p', { class: 'tp-editor-kind', text: isNfa ? `עורך NFA${epsilon ? ' (מותרים מעברי ε)' : ''}` : 'עורך DFA' }),
      el('label', { for: `${uid}-states`, text: `מצבים (מופרדים בפסיקים), אלפבית: {${alphabet.join(',')}}` }),
      el('div', { class: 'tp-dfa-row' }, statesInput, applyBtn),
      el('div', { class: 'tp-dfa-scroll' }, table),
      problems,
      ...(preview ? [preview] : []),
      el('p', { class: 'tp-muted', text: isNfa
        ? 'בכל תא כותבים את מצבי היעד מופרדים ברווח (למשל: q0 q1). תא ריק = אין מעבר.'
        : 'מעבר שנשאר ריק (—) נחשב מעבר לבור: מצב לא מקבל שאי אפשר לצאת ממנו.' }),
      ...(showCheck ? [el('div', { class: 'tp-dfa-row' }, checkBtn), result] : []),
    );

    function current() {
      return isNfa ? buildNfa(model) : buildDfa(model);
    }

    // The editor may be built off-screen (detached card, hidden tab): draw once the box has a size.
    let pending = false;
    // Only a real width change matters, and the redraw runs in the next frame: changing the
    // layout inside the callback makes Safari report "ResizeObserver loop completed ...".
    if (canPreview && typeof ResizeObserver === 'function') {
      let lastWidth = -1;
      let frame = 0;
      new ResizeObserver((entries) => {
        const width = Math.round(entries[entries.length - 1].contentRect.width);
        if (width === lastWidth) return;
        lastWidth = width;
        cancelAnimationFrame(frame);
        frame = requestAnimationFrame(() => {
          if (graphBox.clientWidth === 0) return;
          if (pending) renderPreview();
          else if (graphBox.tpGraph) graphBox.tpGraph.fit();
        });
      }).observe(graphBox);
    }

    /** Redraw the read-only preview from the model (no-op without Cytoscape), and report the change. */
    function renderPreview() {
      if (onChange) onChange(current());
      if (!canPreview) return;
      pending = graphBox.clientWidth === 0;
      if (pending) return;
      const a = previewAutomaton(Object.assign({ type: kind, alphabet: symbols }, current()));
      positions = stablePositions(a.states, positions, Graph.ltrPositions(a));
      Graph.render(graphBox, a, { positions, showStart: true, interactive: false, padding: 24 });
    }

    function renderTable() {
      const head = el('tr', {},
        el('th', { scope: 'col', text: 'מצב' }),
        el('th', { scope: 'col', text: 'התחלה' }),
        el('th', { scope: 'col', text: 'מקבל' }),
        ...symbols.map(a => el('th', { scope: 'col', text: `עם ${a}` })));
      const rows = model.states.map(s => {
        const start = el('input', { type: 'radio', name: `${uid}-start`, 'aria-label': `מצב התחלה: ${s}` });
        start.checked = model.start === s;
        start.addEventListener('change', () => { model.start = s; renderPreview(); });
        const acc = el('input', { type: 'checkbox', 'aria-label': `מצב מקבל: ${s}` });
        acc.checked = model.accept.includes(s);
        acc.addEventListener('change', () => {
          model.accept = acc.checked ? [...model.accept, s] : model.accept.filter(x => x !== s);
          renderPreview();
        });
        const cells = symbols.map(a => {
          if (isNfa) {
            const inp = el('input', { class: 'tp-input nfa-targets', dir: 'ltr', 'aria-label': `מעברים מ-${s} עם ${a} (אפשר כמה מצבים)` });
            inp.dataset.from = s;
            inp.dataset.symbol = a;
            inp.value = (model.transitions[s] || {})[a] || '';
            inp.addEventListener('input', () => {
              model.transitions[s] = { ...(model.transitions[s] || {}), [a]: inp.value };
              removedNote = [];
              showProblems();
              renderPreview();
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
            removedNote = [];
            showProblems();
            renderPreview();
          });
          return el('td', {}, sel);
        });
        const row = el('tr', {}, el('th', { scope: 'row', text: s }), el('td', {}, start), el('td', {}, acc), ...cells);
        row.dataset.state = s;
        return row;
      });
      table.replaceChildren(el('thead', {}, head), el('tbody', {}, ...rows));
      showProblems();
      renderPreview();
    }

    /** Mark NFA cells that name missing states, and say what was removed with a state. */
    function showProblems() {
      const unknown = isNfa ? unknownTargets(model) : [];
      const bad = new Set(unknown.map(u => `${u.from} ${u.symbol}`));
      table.querySelectorAll('input.nfa-targets').forEach(inp => {
        const on = bad.has(`${inp.dataset.from} ${inp.dataset.symbol}`);
        inp.classList.toggle('is-invalid', on);
        if (on) inp.setAttribute('aria-invalid', 'true'); else inp.removeAttribute('aria-invalid');
      });
      const text = problemText(unknown, removedNote);
      problems.textContent = text;
      problems.hidden = !text;
    }

    function applyStates() {
      const states = parseStates(statesInput.value).slice(0, MAX_STATES);
      model.states = states;
      if (!states.includes(model.start)) model.start = states[0] || null;
      model.accept = model.accept.filter(s => states.includes(s));
      // DFA cells are lists of states: an arrow into a removed state cannot stay, so it is removed
      // and the editor says which ones (NFA cells keep their text and are marked instead)
      removedNote = isNfa ? [] : danglingTargets(model);
      for (const r of removedNote) delete model.transitions[r.from][r.symbol];
      result.textContent = '';
      result.className = 'tp-dfa-result';
      renderTable();
    }

    applyBtn.addEventListener('click', applyStates);
    statesInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); applyStates(); } });
    checkBtn.addEventListener('click', async () => {
      checkBtn.disabled = true;
      result.className = 'tp-dfa-result is-pending';
      result.textContent = '⏳ בודק…';
      const show = (res) => {
        result.className = `tp-dfa-result is-${resultTone(res)}`;
        result.textContent = describeResult(res);
      };
      try {
        show(await onCheck(current()));
      } catch (e) {
        show({ ok: false, message: 'שגיאה בתקשורת עם השרת.' });
      } finally {
        checkBtn.disabled = false;
      }
    });

    applyStates();
    return { model, applyStates, preview: () => (canPreview ? graphBox.tpGraph : null),
      problems: () => problemText(isNfa ? unknownTargets(model) : [], removedNote) };
  }

  const api = { parseStates, buildDfa, buildNfa, modelFrom, stablePositions, previewAutomaton, describeResult, resultTone,
    unknownTargets, danglingTargets, problemText, mount };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.DfaEditor = api;
  }
})(this);
