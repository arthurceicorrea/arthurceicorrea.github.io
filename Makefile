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
.PHONY: setup build lint test serve import

# Installs the test and code-checking tools, in the exact versions of ci/requirements.txt
# and ci/package-lock.json (npm ci installs exactly what is in the lockfile).
setup:
	$(PYTHON) -m pip install -r ci/requirements.txt
	npm ci --prefix ci --no-audit --no-fund

# Builds the site in _site/ (the home page, a page per language, 404, PDF CVs and files).
# The CVs are printed in Chrome: the system's, or the one at the path in CHROME_PATH.
build:
	$(PYTHON) ci/build.py

# Checks the code style: Python with Ruff (ci/ruff.toml), the workflows with actionlint (ci/actionlint.py), CSS with Stylelint,
# JavaScript with ESLint, and the formatting of both with Prettier. To fix the formatting: $(BIN)/prettier --write "src/css/**/*.css" "src/js/**/*.js"
lint:
	$(PYTHON) -m ruff check --config ci/ruff.toml ci tests
	$(PYTHON) ci/actionlint.py
	$(BIN)/stylelint --config ci/stylelint.config.js "src/css/**/*.css"
	$(BIN)/eslint --config ci/eslint.config.js src/js
	$(BIN)/prettier --check "src/css/**/*.css" "src/js/**/*.js"

# Validates the built site, in the pipeline's order: complete texts and static validation (pytest),
# the W3C validator, the browser test (pytest) and accessibility (pytest). The tests are in tests/.
# The W3C validator also reads the forged site, built into _forged/ (never _site/) by tests/forged_site.py.
test:
	$(PYTHON) -m pytest tests/test_content.py tests/test_static.py tests/test_forged.py tests/test_obsidian.py tests/test_weekly_pins.py
	$(PYTHON) tests/forged_site.py _forged
	$(JAVA) -jar $(VNU) --errors-only --format gnu --skip-non-html $(SITE) _forged
	$(PYTHON) -m pytest tests/test_browser.py
	$(PYTHON) -m pytest tests/test_a11y.py

# Brings the notes marked publish: true from Obsidian and, after a yes typed at the keyboard, opens the pull request.
# It needs gh signed in and the publishing folder set, once: git config obsidian.folder "<the path of the folder>"
import:
	$(PYTHON) ci/obsidian.py

# Serves the built site at http://localhost:8000/
serve:
	$(PYTHON) -m http.server 8000 -d $(SITE)
