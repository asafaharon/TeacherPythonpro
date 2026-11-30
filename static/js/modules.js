/* modules.js – רשימת מודולים עם חיפוש וסינון לפי רמות */
document.addEventListener('DOMContentLoaded', async () => {
  const listEl = document.getElementById('modules-list');
  const searchEl = document.getElementById('search');
  const filterButtons = document.querySelectorAll('#filters button');

  let modules = [];
  let currentFilter = "all";

  try {
    const url = '/static/content/index.json?ts=' + Date.now();
    const res = await fetch(url, { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP ${res.status} (${res.statusText})`);

    const data = await res.json();
    modules = Array.isArray(data) ? data : data.modules;
    if (!Array.isArray(modules)) throw new Error('פורמט index.json לא תקין');

    renderModules(modules);
    loadAutomataTrack();

    // חיפוש
    searchEl.addEventListener('input', () => {
      applyFilters();
    });

    // סינון לפי רמות
    filterButtons.forEach(btn => {
      btn.addEventListener('click', () => {
        filterButtons.forEach(b => b.classList.remove('tp-btn--active'));
        btn.classList.add('tp-btn--active');
        currentFilter = btn.dataset.level;
        applyFilters();
      });
    });

  } catch (e) {
    console.error('[modules] load error', e);
    listEl.innerHTML = `<p class="tp-error">❌ ${escapeHtml(e.message)}</p>`;
  }

  function applyFilters() {
    const term = searchEl.value.trim();
    let filtered = modules;

    // חיפוש
    if (term) {
      filtered = filtered.filter(m =>
        m.title.includes(term) ||
        String(m.id).includes(term) ||
        (m.level && m.level.includes(term))
      );
    }

    // סינון לפי רמה
    if (currentFilter !== "all") {
      filtered = filtered.filter(m => m.level === currentFilter);
    }

    renderModules(filtered);
  }

  function renderModules(list) {
    if (!list.length) {
      listEl.innerHTML = `<p class="tp-muted">לא נמצאו מודולים</p>`;
      return;
    }

    // קיבוץ לפי רמה
    const levels = ["מתחילים", "בינוני", "מתקדם"];
    let html = "";

    levels.forEach(level => {
      const items = list.filter(m => m.level === level);
      if (!items.length) return;

      html += `<h3 class="tp-section-title">${level}</h3><ul class="tp-list">`;
      html += items.map(m => `
        <li class="tp-list-item">
          <a href="/module/${m.id}" class="tp-card-link">
            <span class="tp-badge">#${m.id}</span>
            <span class="tp-module-title">${m.title}</span>
            ${progressBadge(m.id)}
            <span class="tp-level-badge ${getLevelClass(m.level)}">${m.level}</span>
          </a>
        </li>
      `).join('');
      html += `</ul>`;
    });

    listEl.innerHTML = html;
  }

  // small marker from TPProgress: opened (✓) and last quiz scores (numbers only)
  function progressBadge(id) {
    const key = String(id);
    const scores = TPProgress.quizScores(key);
    if (!TPProgress.isVisited(key) && !scores.length) return '';
    const label = scores.length
      ? '✓ ' + scores.map(s => `${Number(s.score)}/${Number(s.total)}`).join(' · ')
      : '✓';
    const title = scores.length ? 'נפתח · ציוני שאלונים אחרונים' : 'נפתח';
    return `<span class="tp-progress-badge" title="${title}" aria-label="${title}: ${label}">${label}</span>`;
  }

  // Automata track (static/content/automata/index.json); separate from the Python list,
  // so search and level filters keep working on the 19 Python modules only.
  const TRACK_LEVELS = { high_school: 'תיכון', university: 'תואר ראשון' };

  async function loadAutomataTrack() {
    const box = document.getElementById('automata-list');
    if (!box) return;
    try {
      const res = await fetch('/static/content/automata/index.json?ts=' + Date.now(), { cache: 'no-store' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const items = await res.json();
      box.innerHTML = `<ul class="tp-list">${items.map(automataItem).join('')}</ul>`;
    } catch (e) {
      box.innerHTML = `<p class="tp-error">❌ ${escapeHtml(e.message)}</p>`;
    }
  }

  function automataItem(m) {
    const level = (m.levels || []).map(l => TRACK_LEVELS[l] || l).join(' + ');
    return `
      <li class="tp-list-item">
        <a href="/automata/module/${Number(m.id)}" class="tp-card-link">
          <span class="tp-badge">A${Number(m.id)}</span>
          <span class="tp-module-title">${escapeHtml(m.title)}</span>
          ${progressBadge('automata-' + Number(m.id))}
          <span class="tp-level-badge tp-level-beginner">${escapeHtml(level)}</span>
        </a>
        ${m.summary ? `<p class="tp-muted tp-track-note">${escapeHtml(m.summary)}</p>` : ''}
      </li>`;
  }

  function getLevelClass(level) {
    switch (level) {
      case "מתחילים": return "tp-level-beginner";
      case "בינוני": return "tp-level-intermediate";
      case "מתקדם": return "tp-level-advanced";
      default: return "";
    }
  }
});
