/* lab-pda.js – the pushdown automaton lab (/pda) on the shared lab kit (lab-kit.js).
 * Three ways to create: AI from a Hebrew description (POST /pda/generate, checked on its own
 * example words), ready-made NPDAs (services/pda_lab.py), and a manual transition table
 * (from, read, pop, push, to) validated by POST /pda/normalize.
 * Step-by-step follows one path (POST /pda/steps): an accepting path when there is one,
 * otherwise the "always the first transition" path, and says which. The computation tree and
 * the "why nondeterminism" demo show all the branches. DOM is built with textContent only.
 * Pure helpers are exported for Node tests.
 */
(function (root) {
  'use strict';

  const eps = (s) => (s === '' || s == null ? 'ε' : s);
  const pushText = (push) => {
    const list = Array.isArray(push) ? push : (typeof push === 'string' ? push.split('') : []);
    return list.length ? list.join('') : 'ε';
  };
  /** The server sends stacks bottom -> top; the page shows them top first. */
  const stackText = (stack) => ([...(stack || [])].reverse().join('') || 'ריקה');

  function transitionLabel(t) {
    return `${eps(t.read)}, ${eps(t.pop)} → ${pushText(t.push)}`;
  }

  function edgeKind(t) {
    const hasPop = t.pop !== '' && t.pop != null;
    const hasPush = pushText(t.push) !== 'ε';
    if (t.read === '' || t.read == null) return 'epsilon';
    if (hasPop && hasPush) return 'pop_push';
    if (hasPop) return 'pop_only';
    if (hasPush) return 'push_only';
    return 'other';
  }

  const STOP_REASONS = {
    no_transition: 'אין אף מעבר שאפשר להפעיל',
    loop: 'המסלול חזר לאותה קונפיגורציה (לולאה)',
    max_steps: 'המסלול חרג ממספר הצעדים המותר',
    accepted: 'המסלול הגיע למצב מקבל',
  };

  /** Runner frames from POST /pda/steps. */
  function pdaFrames(pda, res) {
    const trace = res.trace || [];
    const word = trace.length ? trace[0].remaining_input : '';
    const frames = trace.map((step, i) => {
      if (i === 0) {
        return { read: '', before: '—', transition: '—', after: step.state, current: `${step.state}, מחסנית: ${stackText(step.stack)}`,
          detail: stackText(step.stack), stack: step.stack,
          text: `התחלה: מצב ${step.state}, במחסנית רק ${pda.initial_stack_symbol || 'Z'}. נותר לקרוא: "${word || 'ε'}".`,
          highlight: { states: [step.state], edges: [] } };
      }
      const t = (pda.transitions || [])[step.transition_index] || {};
      const prev = trace[i - 1];
      return { read: step.consumed === 'ε' ? '' : step.consumed, before: prev.state,
        transition: t.from ? `${t.from} → ${t.to}: ${transitionLabel(t)}` : '?', after: step.state,
        current: `${step.state}, מחסנית: ${stackText(step.stack)}`, detail: stackText(step.stack), stack: step.stack,
        text: `${step.consumed === 'ε' ? 'מעבר ε (בלי לקרוא תו)' : `קוראים ${step.consumed}`}: ` +
          `${t.pop ? `שולפים ${t.pop}` : 'לא שולפים'}, ${pushText(t.push) === 'ε' ? 'לא דוחפים' : `דוחפים ${pushText(t.push)}`}, ` +
          `ועוברים ל-${step.state}. נותר לקרוא: "${step.remaining_input || 'ε'}".`,
        highlight: { states: [step.state], edges: step.transition_index == null ? [] : [`e${step.transition_index}`] } };
    });
    const summary = res.path === 'accepting'
      ? 'מוצג מסלול מקבל (יש עוד ענפים בעץ החישוב).'
      : `אין מסלול מקבל. מוצג המסלול "תמיד המעבר הראשון", שנעצר: ${STOP_REASONS[res.stop_reason] || res.stop_reason}.`;
    return { frames, accepted: Boolean(res.accepted), summary };
  }

  function init(doc, presets) {
    const $ = (id) => doc.getElementById(id);
    const K = root.LabKit;
    const graphBox = $('diagram');
    let pda = null;
    let cy = null;
    let treeCy = null;

    K.tabs(doc.querySelector('.lk-creation'));
    const exporter = K.exportBar($('exportBar'), { name: 'pda', getGraph: () => cy, getMachine: () => pda });
    const post = (url, body) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      .then(r => r.json().catch(() => ({ ok: false })));

    // ---- the NPDA graph (its own style: arrows colored by what they do to the stack) ----
    function drawGraph() {
      if (cy) { cy.destroy(); cy = null; }
      if (!pda || !root.cytoscape) return;
      const accept = new Set(pda.accept_states || []);
      const elements = (pda.states || []).map(s => ({
        data: { id: s, label: s }, classes: [accept.has(s) ? 'accept' : '', s === pda.start_state ? 'start' : ''].join(' ') }));
      elements.push({ data: { id: '__start__' }, classes: 'start-anchor' },
        { data: { id: '__start__edge', source: '__start__', target: pda.start_state }, classes: 'start-edge' });
      (pda.transitions || []).forEach((t, i) => elements.push({
        data: { id: `e${i}`, source: t.from, target: t.to, label: transitionLabel(t), kind: edgeKind(t), tIndex: i } }));
      cy = root.cytoscape({
        container: graphBox, elements, userZoomingEnabled: false, boxSelectionEnabled: false,
        style: [
          { selector: 'node', style: { 'background-color': '#6366f1', label: 'data(label)', color: '#fff', 'text-valign': 'center',
            'font-size': '16px', width: 52, height: 52, 'border-width': 2, 'border-color': '#312e81' } },
          { selector: 'node.start', style: { 'border-width': 4, 'border-color': '#1e1b4b' } },
          { selector: 'node.accept', style: { 'border-width': 6, 'border-color': '#22c55e', 'background-color': '#bbf7d0', color: '#065f46' } },
          { selector: 'node.highlight', style: { 'background-color': '#facc15', color: '#000' } },
          { selector: 'node.start-anchor', style: { width: 1, height: 1, opacity: 0, label: '' } },
          { selector: 'edge', style: { 'curve-style': 'bezier', 'target-arrow-shape': 'triangle', 'line-color': '#6366f1',
            'target-arrow-color': '#4338ca', width: 2, label: 'data(label)', 'font-size': '12px', 'text-wrap': 'wrap',
            'text-max-width': 120, 'text-background-color': '#ffffff', 'text-background-opacity': 0.9,
            'text-background-padding': 3, color: '#1f2937' } },
          { selector: 'edge.start-edge', style: { 'line-color': '#1e1b4b', 'target-arrow-color': '#1e1b4b', width: 3, label: '' } },
          { selector: 'edge[kind = "epsilon"]', style: { 'line-color': '#f97316', 'target-arrow-color': '#f97316', color: '#9a3412' } },
          { selector: 'edge[kind = "pop_only"]', style: { 'line-color': '#ef4444', 'target-arrow-color': '#ef4444', color: '#991b1b' } },
          { selector: 'edge[kind = "push_only"]', style: { 'line-color': '#3b82f6', 'target-arrow-color': '#3b82f6', color: '#1d4ed8' } },
          { selector: 'edge[kind = "pop_push"]', style: { 'line-color': '#a855f7', 'target-arrow-color': '#a855f7', color: '#7e22ce' } },
          { selector: 'edge.highlight', style: { 'line-color': '#facc15', 'target-arrow-color': '#ca8a04', width: 5, 'font-weight': 'bold' } },
        ],
        layout: { name: 'preset' },
      });
      cy.elements().not('.start-anchor, .start-edge').layout({ name: 'circle' }).run();
      const s = cy.$id(pda.start_state);
      if (s.nonempty()) cy.$id('__start__').position({ x: s.position().x - 80, y: s.position().y });
      cy.fit(undefined, 30);
      if (cy.zoom() > 1.3) { cy.zoom(1.3); cy.center(); }
      cy.on('tap', 'edge', (e) => { const i = e.target.data('tIndex'); if (i != null) markRow(i); });
      cy.on('tap', 'node', (e) => showStateInfo(e.target.id()));
      graphBox.tpGraph = {
        cy, counts: () => ({ states: cy.nodes().not('.start-anchor').length, transitions: cy.edges().not('.start-edge').length }),
        highlight: (states, edges) => { cy.elements().removeClass('highlight'); states.forEach(x => cy.$id(x).addClass('highlight')); edges.forEach(x => cy.$id(x).addClass('highlight')); },
        clear: () => cy.elements().removeClass('highlight'),
        highlighted: () => ({ states: cy.nodes('.highlight').map(n => n.id()).sort(), edges: cy.edges('.highlight').map(e => e.id()).sort() }),
      };
    }

    function renderTable() {
      const body = $('transitionTableBody');
      body.replaceChildren(...(pda.transitions || []).map((t, i) => {
        const tr = K.el('tr', { id: `transition-row-${i}`, class: 'transition-row' },
          ...[String(i), t.from, eps(t.read), eps(t.pop), pushText(t.push), t.to].map(v => K.el('td', {}, K.ltr(v))));
        tr.addEventListener('click', () => markRow(i));
        return tr;
      }));
    }

    function markRow(i) {
      doc.querySelectorAll('.transition-row').forEach(r => r.classList.toggle('transition-row--active', r.id === `transition-row-${i}`));
    }

    function showStateInfo(state) {
      const out = (pda.transitions || []).filter(t => t.from === state).map(t => `${transitionLabel(t)} → ${t.to}`);
      const inc = (pda.transitions || []).filter(t => t.to === state).map(t => `${t.from} → (${transitionLabel(t)})`);
      const list = (items, empty) => K.el('ul', {}, ...(items.length ? items : [empty]).map(x => K.el('li', {}, K.ltr(x))));
      $('stateInfo').replaceChildren(
        K.el('p', { text: `מצב ${state}: ${(pda.accept_states || []).includes(state) ? 'מצב מקבל ✅' : 'מצב רגיל'}${state === pda.start_state ? ', מצב התחלה' : ''}.` }),
        K.el('p', { text: 'מעברים יוצאים:' }), list(out, 'אין'), K.el('p', { text: 'מעברים נכנסים:' }), list(inc, 'אין'));
    }

    function renderStack(stack) {
      const view = $('stackView');
      if (!stack) { view.replaceChildren(K.el('span', { class: 'tp-muted', text: 'המחסנית תוצג כאן בזמן הסימולציה.' })); return; }
      const items = [...stack].reverse();
      view.replaceChildren(K.el('span', { class: 'tp-muted', text: items.length ? 'מהראש לתחתית:' : 'המחסנית ריקה.' }),
        ...items.map((s, i) => K.el('span', { class: 'stack-badge' + (i === items.length - 1 ? ' stack-badge-bottom' : ''), text: s })));
    }

    const runnerApi = K.runner($('runner'), {
      id: 'pda', currentLabel: 'מצב ומחסנית', detailLabel: 'מחסנית (הראש משמאל)', enabled: false,
      alphabet: () => (pda ? pda.input_alphabet : []),
      simulate: async (word) => {
        const res = await post('/pda/steps', { pda, word });
        if (!res.ok) return { ok: false, message: res.message };
        return Object.assign({ ok: true }, pdaFrames(pda, res));
      },
      onFrame: (frame) => {
        renderStack(frame ? frame.stack : null);
        if (!graphBox.tpGraph) return;
        if (frame) graphBox.tpGraph.highlight(frame.highlight.states, frame.highlight.edges);
        else graphBox.tpGraph.clear();
      },
    });

    function clearTree() {
      if (treeCy) { treeCy.destroy(); treeCy = null; }
      $('treeGraph').replaceChildren();
      $('treeGraph').hidden = true;
      K.message($('treeResult'), '');
      $('nondetExplain').hidden = true;
    }

    function setMachine(next, { info = '' } = {}) {
      pda = next;
      runnerApi.invalidate();
      clearTree();
      const ready = Boolean(pda);
      $('emptyState').hidden = ready;
      exporter.setEnabled(ready);
      runnerApi.setEnabled(ready);
      $('runTreeBtn').disabled = $('whyNondetBtn').disabled = !ready;
      $('pdaDetails').hidden = !ready;
      $('machineInfo').hidden = !info;
      $('machineInfoText').textContent = info;
      if (!ready) { $('diagramCaption').textContent = ''; if (cy) { cy.destroy(); cy = null; } delete graphBox.tpGraph; return; }
      $('diagramCaption').textContent = `אוטומט מחסנית (NPDA) עם ${pda.states.length} מצבים ו-${pda.transitions.length} מעברים. ` +
        `אלפבית הקלט: {${pda.input_alphabet.join(',')}}, סמל תחתית המחסנית: ${pda.initial_stack_symbol}. ` +
        `מצב התחלה: ${pda.start_state}. מצבים מקבלים: ${(pda.accept_states || []).join(', ') || 'אין'}. תווית חץ: קורא, שולף → דוחף.`;
      drawGraph();
      renderTable();
      $('stateInfo').replaceChildren(K.el('p', { class: 'tp-muted', text: 'לחצו על מצב בדיאגרמה כדי לראות את המעברים שלו.' }));
      renderStack(null);
      fillEditor(pda);
    }

    // ---- computation tree + why nondeterminism ----
    function renderTree(data) {
      if (treeCy) { treeCy.destroy(); treeCy = null; }
      const tree = data.tree || {};
      const elements = [];
      for (const [id, n] of Object.entries(tree)) {
        elements.push({ data: { id, label: `${n.state}\n|${stackText(n.stack)}|`, accepting: Boolean(n.is_accepting),
          dead: Boolean(n.is_dead), state: n.state, position: n.position, stack: n.stack || [] } });
        if (n.parent) elements.push({ data: { id: `${n.parent}-${id}`, source: n.parent, target: id } });
      }
      $('treeGraph').hidden = false;
      treeCy = root.cytoscape({
        container: $('treeGraph'), elements, layout: { name: 'breadthfirst', directed: true, spacingFactor: 1.15 },
        style: [
          { selector: 'node', style: { label: 'data(label)', 'text-valign': 'center', 'text-wrap': 'wrap', 'background-color': '#e5e7eb',
            'border-width': 1, 'border-color': '#9ca3af', 'font-size': 10, shape: 'round-rectangle', width: 'label', height: 'label', padding: 6 } },
          { selector: 'node[?accepting]', style: { 'background-color': '#22c55e', color: '#fff', 'border-color': '#16a34a', 'border-width': 3 } },
          { selector: 'node[?dead]', style: { 'background-color': '#ef4444', color: '#fff', 'border-color': '#dc2626', 'border-width': 3 } },
          { selector: 'edge', style: { width: 2, 'line-color': '#9ca3af', 'target-arrow-color': '#9ca3af', 'target-arrow-shape': 'triangle', 'curve-style': 'bezier' } },
        ],
      });
      $('treeGraph').tpTree = treeCy;
      (data.accepting_path || []).forEach((id, i, path) => {
        treeCy.$id(id).style({ 'border-width': 4, 'border-color': '#2563eb' });
        if (i) treeCy.$id(`${path[i - 1]}-${id}`).style({ 'line-color': '#2563eb', 'target-arrow-color': '#2563eb', width: 4 });
      });
      K.message($('treeResult'), data.accepted ? '✔ קיימת הרצה שמקבלת (המסלול המודגש בכחול).' : '✘ אף הרצה לא מקבלת.',
        data.accepted ? 'accept' : 'reject');
      treeCy.resize(); treeCy.fit(undefined, 20);
    }

    function firstChoiceOnTree(trace, word) {
      if (!treeCy || !trace.length) return;
      let node = treeCy.nodes().roots().first();
      for (let i = 0; node && node.nonempty(); i++) {
        node.style({ 'border-color': '#f97316', 'border-width': i === trace.length - 1 ? 8 : 4 });
        if (i === trace.length - 1) break;
        const next = trace[i + 1];
        const pos = word.length - next.remaining_input.length;
        node = node.outgoers('node').filter(n => n.data('state') === next.state && n.data('position') === pos &&
          JSON.stringify(n.data('stack')) === JSON.stringify(next.stack)).first();
      }
    }

    const currentWord = () => K.normalizeWord(runnerApi.input.value);
    function badWord(word) {
      const bad = K.badSymbol(word, pda.input_alphabet);
      if (bad === null) return false;
      K.message($('treeResult'), `⚠️ התו ${bad} לא שייך לאלפבית ${K.alphabetText(pda.input_alphabet)}.`, 'error');
      return true;
    }

    $('runTreeBtn').addEventListener('click', async () => {
      const word = currentWord();
      if (!pda || badWord(word)) return;
      $('nondetExplain').hidden = true;
      K.message($('treeResult'), '⏳ בונה עץ חישוב…', 'pending');
      const data = await post('/pda/simulate/tree', { pda, word });
      if (data.error) { K.message($('treeResult'), '⚠️ ' + data.error, 'error'); return; }
      renderTree(data);
    });

    $('whyNondetBtn').addEventListener('click', async () => {
      const word = currentWord();
      if (!pda || badWord(word)) return;
      const [single, tree] = await Promise.all([post('/pda/simulate/first-choice', { pda, word }), post('/pda/simulate/tree', { pda, word })]);
      renderTree(tree);
      firstChoiceOnTree(single.trace || [], word);
      const stop = single.stopped_at || {};
      const consumed = word.slice(0, word.length - (stop.remaining_input || '').length);
      const where = `המסלול נעצר במצב ${stop.state} אחרי שקרא "${consumed || 'ε'}" (נותר: "${stop.remaining_input || 'ε'}"), ` +
        `כשבמחסנית (מהראש): ${stackText(stop.stack)}. סיבה: ${STOP_REASONS[single.stop_reason] || single.stop_reason}.`;
      let lines;
      if (!single.accepted && tree.accepted) {
        lines = ['🔴 מסלול דטרמיניסטי יחיד (תמיד המעבר הראשון) נכשל:', where,
          '🟢 בעץ החישוב יש ענף אחר שמגיע לקבלה (מודגש בכחול).',
          'זה בדיוק הכוח של אי־דטרמיניזם: מספיק שענף אחד יקבל. מסלול שבוחר תמיד את האפשרות הראשונה "מנחש לא נכון" ונתקע.'];
      } else if (single.accepted) {
        lines = ['🟢 גם המסלול הדטרמיניסטי (תמיד המעבר הראשון) מקבל את המילה הזו.',
          'במילה הזו הבחירה הראשונה הייתה גם הנכונה, ולכן אי־דטרמיניזם לא נדרש. נסו מילה אחרת מהשפה.'];
      } else {
        lines = ['❌ המילה אינה מתקבלת: אף ענף בעץ החישוב לא מגיע לקבלה.', where,
          'כדי לראות את היתרון של אי־דטרמיניזם צריך לבחור מילה שכן שייכת לשפה.'];
      }
      const box = $('nondetExplain');
      box.replaceChildren(...lines.map(t => K.el('p', { text: t })));
      box.hidden = false;
    });

    // ---- manual editor ----
    const rows = $('pdaRows');
    function addRow(t = { from: '', read: '', pop: '', push: '', to: '' }) {
      const cell = (key, label, value) => {
        const input = K.el('input', { class: 'tp-input', dir: 'ltr', 'aria-label': label, 'data-key': key, placeholder: key === 'read' || key === 'pop' || key === 'push' ? 'ε' : '' });
        input.value = value || '';
        return K.el('td', {}, input);
      };
      const del = K.el('button', { type: 'button', class: 'tp-btn tp-btn--small', text: 'מחק', 'aria-label': 'מחיקת המעבר' });
      const push = Array.isArray(t.push) ? t.push.join('') : (t.push || '');
      const tr = K.el('tr', {}, cell('from', 'ממצב', t.from), cell('read', 'קורא (ריק = ε)', t.read), cell('pop', 'שולף (ריק = ε)', t.pop),
        cell('push', 'דוחף (התו הראשון למעלה, ריק = ε)', push), cell('to', 'למצב', t.to), K.el('td', {}, del));
      del.addEventListener('click', () => tr.remove());
      rows.append(tr);
    }
    function fillEditor(p) {
      $('pdaStates').value = p.states.join(', ');
      $('pdaStart').value = p.start_state;
      $('pdaAccept').value = (p.accept_states || []).join(', ');
      $('pdaInput').value = (p.input_alphabet || []).join(', ');
      $('pdaStack').value = (p.stack_alphabet || []).join(', ');
      $('pdaBottom').value = p.initial_stack_symbol || 'Z';
      rows.replaceChildren();
      (p.transitions || []).forEach(t => addRow(t));
    }
    $('pdaAddRow').addEventListener('click', () => addRow());
    $('pdaApply').addEventListener('click', async () => {
      const transitions = [...rows.querySelectorAll('tr')].map(tr => {
        const v = (k) => tr.querySelector(`[data-key="${k}"]`).value;
        return { from: v('from'), read: v('read'), pop: v('pop'), push: v('push'), to: v('to') };
      }).filter(t => t.from || t.to || t.read || t.pop || t.push);
      const res = await post('/pda/normalize', { pda: { states: $('pdaStates').value, start_state: $('pdaStart').value,
        accept_states: $('pdaAccept').value, input_alphabet: $('pdaInput').value, stack_alphabet: $('pdaStack').value,
        initial_stack_symbol: $('pdaBottom').value, transitions } });
      if (!res.ok) { K.message($('manualError'), '⚠️ ' + (res.message || 'האוטומט לא תקין.'), 'error'); return; }
      K.message($('manualError'), '');
      K.aiCheck($('aiCheck'), null);
      runnerApi.input.value = '';
      setMachine(res.pda);
    });

    // ---- ready examples ----
    const select = $('presetSelect');
    presets.forEach((p, i) => select.append(K.el('option', { value: p.id, text: `${i + 1}. ${p.label}` })));
    $('loadPreset').addEventListener('click', () => {
      const p = presets.find(x => x.id === select.value);
      if (!p) return;
      K.aiCheck($('aiCheck'), null);
      runnerApi.input.value = '';
      setMachine(JSON.parse(JSON.stringify(p.pda)));
      $('presetInfo').textContent = K.presetInfoText(p.label);
    });

    // ---- AI ----
    const aiButton = $('aiButton');
    const aiStatus = $('aiStatus');
    $('aiForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      if (aiButton.disabled) return;
      const description = $('description').value.trim();
      if (!description) { K.message(aiStatus, 'כתבו קודם תיאור של שפה.', 'error'); return; }
      aiButton.disabled = true;
      K.aiCheck($('aiCheck'), null);
      K.message(aiStatus, '⏳ בונה אוטומט מחסנית…', 'pending');
      try {
        const res = await fetch('/pda/generate', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: new URLSearchParams({ description }) });
        const data = await res.json().catch(() => ({}));
        if (data.type !== 'PDA') {
          K.message(aiStatus, '⚠️ ' + (data.message || data.explanation || 'לא נבנה אוטומט מחסנית.'), 'error');
          return;
        }
        runnerApi.input.value = '';
        setMachine(data, { info: [data.explanation, data.logic].filter(Boolean).join(' ') });
        const warnings = data.warnings || [];
        const ok = data.verified === true && !warnings.length;
        K.message(aiStatus, K.aiStatusText('אוטומט מחסנית', ok), ok ? 'ok' : 'error');
        K.aiCheck($('aiCheck'), { verified: ok, warnings });
      } catch (err) {
        K.message(aiStatus, '⚠️ אין תקשורת עם השרת. נסו שוב.', 'error');
      } finally {
        aiButton.disabled = false;
      }
    });

    setMachine(null);
  }

  const api = { transitionLabel, edgeKind, stackText, pdaFrames, init };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.PdaLab = api;
  }
})(this);
