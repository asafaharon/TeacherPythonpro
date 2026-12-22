/* word-input.js – one rule for the word typed into a lab's simulation field.
 * An empty field and "ε" both mean the empty word (ε is the empty word, so it is also
 * dropped inside a word: "aεb" is "ab"). Spaces around the word are ignored.
 * Used by the DFA, NFA, PDA and TM labs; tested in Node.
 */
(function (root) {
  'use strict';

  const EPSILON_CHARS = /[εϵ]/g;  // Greek small epsilon and its lunate variant

  function normalizeWord(text) {
    return String(text == null ? '' : text).trim().replace(EPSILON_CHARS, '');
  }

  /** "" -> "ε (המילה הריקה)", otherwise the word itself */
  function showWord(word) {
    return word === '' ? 'ε (המילה הריקה)' : word;
  }

  const api = { normalizeWord, showWord };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.WordInput = api;
  }
})(this);
