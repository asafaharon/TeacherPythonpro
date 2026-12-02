/* ai-format.js – safe rendering of AI chat answers.
 * Everything is HTML-escaped. The only markup produced is:
 *   ```lang\ncode```  ->  <pre dir="ltr"><code>…</code></pre>
 *   newline outside code  ->  <br>
 * escapeHtml is also exported for any other model-generated text that goes into innerHTML
 * (state names, symbols, explanations).
 * Works in the browser (window.formatAIAnswer / window.escapeHtml) and in Node (module.exports) for tests.
 */
(function (root) {
  'use strict';

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function formatAIAnswer(text) {
    const parts = String(text == null ? '' : text).split('```');
    let html = '';
    parts.forEach((part, i) => {
      const isClosedCode = i % 2 === 1 && i < parts.length - 1;
      if (isClosedCode) {
        const code = part.replace(/^[A-Za-z0-9_+-]*\r?\n/, '').replace(/\r?\n$/, '');
        html += `<pre dir="ltr"><code>${escapeHtml(code)}</code></pre>`;
      } else {
        // an unclosed fence is shown literally
        const plain = i % 2 === 1 ? '```' + part : part;
        html += escapeHtml(plain).replace(/\r?\n/g, '<br>');
      }
    });
    return html;
  }

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { formatAIAnswer, escapeHtml };
  } else {
    root.formatAIAnswer = formatAIAnswer;
    root.escapeHtml = escapeHtml;
  }
})(this);
