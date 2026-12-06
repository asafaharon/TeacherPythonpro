/* module.js – טעינת מודול, טאבים, עורך קוד וניווט */
(function () {
  'use strict';

  const root = window;
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  let moduleData = null;
  let currentTab = 'theory';
  let editor = null;
  let totalModules = null;

  // Learning track: "python" (/module/N) or "automata" (/automata/module/N)
  const TRACK = document.body.dataset.track === 'automata' ? 'automata' : 'python';
  const CONTENT_BASE = TRACK === 'automata' ? '/static/content/automata' : '/static/content';

  function moduleUrl(id) {
    return TRACK === 'automata' ? `/automata/module/${id}` : `/module/${id}`;
  }

  // key used for this module in TPProgress (localStorage)
  function progressKey() {
    const id = getModuleIdFromURL();
    return TRACK === 'automata' ? `automata-${id}` : String(id);
  }

  function getModuleIdFromURL() {
    const m = location.pathname.match(/\/module\/(\d+)/);
    if (m) return parseInt(m[1], 10);
    const sp = new URLSearchParams(location.search);
    return parseInt(sp.get('id') || '1', 10);
  }

  async function getTotalModules() {
    try {
      const res = await fetch(`${CONTENT_BASE}/index.json?ts=${Date.now()}`);
      if (!res.ok) throw new Error("לא הצלחתי לטעון את index.json");
      const data = await res.json();
      const arr = Array.isArray(data) ? data : data.modules;
      if (!Array.isArray(arr)) return null;
      return arr.length;
    } catch (e) {
      console.warn("[module] לא הצלחתי להביא מספר מודולים:", e.message);
      return null;
    }
  }

  async function loadModule() {
    const id = getModuleIdFromURL();
    totalModules = await getTotalModules();

    const url = `${CONTENT_BASE}/module-${id}/module.json?ts=${Date.now()}`;
    console.debug('[module] fetching', url);

    try {
      const res = await fetch(url, { cache: 'no-store' });
      if (!res.ok) throw new Error(`HTTP ${res.status} (${res.statusText})`);
      const text = await res.text();
      if (!text) throw new Error('קובץ module.json ריק');
      moduleData = JSON.parse(text);

      $('#module-title').textContent = moduleData.title || `מודול ${id}`;
      const crumb = $('#crumb-current');
      if (crumb) crumb.textContent = moduleData.title || `מודול ${id}`;
      $('#module-id').textContent = `#${moduleData.id || id}`;
      renderNavButtons(id);
      TPProgress.markVisited(progressKey());
      // the AI helper summarises the Python modules only; the lab tab exists only for automata units
      const aiTab = $('.tp-tab[data-tab="ai"]');
      if (aiTab) aiTab.hidden = TRACK !== 'python';
      const labTab = $('.tp-tab[data-tab="lab"]');
      if (labTab) labTab.hidden = TRACK !== 'automata';
      const examplesTab = $('.tp-tab[data-tab="examples"]');
      if (examplesTab && TRACK === 'automata') examplesTab.textContent = '💡 דוגמאות';
      const lastTab = TPProgress.getLastTab(progressKey());
      const hiddenTab = (TRACK === 'python' && lastTab === 'lab') || (TRACK !== 'python' && lastTab === 'ai');
      activateTab(hiddenTab ? 'theory' : lastTab);


      console.info(`[module] ✅ מודול ${id} נטען בהצלחה`);
    } catch (e) {
      console.error('[module] load error', e);
      $('#tab-content').innerHTML = `<div class="tp-error" role="alert">❌ ${escapeHtml(e.message)}</div>`;
      $('#module-title').textContent = 'המודול לא נטען';
    } finally {
      $('#tab-content').removeAttribute('aria-busy');
    }
  }

  // ---- module progress bar (progress.js moduleProgress; four steps of equal weight) ----
  const STEP_LABELS = { theory: 'הסבר', examples: 'דוגמאות', exercises: 'תרגילים', quiz: 'שאלון' };

  function checkableExerciseIds() {
    if (TRACK !== 'automata' || !moduleData) return [];
    return (moduleData.exercises || []).filter(ex => ex && ex.automaton_check).map(ex => ex.id);
  }

  function renderProgress() {
    const box = $('#module-progress');
    if (!box || !moduleData) return;
    const { steps, percent } = TPProgress.moduleProgress(progressKey(), { exerciseIds: checkableExerciseIds() });
    const bar = box.querySelector('[role="progressbar"]');
    bar.setAttribute('aria-valuenow', String(percent));
    bar.setAttribute('aria-valuetext', `${percent}%`);
    box.querySelector('.tp-progress__fill').style.width = `${percent}%`;
    box.querySelector('.tp-progress__value').textContent = `${percent}%`;
    box.querySelector('.tp-progress__steps').replaceChildren(...steps.map(st => {
      const li = document.createElement('li');
      const state = st.value >= 1 ? 'done' : st.value > 0 ? 'partial' : 'todo';
      li.className = `tp-progress__step is-${state}`;
      li.dataset.step = st.id;
      const count = st.total ? ` ${st.done}/${st.total}` : '';
      li.textContent = `${state === 'done' ? '✓' : state === 'partial' ? '◐' : '○'} ${STEP_LABELS[st.id]}${count}`;
      return li;
    }));
    box.hidden = false;
  }

  function bindTabs() {
    const tabsNav = $('.tp-tabs');
    if (!tabsNav) return;

    tabsNav.addEventListener('click', (ev) => {
      const btn = ev.target.closest('.tp-tab');
      if (!btn) return;

      activateTab(btn.dataset.tab || 'theory');
    });
  }

  function activateTab(tab) {
    currentTab = tab;
    TPProgress.setLastTab(progressKey(), tab);
    TPProgress.markTabSeen(progressKey(), tab);
    renderProgress();
    $$('.tp-tab').forEach(b => {
      const active = b.dataset.tab === tab;
      b.classList.toggle('is-active', active);
      b.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    renderTab(tab);
    showFormulasLtr($('#tab-content'));
  }

  // Python track: syntax colors for the course's code blocks (code-highlight.js)
  function highlightCode(node) {
    if (TRACK === 'python' && root.CodeHighlight) root.CodeHighlight.highlightAll(node);
  }

  // automata track: formulas such as {p, q} or δ(q, a) read left-to-right inside Hebrew (formula-dir.js)
  function showFormulasLtr(node) {
    if (TRACK === 'automata' && root.FormulaDir) root.FormulaDir.wrapFormulas(node);
  }

  // ---- automata track: exercise cards (automata-exercise.js) and the "try in the lab" tab ----
  function renderAutomataExercises(container) {
    const exercises = moduleData.exercises || [];
    if (!exercises.length) { container.textContent = 'אין תרגילים'; return; }
    container.replaceChildren(...exercises.map((ex, idx) =>
      AutomataExercise.render(document.createElement('article'), ex, { moduleId: getModuleIdFromURL(), number: idx + 1, headingLevel: 2 })));
  }

  // examples: "### heading" strings, HTML strings, or {id, html, automaton} shown with a graph
  function renderAutomataExamples(container) {
    const nodes = [];
    for (const ex of moduleData.examples || []) {
      const heading = typeof ex === 'string' && ex.match(/^#{1,6}\s+(.*)$/);
      if (heading) {
        const h = document.createElement('h2');
        h.className = 'tp-md-h3';
        h.textContent = heading[1];
        nodes.push(h);
        continue;
      }
      const box = document.createElement('div');
      box.className = 'tp-example';
      box.innerHTML = typeof ex === 'string' ? ex : ex.html;  // course content
      if (ex && ex.automaton && window.AutomatonView) {
        const host = document.createElement('div');
        host.className = 'tp-example-graph';
        host.id = `graph-${ex.id}`;
        box.append(host);
        nodes.push(box);
        container.replaceChildren(...nodes);  // the graph needs a visible, sized container
        const title = nodes.filter(n => n.tagName === 'H2').pop();
        AutomatonView.mount(host, ex.automaton, { label: title ? title.textContent : '' });
        continue;
      }
      nodes.push(box);
    }
    container.replaceChildren(...(nodes.length ? nodes : [document.createTextNode('אין דוגמאות')]));
  }

  function renderLabTab(container) {
    const items = Array.isArray(moduleData.lab) ? moduleData.lab : [];
    const intro = document.createElement('p');
    intro.textContent = 'כאן אפשר לנסות את הנושא במעבדה. קישור למעבדת ה-NFA טוען אוטומט מוכן מהיחידה; קישור למעבדה אחרת ממלא תיאור שפה, ולוחצים על "צור" כדי לבנות את האוטומט.';
    const list = document.createElement('ul');
    list.className = 'tp-lab-links';
    for (const item of items) {
      const a = document.createElement('a');
      a.className = 'tp-btn tp-btn--primary tp-lab-link';
      // the NFA lab opens a ready-made automaton (?preset=); the AI labs get a description to fill in
      a.href = item.preset
        ? `${item.path}?preset=${encodeURIComponent(item.preset)}`
        : `${item.path}?description=${encodeURIComponent(item.description)}`;
      a.textContent = item.label;
      const desc = document.createElement('p');
      desc.className = 'tp-muted';
      desc.textContent = item.preset ? `ייטען: ${item.description}` : `התיאור שיוזן: "${item.description}"`;
      const li = document.createElement('li');
      li.append(a, desc);
      list.append(li);
    }
    container.replaceChildren(intro, items.length ? list : document.createTextNode('אין קישורים למעבדה ביחידה הזו.'));
  }

  // "### כותרת" entries in examples are section headings, the rest is course HTML
  function renderExample(ex) {
    const heading = typeof ex === 'string' && ex.match(/^#{1,6}\s+(.*)$/);
    if (heading) return `<h2 class="tp-md-h3">${escapeHtml(heading[1])}</h2>`;
    return `<div class="tp-example">${ex}</div>`;
  }
function renderTab(tab) {
  if (!moduleData) return;
  const container = $('#tab-content');
  if (!container) return;

  if (tab !== 'exercises') removePlayground();

  switch (tab) {
    case 'theory':
      container.innerHTML = moduleData.theoryHTML || "<p>אין תוכן תיאורטי</p>";
      highlightCode(container);
      break;

    case 'examples':
      if (TRACK === 'automata') {
        renderAutomataExamples(container);
        break;
      }
      container.innerHTML = (moduleData.examples || [])
        .map(renderExample)
        .join('') || "<p>אין דוגמאות</p>";
      highlightCode(container);
      break;

case 'exercises':
  if (TRACK === 'automata') {
    renderAutomataExercises(container);
    break;
  }
  container.innerHTML = (moduleData.exercises || [])
    .map((ex, idx) => `
      <div class="tp-exercise">
        <p>${typeof ex === 'string' ? ex : ex.question}</p>
        <button class="tp-btn tp-btn--small show-solution" data-ex="${idx}">הצג פתרון</button>
        <pre class="tp-solution" id="solution-${idx}" style="display:none;"></pre>
      </div>
    `).join('') || "<p>אין תרגילים</p>";

  renderPlayground();

  // חיבור הכפתורים
  $$('.show-solution').forEach(btn => {
    btn.addEventListener('click', () => {
      const idx = parseInt(btn.dataset.ex, 10);
      const ex = moduleData.exercises[idx];
      const solDiv = $(`#solution-${idx}`);
      if (!solDiv) return;
      solDiv.style.display = "block";
      solDiv.textContent = typeof ex === 'string' ? "אין פתרון זמין" : ex.solution || "אין פתרון זמין";
      delete solDiv.dataset.hl;
      if (typeof ex !== 'string' && ex.solution) highlightCode(solDiv.parentNode);
    });
  });
  break;


case 'quiz':
  container.innerHTML = `<div id="quiz-container"></div>`;

  if (moduleData.quizzes && moduleData.quizzes.length) {
    // הוספת תפריט לבחירת שאלון
    const selectorHtml = moduleData.quizzes.map((q, i) =>
      `<button class="tp-btn tp-btn--small quiz-selector" data-quiz-index="${i}">
         ${q.title || "שאלון " + (i+1)}
       </button>`
    ).join(" ");

    container.innerHTML = `<div class="tp-quiz-select">${selectorHtml}</div><div id="quiz-container"></div>`;

    // ברירת מחדל: טוען את הראשון
    renderQuiz(moduleData.quizzes[0], 0);

    // חיבור האירועים לכפתורים
    $$('.quiz-selector').forEach(btn => {
      btn.addEventListener('click', () => {
        const idx = parseInt(btn.dataset.quizIndex, 10);
        renderQuiz(moduleData.quizzes[idx], idx);
      });
    });

  } else {
    container.innerHTML = "<p>אין שאלון</p>";
  }
  break;
case 'ai':
  renderAITab(container);
  break;
case 'lab':
  renderLabTab(container);
  break;


    default:
      container.innerHTML = "<p>לא נמצא תוכן</p>";
  }
}

  // Python runs in the browser (Pyodide in a Web Worker, see py-runner.js).
  let pyRunner = null;

  function removePlayground() {
    if (pyRunner && pyRunner.running) pyRunner.stop();
    if (editor) { editor.destroy(); editor = null; }
    const container = $('#playground-container');
    if (container) container.innerHTML = '';
  }

  function renderPlayground() {
    const container = $('#playground-container');
    if (!container) return;

    container.innerHTML = `
      <section id="playground" class="tp-playground tp-card" aria-label="עורך קוד והרצה">
        <div class="tp-playground__toolbar">
          <div class="tp-toolbar__left"><strong>עורך קוד</strong> <span id="run-status" class="tp-run-status" aria-live="polite"></span></div>
          <div class="tp-toolbar__right">
            <button id="run-code" class="tp-btn tp-btn--primary" type="button">▶ הרץ קוד</button>
            <button id="stop-code" class="tp-btn" type="button" disabled>⏹ עצור</button>
            <button id="clear-output" class="tp-btn tp-btn--ghost" type="button">נקה פלט</button>
          </div>
        </div>
        <div class="tp-playground__grid">
          <div id="editor" class="tp-editor"></div>
          <div class="tp-output">
            <label for="program-input" class="tp-output__header"><strong>קלט לתוכנית</strong>
              <span class="tp-muted">(שורה אחת לכל קריאה ל-input)</span></label>
            <textarea id="program-input" class="tp-textarea" rows="3" dir="auto"></textarea>
            <div class="tp-output__header"><strong>פלט</strong></div>
            <pre id="output" class="tp-terminal" dir="ltr" aria-live="polite"></pre>
          </div>
        </div>
      </section>
    `;

    editor = ace.edit("editor");
    editor.setTheme("ace/theme/monokai");
    editor.session.setMode("ace/mode/python");
    editor.setOptions({ enableBasicAutocompletion: true, enableLiveAutocompletion: true });
    editor.textInput.getElement().setAttribute('aria-label', 'עורך קוד פייתון');

    if (!pyRunner) pyRunner = new PyRunner({ timeoutMs: PyErrors.TIMEOUT_SECONDS * 1000 });
    const output = $('#output');
    const status = $('#run-status');
    const runBtn = $('#run-code');
    const stopBtn = $('#stop-code');

    const append = (text, cls) => {
      const span = document.createElement('span');
      if (cls) span.className = cls;
      span.textContent = text;
      output.appendChild(span);
    };

    runBtn.addEventListener("click", async () => {
      if (pyRunner.running) return;
      output.textContent = "";
      runBtn.disabled = true;
      stopBtn.disabled = false;

      const result = await pyRunner.run(
        editor.getValue(),
        PyErrors.splitInputLines($('#program-input').value),
        {
          onOutput: (text, stream) => append(text, stream === 'stderr' ? 'tp-stderr' : ''),
          onStatus: (s) => {
            status.textContent = s === 'loading' ? PyErrors.MESSAGES.loading : '▶ רץ…';
            status.className = `tp-run-status is-${s === 'loading' ? 'loading' : 'running'}`;
          },
        }
      );

      status.textContent = "";
      status.className = "tp-run-status";
      runBtn.disabled = false;
      stopBtn.disabled = true;
      const message = {
        ok: null,
        timeout: PyErrors.MESSAGES.timeout,
        stopped: PyErrors.MESSAGES.stopped,
        load_error: PyErrors.MESSAGES.loadError,  // shown as .tp-run-message.is-error
        error: PyErrors.formatPythonError(result.traceback),
      }[result.status];
      if (message) {
        if (output.textContent && !output.textContent.endsWith("\n")) append("\n");
        append(message, result.status === 'load_error' ? 'tp-run-message is-error' : 'tp-run-message');
      }
      if (result.status === 'ok' && !output.textContent) append("(התוכנית לא הדפיסה דבר)", 'tp-muted');
    });

    stopBtn.addEventListener("click", () => pyRunner.stop());

    $('#clear-output').addEventListener("click", () => {
      output.textContent = "";
    });
  }
// החלף את כל הפונקציה renderNavButtons בזה:
function renderNavButtons(currentId) {
  // לא יוצרים #module-nav חדש ולא מוסיפים HTML בתחתית

  // חיבור הכפתורים העליונים שכבר קיימים ב-HTML
  const btnHome = $('#go-home');
  if (btnHome) {
    btnHome.onclick = () => { window.location.href = "/"; };
  }

  const btnPrev = $('#go-prev');
  if (btnPrev) {
    if (currentId > 1) {
      btnPrev.style.display = "";
      btnPrev.onclick = () => { window.location.href = moduleUrl(currentId - 1); };
    } else {
      btnPrev.style.display = "none";
    }
  }

  const btnNext = $('#go-next');
  if (btnNext) {
    if (totalModules && currentId < totalModules) {
      btnNext.style.display = "";
      btnNext.onclick = () => { window.location.href = moduleUrl(currentId + 1); };
    } else {
      btnNext.style.display = "none";
    }
  }
}

  function renderQuiz(quizData, quizIndex) {
    const container = document.getElementById("quiz-container");
    if (!container) return;

    let html = `<h2 class="tp-h2-sm">${quizData.title}</h2>`;
    quizData.questions.forEach((q, i) => {
      html += `
        <div class="tp-question">
          <p><strong>${q.question}</strong></p>
          ${q.code ? `<pre class="tp-quiz-code" dir="ltr"><code>${escapeHtml(q.code)}</code></pre>` : ''}
          ${q.options.map((opt, j) => `
            <label>
              <input type="radio" name="q${i}" value="${j}"> ${opt}
            </label><br/>
          `).join('')}
          <p class="tp-feedback" id="feedback-${i}"></p>
          <p class="tp-explanation" id="explanation-${i}" hidden></p>
        </div>
      `;
    });
    html += `<button id="finish-quiz" class="tp-btn tp-btn--primary">סיים שאלון</button>`;
    html += `<p id="quiz-result"></p>`;
    container.innerHTML = html;
    showFormulasLtr(container);
    highlightCode(container);  // the code of a question (q.code) is shown as a block

    // חישוב ציון + פידבק
    const finishBtn = document.getElementById("finish-quiz");
    if (finishBtn) {
      finishBtn.addEventListener("click", () => {
        let correctCount = 0;
        quizData.questions.forEach((q, i) => {
          const correct = q.answer;
          const selected = document.querySelector(`input[name="q${i}"]:checked`);
          const feedback = document.getElementById(`feedback-${i}`);
          if (!selected) {
            feedback.textContent = "❓ לא נבחרה תשובה";
            feedback.className = "tp-feedback is-missing";
          } else if (parseInt(selected.value) === correct) {
            feedback.textContent = "נכון ✅";
            feedback.className = "tp-feedback is-correct";
            correctCount++;
          } else {
            feedback.textContent = `לא נכון ❌. התשובה הנכונה: ${q.options[correct]}`;
            feedback.className = "tp-feedback is-wrong";
            showFormulasLtr(feedback);
          }
          const explanation = document.getElementById(`explanation-${i}`);
          if (explanation && q.explanation) {
            explanation.textContent = `הסבר: ${q.explanation}`;
            explanation.hidden = false;
            showFormulasLtr(explanation);
          }
        });
        const result = document.getElementById("quiz-result");
        result.textContent = `ענית נכון על ${correctCount} מתוך ${quizData.questions.length} שאלות.`;
        TPProgress.saveQuizScore(progressKey(), quizIndex, correctCount, quizData.questions.length);
        renderProgress();
        result.style.fontWeight = "bold";
      });
    }
  }

  function renderAITab(container) {
  const moduleId = getModuleIdFromURL();
  container.innerHTML = `
    <section class="tp-card">
      <h2 class="tp-h2-sm">שאל את ה-AI על המודול הזה</h2>
      <div id="ai-chat" class="tp-ai-chat">
        <div id="ai-messages" class="tp-ai-messages" aria-live="polite"></div>
        <div class="tp-ai-input">
          <textarea id="ai-question" class="tp-textarea" rows="3" placeholder="כתוב שאלה..."></textarea>
          <div class="tp-ai-actions">
            <button id="ai-send" class="tp-btn tp-btn--primary">שלח</button>
            <span id="ai-hint" class="tp-muted">מוגבל ל-10 שאלות / 5 דקות</span>
          </div>
        </div>
      </div>
    </section>
  `;

  const messagesEl = $('#ai-messages');
  const inputEl = $('#ai-question');
  const sendBtn = $('#ai-send');

  function appendMessage(role, text) {
  const el = document.createElement('div');
  el.className = role === 'user' ? 'tp-msg tp-msg--user' : 'tp-msg tp-msg--ai';

  // שמירה על כיוון LTR כברירת מחדל לקוד
  if (role === 'ai') {
    // formatAIAnswer (ai-format.js) מבצע escape לכל ה-HTML ומאפשר רק בלוקי קוד ושבירות שורה
    el.innerHTML = `<div dir="ltr">${formatAIAnswer(text)}</div>`;
  } else {
    el.textContent = text;
  }

  messagesEl.appendChild(el);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}


  async function askAI() {
    const q = (inputEl.value || "").trim();
    if (!q) return;
    inputEl.value = "";
    appendMessage('user', q);
    sendBtn.disabled = true;
    sendBtn.textContent = "חושב…";

    try {
      const res = await fetch('/ask_ai', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: q, module_id: moduleId })
      });

      if (res.status === 429) {
        const data = await res.json();
        appendMessage('ai', `❗ ${data.detail}`);
        return;
      }

      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        appendMessage('ai', `❌ שגיאה: ${data.detail || res.statusText}`);
        return;
      }

      const data = await res.json();
      appendMessage('ai', data.answer || "לא התקבלה תשובה");
    } catch (err) {
      appendMessage('ai', "❌ שגיאה בחיבור לשרת: " + err.message);
    } finally {
      sendBtn.disabled = false;
      sendBtn.textContent = "שלח";
      inputEl.focus();
    }
  }

  sendBtn.addEventListener('click', askAI);
  inputEl.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
      askAI();
    }
  });
}




  document.addEventListener('DOMContentLoaded', () => {
    bindTabs();
    loadModule();
    // automata-exercise.js announces started / solved exercises
    document.addEventListener('tp:progress', renderProgress);
  });
})();
