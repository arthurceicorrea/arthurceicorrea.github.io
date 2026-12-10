// Stylelint: checks the CSS in src/css/ with the standard configuration (stylelint-config-standard).
// Usage: make lint (or ci/node_modules/.bin/stylelint --config ci/stylelint.config.js "src/css/**/*.css")
//
// Two rules adjusted, because the standard configuration would ask for a syntax that some browsers
// the site serves do not understand:
module.exports = {
  extends: ['stylelint-config-standard'],
  rules: {
    // Prefixes kept on purpose:
    // - -webkit-text-size-adjust: the iPhone's Safari only understands the prefixed version, even in
    //   current versions; without it, the iPhone enlarges the text on its own when the screen is rotated.
    // - -webkit-mask-image: Chrome before 120 (December 2023) only understands the prefixed version;
    //   it makes the fade at the edge of the phone's scrolling table of contents.
    'property-no-vendor-prefix': [true, { ignoreProperties: ['-webkit-text-size-adjust', '-webkit-mask-image'] }],
    // (min-width: ...) instead of (width >= ...): browsers before Safari 16.4 (March 2023) and
    // Chrome 104 ignore the whole media query in the new syntax, including the phone's table of contents.
    'media-feature-range-notation': 'prefix',
  },
};
