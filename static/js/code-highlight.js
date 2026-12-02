/* code-highlight.js – small syntax highlighter for the Python code blocks of the course
 * (theory, examples, solutions). No library: a tokenizer splits the text into comments,
 * strings, numbers, keywords, builtins and plain text, and the block is rebuilt from
 * span elements (class tp-tok-keyword, tp-tok-string, ...) with textContent only, so the text itself never
 * changes (copying the code gives exactly what was there). Colors: static/css/style.css.
 * Pure helpers are exported for Node tests.
 */
(function (root) {
  'use strict';

  const KEYWORDS = new Set(('False None True and as assert async await break class continue def del elif else ' +
    'except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield ' +
    'match case').split(' '));
  const BUILTINS = new Set(('print input len range int float str bool list dict set tuple type abs min max sum ' +
    'sorted reversed enumerate zip map filter open round isinstance super object Exception ValueError TypeError ' +
    'KeyError IndexError ZeroDivisionError self').split(' '));

  // order matters: comments and strings first, so "#" or keywords inside them stay theirs
  const TOKEN = new RegExp([
    '(#[^\\n]*)',                                                                   // 1 comment
    '((?:[rRbBuUfF]{1,2})?(?:"""[\\s\\S]*?(?:"""|$)|\'\'\'[\\s\\S]*?(?:\'\'\'|$)' +
      '|"(?:\\\\.|[^"\\\\\\n])*"?|\'(?:\\\\.|[^\'\\\\\\n])*\'?))',                  // 2 string
    '(\\b\\d+(?:\\.\\d+)?(?:[eE][+-]?\\d+)?\\b)',                                   // 3 number
    '([A-Za-z_][A-Za-z0-9_]*)',                                                     // 4 name
  ].join('|'), 'g');

  /** "x = 1  # n" -> [{text, cls}] with cls in comment|string|number|keyword|builtin|'' */
  function tokenize(code) {
    const text = String(code == null ? '' : code);
    const out = [];
    const push = (t, cls) => {
      if (!t) return;
      const last = out[out.length - 1];
      if (last && last.cls === cls) last.text += t;
      else out.push({ text: t, cls });
    };
    let pos = 0;
    TOKEN.lastIndex = 0;
    let m;
    while ((m = TOKEN.exec(text)) !== null) {
      if (m[0] === '') { TOKEN.lastIndex++; continue; }
      push(text.slice(pos, m.index), '');
      let cls = '';
      if (m[1]) cls = 'comment';
      else if (m[2]) cls = 'string';
      else if (m[3]) cls = 'number';
      else if (m[4]) cls = KEYWORDS.has(m[4]) ? 'keyword' : BUILTINS.has(m[4]) ? 'builtin' : '';
      push(m[0], cls);
      pos = TOKEN.lastIndex;
    }
    push(text.slice(pos), '');
    return out;
  }

  /** Rebuild one element (a <code> or a <pre> without <code>) from its own text. */
  function highlightElement(node) {
    if (!node || node.dataset.hl === '1') return;
    const doc = node.ownerDocument;
    const parts = tokenize(node.textContent).map(({ text, cls }) => {
      if (!cls) return doc.createTextNode(text);
      const span = doc.createElement('span');
      span.className = `tp-tok-${cls}`;
      span.textContent = text;
      return span;
    });
    node.replaceChildren(...parts);
    node.dataset.hl = '1';
  }

  /** Highlight the code blocks inside `container` (not the program output terminal). */
  function highlightAll(container) {
    if (!container) return;
    container.querySelectorAll('pre > code, pre.tp-solution').forEach(node => {
      if (node.closest('.tp-terminal')) return;
      highlightElement(node);
    });
  }

  const api = { KEYWORDS, BUILTINS, tokenize, highlightElement, highlightAll };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.CodeHighlight = api;
  }
})(this);
