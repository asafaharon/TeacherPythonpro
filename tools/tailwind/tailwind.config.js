/* Tailwind build for the three lab pages (/automaton, /pda, /tm), which used the play CDN.
 * Build (from the repository root):  see tools/tailwind/README.md */
module.exports = {
  content: [
    './templates/automaton.html',
    './templates/pda.html',
    './templates/tm.html',
    './templates/_lab_nav.html',
    './static/js/**/*.js',
  ],
  theme: { extend: {} },
  plugins: [],
};
