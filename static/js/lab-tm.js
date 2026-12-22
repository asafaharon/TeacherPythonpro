/* lab-tm.js – the Turing machine lab (/tm) on the shared lab kit (lab-kit.js).
 * Three ways to create: AI from a Hebrew description (POST /tm/generate, checked on its own
 * example words), the ready-made machines (GET /tm/languages/{id}), and a manual transition
 * table (from, read, write, move, to) validated by POST /tm/validate.
 * The diagram (states, arrows "read→write, move") is drawn next to the tape, not instead of it.
 * A check runs the machine on the server once (/tm/init + /tm/run, with the step cap) and the
 * student moves through the steps by hand; a new input or machine always means a new run.
 * Pure helpers are exported for Node tests.
 */
(function (root) {
  'use strict';

  const MOVES = { L: 'שמאלה', R: 'ימינה', S: 'במקום' };

  /** TM spec -> graph automaton: one arrow per (from, to) pair, its label lists every "read→write, move". */
  function graphOf(spec) {
    const labels = {};
    for (const t of spec.transitions || []) {
      const key = `${t.from}\u0000${t.to}`;
      (labels[key] = labels[key] || []).push(`${t.read}→${t.write}, ${t.move}`);
    }
    const transitions = {};
    const edgeOf = {};
    for (const [key, list] of Object.entries(labels)) {
      const [from, to] = key.split('\u0000');
      const label = list.join('\n');
      (transitions[from] = transitions[from] || {})[label] = to;
      edgeOf[key] = `${from}_${to}_${label}`;
    }
    return {
      automaton: { type: 'TM', alphabet: spec.input_alphabet || [], states: spec.states || [], start_state: spec.start_state,
        accept_states: spec.accept_states || [], transitions },
      edgeId: (from, to) => edgeOf[`${from}\u0000${to}`],
    };
  }

  /** Tape window -> "_ a [a] b _" (the head in brackets). */
  function tapeText(window) {
    return (window || []).map(c => (c.is_head ? `[${c.symbol}]` : c.symbol)).join(' ');
  }

  /** Runner frames from /tm/init (window) and /tm/run (trace). */
  function tmFrames(spec, init, run, cap, edgeId) {
    const accept = new Set(spec.accept_states || []);
    const start = init.config;
    const frames = [{
      read: '', before: '—', transition: '—', after: start.state, current: `${start.state}, הראש בתא ${start.head}`,
      detail: tapeText(init.window), window: init.window,
      text: `התחלה: המכונה במצב ${start.state}, והראש על התא הראשון של הקלט.`,
      highlight: { states: [start.state], edges: [] },
    }];
    for (const step of run.trace || []) {
      const cfg = step.config;
      const t = step.transition;
      if (!t) {
        // a halting check: the machine is in an accepting/rejecting state, or has no transition
        const last = frames[frames.length - 1];
        if (step.reason === 'stuck_no_transition') {
          const read = (step.window || []).find(c => c.is_head);
          frames.push({
            read: read ? read.symbol : '', before: cfg.state, transition: `δ(${cfg.state}, ${read ? read.symbol : '?'}) = —`,
            after: cfg.state, current: `${cfg.state} (אין מעבר)`, detail: tapeText(step.window), window: step.window,
            text: `אין מעבר מהמצב ${cfg.state} עם התו ${read ? read.symbol : '?'}: המכונה עוצרת ודוחה.`,
            highlight: { states: [cfg.state], edges: [] },
          });
        } else {
          last.text += accept.has(cfg.state) ? ' המכונה במצב מקבל ועוצרת.' : ' המכונה במצב דוחה ועוצרת.';
        }
        continue;
      }
      frames.push({
        read: t.read, before: t.from, transition: `δ(${t.from}, ${t.read}) = (${t.to}, ${t.write}, ${t.move})`,
        after: t.to, current: `${t.to}, הראש בתא ${cfg.head}`, detail: tapeText(step.window), window: step.window,
        text: `צעד ${cfg.step}: במצב ${t.from} קוראים ${t.read}, כותבים ${t.write}, זזים ${MOVES[t.move] || t.move} ועוברים ל-${t.to}.` +
          (accept.has(t.to) ? ' זה מצב מקבל: המכונה עוצרת ומקבלת.' : (spec.reject_states || []).includes(t.to) ? ' זה מצב דוחה: המכונה עוצרת ודוחה.' : ''),
        highlight: { states: [t.to], edges: [edgeId(t.from, t.to)].filter(Boolean) },
      });
    }
    if (!run.halted) {
      return { frames, accepted: false,
        verdict: `⏹ המכונה לא עצרה תוך ${cap} צעדים על הקלט הזה. ייתכן שהיא לא עוצרת לעולם – בדקו את המעברים. (אפשר לעבור על ${frames.length - 1} הצעדים הראשונים.)`,
        tone: 'error' };
    }
    return { frames, accepted: run.accepted === true };
  }

  /** Manual editor rows -> a TM spec (the tape alphabet is everything the machine reads or writes). */
  function specFromForm(form) {
    const list = (text) => String(text || '').split(/[,\s]+/).map(s => s.trim()).filter(Boolean);
    const blank = (String(form.blank || '_').trim() || '_');
    const transitions = (form.rows || []).filter(r => r.from || r.read || r.to)
      .map(r => ({ from: r.from.trim(), read: r.read.trim() || blank, write: r.write.trim() || r.read.trim() || blank,
        move: r.move, to: r.to.trim() }));
    // the states are the ones the student listed (a typo in a transition must be reported, not added);
    // only when the field is empty are they taken from the transitions
    const listed = list(form.states);
    const states = listed.length ? [...new Set(listed)] : [...new Set(transitions.flatMap(t => [t.from, t.to]).filter(Boolean))];
    const input = list(form.input_alphabet);
    const tape = [...new Set([...input, blank, ...transitions.flatMap(t => [t.read, t.write])])];
    return { type: 'TM', states, start_state: form.start.trim(), accept_states: list(form.accept),
      reject_states: list(form.reject), input_alphabet: input, tape_alphabet: tape, blank, transitions };
  }

  function init(doc, presets) {
    const $ = (id) => doc.getElementById(id);
    const K = root.LabKit;
    const Graph = root.AutomatonGraph;
    const canDraw = Boolean(Graph && root.cytoscape);
    const graphBox = $('diagram');
    let spec = null;
    let graph = null;

    K.tabs(doc.querySelector('.lk-creation'));
    const exporter = K.exportBar($('exportBar'), { name: 'turing-machine', getGraph: () => graphBox.tpGraph, getMachine: () => spec });

    const post = (url, body) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      .then(r => r.json().catch(() => ({ ok: false })));
    const cap = () => Math.min(5000, Math.max(1, parseInt($('maxSteps').value || '600', 10) || 600));
    const radius = () => Math.min(40, Math.max(3, parseInt($('radius').value || '12', 10) || 12));

    function renderTape(window) {
      const row = $('tapeRow');
      row.replaceChildren(...(window || []).map(c => {
        const cell = K.el('div', { class: 'lk-tape-cell' + (c.is_head ? ' is-head' : ''), title: `תא ${c.index}` },
          K.el('span', { class: 'lk-tape-index', text: String(c.index) }),
          K.el('span', { class: 'lk-tape-symbol', text: c.symbol }));
        if (c.is_head) cell.setAttribute('aria-label', `הראש על תא ${c.index}: ${c.symbol}`);
        return cell;
      }));
    }

    const runnerApi = K.runner($('runner'), {
      id: 'tm', currentLabel: 'מצב והראש', detailLabel: 'סרט (הראש בסוגריים)', enabled: false,
      alphabet: () => (spec ? spec.input_alphabet : []),
      simulate: async (word) => {
        const init = await post('/tm/init', { spec, input_str: word, window_radius: radius() });
        if (!init.ok) return { ok: false, message: init.message };
        const run = await post('/tm/run', { spec, input_str: word, max_steps: cap(), window_radius: radius() });
        if (!run.ok) return { ok: false, message: run.message };
        return Object.assign({ ok: true }, tmFrames(spec, init, run, cap(), graph.edgeId));
      },
      onFrame: (frame) => {
        if (frame) renderTape(frame.window);
        else $('tapeRow').replaceChildren();
        if (!graphBox.tpGraph) return;
        if (frame) graphBox.tpGraph.highlight(frame.highlight.states, frame.highlight.edges);
        else graphBox.tpGraph.clear();
      },
    });

    function setMachine(next, { info = '' } = {}) {
      spec = next;
      runnerApi.invalidate();
      const ready = Boolean(spec);
      $('emptyState').hidden = ready;
      exporter.setEnabled(ready);
      runnerApi.setEnabled(ready);
      $('machineInfo').hidden = !info;
      $('machineInfoText').textContent = info;
      if (!ready) { $('diagramCaption').textContent = ''; return; }
      graph = graphOf(spec);
      $('diagramCaption').textContent = `מכונת טיורינג עם ${spec.states.length} מצבים ו-${spec.transitions.length} מעברים. ` +
        `אלפבית הקלט: {${spec.input_alphabet.join(',')}}. מצב התחלה: ${spec.start_state}. ` +
        `מצבים מקבלים: ${(spec.accept_states || []).join(', ') || 'אין'}. תווית חץ: קורא→כותב, תזוזה (L שמאלה, R ימינה, S במקום).`;
      // TM labels are long ("a→X, R" per line): more room between columns and rows than a DFA needs
      const positions = Graph.ltrPositions(graph.automaton, { dx: 230, dy: 170 });
      if (canDraw) Graph.render(graphBox, graph.automaton, { positions, showStart: true, padding: 30, maxZoom: 1.2 });
      fillEditor(spec);
    }

    // ---- manual editor: a transition table ----
    const rowsBody = $('tmRows');
    function addRow(r = { from: '', read: '', write: '', move: 'R', to: '' }) {
      const cell = (key, label) => {
        const input = K.el('input', { class: 'tp-input', dir: 'ltr', 'aria-label': label, 'data-key': key });
        input.value = r[key] || '';
        return K.el('td', {}, input);
      };
      const move = K.el('select', { class: 'tp-select', 'aria-label': 'תזוזה', 'data-key': 'move' },
        ...Object.entries(MOVES).map(([v, he]) => K.el('option', { value: v, text: `${v} (${he})` })));
      move.value = r.move || 'R';
      const del = K.el('button', { type: 'button', class: 'tp-btn tp-btn--small', text: 'מחק', 'aria-label': 'מחיקת המעבר' });
      const tr = K.el('tr', {}, cell('from', 'ממצב'), cell('read', 'קורא'), cell('write', 'כותב'), K.el('td', {}, move), cell('to', 'למצב'), K.el('td', {}, del));
      del.addEventListener('click', () => tr.remove());
      rowsBody.append(tr);
    }
    function readForm() {
      const rows = [...rowsBody.querySelectorAll('tr')].map(tr => {
        const v = (k) => tr.querySelector(`[data-key="${k}"]`).value;
        return { from: v('from'), read: v('read'), write: v('write'), move: v('move'), to: v('to') };
      });
      return { states: $('tmStates').value, start: $('tmStart').value, accept: $('tmAccept').value, reject: $('tmReject').value,
        input_alphabet: $('tmInput').value, blank: $('tmBlank').value, rows };
    }
    function fillEditor(s) {
      $('tmStates').value = s.states.join(', ');
      $('tmStart').value = s.start_state;
      $('tmAccept').value = (s.accept_states || []).join(', ');
      $('tmReject').value = (s.reject_states || []).join(', ');
      $('tmInput').value = (s.input_alphabet || []).join(', ');
      $('tmBlank').value = s.blank || '_';
      rowsBody.replaceChildren();
      (s.transitions || []).forEach(t => addRow(t));
    }
    $('tmAddRow').addEventListener('click', () => addRow());
    $('tmApply').addEventListener('click', async () => {
      K.message($('manualError'), '');
      const res = await post('/tm/validate', { spec: specFromForm(readForm()) });
      if (!res.ok) { K.message($('manualError'), '⚠️ ' + (res.message || 'המכונה לא תקינה.'), 'error'); return; }
      K.aiCheck($('aiCheck'), null);
      runnerApi.input.value = '';
      setMachine(res.spec);
      K.message($('manualError'), '');
      $('presetInfo').textContent = '';
    });

    // ---- ready examples ----
    const select = $('presetSelect');
    presets.forEach((p, i) => select.append(K.el('option', { value: p.id, text: `${i + 1}. ${p.title}` })));
    async function loadPreset(id, word) {
      const res = await fetch(`/tm/languages/${encodeURIComponent(id)}`).then(r => r.json()).catch(() => ({ ok: false }));
      if (!res.ok) { $('presetInfo').textContent = '⚠️ ' + (res.message || 'לא ניתן לטעון את הדוגמה.'); return; }
      K.aiCheck($('aiCheck'), null);
      runnerApi.input.value = word === undefined ? '' : word;
      setMachine(res.spec, { info: res.explanation_he || '' });
      const show = (w) => (w === '' ? 'ε' : w);
      $('presetInfo').textContent = `נטענה הדוגמה: ${res.title}. מתקבלות: ${res.examples.accepted.map(show).join(', ')}. ` +
        `נדחות: ${res.examples.rejected.map(show).join(', ')}.`;
    }
    $('loadPreset').addEventListener('click', () => loadPreset(select.value));

    // ---- AI ----
    const aiButton = $('aiButton');
    const aiStatus = $('aiStatus');
    $('aiForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      if (aiButton.disabled) return;
      const description = $('description').value.trim();
      if (description.length < 3) { K.message(aiStatus, 'כתבו תיאור של השפה (לפחות כמה מילים).', 'error'); return; }
      aiButton.disabled = true;
      K.aiCheck($('aiCheck'), null);
      K.message(aiStatus, '⏳ בונה מכונת טיורינג…', 'pending');
      try {
        const res = await post('/tm/generate', { language_description: description });
        if (!res.ok) { K.message(aiStatus, '⚠️ ' + (res.message || 'לא ניתן לייצר מכונה.'), 'error'); return; }
        runnerApi.input.value = '';
        setMachine(res.spec, { info: res.explanation_he || '' });
        const warnings = res.warnings || [];
        const ok = res.verified === true && !warnings.length;
        K.message(aiStatus, K.aiStatusText('מכונת טיורינג', ok, { feminine: true }), ok ? 'ok' : 'error');
        K.aiCheck($('aiCheck'), { verified: ok, warnings });
      } catch (err) {
        K.message(aiStatus, '⚠️ אין תקשורת עם השרת. נסו שוב.', 'error');
      } finally {
        aiButton.disabled = false;
      }
    });

    setMachine(null);
  }

  const api = { graphOf, tapeText, tmFrames, specFromForm, init };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.TmLab = api;
  }
})(this);
