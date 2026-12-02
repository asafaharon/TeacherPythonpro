/* py-runner.js – main-thread controller for py-worker.js.
 * One run at a time; a run is stopped (worker terminated) on timeout or on stop().
 * The 10-second clock starts when the code starts, not while Pyodide is loading.
 */
(function (root) {
  'use strict';

  class PyRunner {
    constructor({ workerUrl = '/static/js/py-worker.js', timeoutMs = 10000 } = {}) {
      this.workerUrl = workerUrl;
      this.timeoutMs = timeoutMs;
      this.worker = null;
      this._finish = null;
    }

    get running() {
      return this._finish !== null;
    }

    /**
     * @param {string} code
     * @param {string[]} stdinLines
     * @param {{onOutput?: (text: string, stream: string) => void, onStatus?: (status: string) => void}} handlers
     * @returns {Promise<{status: 'ok'|'error'|'timeout'|'stopped'|'load_error', traceback?: string}>}
     */
    run(code, stdinLines, { onOutput = () => {}, onStatus = () => {} } = {}) {
      if (this.running) return Promise.reject(new Error('already running'));
      if (!this.worker) this.worker = new Worker(this.workerUrl);

      return new Promise((resolve) => {
        let timer = null;
        this._finish = (result, { kill = false } = {}) => {
          clearTimeout(timer);
          this.worker.onmessage = null;
          if (kill) {
            this.worker.terminate();
            this.worker = null;  // next run starts a fresh worker
          }
          this._finish = null;
          resolve(result);
        };

        this.worker.onmessage = ({ data }) => {
          switch (data.type) {
            case 'loading':
              onStatus('loading');
              break;
            case 'started':
              onStatus('running');
              timer = setTimeout(() => this._finish({ status: 'timeout' }, { kill: true }), this.timeoutMs);
              break;
            case 'stdout':
            case 'stderr':
              onOutput(data.text, data.type);
              break;
            case 'done':
              this._finish({ status: 'ok' });
              break;
            case 'error':
              this._finish({ status: 'error', traceback: data.traceback });
              break;
            case 'load_error':
              this._finish({ status: 'load_error', traceback: data.message }, { kill: true });
              break;
          }
        };
        this.worker.onerror = (e) => {
          if (this._finish) this._finish({ status: 'load_error', traceback: e.message }, { kill: true });
        };
        this.worker.postMessage({ code, stdinLines });
      });
    }

    stop() {
      if (this._finish) this._finish({ status: 'stopped' }, { kill: true });
    }
  }

  root.PyRunner = PyRunner;
})(this);
