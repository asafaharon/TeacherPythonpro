/* py-worker.js – runs student Python code with Pyodide inside a Web Worker.
 * The page can terminate() this worker to stop infinite loops (see py-runner.js).
 *
 * in:  { code: string, stdinLines: string[] }
 * out: { type: "loading" } | { type: "started" } | { type: "stdout"|"stderr", text }
 *      | { type: "done" } | { type: "error", traceback } | { type: "load_error", message }
 */
const PYODIDE_VERSION = '0.26.4';
const INDEX_URL = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
const NO_INPUT_MARKER = '__TP_NO_INPUT__';

// input() reads the next line from the "program input" field, echoing prompt + value
// like a terminal would. When the lines run out it raises EOFError with a marker the
// page turns into a Hebrew message.
const PRELUDE = `
import builtins, sys

def __tp_run(src, lines):
    it = iter(list(lines))

    def _input(prompt=""):
        try:
            value = next(it)
        except StopIteration:
            sys.stdout.write(str(prompt))
            raise EOFError("${NO_INPUT_MARKER}") from None
        sys.stdout.write(f"{prompt}{value}\\n")
        return value

    scope = {"__name__": "__main__", "__builtins__": builtins, "input": _input}
    try:
        exec(compile(src, "<code>", "exec"), scope)
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
`;

let pyodidePromise = null;

function streamTo(type) {
  const decoder = new TextDecoder();
  return {
    write(buffer) {
      postMessage({ type, text: decoder.decode(buffer, { stream: true }) });
      return buffer.length;
    },
  };
}

function loadRuntime() {
  if (!pyodidePromise) {
    pyodidePromise = (async () => {
      importScripts(INDEX_URL + 'pyodide.js');
      const py = await loadPyodide({ indexURL: INDEX_URL });
      py.setStdout(streamTo('stdout'));
      py.setStderr(streamTo('stderr'));
      py.runPython(PRELUDE);
      return py;
    })();
  }
  return pyodidePromise;
}

self.onmessage = async (event) => {
  const { code, stdinLines } = event.data || {};
  let py;
  try {
    postMessage({ type: 'loading' });
    py = await loadRuntime();
  } catch (err) {
    pyodidePromise = null;
    postMessage({ type: 'load_error', message: String(err && err.message || err) });
    return;
  }

  postMessage({ type: 'started' });
  const run = py.globals.get('__tp_run');
  const lines = py.toPy(stdinLines || []);
  try {
    run(code || '', lines);
    postMessage({ type: 'done' });
  } catch (err) {
    postMessage({ type: 'error', traceback: String(err && err.message || err) });
  } finally {
    lines.destroy();
    run.destroy();
  }
};
