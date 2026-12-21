"""The weekly run (ADR 19): reads the repositories pinned on the owner's GitHub profile, decides what changes in
the list of the projects the site shows, src/pins.toml, and which notices are opened or closed, and decides
whether the pull request that changes the list may merge by itself.

Called by .github/workflows/pins.yml, which only runs gh with what this script writes: no decision is made in
the workflow. Three commands:

- fetch: the only part that uses the network. It asks GitHub's GraphQL API for the pins, with the App's
  token (TOKEN), and writes to --out only the public repositories among them, in order: a private repository
  or a gist is dropped as soon as the answer arrives, and is never written, printed or named. When GitHub
  does not answer, or answers with an error, the file says so with the kind of failure, and nothing else.
  --answer FILE reads a forged answer instead of asking GitHub: the tests run it without the network.
- decide: with no network. From what fetch wrote, src/pins.toml, the texts (src/content/, read and checked
  by ci/content.py) and the notices already opened (the issues labelled pins, as gh issue list writes them),
  it rewrites src/pins.toml only if the list changes, and writes in --out the body of the pull request, the
  notices to open and those to close; changed=true or false goes to GITHUB_OUTPUT, and the summary, which
  names only public repositories, to GITHUB_STEP_SUMMARY. What it does with each answer is ADR 19's table:
    the same pins                  nothing is written, and nothing is sent;
    a change among those with texts the list changes, in GitHub's order;
    a pin without texts            it stays out of the list, and one notice says so;
    a repository renamed           recognised by its number, it stays under the address its texts have, with
                                   one notice, until its address changes in one pull request, the list included;
    no answer, or an error         nothing is written, no notice is opened or closed, and the run fails;
    no pins, or none with texts    the list stays as it is: it is never written empty.
  A pin whose address or number is not in the form expected is refused, and the run stops: nothing is
  repaired (ADR 16).
- may-merge: with no network. It decides whether the workflow's pull request merges by itself, from the pull
  request, its files and the check runs of its head, as GitHub's REST API gives them: only when the workflow
  opened it, src/pins.toml is the only file it changes, and the two checks the main ruleset asks for are green
  on the commit the workflow pushed: Validate, from GitHub Actions, and CodeQL, the check in which GitHub's
  code scanning gives its result (ADR 20). Its exit code says what the workflow does: MERGE, NO (stays open,
  Arthur is told, the run fails), WAIT (a check has not finished: ask again) or BEHIND (main moved: it stays
  open and the next run rebuilds the branch). A green CodeQL check is not the whole of the ruleset's rule, which
  also stops the alerts too small to fail the check: GitHub refuses that merge, and the workflow says so.

A notice is an issue labelled pins, with a marker in its body. One is opened only if no issue, open or closed,
has its marker: one closed by hand is never opened again. When its case ends, the run closes it and changes its
marker to a resolved one, so that the same case, if it comes back, has its notice again.
"""
import argparse
import http.client
import json
import os
import re
import sys
import urllib.error
import urllib.request

import pins
from content import CODES, FORM, REPOSITORY, ContentError, load

# Gists are left out by the query; private repositories, by public_pins(), without a word about them.
QUERY = '''query($login: String!) {
  user(login: $login) {
    pinnedItems(first: 6, types: [REPOSITORY]) {
      nodes { __typename ... on Repository { url databaseId visibility } }
    }
  }
}'''
BRANCH = 'pins/follow-profile'  # the one branch of the workflow's pull request, rebuilt from main on every run
CHECK = 'Validate'  # the check the main ruleset requires
CHECK_APP = 'github-actions'  # the app that runs it: a check of the same name from any other is not it
SCAN = 'CodeQL'  # the check that holds the result of code scanning, named after its tool (ADR 20)
SCAN_APP = 'github-advanced-security'  # the app that writes it; the Analyze jobs, from GitHub Actions, only run the analyses
# The checks a merge waits for: (its name, its app, how a reason names it).
REQUIRED = ((CHECK, CHECK_APP, '**Validate**'), (SCAN, SCAN_APP, 'The result of code scanning (the **CodeQL** check)'))
LABEL = 'pins'
MARKER = re.compile(r'<!-- pins: (waiting \d+|renamed \d+ \S+) -->')
# The header of src/pins.toml, written again with every list.
HEADER = ('# The projects the site shows, in order: those pinned on the GitHub profile that have texts (ADR 19).\n'
          '# Only the weekly workflow writes this file: do not edit it by hand, but for the address of a renamed repository,\n'
          '# as its notice asks. Each project has its repository\'s address and the number GitHub gives it, and no text:\n'
          '# the texts are in src/content/, under the address.\n')
# may-merge's exit codes.
MERGE, NO, WAIT, BEHIND = 0, 1, 2, 3


class Refused(Exception):
    """A pin in a form that is not expected: the run stops, and nothing is written."""


# ---------- fetch ----------

def public_pins(answer):
    """The public repositories among the pins of GitHub's answer, in order, as [{'repository', 'number'}], or the
    failure, as a text that names no repository. Anything that is not a public repository is dropped unread."""
    if not isinstance(answer, dict):
        return None, 'an answer from GitHub that is not a JSON object'
    if answer.get('errors'):
        # The message of an error may name what it is about; its type is one word, such as FORBIDDEN.
        types = {str(error.get('type')) if isinstance(error, dict) else '' for error in answer['errors']}
        known = sorted(kind for kind in types if re.fullmatch('[A-Z_]+', kind))
        return None, 'GitHub returned an error (%s)' % (', '.join(known) or 'with no type')
    user = (answer.get('data') or {}).get('user')
    if not isinstance(user, dict):
        return None, 'GitHub answered with no profile'
    nodes = (user.get('pinnedItems') or {}).get('nodes')
    if not isinstance(nodes, list):
        return None, 'GitHub answered with no list of pins'
    found = [{'repository': node.get('url'), 'number': node.get('databaseId')} for node in nodes
             if isinstance(node, dict) and node.get('__typename') == 'Repository' and node.get('visibility') == 'PUBLIC']
    return found, None


def ask_github(token, login, url):
    """GitHub's answer to QUERY, or the kind of failure (OSError), which names nothing that was pinned."""
    if not url.startswith('https://'):
        raise OSError('the address of GitHub\'s API is not https')
    request = urllib.request.Request(url, json.dumps({'query': QUERY, 'variables': {'login': login}}).encode(),  # noqa: S310 -- https only, checked above
                                     {'Authorization': 'Bearer %s' % token, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 -- https only, checked above
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise OSError('GitHub returned an error (HTTP %d)' % error.code) from None
    except (OSError, ValueError, http.client.HTTPException):
        raise OSError('no answer from GitHub, or one that is not JSON') from None


def fetch(options):
    if options.answer:
        with open(options.answer, encoding='utf-8') as f:
            answer = json.load(f)
    else:
        try:
            answer = ask_github(os.environ['TOKEN'], os.environ['LOGIN'], os.environ.get('GITHUB_GRAPHQL_URL', 'https://api.github.com/graphql'))
        except OSError as error:
            answer = {'failure': str(error)}
    found, failure = (None, str(answer['failure'])) if isinstance(answer, dict) and 'failure' in answer else public_pins(answer)
    with open(options.out, 'w', encoding='utf-8') as f:
        json.dump({'failure': failure} if failure else {'pins': found}, f, indent=1)
    print('GitHub did not answer: %s.' % failure if failure else 'GitHub answered, with %d public repositories pinned.' % len(found))
    return 0


# ---------- decide ----------

def checked(found):
    """The public pins as fetch wrote them, refused if one is not in the form expected (ADR 16)."""
    problems = []
    for i, pin in enumerate(found, 1):
        address, number = pin.get('repository'), pin.get('number')
        if not isinstance(address, str) or not REPOSITORY.fullmatch(address):
            problems.append('pin %d: its address should be %s' % (i, FORM))
        if type(number) is not int or number < 1:  # type(): in Python, true is also an int
            problems.append('pin %d: its number should be a whole number above zero' % i)
    if problems:
        raise Refused('GitHub answered with a pin in a form that is not expected, and nothing was written:\n  ' + '\n  '.join(problems))
    return [{'repository': pin['repository'], 'number': pin['number']} for pin in found]


def with_texts(texts):
    """The repositories that have their texts, all of them (pins.FIELDS), in the four languages: {address in
    lowercase: the address as the language files write it}. GitHub ignores the capitals; the build does not."""
    complete = {}
    for address in texts[CODES[0]]['projects']:
        tables = [texts[code]['projects'].get(address) for code in CODES]
        if all(isinstance(table, dict) and all(isinstance(table.get(field), str) and table[field].strip() for field in pins.FIELDS)
               for table in tables):
            complete[address.casefold()] = address
    return complete


def name(address):
    return address.removeprefix('https://github.com/')


def waiting_notice(pin):
    address = pin['repository']
    marker = 'waiting %d' % pin['number']
    body = (
        '<!-- pins: %s -->\n'
        'The repository %s is pinned on the GitHub profile and has no texts in the language files, so it stays out of the '
        'site (ADR 19). It enters with the first run of the weekly workflow after its texts are merged: the week\'s, or one '
        'started by hand.\n\n'
        'To draft them, paste this into Claude Code, in this repository:\n\n'
        '```text\n'
        'Draft the texts of the project %s for the site, in the four languages, as CLAUDE.md says in "Project texts, '
        'drafted by Claude": a table [projects."%s"] in src/content/{pt,en,es,it}.toml, with %s, from what the repository '
        'shows. Ask me about what it does not show, beginning with my role. Open a pull request for me to read, and do not '
        'edit src/pins.toml.\n'
        '```\n\n'
        'This is the one notice for this repository: the workflow does not open another, and closes this one when the '
        'project enters the site or leaves the pins.\n'
    ) % (marker, address, address, address, ', '.join(pins.FIELDS))
    return {'marker': marker, 'title': 'Pinned without texts: %s' % name(address), 'body': body}


def renamed_notice(old, new, number):
    marker = 'renamed %d %s' % (number, new)
    body = (
        '<!-- pins: %s -->\n'
        'The repository pinned as %s is %s on the site: the same repository, number %d, renamed on GitHub. The site keeps '
        'the old address, which GitHub redirects, until it changes in the language files and in the list (ADR 19).\n\n'
        'To change it, paste this into Claude Code, in this repository:\n\n'
        '```text\n'
        'The repository %s was renamed to %s. In one pull request for me to read, change its address in '
        'src/content/{pt,en,es,it}.toml (the table [projects."%s"] and the links in projects of [[skills.groups]]) and in '
        'src/pins.toml, as CLAUDE.md says for a renamed repository.\n'
        '```\n\n'
        'This is the one notice for this name: the workflow does not open another, and closes this one when the address '
        'has changed or the repository leaves the pins.\n'
    ) % (marker, new, old, number, old, new, old)
    return {'marker': marker, 'title': 'Pinned repository renamed: %s to %s' % (name(old), name(new)), 'body': body}


def resolved(body):
    """The body of a notice whose case ended, with its marker changed so that it no longer counts."""
    return MARKER.sub(lambda m: '<!-- pins: resolved %s -->' % m.group(1), body, count=1)


def decide(current, answer, texts, notices):
    """What changes. current: the list (pins.load); answer: what fetch wrote; texts: the four languages
    (content.load); notices: the issues labelled pins, [{'number', 'state', 'body'}]. Returns a dict:
    failure, the text of a failure, or None; pins, the new list, or None if it stays as it is; open, the
    notices to open; close, the notices to close, [{'number', 'body', 'comment'}]; summary, its lines."""
    decision = {'failure': None, 'pins': None, 'open': [], 'close': [], 'summary': []}
    say = decision['summary'].append
    if answer.get('failure') or not isinstance(answer.get('pins'), list):
        decision['failure'] = answer.get('failure') or 'an answer without the list of the pins'
        say('GitHub did not answer: %s. The list stays as it is, and the next run tries again.' % decision['failure'])
        return decision
    found = checked(answer['pins'])
    if not found:
        say('GitHub says there are no public repositories pinned. The list stays as it is: it is never written empty.')
        return decision
    known = with_texts(texts)
    by_number = {pin['number']: pin for pin in current}
    listed, cases = [], {}
    for pin in found:
        written = known.get(pin['repository'].casefold())
        before = by_number.get(pin['number'])
        if written:
            listed.append({'repository': written, 'number': pin['number']})
        elif before and before['repository'].casefold() in known:
            listed.append({'repository': before['repository'], 'number': pin['number']})
            notice = renamed_notice(before['repository'], pin['repository'], pin['number'])
            cases[notice['marker']] = notice
        else:
            notice = waiting_notice(pin)
            cases[notice['marker']] = notice
    for key in ('repository', 'number'):
        values = [pin[key].casefold() if key == 'repository' else pin[key] for pin in listed]
        if len(set(values)) != len(values):
            raise Refused('GitHub answered with two pins for one project (by its %s), and nothing was written' % key)

    say('Pinned on the profile, in order (public repositories only):')
    decision['summary'] += ['%d. %s' % (i, pin['repository']) for i, pin in enumerate(found, 1)]
    if not listed:
        say('None of them has texts. The list stays as it is: it is never written empty.')
    elif listed == current:
        say('The list is the same as on main: nothing changes, and nothing is sent.')
    else:
        decision['pins'] = listed
        say('The list changes, through a pull request.')

    seen = set()
    open_issues = {}
    for issue in notices:
        found_marker = MARKER.search(issue.get('body') or '')
        if found_marker:
            seen.add(found_marker.group(1))
            if issue.get('state') == 'OPEN':
                open_issues[found_marker.group(1)] = issue
    decision['open'] = [notice for marker, notice in cases.items() if marker not in seen]
    over = 'The weekly run found this case over (the project entered the site, its address changed, or it left the pins): closed.'
    decision['close'] = [{'number': issue['number'], 'body': resolved(issue['body']), 'comment': over}
                         for marker, issue in open_issues.items() if marker not in cases]
    for notice in cases.values():
        say('Notice: %s%s' % (notice['title'], '' if notice['marker'] in seen else ' (opened by this run)'))
    for issue in decision['close']:
        say('Notice closed, its case over: #%d' % issue['number'])
    return decision


def toml_text(listed):
    """src/pins.toml for these pins, in this order, with its header."""
    return HEADER + ''.join('\n[[pins]]\nrepository = "%s"\nnumber = %d\n' % (pin['repository'], pin['number']) for pin in listed)


def pull_request_body(current, listed):
    """The body of the pull request: what entered, left or moved, by address."""
    before = [pin['repository'] for pin in current]
    after = [pin['repository'] for pin in listed]
    lines = ['The pins of the GitHub profile changed, and this changes the list of the projects the site shows, '
             '`src/pins.toml`, and nothing else (ADR 19).', '']
    lines += ['- Enters: %s' % address for address in after if address not in before]
    lines += ['- Leaves: %s' % address for address in before if address not in after]
    common_before = [address for address in before if address in after]
    common_after = [address for address in after if address in before]
    if common_before != common_after:
        lines.append('- New order: %s' % ', '.join(after))
    lines += ['', 'It merges by itself when the workflow opened it, `src/pins.toml` is the only file it changes, and **Validate** '
              'and the result of code scanning (the **CodeQL** check) are green. Otherwise it stays open, and the workflow says '
              'why here.']
    return '\n'.join(lines) + '\n'


def write(path, text):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def report(lines):
    print('\n'.join(lines))
    target = os.environ.get('GITHUB_STEP_SUMMARY')
    if target:
        with open(target, 'a', encoding='utf-8') as f:
            f.write('### The pins\n\n' + '\n'.join(lines) + '\n')


def output(key, value):
    target = os.environ.get('GITHUB_OUTPUT')
    if target:
        with open(target, 'a', encoding='utf-8') as f:
            f.write('%s=%s\n' % (key, value))


def run_decide(options):
    with open(options.answer, encoding='utf-8') as f:
        answer = json.load(f)
    with open(options.notices, encoding='utf-8') as f:
        notices = json.load(f)
    current = pins.load(options.pins)
    try:
        decision = decide(current, answer, load(options.content), notices)
    except Refused as error:
        report([str(error)])
        return 1
    if decision['pins'] is not None:
        write(options.pins, toml_text(decision['pins']))
        pins.load(options.pins)  # the list written is one the build reads: refused here, if not
        write(os.path.join(options.out, 'pull-request.md'), pull_request_body(current, decision['pins']))
    for i, notice in enumerate(decision['open'], 1):
        write(os.path.join(options.out, 'open', str(i), 'title'), notice['title'])
        write(os.path.join(options.out, 'open', str(i), 'body.md'), notice['body'])
    for issue in decision['close']:
        write(os.path.join(options.out, 'close', str(issue['number']), 'body.md'), issue['body'])
        write(os.path.join(options.out, 'close', str(issue['number']), 'comment.md'), issue['comment'])
    output('changed', 'true' if decision['pins'] is not None else 'false')
    report(decision['summary'])
    return 1 if decision['failure'] else 0


# ---------- may-merge ----------

def may_merge(pull, files, runs, app_login, pushed, base, main, final=False):
    """Whether the workflow's pull request merges by itself (ADR 19): (MERGE, NO, WAIT or BEHIND, the reason).
    pull: the pull request; files: its files; runs: the check runs of its head, as the REST API gives them;
    app_login: the App's login; pushed: the commit the workflow pushed; base: the commit of main it was made on;
    main: main's commit now; final: the last time it is asked, when a check still running is a no.
    Each check of REQUIRED counts only from its own app and on the commit pushed, and its latest run is the one
    read. One that ended without success is a no at once, whatever the other does; a neutral one too, which is
    how code scanning says that it could not compare the pull request with main."""
    opener = (pull.get('user') or {}).get('login')
    if opener != app_login:
        return NO, 'The workflow did not open this pull request (%s did): it does not merge by itself.' % opener
    head, target = pull.get('head') or {}, pull.get('base') or {}
    if head.get('ref') != BRANCH or (head.get('repo') or {}).get('full_name') != (target.get('repo') or {}).get('full_name') \
            or target.get('ref') != 'main' or pull.get('state') != 'open':
        return NO, 'This pull request is not the workflow\'s, open from %s into main: it does not merge by itself.' % BRANCH
    changed = sorted({f.get('filename') for f in files} | {f['previous_filename'] for f in files if f.get('previous_filename')})
    if changed != [pins.FILE] or len(files) != 1:
        return NO, 'This pull request changes more than %s (%s): it does not merge by itself.' % (pins.FILE, ', '.join(map(str, changed)))
    if head.get('sha') != pushed:
        return NO, 'Something was pushed to this pull request after the workflow: it does not merge by itself.'
    if base != main:
        return BEHIND, 'main moved after this branch was made from it, so it is behind: the next run makes it again.'
    unfinished = []
    for check, app, label in REQUIRED:
        found = [run for run in runs if run.get('name') == check and (run.get('app') or {}).get('slug') == app
                 and run.get('head_sha') == pushed]
        latest = max(found, key=lambda run: run.get('id', 0)) if found else {}
        if latest.get('status') != 'completed':
            unfinished.append(label)
        elif latest.get('conclusion') != 'success':
            return NO, '%s ended with %s: this pull request stays open.' % (label, latest.get('conclusion'))
    if unfinished and final:
        return NO, '%s did not finish in time: this pull request stays open.' % unfinished[0]
    if unfinished:
        return WAIT, '%s has not finished.' % unfinished[0]
    return MERGE, ('Opened by the workflow, changing only %s, with **Validate** and the result of code scanning green: '
                   'it merges by itself.' % pins.FILE)


def run_may_merge(options):
    parts = []
    for path in (options.pull, options.files, options.checks):
        with open(path, encoding='utf-8') as f:
            parts.append(json.load(f))
    pull, files, checks = parts
    code, reason = may_merge(pull, files, checks.get('check_runs', []), options.app, options.pushed, options.base, options.main, options.final)
    write(options.out, reason + '\n')
    if code != WAIT:
        report([reason])
    else:
        print(reason)
    return code


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    commands = parser.add_subparsers(dest='command', required=True)
    fetching = commands.add_parser('fetch', help='read the pins from GitHub (TOKEN, LOGIN), keep the public ones')
    fetching.add_argument('--out', required=True)
    fetching.add_argument('--answer', help='a forged answer of GitHub, read instead of asking it (the tests)')
    deciding = commands.add_parser('decide', help='decide the list and the notices, with no network')
    deciding.add_argument('--answer', required=True, help='what fetch wrote')
    deciding.add_argument('--notices', required=True, help='the issues labelled pins, from gh issue list --json number,state,body')
    deciding.add_argument('--out', required=True)
    deciding.add_argument('--pins', default=pins.FILE)
    deciding.add_argument('--content', default=os.path.join('src', 'content'))
    merging = commands.add_parser('may-merge', help='decide whether the pull request merges by itself, with no network')
    for option in ('pull', 'files', 'checks', 'app', 'pushed', 'base', 'main', 'out'):
        merging.add_argument('--' + option, required=True)
    merging.add_argument('--final', action='store_true', help='the last time it is asked: a check still running is a no')
    options = parser.parse_args(argv)
    try:
        return {'fetch': fetch, 'decide': run_decide, 'may-merge': run_may_merge}[options.command](options)
    except ContentError as error:
        report(['The texts or the list have a problem, and nothing was written: %s' % error])
        return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
