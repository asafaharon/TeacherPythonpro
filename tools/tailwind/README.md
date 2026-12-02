# Tailwind for the lab pages

`/automaton`, `/pda` and `/tm` are styled with Tailwind utility classes. They used the
Tailwind *play CDN* (`cdn.tailwindcss.com`), which compiles CSS in the browser at runtime and
is meant for development only. The CSS is now built once and served locally:
`static/css/tailwind.css` (minified, committed), linked last in `<head>` – where the play CDN
injected its styles – so the cascade is the same.

Rebuild after adding or changing Tailwind classes in those templates (run from the repository root):

    npx tailwindcss@3.4.17 -c tools/tailwind/tailwind.config.js -i tools/tailwind/input.css -o static/css/tailwind.css --minify

The content paths in `tailwind.config.js` are relative to the repository root. Class names must
appear literally in the scanned files (no `'bg-' + color`), or the build will not include them.
`tests/test_tailwind.py` checks that every class the lab pages use is in the built file.
