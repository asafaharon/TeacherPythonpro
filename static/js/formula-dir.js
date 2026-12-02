/* formula-dir.js – show formulas left-to-right inside Hebrew (RTL) text.
 * In RTL text a formula such as "{p, q}", "δ(q0, 1) = q1" or "L(A) = { w ∈ Σ* }" can be
 * reordered by the bidi algorithm (braces mirrored, parts swapped). wrapFormulas(root) finds
 * runs of non-Hebrew text that contain a math sign and wraps each one, and only it, in
 * <bdi dir="ltr" class="tp-math">. The course JSON stays plain text/HTML.
 * Tables, code, editors, graphs and form fields are skipped (they are LTR already or are input).
 * splitFormulas is pure and tested in Node.
 */
(function (root) {
  'use strict';

  // a run = maximal text without Hebrew letters or line breaks
  const RUN = /[^֐-׿\n]+/g;
  // a run is a formula if it contains one of these
  const MATH = /[δεΣΓ∅∪∩⋃×→←↔∈∉⊆⊂≠≤≥⇔⇒∀∃{}=|*ⁿ⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃]/;
  // sentence punctuation around a formula stays outside it
  const EDGE_PUNCT = /[\s,.:;!?"'–—-]/;

  function count(s, ch) {
    return s.split(ch).length - 1;
  }

  /** Trim [start, end) so the formula excludes surrounding spaces, punctuation and unmatched brackets. */
  function trimRun(text, start, end) {
    let changed = true;
    while (changed && start < end) {
      changed = false;
      const s = text.slice(start, end);
      const first = s[0];
      const last = s[s.length - 1];
      if (EDGE_PUNCT.test(first)) { start++; changed = true; continue; }
      if (EDGE_PUNCT.test(last)) { end--; changed = true; continue; }
      if (last === '(' || (last === ')' && count(s, ')') > count(s, '('))) { end--; changed = true; continue; }
      if (first === ')' || (first === '(' && count(s, '(') > count(s, ')'))) { start++; changed = true; continue; }
    }
    return [start, end];
  }

  /** "הקבוצה {p, q} מקבלת" -> [{text:'הקבוצה ', math:false}, {text:'{p, q}', math:true}, {text:' מקבלת', math:false}] */
  function splitFormulas(text) {
    const out = [];
    let pos = 0;
    const push = (t, math) => {
      if (!t) return;
      const last = out[out.length - 1];
      if (last && last.math === math && !math) last.text += t;
      else out.push({ text: t, math });
    };
    RUN.lastIndex = 0;
    let m;
    while ((m = RUN.exec(text)) !== null) {
      if (!MATH.test(m[0])) continue;
      // "על 1: δ(p,1) ∪ …" – a colon/period/semicolon followed by a space ends a sentence part
      const pieces = [];
      let from = m.index;
      const SEP = /[:;.]\s+/g;
      let sm;
      while ((sm = SEP.exec(m[0])) !== null) {
        pieces.push([from, m.index + sm.index + 1]);
        from = m.index + sm.index + sm[0].length;
      }
      pieces.push([from, m.index + m[0].length]);
      for (const [a, b] of pieces) {
        const [s, e] = trimRun(text, a, b);
        if (s >= e || !MATH.test(text.slice(s, e))) continue;
        push(text.slice(pos, s), false);
        push(text.slice(s, e), true);
        pos = e;
      }
    }
    push(text.slice(pos), false);
    return out;
  }

  const SKIP = 'script, style, textarea, input, select, option, code, bdi, table, svg, canvas, [dir="ltr"], .tp-dfa-editor, .tp-graph, .tp-graph-editor';

  /** Wrap formulas in every text node under `node` (idempotent: wrapped parts are skipped). */
  function wrapFormulas(node) {
    if (!node || typeof document === 'undefined') return;
    const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT, {
      acceptNode(t) {
        const parent = t.parentElement;
        if (!parent || parent.closest(SKIP)) return NodeFilter.FILTER_REJECT;
        return MATH.test(t.nodeValue) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
      },
    });
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    for (const t of nodes) {
      const parts = splitFormulas(t.nodeValue);
      if (!parts.some(p => p.math)) continue;
      const frag = document.createDocumentFragment();
      for (const p of parts) {
        if (!p.math) { frag.append(document.createTextNode(p.text)); continue; }
        const bdi = document.createElement('bdi');
        bdi.dir = 'ltr';
        bdi.className = 'tp-math';
        bdi.textContent = p.text;
        frag.append(bdi);
      }
      t.replaceWith(frag);
    }
  }

  const api = { splitFormulas, wrapFormulas };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.FormulaDir = api;
  }
})(this);
