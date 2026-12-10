// ESLint: checks the JavaScript in src/js/ with the recommended rules (@eslint/js).
// Usage: make lint (or ci/node_modules/.bin/eslint --config ci/eslint.config.js src/js), from the
// repository root: the paths below are relative to it.
const js = require('@eslint/js');
const globals = require('globals');

module.exports = [
  {
    files: ['src/js/**/*.js'],
    rules: js.configs.recommended.rules,
    languageOptions: { ecmaVersion: 'latest', globals: globals.browser },
  },
  // language.js is a classic script, loaded in the <head> without defer, before the first paint.
  { files: ['src/js/language.js'], languageOptions: { sourceType: 'script' } },
  // page.js is loaded as a module (type="module").
  { files: ['src/js/page.js'], languageOptions: { sourceType: 'module' } },
];
