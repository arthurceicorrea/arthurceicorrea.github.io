<#
.SYNOPSIS
The Makefile's targets for Windows, where make is usually missing: same commands, same order.

.DESCRIPTION
setup   installs the tools at the exact versions in ci/requirements.txt and ci/package-lock.json
lint    checks the code: Ruff on ci/ and tests/, actionlint on .github/workflows/, Stylelint, ESLint and Prettier on src/css/ and src/js/
build   builds the site into _site/ (python ci/build.py)
test    runs the pipeline's checks on _site/, in its order: static tests, W3C validator (also on the forged site, in _forged/), browser, accessibility
serve   serves _site/ at http://localhost:8000/
import  brings the notes marked publish: true from Obsidian and opens the pull request (python ci/obsidian.py);
        once, before it: git config obsidian.folder "<the path of the publishing folder>"

.PARAMETER Python
The Python to use; by default $env:PYTHON, or python. For example: -Python .venv\Scripts\python

.PARAMETER Java
The Java for the W3C validator, version 17 or later; by default $env:JAVA, or java on the PATH.
For example: -Java 'C:\Program Files\Java\jdk-26.0.2.1\bin\java.exe'

.EXAMPLE
.\make.ps1 setup
.\make.ps1 lint
.\make.ps1 build
.\make.ps1 test -Java 'C:\Program Files\Java\jdk-26.0.2.1\bin\java.exe'
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [ValidateSet('setup', 'lint', 'build', 'test', 'serve', 'import')]
    [string] $Target = 'build',
    [string] $Python = $(if ($env:PYTHON) { $env:PYTHON } else { 'python' }),
    [string] $Java = $(if ($env:JAVA) { $env:JAVA } else { 'java' })
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$Site = '_site'
$Bin = Join-Path 'ci' (Join-Path 'node_modules' '.bin')
$Vnu = 'ci/node_modules/vnu-jar/build/dist/vnu.jar'

function Invoke-Tool {
    # Runs a command and stops at the first failure, like make.
    param([string] $Command, [Parameter(ValueFromRemainingArguments)] [string[]] $Arguments)
    Write-Host "> $Command $Arguments" -ForegroundColor DarkGray
    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "'$Command' failed with exit code $LASTEXITCODE."
    }
}

function Assert-JavaVersion {
    # The W3C validator needs Java 17 or later; say which Java was found, instead of a stack trace.
    $output = (& $Java -version 2>&1 | Out-String)
    if ($output -notmatch 'version "(\d+)(?:\.(\d+))?') {
        throw "Could not read the version of '$Java'. Install Java 17 or later, or pass -Java with its path."
    }
    $major = [int]$Matches[1]
    if ($major -eq 1) { $major = [int]$Matches[2] }
    if ($major -lt 17) {
        throw "The W3C validator needs Java 17 or later; '$Java' is Java $major. Pass -Java, or set `$env:JAVA, with the path to a newer java.exe."
    }
}

$savedUtf8 = $env:PYTHONUTF8
# Python prints the site's accented texts in UTF-8, even when the console's code page is not.
$env:PYTHONUTF8 = '1'
Push-Location $PSScriptRoot
try {
    switch ($Target) {
        'setup' {
            Invoke-Tool $Python -m pip install -r ci/requirements.txt
            Invoke-Tool npm ci --prefix ci --no-audit --no-fund
        }
        'lint' {
            Invoke-Tool $Python -m ruff check --config ci/ruff.toml ci tests
            Invoke-Tool $Python ci/actionlint.py
            Invoke-Tool (Join-Path $Bin 'stylelint') --config ci/stylelint.config.js 'src/css/**/*.css'
            Invoke-Tool (Join-Path $Bin 'eslint') --config ci/eslint.config.js src/js
            Invoke-Tool (Join-Path $Bin 'prettier') --check 'src/css/**/*.css' 'src/js/**/*.js'
        }
        'build' {
            Invoke-Tool $Python ci/build.py
        }
        'test' {
            Assert-JavaVersion
            Invoke-Tool $Python -m pytest tests/test_content.py tests/test_static.py tests/test_forged.py tests/test_obsidian.py tests/test_weekly_pins.py
            # the W3C validator also reads the forged site, built into _forged/ (never _site/)
            Invoke-Tool $Python tests/forged_site.py _forged
            Invoke-Tool $Java -jar $Vnu --errors-only --format gnu --skip-non-html $Site _forged
            Invoke-Tool $Python -m pytest tests/test_browser.py
            Invoke-Tool $Python -m pytest tests/test_a11y.py
        }
        'serve' {
            Invoke-Tool $Python -m http.server 8000 -d $Site
        }
        'import' {
            Invoke-Tool $Python ci/obsidian.py
        }
    }
}
finally {
    Pop-Location
    $env:PYTHONUTF8 = $savedUtf8
}
