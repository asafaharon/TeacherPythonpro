/* automaton-graph.js – the automaton graph (Cytoscape) shared by the DFA lab (/automaton),
 * the automata units (examples, solutions) and the graphical editor.
 * Same look as the lab: indigo states, accepting states with a thick green ring, labelled
 * arrows, yellow highlight. Works for DFAs (one target per symbol) and NFAs (lists of
 * targets, "ε" moves); parallel arrows are drawn as separate curved edges.
 *
 * Options: layout 'circle' (the lab's) or 'ltr' (start on the left, BFS levels to the
 * right – reads left-to-right even inside an RTL page); showStart draws an entry arrow;
 * positions {state: {x, y}} fixes node positions (states without one keep the 'ltr' place);
 * interactive: false makes the graph read-only (no zoom, pan, drag or selection).
 * The defaults (circle, interactive) are exactly what the lab always had.
 * Pure helpers (elements, positions, simulation) are exported for Node tests.
 */
(function (root) {
  'use strict';

  const EPSILON = 'ε';
  const START_ANCHOR = '__start__';

  /**
   * Graph colors. The defaults are the lab's original look; a page can override any of them
   * with CSS custom properties on :root (--graph-node, --graph-accept, ...), see style.css.
   */
  const PALETTE = {
    node: '#6366f1', nodeText: '#ffffff', nodeBorder: '#312e81',
    start: '#1e1b4b',
    accept: '#22c55e', acceptFill: '#bbf7d0', acceptText: '#065f46',
    edge: '#6366f1', arrow: '#4338ca',
    highlight: '#facc15', highlightText: '#000000',
    labelBg: '#ffffff', epsilon: '#c2410c',
  };
  const CSS_VARS = {
    node: '--graph-node', nodeText: '--graph-node-text', nodeBorder: '--graph-node-border', start: '--graph-start',
    accept: '--graph-accept', acceptFill: '--graph-accept-fill', acceptText: '--graph-accept-text',
    edge: '--graph-edge', arrow: '--graph-arrow', highlight: '--graph-highlight', highlightText: '--graph-highlight-text', labelBg: '--graph-bg', epsilon: '--graph-epsilon',
  };

  /** PALETTE with the values `read(cssVar)` returns (empty = keep the default). */
  function paletteFrom(read) {
    const out = Object.assign({}, PALETTE);
    if (typeof read !== 'function') return out;
    for (const [key, name] of Object.entries(CSS_VARS)) {
      const v = String(read(name) || '').trim();
      if (v) out[key] = v;
    }
    return out;
  }

  function styleFor(c) {
    return [
      { selector: 'node', style: {
        'background-color': c.node, 'label': 'data(label)', 'color': c.nodeText, 'font-size': '17px',
        'text-valign': 'center', 'border-width': 2, 'border-color': c.nodeBorder, 'width': 50, 'height': 50 } },
      // start state: a darker, thicker ring (plus the entry arrow where it is drawn)
      { selector: 'node.start', style: { 'border-width': 4, 'border-color': c.start } },
      { selector: 'node.accept', style: {
        'border-width': 6, 'border-color': c.accept, 'background-color': c.acceptFill, 'color': c.acceptText } },
      { selector: 'node.highlight', style: { 'background-color': c.highlight, 'color': c.highlightText } },
      { selector: 'edge', style: {
        'curve-style': 'bezier', 'target-arrow-shape': 'triangle', 'label': 'data(label)', 'font-size': '14px',
        'line-color': c.edge, 'target-arrow-color': c.arrow, 'text-margin-y': -10,
        // labels stay readable where arrows cross; multi-line labels (TM: one line per transition)
        'text-wrap': 'wrap', 'text-background-color': c.labelBg, 'text-background-opacity': 0.9,
        'text-background-padding': '2px', 'text-background-shape': 'roundrectangle' } },
      // ε moves: dashed and in their own color, the same in the labs, the units and the legend
      { selector: 'edge.epsilon', style: { 'line-style': 'dashed', 'line-color': c.epsilon, 'target-arrow-color': c.epsilon, 'color': c.epsilon } },
      { selector: 'edge.highlight', style: {
        'line-color': c.highlight, 'target-arrow-color': c.highlight, 'font-weight': 'bold' } },
      // entry arrow into the start state
      { selector: 'node.start-anchor', style: { 'width': 1, 'height': 1, 'opacity': 0, 'label': '' } },
      { selector: 'edge.start-edge', style: {
        'line-color': c.start, 'target-arrow-color': c.start, 'width': 3, 'label': '' } },
      // graphical editor
      { selector: 'node.selected', style: { 'border-color': '#f97316', 'border-width': 5 } },
      { selector: 'node.problem', style: { 'border-color': '#dc2626', 'border-width': 6, 'border-style': 'dashed' } },
    ];
  }

  const STYLE = styleFor(PALETTE);

  function targetsOf(dst) {
    if (dst === null || dst === undefined || dst === '') return [];
    return Array.isArray(dst) ? dst : [dst];
  }

  /** Same id scheme as the lab page always used (it highlights edges by this id). */
  function edgeId(src, dst, symbol) {
    return `${src}_${dst}_${symbol}`;
  }

  /**
   * Cytoscape elements: one node per state, one edge per (state, symbol, target).
   * merge: one arrow per pair of states with all their symbols in one label ("0, 1"), so
   * parallel arrows and self-loops do not overlap; ε moves stay a separate (dashed) arrow.
   * A merged arrow keeps the ids of its transitions in data.members (highlight uses them).
   */
  function toElements(automaton, { showStart = false, merge = false } = {}) {
    const accept = new Set(automaton.accept_states || []);
    const elements = (automaton.states || []).map(s => ({
      data: { id: s, label: s },
      classes: [s === automaton.start_state ? 'start' : '', accept.has(s) ? 'accept' : ''].filter(Boolean).join(' '),
    }));
    const groups = new Map();
    for (const [src, row] of Object.entries(automaton.transitions || {})) {
      for (const [symbol, dst] of Object.entries(row || {})) {
        for (const t of targetsOf(dst)) {
          const eps = symbol === EPSILON;
          if (!merge) {
            elements.push({ data: { id: edgeId(src, t, symbol), source: src, target: t, label: symbol }, classes: eps ? 'epsilon' : '' });
            continue;
          }
          const key = `${src}\u0000${t}\u0000${eps}`;
          if (!groups.has(key)) groups.set(key, { src, t, eps, symbols: [], members: [] });
          const g = groups.get(key);
          g.symbols.push(symbol);
          g.members.push(edgeId(src, t, symbol));
        }
      }
    }
    for (const g of groups.values()) {
      elements.push({ data: { id: g.members.join('|'), source: g.src, target: g.t, label: g.symbols.join(', '), members: g.members },
        classes: g.eps ? 'epsilon' : '' });
    }
    if (showStart && automaton.start_state != null) {
      elements.push({ data: { id: START_ANCHOR, label: '' }, classes: 'start-anchor' });
      elements.push({ data: { id: `${START_ANCHOR}_edge`, source: START_ANCHOR, target: automaton.start_state }, classes: 'start-edge' });
    }
    return elements;
  }

  /** Number of states and of transition arrows (without the entry arrow). */
  function countElements(automaton) {
    let transitions = 0;
    for (const row of Object.values(automaton.transitions || {})) {
      for (const dst of Object.values(row || {})) transitions += targetsOf(dst).length;
    }
    return { states: (automaton.states || []).length, transitions };
  }

  /** Left-to-right positions: column = BFS distance from the start state, unreachable states last. */
  function ltrPositions(automaton, { dx = 150, dy = 110 } = {}) {
    const states = automaton.states || [];
    const level = {};
    if (states.includes(automaton.start_state)) {
      level[automaton.start_state] = 0;
      const queue = [automaton.start_state];
      while (queue.length) {
        const s = queue.shift();
        const row = (automaton.transitions || {})[s] || {};
        for (const sym of Object.keys(row).sort()) {
          for (const t of targetsOf(row[sym])) {
            if (states.includes(t) && !(t in level)) { level[t] = level[s] + 1; queue.push(t); }
          }
        }
      }
    }
    const maxLevel = Math.max(0, ...Object.values(level));
    const columns = {};
    for (const s of states) {
      const col = s in level ? level[s] : maxLevel + 1;
      (columns[col] = columns[col] || []).push(s);
    }
    const pos = {};
    for (const [col, list] of Object.entries(columns)) {
      const offset = (list.length - 1) / 2;
      list.forEach((s, i) => { pos[s] = { x: Number(col) * dx, y: (i - offset) * dy }; });
    }
    return pos;
  }

  // ---- simulation on sets of states (a DFA is the special case of one state per set) ----

  function closure(automaton, states) {
    const seen = new Set(states);
    const stack = [...states];
    while (stack.length) {
      const s = stack.pop();
      for (const t of targetsOf(((automaton.transitions || {})[s] || {})[EPSILON])) {
        if (!seen.has(t)) { seen.add(t); stack.push(t); }
      }
    }
    return seen;
  }

  function startSet(automaton) {
    return closure(automaton, [automaton.start_state]);
  }

  /** One step: {states: next set (with ε-closure), edges: ids of the arrows used on `symbol`}. */
  function step(automaton, current, symbol) {
    const edges = [];
    const next = new Set();
    for (const s of current) {
      for (const t of targetsOf(((automaton.transitions || {})[s] || {})[symbol])) {
        next.add(t);
        edges.push(edgeId(s, t, symbol));
      }
    }
    return { states: closure(automaton, next), edges };
  }

  function isAccepting(automaton, set) {
    return (automaton.accept_states || []).some(s => set.has(s));
  }

  /** Cytoscape interaction flags: none for the default (Cytoscape's own), all off when read-only. */
  const READ_ONLY = {
    userZoomingEnabled: false, userPanningEnabled: false, boxSelectionEnabled: false,
    autoungrabify: true, autounselectify: true,
  };

  /**
   * Layout spec for render(): the lab's 'circle' unless fixed positions or 'ltr' are asked for.
   * Fixed positions win over the layout; missing states fall back to their 'ltr' place.
   */
  function layoutSpec(automaton, { layout = 'circle', positions = null } = {}) {
    if (!positions && layout !== 'ltr') return { name: 'circle' };
    const pos = Object.assign({}, ltrPositions(automaton));
    for (const [s, p] of Object.entries(positions || {})) {
      if (p && Number.isFinite(p.x) && Number.isFinite(p.y)) pos[s] = { x: p.x, y: p.y };
    }
    const start = pos[automaton.start_state] || { x: 0, y: 0 };
    pos[START_ANCHOR] = { x: start.x - 80, y: start.y };
    return { name: 'preset', positions: pos };
  }

  /** Everything handed to cytoscape() except the container (pure, for Node tests). */
  function graphOptions(automaton, { layout = 'circle', showStart = false, positions = null, interactive = true,
                                     palette = PALETTE, merge = false } = {}) {
    const spec = layoutSpec(automaton, { layout, positions });
    const options = { elements: toElements(automaton, { showStart, merge }), style: styleFor(palette), layout: spec };
    return interactive ? options : Object.assign(options, READ_ONLY);
  }

  /**
   * Draw `automaton` in `container`. Returns a controller {cy, highlight(states, edges), clear(),
   * counts(), positions(), destroy()}, also kept on container.tpGraph (used by the browser tests).
   */
  function cssPalette() {
    const doc = root.document;
    if (!doc || typeof root.getComputedStyle !== 'function') return PALETTE;
    const css = root.getComputedStyle(doc.documentElement);
    return paletteFrom(name => css.getPropertyValue(name));
  }

  /** Box height for `rows` rows of states: no tall empty box around a small automaton. */
  function fitHeightFor(rows, { min = 190, max = 440, perRow = 105, extra = 110 } = {}) {
    return Math.max(min, Math.min(max, extra + rows * perRow));
  }

  /** Node width for a state name: set names such as "{a0, a1, b1}" get a wide node instead of overflowing. */
  function nodeWidthFor(label) {
    const n = String(label).length;
    return n <= 3 ? 50 : Math.max(50, 9 * n + 18);
  }

  function render(container, automaton, { layout = 'circle', showStart = false, padding = 0,
                                           positions = null, interactive = true, maxZoom = 1.4,
                                           merge = false, fitHeight = false, fitLabels = false } = {}) {
    if (container.tpGraph) container.tpGraph.destroy();
    if (fitLabels && !positions && layout === 'ltr') {
      // wide nodes need wider columns, so the arrows between them keep room for their labels
      const widest = Math.max(50, ...(automaton.states || []).map(nodeWidthFor));
      positions = ltrPositions(automaton, { dx: Math.max(150, widest + 100) });
    }
    const options = graphOptions(automaton, { layout, showStart, positions, interactive, palette: cssPalette(), merge });
    if (fitHeight && options.layout.name === 'preset') {
      // the box is as tall as the rows the states actually span (ltr rows are 110 apart)
      const ys = Object.entries(options.layout.positions).filter(([k]) => k !== START_ANCHOR).map(([, p]) => p.y);
      const rows = ys.length ? Math.round((Math.max(...ys) - Math.min(...ys)) / 110) + 1 : 1;
      container.style.height = `${fitHeightFor(rows)}px`;
    }
    let circleWithStart = false;
    if (options.layout.name === 'preset') {
      const pos = options.layout.positions;
      options.layout = { name: 'preset', positions: (node) => pos[node.id()] || { x: 0, y: 0 } };
    } else if (showStart) {
      // the circle is laid out on the states only; the entry arrow is added on its left afterwards
      options.layout = { name: 'preset' };
      circleWithStart = true;
    }
    const cy = root.cytoscape(Object.assign({ container }, options));
    if (fitLabels) cy.nodes().forEach(n => { if (n.id() !== START_ANCHOR) n.style('width', nodeWidthFor(n.data('label'))); });
    if (circleWithStart) {
      const anchor = cy.$id(START_ANCHOR);
      cy.elements().not(anchor).not(anchor.connectedEdges()).layout({ name: 'circle' }).run();
      const start = cy.$id(automaton.start_state);
      if (start.nonempty()) {
        const p = start.position();
        anchor.position({ x: p.x - 80, y: p.y });
      }
    }
    // a two-state automaton should not fill the whole panel
    const fit = () => {
      cy.fit(undefined, padding);
      if (maxZoom && cy.zoom() > maxZoom) { cy.zoom(maxZoom); cy.center(); }
    };
    fit();
    // a transition id (src_dst_symbol) -> the arrow that draws it (itself, or a merged arrow)
    const arrowOf = {};
    cy.edges().forEach(e => (e.data('members') || [e.id()]).forEach(m => { arrowOf[m] = e.id(); }));
    let litEdges = [];
    const controller = {
      cy,
      /** Fit the graph to the box again (after a resize), with the same padding and zoom cap. */
      fit() { cy.resize(); fit(); },
      clear() { cy.elements().removeClass('highlight'); litEdges = []; },
      highlight(states = [], edges = []) {
        controller.clear();
        states.forEach(s => cy.$id(s).addClass('highlight'));
        litEdges = edges.filter(e => arrowOf[e]);
        litEdges.forEach(e => cy.$id(arrowOf[e]).addClass('highlight'));
      },
      /** The highlighted states, and the transitions (src_dst_symbol ids) whose arrows are lit. */
      highlighted() {
        return {
          states: cy.nodes('.highlight').map(n => n.id()).sort(),
          edges: [...new Set(litEdges)].sort(),
        };
      },
      counts() {
        let transitions = 0;
        cy.edges().filter(e => !e.hasClass('start-edge')).forEach(e => { transitions += (e.data('members') || [1]).length; });
        return { states: cy.nodes().filter(n => n.id() !== START_ANCHOR).length, transitions };
      },
      /** Arrows actually drawn (a merged arrow counts once). */
      arrows() { return cy.edges().filter(e => !e.hasClass('start-edge')).length; },
      /** Model positions of the states (not the entry arrow), rounded: {state: {x, y}}. */
      positions() {
        const out = {};
        cy.nodes().filter(n => n.id() !== START_ANCHOR).forEach(n => {
          const p = n.position();
          out[n.id()] = { x: Math.round(p.x), y: Math.round(p.y) };
        });
        return out;
      },
      interactive: interactive,
      destroy() { cy.destroy(); delete container.tpGraph; },
    };
    container.tpGraph = controller;
    return controller;
  }

  const api = {
    EPSILON, PALETTE, STYLE, paletteFrom, styleFor, edgeId, toElements, countElements, ltrPositions, fitHeightFor, nodeWidthFor,
    closure, startSet, step, isAccepting, READ_ONLY, layoutSpec, graphOptions, render,
  };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.AutomatonGraph = api;
  }
})(this);
