/* lab-kit.js – the parts every automata lab shares (DFA, NFA, PDA, TM), so the four labs
 * look and behave the same:
 *   tabs(root)            the three ways to create a machine (AI / ready examples / manual)
 *   runner(host, opts)    word check (field, "בדיקה", "ε" = test the empty word) + manual
 *                         step-by-step (⏮ איפוס, ◀ קודם, ▶ הבא, ⏭ עד הסוף) + one trace table.
 *                         No timers: the simulation moves only when the student presses a button.
 *   aiCheck(box, result)  the same AI reliability notice in every lab (+ the automatic check)
 *   exportBar(host, opts) one PNG and one JSON button
 *   message(el, text, tone) inline messages instead of alert()
 * A lab gives the runner a simulate(word) function that returns frames:
 *   {read, before, transition, after, detail, current, text, highlight: {states, edges}}
 * frames[0] is the start (nothing read yet); the last frame carries the verdict.
 * The highlight always comes from the frame on screen, so it matches the state shown in text.
 * DOM is built with textContent only. Pure helpers are exported for Node tests.
 */
(function (root) {
  'use strict';

  // one rule for the typed word in every lab: empty field or "ε" = the empty word (word-input.js)
  const W = root.WordInput || (typeof require === 'function' ? require('./word-input.js') : null);
  const normalizeWord = W.normalizeWord;
  const showWord = W.showWord;

  /** The first symbol of `word` that is not in `alphabet`, or null. */
  function badSymbol(word, alphabet) {
    const allowed = new Set(alphabet || []);
    for (const ch of word) if (!allowed.has(ch)) return ch;
    return null;
  }

  function alphabetText(alphabet) {
    return `{${(alphabet || []).join(',')}}`;
  }

  function verdictText(word, accepted, summary) {
    const base = accepted ? `✔ המילה ${showWord(word)} מתקבלת.` : `✘ המילה ${showWord(word)} נדחית.`;
    return summary ? `${base} ${summary}` : base;
  }

  /** The same status line in every lab after an AI generation. */
  function aiStatusText(model, ok, { feminine = false } = {}) {
    if (feminine) return ok ? `✔ נוצרה ${model} ונטענה לעורך.` : `⚠️ נוצרה ${model}, אבל היא דורשת בדיקה.`;
    return ok ? `✔ נוצר ${model} ונטען לעורך.` : `⚠️ נוצר ${model}, אבל הוא דורש בדיקה.`;
  }

  /** The same line in every lab after a ready example is loaded. */
  function presetInfoText(label) {
    return `נטענה הדוגמה: ${label}. אפשר לערוך אותה בלשונית "עריכה ידנית".`;
  }

  /** A word that uses a symbol the (new) alphabet does not have is cleared, never left behind. */
  function keepWordFor(input, alphabet) {
    if (badSymbol(normalizeWord(input.value), alphabet) !== null) input.value = '';
  }

  /** Clamp a frame position after a move: 'reset' | 'prev' | 'next' | 'end'. */
  function move(position, last, action) {
    if (action === 'reset') return 0;
    if (action === 'end') return last;
    if (action === 'prev') return Math.max(0, position - 1);
    if (action === 'next') return Math.min(last, position + 1);
    return position;
  }

  // ---------------- DOM helpers ----------------

  function el(tag, props = {}, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (v === undefined || v === null || v === false) continue;
      if (k === 'class') node.className = v;
      else if (k === 'text') node.textContent = v;
      else node.setAttribute(k, v === true ? '' : v);
    }
    children.forEach(c => c != null && node.append(c));
    return node;
  }

  /** Symbols, states and formulas read left-to-right inside the RTL page. */
  function ltr(text) {
    return el('bdi', { dir: 'ltr', class: 'tp-math', text: text == null ? '' : String(text) });
  }

  function message(node, text, tone) {
    if (!node) return;
    node.textContent = text || '';
    node.dataset.tone = tone || '';
    node.hidden = !text;
  }

  // ---------------- creation tabs ----------------

  function tabs(rootEl) {
    const buttons = [...rootEl.querySelectorAll('[role="tab"]')];
    function select(btn, focus) {
      for (const b of buttons) {
        const on = b === btn;
        b.setAttribute('aria-selected', String(on));
        b.tabIndex = on ? 0 : -1;
        const panel = document.getElementById(b.getAttribute('aria-controls'));
        if (panel) panel.hidden = !on;
      }
      if (focus) btn.focus();
    }
    buttons.forEach((b, i) => {
      b.addEventListener('click', () => select(b, false));
      b.addEventListener('keydown', (e) => {
        // RTL: the right arrow goes to the previous tab
        const step = e.key === 'ArrowLeft' ? 1 : e.key === 'ArrowRight' ? -1 : 0;
        if (!step) return;
        e.preventDefault();
        select(buttons[(i + step + buttons.length) % buttons.length], true);
      });
    });
    const first = buttons.find(b => b.getAttribute('aria-selected') === 'true') || buttons[0];
    if (first) select(first, false);
    return { select: (id) => { const b = buttons.find(x => x.dataset.tab === id); if (b) select(b, false); } };
  }

  // ---------------- runner: word check + manual stepping + trace ----------------

  const DEFAULT_COLUMNS = ['צעד', 'נקרא', 'לפני', 'מעבר', 'אחרי'];

  function runner(host, opts) {
    const id = opts.id || 'lab';
    const input = el('input', { id: `${id}-word`, class: 'tp-input lk-word', dir: 'ltr', autocomplete: 'off',
      spellcheck: 'false', 'aria-describedby': `${id}-word-hint` });
    input.value = opts.initialWord || '';
    const checkBtn = el('button', { type: 'button', class: 'tp-btn tp-btn--primary lk-check', text: 'בדיקה' });
    const epsBtn = el('button', { type: 'button', class: 'tp-btn lk-epsilon', text: 'ε',
      'aria-label': 'בדיקת המילה הריקה ε', title: 'בדיקת המילה הריקה ε' });
    const verdict = el('p', { class: 'lk-verdict', 'aria-live': 'polite', role: 'status' });
    const resetBtn = el('button', { type: 'button', class: 'tp-btn lk-reset', text: '⏮ איפוס' });
    const prevBtn = el('button', { type: 'button', class: 'tp-btn lk-prev', text: '◀ קודם' });
    const nextBtn = el('button', { type: 'button', class: 'tp-btn tp-btn--primary lk-next', text: '▶ הבא' });
    const endBtn = el('button', { type: 'button', class: 'tp-btn lk-end', text: '⏭ עד הסוף' });
    const current = el('p', { class: 'lk-current' });
    const status = el('p', { class: 'lk-status', 'aria-live': 'polite' });
    const disabledNote = el('p', { class: 'lk-disabled-note tp-muted', text: opts.disabledNote || 'קודם צרו או טענו מכונה.' });
    const columns = [...DEFAULT_COLUMNS, ...(opts.detailLabel ? [opts.detailLabel] : [])];
    const tbody = el('tbody');
    const table = el('table', { class: 'tp-dfa-table lk-trace' },
      el('caption', { class: 'tp-sr-caption', dir: 'rtl', text: 'טרייס: שורה לכל צעד. השורה המסומנת ◀ היא הצעד שמוצג עכשיו.' }),
      el('thead', {}, el('tr', {}, ...columns.map(c => el('th', { scope: 'col', dir: 'rtl', text: c })))),
      tbody);

    host.replaceChildren(
      el('div', { class: 'lk-section' },
        el('h3', { class: 'lk-h3', text: 'בדיקת מילה' }),
        el('label', { for: `${id}-word`, class: 'lk-label', text: opts.wordLabel || 'מילה לבדיקה' }),
        el('div', { class: 'tp-dfa-row lk-row' }, input, checkBtn, epsBtn),
        el('p', { id: `${id}-word-hint`, class: 'tp-muted lk-hint', text: 'שדה ריק או ε = המילה הריקה. הכפתור ε בודק אותה מיד.' }),
        verdict),
      el('div', { class: 'lk-section' },
        el('h3', { class: 'lk-h3', text: 'סימולציה צעד אחר צעד' }),
        el('div', { class: 'tp-dfa-row lk-row', role: 'group', 'aria-label': 'שליטה בסימולציה' }, resetBtn, prevBtn, nextBtn, endBtn),
        current, status,
        el('div', { class: 'tp-dfa-scroll lk-trace-box', tabindex: '0', 'aria-label': 'טרייס' }, table)),
      disabledNote);

    const buttons = [checkBtn, epsBtn, resetBtn, prevBtn, nextBtn, endBtn];
    let run = null;      // {word, frames, accepted, summary}
    let position = 0;
    let enabled = true;
    let busy = false;

    function clearView() {
      message(verdict, '');
      current.textContent = '';
      status.textContent = '';
      tbody.replaceChildren();
    }

    function invalidate() {
      run = null;
      position = 0;
      clearView();
      if (opts.onFrame) opts.onFrame(null);
      syncButtons();
    }

    function syncButtons() {
      for (const b of buttons) b.disabled = !enabled || busy;
      input.disabled = !enabled;
      if (run && enabled && !busy) {
        resetBtn.disabled = prevBtn.disabled = position === 0;
        nextBtn.disabled = endBtn.disabled = position === run.frames.length - 1;
      }
      disabledNote.hidden = enabled;
    }

    function render() {
      const frames = run.frames;
      const frame = frames[position];
      const rows = frames.slice(0, position + 1).map((f, i) => {
        const tr = el('tr', { 'data-step': String(i) },
          el('td', { text: i === position ? `${i} ◀` : String(i) }),
          el('td', {}, ltr(i === 0 ? '—' : (f.read === '' ? 'ε' : f.read))),
          el('td', {}, ltr(f.before)), el('td', {}, ltr(f.transition)), el('td', {}, ltr(f.after)),
          ...(opts.detailLabel ? [el('td', {}, ltr(f.detail))] : []));
        if (i === position) { tr.setAttribute('aria-current', 'step'); tr.className = 'is-current'; }
        return tr;
      });
      tbody.replaceChildren(...rows);
      // long runs (a TM) scroll inside the trace box, which keeps the current row in view
      const box = table.parentElement;
      const cur = rows[rows.length - 1];
      if (box && cur && box.scrollHeight > box.clientHeight) box.scrollTop = Math.max(0, cur.offsetTop - box.clientHeight / 2);
      current.replaceChildren(document.createTextNode(`צעד ${position} מתוך ${frames.length - 1}. ${opts.currentLabel || 'מצב נוכחי'}: `), ltr(frame.current));
      status.textContent = frame.text || '';
      if (root.FormulaDir) root.FormulaDir.wrapFormulas(status);
      if (position === frames.length - 1) {
        // a lab may give its own verdict (a TM that did not halt is neither accepted nor rejected)
        if (run.verdict) message(verdict, run.verdict, run.tone || 'error');
        else message(verdict, verdictText(run.word, run.accepted, run.summary), run.accepted ? 'accept' : 'reject');
      } else {
        message(verdict, '');
      }
      if (opts.onFrame) opts.onFrame(frame);
      syncButtons();
    }

    async function ensureRun() {
      const word = normalizeWord(input.value);
      if (run && run.word === word) return true;
      const alphabet = opts.alphabet ? opts.alphabet() : null;
      const bad = alphabet ? badSymbol(word, alphabet) : null;
      if (bad !== null) {
        invalidate();
        message(verdict, `⚠️ התו ${bad} לא שייך לאלפבית ${alphabetText(alphabet)}. אפשר להשתמש רק בתווים האלה (או במילה הריקה).`, 'error');
        return false;
      }
      busy = true;
      syncButtons();
      let res;
      try {
        res = await opts.simulate(word);
      } catch (e) {
        res = { ok: false, message: 'אין תקשורת עם השרת. נסו שוב.' };
      }
      busy = false;
      if (!res || !res.ok || !Array.isArray(res.frames) || !res.frames.length) {
        invalidate();
        message(verdict, '⚠️ ' + ((res && res.message) || 'הסימולציה נכשלה.'), 'error');
        return false;
      }
      run = { word, frames: res.frames, accepted: Boolean(res.accepted), summary: res.summary || '',
        verdict: res.verdict || '', tone: res.tone || '' };
      position = 0;
      return true;
    }

    async function act(action) {
      if (!enabled || busy) return;
      const fresh = !(run && run.word === normalizeWord(input.value));
      if (!(await ensureRun())) return;
      position = fresh && action === 'next' ? 0 : move(position, run.frames.length - 1, action);
      render();
    }

    checkBtn.addEventListener('click', () => act('end'));
    epsBtn.addEventListener('click', () => { input.value = ''; invalidate(); act('end'); });
    resetBtn.addEventListener('click', () => act('reset'));
    prevBtn.addEventListener('click', () => act('prev'));
    nextBtn.addEventListener('click', () => act('next'));
    endBtn.addEventListener('click', () => act('end'));
    input.addEventListener('input', invalidate);
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); act('end'); } });

    function setEnabled(on) {
      enabled = Boolean(on);
      if (!enabled) invalidate();
      syncButtons();
    }

    setEnabled(opts.enabled !== false);
    return {
      input, invalidate, setEnabled,
      check: (word) => { if (word !== undefined) input.value = word; invalidate(); return act('end'); },
      state: () => ({ run, position }),
    };
  }

  // ---------------- AI reliability ----------------

  /** Same notice in every lab. result: {verified, warnings}; null hides the box. */
  function aiCheck(box, result) {
    if (!box) return;
    if (!result) { box.hidden = true; box.replaceChildren(); return; }
    const warnings = result.warnings || [];
    const ok = result.verified === true && !warnings.length;
    box.dataset.tone = ok ? 'ok' : 'warn';
    box.replaceChildren(
      el('p', { class: 'lk-ai-title', text: ok
        ? '✔ נוצר ב-AI ועבר את הבדיקה האוטומטית על מילות הדוגמה. זו לא הוכחה: ה-AI עלול לטעות, בדקו גם מילים משלכם.'
        : '⚠️ נוצר ב-AI, אבל הוא דורש בדיקה: הבדיקה האוטומטית לא אישרה אותו. ה-AI עלול לטעות.' }),
      ...(warnings.length ? [el('ul', { class: 'lk-ai-list' }, ...warnings.map(w => el('li', { text: w })))] : []));
    box.hidden = false;
  }

  // ---------------- export ----------------

  function download(name, blob) {
    const a = el('a', { href: URL.createObjectURL(blob), download: name });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  /** getMachine() -> plain object (or null), getGraph() -> the AutomatonGraph controller / cy (or null). */
  function exportBar(host, { name, getMachine, getGraph }) {
    const png = el('button', { type: 'button', class: 'tp-btn tp-btn--small lk-export-png', text: '📷 ייצוא תמונה (PNG)' });
    const json = el('button', { type: 'button', class: 'tp-btn tp-btn--small lk-export-json', text: '⬇ ייצוא JSON' });
    host.replaceChildren(el('div', { class: 'tp-dfa-row lk-export', role: 'group', 'aria-label': 'ייצוא' }, png, json));
    png.addEventListener('click', () => {
      const g = getGraph();
      const cy = g && (g.cy || g);
      if (!cy || typeof cy.png !== 'function') return;
      fetch(cy.png({ full: true, bg: '#ffffff', scale: 2 })).then(r => r.blob()).then(b => download(`${name}.png`, b));
    });
    json.addEventListener('click', () => {
      const m = getMachine();
      if (m) download(`${name}.json`, new Blob([JSON.stringify(m, null, 2)], { type: 'application/json' }));
    });
    function setEnabled(on) { png.disabled = json.disabled = !on; }
    setEnabled(false);
    return { setEnabled };
  }

  const api = { normalizeWord, showWord, badSymbol, alphabetText, verdictText, aiStatusText, presetInfoText, keepWordFor, move,
    el, ltr, message, tabs, runner, aiCheck, exportBar };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.LabKit = api;
  }
})(this);
