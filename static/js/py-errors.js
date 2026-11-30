/* py-errors.js – Hebrew messages for the in-browser Python runner.
 * Pure functions (no DOM), shared by the page and by Node tests.
 */
(function (root) {
  'use strict';

  const TIMEOUT_SECONDS = 10;

  const MESSAGES = {
    timeout:
      `⏱️ התוכנית רצה יותר מ-${TIMEOUT_SECONDS} שניות ונעצרה. ` +
      'ייתכן שיש לולאה אינסופית: בדקו שתנאי העצירה של הלולאה מתקיים בסוף.',
    noInput:
      '⌨️ התוכנית ביקשה קלט (input) אבל אין עוד שורות בשדה "קלט לתוכנית". ' +
      'כתבו שורה אחת לכל קריאה ל-input().',
    stopped: '⏹️ ההרצה נעצרה.',
    loadError: '⚠️ לא הצלחנו לטעון את פייתון בדפדפן. בדקו את החיבור לאינטרנט ונסו שוב.',
    loading: '⏳ טוען פייתון בדפדפן (בפעם הראשונה זה לוקח כמה שניות)…',
  };

  // marker raised by our input() replacement when the input lines run out
  const NO_INPUT_MARKER = '__TP_NO_INPUT__';

  const ERROR_NAMES = {
    SyntaxError: ['שגיאת תחביר', 'בדקו סוגריים, נקודתיים (:) וגרשיים.'],
    IndentationError: ['שגיאת הזחה', 'בדקו שהרווחים בתחילת השורות אחידים (4 רווחים לכל רמה).'],
    NameError: ['שם לא מוכר', 'אולי יש שגיאת כתיב, או שהמשתנה לא הוגדר לפני השימוש.'],
    TypeError: ['סוג נתון לא מתאים', 'למשל חיבור מחרוזת למספר. אפשר להמיר עם int() או str().'],
    ValueError: ['ערך לא תקין', 'למשל int("abc"). בדקו את הקלט.'],
    ZeroDivisionError: ['חלוקה באפס', 'אי אפשר לחלק ב-0.'],
    IndexError: ['אינדקס מחוץ לטווח', 'האינדקס גדול מאורך הרשימה או המחרוזת.'],
    KeyError: ['מפתח לא קיים במילון', 'בדקו שהמפתח קיים, או השתמשו ב-get().'],
    AttributeError: ['אין תכונה או פעולה כזו', 'בדקו את שם הפעולה ואת סוג האובייקט.'],
    RecursionError: ['רקורסיה עמוקה מדי', 'בדקו שיש תנאי עצירה לרקורסיה.'],
    EOFError: ['אין עוד קלט', ''],
  };

  /** Turn a Pyodide traceback (PythonError.message) into a short Hebrew explanation. */
  function formatPythonError(traceback) {
    const text = String(traceback || '');
    if (text.includes(NO_INPUT_MARKER)) return MESSAGES.noInput;

    const lines = text.trim().split('\n');
    const last = lines[lines.length - 1] || '';
    const m = last.match(/^([A-Za-z_][\w.]*)(?::\s?(.*))?$/);
    const type = m ? m[1].split('.').pop() : 'Error';
    const detail = m && m[2] ? m[2] : '';

    const lineMatches = [...text.matchAll(/File "<code>", line (\d+)/g)];
    const lineNo = lineMatches.length ? lineMatches[lineMatches.length - 1][1] : null;

    const [name, hint] = ERROR_NAMES[type] || ['שגיאה בזמן ריצה', ''];
    let msg = `❌ ${name}` + (lineNo ? ` בשורה ${lineNo}` : '') + ` (${type})`;
    if (detail) msg += `\n${detail}`;
    if (hint) msg += `\n💡 ${hint}`;
    return msg;
  }

  /** Split the "program input" textarea into one string per input() call. */
  function splitInputLines(text) {
    if (!text) return [];
    const lines = String(text).replace(/\r\n?/g, '\n').split('\n');
    if (lines[lines.length - 1] === '') lines.pop();  // trailing newline is not an extra line
    return lines;
  }

  const api = { MESSAGES, NO_INPUT_MARKER, TIMEOUT_SECONDS, formatPythonError, splitInputLines };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.PyErrors = api;
  }
})(this);
