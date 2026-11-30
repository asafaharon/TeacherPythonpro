/* progress.js – learner progress kept only in this browser (localStorage).
 * No server, no accounts. Stores: which modules were opened, the last quiz score per
 * quiz, and the last tab per module. Storage failures (private mode, quota, corrupt
 * data) never break the page: the store falls back to defaults / memory.
 */
(function (root) {
  'use strict';

  const KEY = 'teacherpython.progress.v1';
  const TABS = ['theory', 'examples', 'exercises', 'quiz', 'ai'];

  function emptyState() {
    return { visited: {}, quizzes: {}, lastTab: {} };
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
