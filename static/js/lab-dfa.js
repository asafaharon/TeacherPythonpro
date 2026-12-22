/* lab-dfa.js – the DFA lab (/automaton) on the shared lab kit (lab-kit.js).
 * Three ways to create: AI from a Hebrew description (POST /generate_automaton), ready-made
 * DFAs (services/dfa_presets.py), and manual editing in the shared DFA table editor
 * (dfa-editor.js). The run is computed here: one state per step, a missing transition is the
 * implicit trap (the run stops and the word is rejected). Pure helpers are exported for Node tests.
 */
(function (root) {
  'use strict';

  /** Runner frames of a DFA on `word` (the word only uses the alphabet; the kit checks that). */
  function dfaFrames(dfa, word) {
    const accept = new Set(dfa.accept_states || []);
    let state = dfa.start_state;
    const frames = [{
      read: '', before: '—', transition: '—', after: state, current: state,
      text: `התחלה במצב ${state}. ${accept.has(state) ? 'הוא מקבל' : 'הוא לא מקבל'}.`,
      highlight: { states: [state], edges: [] },
    }];
    for (let i = 0; i < word.length; i++) {
      const sym = word[i];
      const next = ((dfa.transitions || {})[state] || {})[sym];
      if (!next) {
        frames.push({
          read: sym, before: state, transition: `δ(${state}, ${sym}) = —`, after: '— (בור)', current: 'אין (בור)',
          text: `אין מעבר מ-${state} עם ${sym}: הריצה נכנסת לבור (מצב לא מקבל שאי אפשר לצאת ממנו). המילה נדחית.`,
          highlight: { states: [], edges: [] }, stuck: true,
        });
        return { frames, accepted: false, stuck: true };
      }
      frames.push({
        read: sym, before: state, transition: `δ(${state}, ${sym}) = ${next}`, after: next, current: next,
        text: `קראנו ${i + 1} מתוך ${word.length} ("${word.slice(0, i + 1)}"): מ-${state} עם ${sym} עוברים ל-${next}.`,
        highlight: { states: [next], edges: [`${state}_${next}_${sym}`] },
      });
      state = next;
    }
    return { frames, accepted: accept.has(state), stuck: false };
  }

  /** The server's checks of an AI-generated DFA (SPEC example words) -> Hebrew warnings for the kit's AI box. */
  function aiWarnings(data) {
    const out = (Array.isArray(data.warnings) ? data.warnings : []).map(w => {
      const word = w.word === '' ? 'ε (המילה הריקה)' : `"${w.word}"`;
      if (w.type === 'false_reject') return `המילה ${word} הייתה אמורה להתקבל, אבל האוטומט דוחה אותה.`;
      if (w.type === 'false_accept') return `המילה ${word} הייתה אמורה להידחות, אבל האוטומט מקבל אותה.`;
      return w.msg || w.type;
    });
    if (data.note) out.push(data.note);
    return out;
  }

  function init(doc, presets) {
    const $ = (id) => doc.getElementById(id);
    const K = root.LabKit;
    const Graph = root.AutomatonGraph;
    const canDraw = Boolean(Graph && root.cytoscape);
    const graphBox = $('diagram');
    let dfa = null;           // the machine on screen: {type, alphabet, states, start_state, accept_states, transitions}
    let alphabet = ['0', '1'];

    K.tabs(doc.querySelector('.lk-creation'));
    const exporter = K.exportBar($('exportBar'), { name: 'dfa', getGraph: () => graphBox.tpGraph, getMachine: () => dfa });
    const runnerApi = K.runner($('runner'), {
      id: 'dfa', alphabet: () => (dfa ? dfa.alphabet : []), currentLabel: 'מצב נוכחי', enabled: false,
      simulate: async (word) => {
        const r = dfaFrames(dfa, word);
        return { ok: true, frames: r.frames, accepted: r.accepted, summary: r.stuck ? 'הריצה נכנסה לבור.' : '' };
      },
      onFrame: (frame) => {
        if (!graphBox.tpGraph) return;
        if (frame) graphBox.tpGraph.highlight(frame.highlight.states, frame.highlight.edges);
        else graphBox.tpGraph.clear();
      },
    });

    function setMachine(next, { info = '' } = {}) {
      dfa = next;
      runnerApi.invalidate();
      const ready = Boolean(dfa && dfa.states && dfa.states.length && dfa.start_state);
      $('emptyState').hidden = ready;
      exporter.setEnabled(ready);
      runnerApi.setEnabled(ready);
      $('machineInfo').hidden = !info;
      $('machineInfoText').textContent = info;
      if (!ready) { $('diagramCaption').textContent = ''; return; }
      const counts = Graph.countElements(dfa);
      $('diagramCaption').textContent = `DFA עם ${counts.states} מצבים ו-${counts.transitions} מעברים מעל {${dfa.alphabet.join(',')}}. ` +
        `מצב התחלה: ${dfa.start_state}. מצבים מקבלים: ${(dfa.accept_states || []).join(', ') || 'אין'}. מעבר שחסר = בור.`;
      if (canDraw) Graph.render(graphBox, dfa, { layout: 'ltr', showStart: true, padding: 30, merge: true, fitHeight: true });
    }

    // ---- manual: alphabet + the shared DFA table editor ----
    function mountEditor(initial) {
      root.DfaEditor.mount($('dfaEditor'), {
        alphabet, kind: 'DFA', initial, showCheck: false, preview: false, initialStates: 'q0, q1',
        onCheck: async () => ({}),
        onChange: (a) => setMachine(Object.assign({ type: 'DFA', alphabet: [...alphabet] }, a)),
      });
    }
    function editorFrom(machine) {
      alphabet = [...machine.alphabet];
      $('alphabetInput').value = alphabet.join(', ');
      mountEditor({ states: machine.states, start_state: machine.start_state, accept_states: machine.accept_states,
        transitions: machine.transitions });
    }
    $('applyAlphabet').addEventListener('click', () => {
      const next = (root.NfaLab ? root.NfaLab.parseAlphabet : (t) => String(t).split(/[,\s]+/).filter(Boolean))($('alphabetInput').value);
      const bad = next.find(s => s.length !== 1 || /[εϵ]/.test(s));
      if (!next.length || bad) {
        K.message($('manualError'), 'האלפבית צריך לכלול תווים בודדים (ε לא יכול להיות תו באלפבית).', 'error');
        return;
      }
      K.message($('manualError'), '');
      alphabet = [...new Set(next)];
      K.keepWordFor(runnerApi.input, alphabet);
      mountEditor(dfa && dfa.states.length ? dfa : null);
    });

    // ---- ready examples ----
    const select = $('presetSelect');
    presets.forEach((p, i) => select.append(K.el('option', { value: p.id, text: `${i + 1}. ${p.label}` })));
    function loadPreset(p, word = '') {
      K.aiCheck($('aiCheck'), null);
      runnerApi.input.value = word;
      editorFrom(p.automaton);  // the editor reports the machine -> setMachine
      $('presetInfo').textContent = K.presetInfoText(p.label);
    }
    $('loadPreset').addEventListener('click', () => {
      const p = presets.find(x => x.id === select.value);
      if (p) loadPreset(p);
    });

    // ---- AI ----
    const aiButton = $('aiButton');
    const aiStatus = $('aiStatus');
    $('aiForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      if (aiButton.disabled) return;  // one generation at a time
      const description = $('description').value.trim();
      if (!description) { K.message(aiStatus, 'כתבו קודם תיאור של שפה.', 'error'); return; }
      aiButton.disabled = true;
      K.aiCheck($('aiCheck'), null);
      K.message(aiStatus, '⏳ בונה את האוטומט…', 'pending');
      try {
        const res = await fetch('/generate_automaton', {
          method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: new URLSearchParams({ description }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          K.message(aiStatus, '⚠️ ' + (data.detail || data.message || 'יצירת האוטומט נכשלה. נסו שוב.'), 'error');
          return;
        }
        if (data.status === 'non_regular_language') {
          K.message(aiStatus, 'ℹ️ ' + (data.user_message || 'השפה אינה רגולרית, ולכן אין לה DFA.'), 'info');
          return;
        }
        runnerApi.input.value = '';
        const machine = { type: 'DFA', alphabet: data.alphabet, states: data.states, start_state: data.start_state,
          accept_states: data.accept_states, transitions: data.transitions };
        editorFrom(machine);
        const info = [data.explanation, data.logic].filter(Boolean).join(' ');
        setMachine(machine, { info });
        const warnings = aiWarnings(data);
        K.message(aiStatus, K.aiStatusText('DFA', !warnings.length), warnings.length ? 'error' : 'ok');
        K.aiCheck($('aiCheck'), { verified: !warnings.length && data.status === 'high_confidence', warnings });
      } catch (err) {
        K.message(aiStatus, '⚠️ אירעה שגיאה בעת יצירת האוטומט. נסו שוב בעוד רגע.', 'error');
      } finally {
        aiButton.disabled = false;
      }
    });

    // like the NFA lab: open with ?preset=<id> or the first ready example, and a word from its alphabet
    const wanted = new URLSearchParams(root.location ? root.location.search : '').get('preset');
    const first = presets.find(p => p.id === wanted) || presets[0];
    if (first) {
      select.value = first.id;
      loadPreset(first, first.sample || '');
    } else {
      mountEditor(null);
      setMachine(null);
    }
  }

  const api = { dfaFrames, aiWarnings, init };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.DfaLab = api;
  }
})(this);
