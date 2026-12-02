/* progress.js – learner progress kept only in this browser (localStorage).
 * No server, no accounts. Stores: which modules were opened, the last quiz score per
 * quiz, the last tab per module, which tabs of a module were opened, which automata
 * exercises were started (checked at least once) and solved (checker said ✅).
 * Storage failures (private mode, quota, corrupt data) never break the page: the store
 * falls back to defaults / memory. Older saved data (without seen/started) still loads.
 */
(function (root) {
  'use strict';

  const KEY = 'teacherpython.progress.v1';
  const TABS = ['theory', 'examples', 'exercises', 'quiz', 'ai', 'lab'];

  function emptyState() {
    return { visited: {}, quizzes: {}, lastTab: {}, solved: {}, seen: {}, started: {} };
  }

  function memoryStorage() {
    const data = {};
    return {
      getItem: (k) => (k in data ? data[k] : null),
      setItem: (k, v) => { data[k] = String(v); },
    };
  }

  function createProgress(storage, now = () => Date.now()) {
    const store = storage || memoryStorage();

    function read() {
      try {
        const parsed = JSON.parse(store.getItem(KEY) || 'null');
        if (!parsed || typeof parsed !== 'object') return emptyState();
        const state = emptyState();
        for (const k of Object.keys(state)) {
          if (parsed[k] && typeof parsed[k] === 'object') state[k] = parsed[k];
        }
        return state;
      } catch (e) {
        return emptyState();
      }
    }

    function write(state) {
      try {
        store.setItem(KEY, JSON.stringify(state));
        return true;
      } catch (e) {
        return false;
      }
    }

    function update(fn) {
      const state = read();
      fn(state);
      return write(state);
    }

    return {
      markVisited(moduleKey) {
        return update((s) => { s.visited[moduleKey] = now(); });
      },
      isVisited(moduleKey) {
        return Boolean(read().visited[moduleKey]);
      },
      saveQuizScore(moduleKey, quizIndex, score, total) {
        return update((s) => {
          s.quizzes[moduleKey] = s.quizzes[moduleKey] || {};
          s.quizzes[moduleKey][quizIndex] = { score, total, at: now() };
        });
      },
      /** Last score of each quiz in the module, ordered by quiz index. */
      quizScores(moduleKey) {
        const q = read().quizzes[moduleKey] || {};
        return Object.keys(q)
          .map(Number)
          .sort((a, b) => a - b)
          .map((index) => ({ index, score: q[index].score, total: q[index].total }));
      },
      setLastTab(moduleKey, tab) {
        if (!TABS.includes(tab)) return false;
        return update((s) => { s.lastTab[moduleKey] = tab; });
      },
      getLastTab(moduleKey, fallback = 'theory') {
        const tab = read().lastTab[moduleKey];
        return TABS.includes(tab) ? tab : fallback;
      },
      markSolved(exerciseId) {
        return update((s) => { s.solved[exerciseId] = now(); });
      },
      isSolved(exerciseId) {
        return Boolean(read().solved[exerciseId]);
      },
      /** The student checked this exercise at least once (it stays "started" after it is solved). */
      markStarted(exerciseId) {
        return update((s) => { s.started[exerciseId] = s.started[exerciseId] || now(); });
      },
      /** 'solved' | 'started' | 'new' */
      exerciseStatus(exerciseId) {
        const s = read();
        if (s.solved[exerciseId]) return 'solved';
        return s.started[exerciseId] ? 'started' : 'new';
      },
      markTabSeen(moduleKey, tab) {
        if (!TABS.includes(tab)) return false;
        return update((s) => {
          s.seen[moduleKey] = s.seen[moduleKey] && typeof s.seen[moduleKey] === 'object' ? s.seen[moduleKey] : {};
          s.seen[moduleKey][tab] = s.seen[moduleKey][tab] || now();
        });
      },
      seenTabs(moduleKey) {
        const seen = read().seen[moduleKey];
        return seen && typeof seen === 'object' ? TABS.filter(t => seen[t]) : [];
      },
      /**
       * Progress through one module, as four steps of equal weight (each 0..1):
       * theory and examples (tab opened), exercises (solved / checkable exercises, or the
       * tab opened when the module has none to check) and quiz (best score ratio).
       * exerciseIds: ids of the module's checkable exercises.
       */
      moduleProgress(moduleKey, { exerciseIds = [] } = {}) {
        const seen = this.seenTabs(moduleKey);
        const solved = exerciseIds.filter(id => this.isSolved(id)).length;
        const quizzes = this.quizScores(moduleKey).filter(q => q.total > 0);
        const best = quizzes.reduce((m, q) => Math.max(m, q.score / q.total), 0);
        const bestQuiz = quizzes.reduce((m, q) => (!m || q.score / q.total > m.score / m.total ? q : m), null);
        const steps = [
          { id: 'theory', value: seen.includes('theory') ? 1 : 0 },
          { id: 'examples', value: seen.includes('examples') ? 1 : 0 },
          exerciseIds.length
            ? { id: 'exercises', value: solved / exerciseIds.length, done: solved, total: exerciseIds.length }
            : { id: 'exercises', value: seen.includes('exercises') ? 1 : 0 },
          bestQuiz
            ? { id: 'quiz', value: best, done: bestQuiz.score, total: bestQuiz.total }
            : { id: 'quiz', value: 0 },
        ];
        const percent = Math.round(100 * steps.reduce((sum, st) => sum + st.value, 0) / steps.length);
        return { steps, percent };
      },
      /** The most recently opened module: {key, at} or null (key "3" or "automata-2"). */
      lastVisited() {
        const visited = read().visited;
        let best = null;
        for (const [key, at] of Object.entries(visited)) {
          if (typeof at === 'number' && (!best || at > best.at)) best = { key, at };
        }
        return best;
      },
      /** How many solved exercise ids start with this prefix (e.g. "a2-" = unit 2). */
      solvedWithPrefix(prefix) {
        return Object.keys(read().solved).filter(id => id.startsWith(prefix)).length;
      },
    };
  }

  function browserStorage() {
    try {
      const ls = root.localStorage;
      const probe = '__tp_probe__';
      ls.setItem(probe, '1');
      ls.removeItem(probe);
      return ls;
    } catch (e) {
      return null;  // createProgress falls back to memory
    }
  }

  const api = { KEY, TABS, createProgress, memoryStorage };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.TPProgress = createProgress(browserStorage());
  }
})(this);
