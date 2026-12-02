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

  const STYLE = [
    { selector: 'node', style: {
      'background-color': '#6366f1', 'label': 'data(label)', 'color': '#ffffff', 'font-size': '17px',
      'text-valign': 'center', 'border-width': 2, 'border-color': '#312e81', 'width': 50, 'height': 50 } },
    { selector: 'node.accept', style: {
      'border-width': 6, 'border-color': '#22c55e', 'background-color': '#bbf7d0', 'color': '#065f46' } },
    { selector: 'node.highlight', style: { 'background-color': '#facc15', 'color': '#000000' } },
    { selector: 'edge', style: {
      'curve-style': 'bezier', 'target-arrow-shape': 'triangle', 'label': 'data(label)', 'font-size': '14px',
      'line-color': '#6366f1', 'target-arrow-color': '#4338ca', 'text-margin-y': -10 } },
    { selector: 'edge.highlight', style: {
      'line-color': '#facc15', 'target-arrow-color': '#facc15', 'font-weight': 'bold' } },
    // entry arrow into the start state (units and editor; the lab does not draw it)
    { selector: 'node.start-anchor', style: { 'width': 1, 'height': 1, 'opacity': 0, 'label': '' } },
    { selector: 'edge.start-edge', style: {
      'line-color': '#312e81', 'target-arrow-color': '#312e81', 'width': 3, 'label': '' } },
    // graphical editor
    { selector: 'node.selected', style: { 'border-color': '#f97316', 'border-width': 5 } },
    { selector: 'node.problem', style: { 'border-color': '#dc2626', 'border-width': 6, 'border-style': 'dashed' } },
  ];

  function targetsOf(dst) {
    if (dst === null || dst === undefined || dst === '') return [];
    return Array.isArray(dst) ? dst : [dst];
  }

  /** Same id scheme as the lab page always used (it highlights edges by this id). */
  function edgeId(src, dst, symbol) {
    return `${src}_${dst}_${symbol}`;
  }

  /** Cytoscape elements: one node per state, one edge per (state, symbol, target). */
  function toElements(automaton, { showStart = false } = {}) {
    const accept = new Set(automaton.accept_states || []);
    const elements = (automaton.states || []).map(s => ({
      data: { id: s, label: s },
      classes: accept.has(s) ? 'accept' : '',
    }));
    for (const [src, row] of Object.entries(automaton.transitions || {})) {
      for (const [symbol, dst] of Object.entries(row || {})) {
        for (const t of targetsOf(dst)) {
          elements.push({ data: { id: edgeId(src, t, symbol), source: src, target: t, label: symbol } });
        }
      }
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
  function graphOptions(automaton, { layout = 'circle', showStart = false, positions = null, interactive = true } = {}) {
    const spec = layoutSpec(automaton, { layout, positions });
    const options = { elements: toElements(automaton, { showStart }), style: STYLE, layout: spec };
    return interactive ? options : Object.assign(options, READ_ONLY);
  }

  /**
   * Draw `automaton` in `container`. Returns a controller {cy, highlight(states, edges), clear(),
   * counts(), positions(), destroy()}, also kept on container.tpGraph (used by the browser tests).
   */
  function render(container, automaton, { layout = 'circle', showStart = false, padding = 0,
                                           positions = null, interactive = true } = {}) {
    if (container.tpGraph) container.tpGraph.destroy();
    const options = graphOptions(automaton, { layout, showStart, positions, interactive });
    if (options.layout.name === 'preset') {
      const pos = options.layout.positions;
      options.layout = { name: 'preset', positions: (node) => pos[node.id()] || { x: 0, y: 0 } };
    }
    const cy = root.cytoscape(Object.assign({ container }, options));
    cy.fit(undefined, padding);
    const controller = {
      cy,
      clear() { cy.elements().removeClass('highlight'); },
      highlight(states = [], edges = []) {
        controller.clear();
        states.forEach(s => cy.$id(s).addClass('highlight'));
        edges.forEach(e => cy.$id(e).addClass('highlight'));
      },
      highlighted() {
        return {
          states: cy.nodes('.highlight').map(n => n.id()).sort(),
          edges: cy.edges('.highlight').map(e => e.id()).sort(),
        };
      },
      counts() {
        return {
          states: cy.nodes().filter(n => n.id() !== START_ANCHOR).length,
          transitions: cy.edges().filter(e => !e.hasClass('start-edge')).length,
        };
      },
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
    EPSILON, STYLE, edgeId, toElements, countElements, ltrPositions,
    closure, startSet, step, isAccepting, READ_ONLY, layoutSpec, graphOptions, render,
  };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.AutomatonGraph = api;
  }
})(this);
