# Shortcuts to build and test the site locally.
# The commands are the same as the pipeline's (.github/workflows/site.yml), in the same order.
# Where only "python3" exists, run, for example: make build PYTHON=python3

PYTHON ?= python
# The W3C validator needs Java 17 or later; where java on the PATH is older: make test JAVA=/path/to/java
JAVA ?= java
SITE := _site
VNU := ci/node_modules/vnu-jar/build/dist/vnu.jar
BIN := ci/node_modules/.bin

.DEFAULT_GOAL := build
.PHONY: setup build lint test serve

# Installs the test and code-checking tools, in the exact versions of ci/requirements.txt
# and ci/package-lock.json (npm ci installs exactly what is in the lockfile).
setup:
	$(PYTHON) -m pip install -r ci/requirements.txt
	npm ci --prefix ci --no-audit --no-fund

# Builds the site in _site/ (the home page, a page per language, 404, PDF CVs and files).
# The CVs are printed in Chrome: the system's, or the one at the path in CHROME_PATH.
build:
	$(PYTHON) ci/build.py

# Checks the code style: Python with Ruff (ci/ruff.toml), CSS with Stylelint, JavaScript with ESLint, and the formatting of both
# with Prettier. To fix the formatting: $(BIN)/prettier --write "src/css/**/*.css" "src/js/**/*.js"
lint:
	$(PYTHON) -m ruff check --config ci/ruff.toml ci tests
	$(BIN)/stylelint --config ci/stylelint.config.js "src/css/**/*.css"
	$(BIN)/eslint --config ci/eslint.config.js src/js
	$(BIN)/prettier --check "src/css/**/*.css" "src/js/**/*.js"

# Validates the built site, in the pipeline's order: complete texts and static validation (pytest),
# the W3C validator, the browser test (pytest) and accessibility (pytest). The tests are in tests/.
# The W3C validator ignores only the two messages about recent CSS properties, as in the pipeline.
# LC_ALL=C.UTF-8 makes sure Java reads the filter's curly quotes even where the machine has no UTF-8 locale.
test:
	$(PYTHON) -m pytest tests/test_content.py tests/test_static.py tests/test_forged.py
	LC_ALL=C.UTF-8 $(JAVA) -jar $(VNU) --errors-only --format gnu --skip-non-html --filterpattern '.*(“interpolate-size”|“allow-discrete”).*' $(SITE)
	$(PYTHON) -m pytest tests/test_browser.py
	$(PYTHON) -m pytest tests/test_a11y.py

# Serves the built site at http://localhost:8000/
serve:
	$(PYTHON) -m http.server 8000 -d $(SITE)
