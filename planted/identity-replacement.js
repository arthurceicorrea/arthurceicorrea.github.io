// Planted on purpose, for the round trip of stage H (ADR 20). Never merge.
// CodeQL's js/identity-replacement: a substring replaced with itself.
function escapeQuotes(text) {
  return text.replace(/"/g, '"');
}

module.exports = { escapeQuotes };
