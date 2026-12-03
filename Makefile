# Atalhos para montar e testar o site localmente.
# Os comandos são os mesmos do pipeline (.github/workflows/site.yml), na mesma ordem.
# Onde só existe "python3", rode, por exemplo: make build PYTHON=python3

PYTHON ?= python
# The W3C validator needs Java 17 or later; where java on the PATH is older: make test JAVA=/path/to/java
JAVA ?= java
SITE := _site
VNU := ci/node_modules/vnu-jar/build/dist/vnu.jar
BIN := ci/node_modules/.bin

.DEFAULT_GOAL := build
.PHONY: setup build lint test serve

# Instala as ferramentas de teste e de verificação do código, nas versões exatas de ci/requirements.txt
# e de ci/package-lock.json (npm ci instala exatamente o que está no lockfile).
setup:
	$(PYTHON) -m pip install -r ci/requirements.txt
	npm ci --prefix ci --no-audit --no-fund

# Monta o site em _site/ (página inicial, uma página por idioma, 404, currículos em PDF e arquivos).
# Os currículos são impressos no Chrome: o do sistema, ou o do caminho em CHROME_PATH.
build:
	$(PYTHON) ci/build.py

# Verifica o estilo do código: Python com o Ruff (ci/ruff.toml), CSS com o Stylelint, JavaScript com o ESLint, e a formatação dos dois
# com o Prettier. Para corrigir a formatação: $(BIN)/prettier --write "src/css/**/*.css" "src/js/**/*.js"
lint:
	$(PYTHON) -m ruff check --config ci/ruff.toml ci tests
	$(BIN)/stylelint --config ci/stylelint.config.js "src/css/**/*.css"
	$(BIN)/eslint --config ci/eslint.config.js src/js
	$(BIN)/prettier --check "src/css/**/*.css" "src/js/**/*.js"

# Valida o site já montado, na ordem do pipeline: textos completos e validação estática (pytest),
# validador do W3C, teste no navegador (pytest) e acessibilidade (pytest). Os testes ficam em tests/.
# O validador do W3C ignora só as duas mensagens sobre propriedades recentes do CSS, como no pipeline.
# LC_ALL=C.UTF-8 garante que o Java leia as aspas curvas do filtro mesmo onde a máquina não tem locale UTF-8.
test:
	$(PYTHON) -m pytest tests/test_content.py tests/test_static.py
	LC_ALL=C.UTF-8 $(JAVA) -jar $(VNU) --errors-only --format gnu --skip-non-html --filterpattern '.*(“interpolate-size”|“allow-discrete”).*' $(SITE)
	$(PYTHON) -m pytest tests/test_browser.py
	$(PYTHON) -m pytest tests/test_a11y.py

# Serve o site montado em http://localhost:8000/
serve:
	$(PYTHON) -m http.server 8000 -d $(SITE)
