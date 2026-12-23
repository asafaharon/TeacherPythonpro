/* automaton-view.js – an automaton shown in a unit: graph (automaton-graph.js), transition
 * table, and a step-by-step simulation on a word the student types.
 * The graph is a canvas, so it is hidden from screen readers; the figure caption describes
 * the automaton and the table carries the same transitions as text. Simulation messages go
 * to an aria-live region. DOM is built with textContent only.
 *
 * mount(host, automaton, {label?}) – automaton: {type, alphabet, states, start_state,
 * accept_states, transitions}; NFA targets are lists, "ε" is a column of its own.
 */
(function (root) {
  'use strict';

  let counter = 0;
  const Graph = () => root.AutomatonGraph || (typeof require === 'function' ? require('./automaton-graph.js') : null);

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

  function setText(states, order) {
    const list = [...states].sort((a, b) => order.indexOf(a) - order.indexOf(b));
    return list.length ? `{${list.join(', ')}}` : '∅';
  }

  function symbolsOf(a) {
    const nfa = a.type === 'NFA';
    const hasEps = Object.values(a.transitions || {}).some(row => row && 'ε' in row);
    return [...(a.alphabet || []), ...(nfa && hasEps ? ['ε'] : [])];
  }

  /** "DFA עם 3 מצבים מעל {0,1}. מצב התחלה: s. מצבים מקבלים: yes." */
  function describe(a) {
    const counts = Graph().countElements(a);
    const accept = (a.accept_states || []).join(', ') || 'אין';
    return `${a.type === 'NFA' ? 'NFA' : 'DFA'} עם ${counts.states} מצבים ו-${counts.transitions} מעברים, ` +
      `מעל האלפבית {${(a.alphabet || []).join(',')}}. מצב התחלה: ${a.start_state}. מצבים מקבלים: ${accept}.`;
  }

  function transitionTable(a, captionText) {
    const symbols = symbolsOf(a);
    const head = el('tr', {}, el('th', { scope: 'col', text: 'מצב' }), ...symbols.map(s => el('th', { scope: 'col', text: s })));
    const rows = (a.states || []).map(s => {
      const mark = (s === a.start_state ? '→ ' : '') + ((a.accept_states || []).includes(s) ? '* ' : '');
      const row = (a.transitions || {})[s] || {};
      const cells = symbols.map(sym => {
        const dst = row[sym];
        if (a.type === 'NFA') {
          const list = dst ? [].concat(dst) : [];
          return el('td', { text: list.length ? `{${list.join(', ')}}` : '∅' });
        }
        return el('td', { text: dst || '—' });
      });
      return el('tr', {}, el('th', { scope: 'row', text: mark + s }), ...cells);
    });
    return el('table', { class: 'tp-dfa-table tp-graph-table' },
      el('caption', { class: 'tp-sr-caption', text: captionText }),
      el('thead', {}, head), el('tbody', {}, ...rows));
  }

  /** How to read the drawing (same marks in the units, the editor preview and the lab). */
  function legend(withSimulation, withEpsilon = false) {
    const item = (mark, text) => el('li', {}, el('span', { class: `tp-legend-mark tp-legend-mark--${mark}`, 'aria-hidden': 'true' }), text);
    return el('ul', { class: 'tp-graph-legend', 'aria-label': 'מקרא' },
      item('start', 'מצב התחלה (חץ נכנס)'),
      item('accept', 'מצב מקבל (טבעת ירוקה)'),
      ...(withSimulation ? [item('current', 'המצב הנוכחי בסימולציה')] : []),
      ...(withEpsilon ? [item('epsilon', 'מעבר ε (קו מקווקו, בלי לקרוא תו)')] : []));
  }

  function mount(host, automaton, { label = '' } = {}) {
    const G = Graph();
    const uid = `av${++counter}`;
    const description = describe(automaton);
    const figure = el('figure', { class: 'tp-graph-figure', 'aria-labelledby': `${uid}-cap` });
    const caption = el('figcaption', { id: `${uid}-cap`, class: 'tp-graph-caption', text: `${label ? label + ': ' : ''}${description}` });
    const graphBox = el('div', { class: 'tp-graph', 'aria-hidden': 'true' });
    const table = transitionTable(automaton, `טבלת המעברים של ${label || 'האוטומט'}`);

    const input = el('input', { class: 'tp-input tp-sim-word', id: `${uid}-word`, dir: 'ltr', autocomplete: 'off' });
    const stepBtn = el('button', { class: 'tp-btn tp-btn--primary tp-sim-step', type: 'button', text: '▶ צעד' });
    const resetBtn = el('button', { class: 'tp-btn tp-sim-reset', type: 'button', text: '↺ מההתחלה' });
    const status = el('p', { class: 'tp-sim-status', 'aria-live': 'polite' });
    const sim = el('div', { class: 'tp-sim' },
      el('label', { for: `${uid}-word`, text: `מילה לסימולציה (מעל {${(automaton.alphabet || []).join(',')}})` }),
      el('div', { class: 'tp-dfa-row' }, input, stepBtn, resetBtn), status);

    figure.append(caption, graphBox, legend(true, symbolsOf(automaton).includes('ε')), el('div', { class: 'tp-dfa-scroll' }, table), sim);
    host.replaceChildren(figure);

    const graph = G.render(graphBox, automaton, { layout: 'ltr', showStart: true, padding: 30 });
    const order = automaton.states || [];
    let current = null;
    let index = 0;
    const say = (text) => {
      status.textContent = text;
      if (root.FormulaDir) root.FormulaDir.wrapFormulas(status);  // {p, q} reads left-to-right
    };

    function reset(message) {
      current = G.startSet(automaton);
      index = 0;
      graph.highlight([...current], []);
      say(message || `התחלה: ${setText(current, order)}. לחצו "צעד" כדי לקרוא את התו הבא.`);
    }

    stepBtn.addEventListener('click', () => {
      const word = input.value.trim();
      if (current === null) reset();
      if (index >= word.length) {
        const ok = G.isAccepting(automaton, current);
        say(`סוף המילה "${word || 'ε'}": ${setText(current, order)} – ${ok ? 'המילה מתקבלת ✔' : 'המילה נדחית ✘'}`);
        return;
      }
      const symbol = word[index];
      if (!(automaton.alphabet || []).includes(symbol)) {
        say(`התו "${symbol}" לא שייך לאלפבית.`);
        return;
      }
      const res = G.step(automaton, current, symbol);
      current = res.states;
      index += 1;
      graph.highlight([...current], res.edges);
      const done = index >= word.length;
      const verdict = done ? ` – סוף המילה: ${G.isAccepting(automaton, current) ? 'המילה מתקבלת ✔' : 'המילה נדחית ✘'}` : '';
      say(`קראנו ${index} מתוך ${word.length} תווים ("${word.slice(0, index)}"): ` +
        `${current.size ? setText(current, order) : '∅ – אין מעבר, הריצה נתקעה'}${verdict}`);
    });
    resetBtn.addEventListener('click', () => reset());
    input.addEventListener('input', () => reset());
    reset();
    return { graph, figure };
  }

  const api = { legend, mount, describe, setText };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.AutomatonView = api;
  }
})(this);
