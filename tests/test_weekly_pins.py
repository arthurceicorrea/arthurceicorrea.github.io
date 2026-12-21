"""The weekly run (ADR 19): ci/weekly_pins.py against forged answers of GitHub, and the workflow that calls it,
.github/workflows/pins.yml, without the network.

The projects are those of tests/projects.py, forged-owner/project-one to project-six, with their texts added to a
copy of the language files; project-seven and the renamed ones have none. No test names a repository pinned today.
Each case of ADR 19's table is seen in a first week and in a second, with the notices the first one opened: the
second opens none. What merges by itself is tested as a rule, one condition at a time.

It does not need the built site, nor Chrome.

Usage: python -m pytest tests/test_weekly_pins.py
"""
import json
import os
import re
import sys

import pytest
import yaml

import helpers
import projects

sys.path.insert(0, os.path.join(helpers.REPO, 'ci'))
import pins
import weekly_pins
from content import load

SENTINEL = 'sentinelhidden'  # in the names of the private repositories and gists: it must be in nothing written
WORKFLOW = os.path.join(helpers.REPO, '.github', 'workflows', 'pins.yml')


def number(name):
    return 1 + projects.NAMES.index(name) if name in projects.NAMES else 7


def listed(*names):
    return [{'repository': projects.address(name), 'number': number(name)} for name in names]


def node(name, visibility='PUBLIC', typename='Repository', url=None, database_id=None):
    return {'__typename': typename, 'url': url or projects.address(name), 'visibility': visibility,
            'databaseId': database_id if database_id is not None else number(name)}


def graphql(*nodes):
    return {'data': {'user': {'pinnedItems': {'nodes': list(nodes)}}}}


HIDDEN = (node('x', visibility='PRIVATE', url='https://github.com/forged-owner/%s-private' % SENTINEL, database_id=90),
          node('x', visibility='INTERNAL', url='https://github.com/forged-owner/%s-internal' % SENTINEL, database_id=91),
          {'__typename': 'Gist', 'url': 'https://gist.github.com/%s-gist' % SENTINEL, 'databaseId': 92, 'visibility': 'PUBLIC'},
          {'__typename': 'Repository', 'url': 'https://github.com/forged-owner/%s-unknown' % SENTINEL, 'databaseId': 93})


def answer_of(*names_or_nodes):
    """What fetch writes for these pins: a forged answer of GitHub, through public_pins()."""
    found, failure = weekly_pins.public_pins(graphql(*(n if isinstance(n, dict) else node(n) for n in names_or_nodes)))
    assert failure is None
    return {'pins': found}


@pytest.fixture(scope='module')
def texts(tmp_path_factory):
    return load(projects.content_folder(str(tmp_path_factory.mktemp('texts') / 'content')))


@pytest.fixture(scope='module')
def content_folder(tmp_path_factory):
    return projects.content_folder(str(tmp_path_factory.mktemp('folder') / 'content'))


# ---------- the list ----------

def test_same_pins_change_nothing(texts):
    decision = weekly_pins.decide(listed('one', 'two', 'three'), answer_of('one', 'two', 'three'), texts, [])
    assert decision['pins'] is None and not decision['open'] and not decision['close'] and not decision['failure'], decision


@pytest.mark.parametrize('before, after', [
    (('one', 'two', 'three'), ('three', 'one', 'two')),  # reordered
    (('one', 'two', 'three'), ('one', 'three')),  # one unpinned
    (('one', 'two'), ('one', 'four', 'two')),  # one pinned, with its texts
    (('one',), ('six', 'five', 'four', 'three', 'two', 'one')),  # six, the most a profile has
], ids=['reordered', 'unpinned', 'pinned-with-texts', 'six'])
def test_a_change_among_projects_with_texts_gives_the_list_in_githubs_order(texts, before, after):
    decision = weekly_pins.decide(listed(*before), answer_of(*after), texts, [])
    assert decision['pins'] == listed(*after) and not decision['open'], decision


def test_address_with_other_capitals_is_written_as_the_texts_have_it(texts):
    """GitHub ignores the capitals of an address; the build finds the texts by the address as the files write it."""
    shouted = node('two', url=projects.address('two').replace('forged-owner/project', 'Forged-Owner/Project'))
    decision = weekly_pins.decide(listed('one'), answer_of('one', shouted), texts, [])
    assert decision['pins'] == listed('one', 'two'), decision


def test_written_list_is_the_one_the_build_reads(tmp_path):
    path = tmp_path / 'pins.toml'
    path.write_text(weekly_pins.toml_text(listed('three', 'one')), encoding='utf-8')
    assert pins.load(path) == listed('three', 'one')


def test_written_list_keeps_the_form_of_src_pins_toml():
    """The same list is written byte for byte as src/pins.toml has it: a run that changes nothing writes nothing new."""
    with open(os.path.join(helpers.REPO, 'src', 'pins.toml'), encoding='utf-8', newline='') as f:
        written = f.read()
    assert weekly_pins.toml_text(pins.load(os.path.join(helpers.REPO, 'src', 'pins.toml'))) == written


def test_project_without_one_of_its_texts_waits(tmp_path):
    """Texts without one of their fields pass ci/content.py, which compares the languages, and not the build: the pin waits."""
    folder = projects.content_folder(str(tmp_path / 'content'), lambda code: projects.table('one', code) + projects.table('seven', code, leave_out='role'))
    decision = weekly_pins.decide(listed('one'), answer_of('one', 'seven'), load(folder), [])
    assert decision['pins'] is None and [n['marker'] for n in decision['open']] == ['waiting 7'], decision


def test_pin_twice_for_one_project_is_refused(texts):
    with pytest.raises(weekly_pins.Refused):
        weekly_pins.decide(listed('one'), answer_of('one', node('one', database_id=50)), texts, [])


@pytest.mark.parametrize('pin', [
    {'repository': 'https://github.com/forged-owner/project-one/tree/main', 'number': 1},
    {'repository': 'http://github.com/forged-owner/project-one', 'number': 1},
    {'repository': 'https://github.com/forged-owner/project-one', 'number': 0},
    {'repository': 'https://github.com/forged-owner/project-one', 'number': True},
    {'repository': 'https://github.com/forged-owner/project-one', 'number': '1'},
    {'repository': None, 'number': 1},
], ids=['address-with-path', 'http', 'number-zero', 'number-true', 'number-text', 'no-address'])
def test_pin_in_another_form_is_refused_and_not_repaired(texts, pin):
    with pytest.raises(weekly_pins.Refused, match='nothing was written'):
        weekly_pins.decide(listed('one'), {'pins': [pin]}, texts, [])


# ---------- what GitHub may fail to say ----------

@pytest.mark.parametrize('answer', [
    {'failure': 'no answer from GitHub, or one that is not JSON'},
    {'failure': 'GitHub returned an error (HTTP 502)'},
    {},
], ids=['no-answer', 'http-error', 'nothing'])
def test_no_answer_changes_nothing_and_touches_no_notice(texts, answer):
    notices = [{'number': 4, 'state': 'OPEN', 'body': weekly_pins.waiting_notice(listed('six')[0])['body']}]
    decision = weekly_pins.decide(listed('one'), answer, texts, notices)
    assert decision['failure'] and decision['pins'] is None and not decision['open'] and not decision['close'], decision


def test_no_pins_changes_nothing_and_touches_no_notice(texts):
    notices = [{'number': 4, 'state': 'OPEN', 'body': weekly_pins.waiting_notice(listed('six')[0])['body']}]
    decision = weekly_pins.decide(listed('one'), answer_of(), texts, notices)
    assert not decision['failure'] and decision['pins'] is None and not decision['open'] and not decision['close'], decision


def test_no_pin_with_texts_keeps_the_list_and_still_gives_the_notice(texts):
    decision = weekly_pins.decide(listed('one'), answer_of('seven'), texts, [])
    assert decision['pins'] is None and [n['marker'] for n in decision['open']] == ['waiting 7'], decision


@pytest.mark.parametrize('answer, kind', [
    ({'errors': [{'type': 'NOT_FOUND', 'message': 'Could not resolve %s' % SENTINEL}]}, 'NOT_FOUND'),
    ({'errors': [{'message': 'about %s' % SENTINEL}]}, 'with no type'),
    ({'data': {'user': None}}, 'no profile'),
    ({'data': {'user': {'pinnedItems': None}}}, 'no list'),
    ([], 'not a JSON object'),
], ids=['error', 'error-without-type', 'no-profile', 'no-list', 'not-an-object'])
def test_failure_of_github_says_its_kind_and_names_nothing(answer, kind):
    found, failure = weekly_pins.public_pins(answer)
    assert found is None and kind in failure and SENTINEL not in failure


# ---------- the notices ----------

def test_pin_without_texts_waits_with_one_notice_in_the_first_week_and_none_in_the_second(texts):
    first = weekly_pins.decide(listed('one'), answer_of('one', 'seven'), texts, [])
    assert first['pins'] is None, 'a pin without texts entered the list: %s' % first['pins']
    assert [n['marker'] for n in first['open']] == ['waiting 7'], first['open']
    notice = first['open'][0]
    assert 'project-seven' in notice['title'] and '<!-- pins: waiting 7 -->' in notice['body']
    assert 'Draft the texts of the project %s' % projects.address('seven') in notice['body'] and 'CLAUDE.md' in notice['body']
    second = weekly_pins.decide(listed('one'), answer_of('one', 'seven'), texts, [{'number': 8, 'state': 'OPEN', 'body': notice['body']}])
    assert second['pins'] is None and not second['open'] and not second['close'], second


def test_notice_closed_by_hand_is_not_opened_again(texts):
    body = weekly_pins.waiting_notice(listed('seven')[0])['body']
    decision = weekly_pins.decide(listed('one'), answer_of('one', 'seven'), texts, [{'number': 8, 'state': 'CLOSED', 'body': body}])
    assert not decision['open'] and not decision['close'], decision


def test_notice_is_closed_when_its_project_enters(texts):
    """project-six has texts: its notice, opened when it had none, is closed in the run that puts it in the list."""
    body = weekly_pins.waiting_notice(listed('six')[0])['body']
    decision = weekly_pins.decide(listed('one'), answer_of('one', 'six'), texts, [{'number': 8, 'state': 'OPEN', 'body': body}])
    assert decision['pins'] == listed('one', 'six') and [c['number'] for c in decision['close']] == [8], decision
    assert weekly_pins.MARKER.search(decision['close'][0]['body']) is None, 'the closed notice keeps a marker that counts'


def test_notice_is_closed_when_its_repository_leaves_the_pins(texts):
    body = weekly_pins.waiting_notice(listed('seven')[0])['body']
    decision = weekly_pins.decide(listed('one'), answer_of('one'), texts, [{'number': 8, 'state': 'OPEN', 'body': body}])
    assert [c['number'] for c in decision['close']] == [8] and not decision['open'], decision


def test_case_that_comes_back_after_its_notice_was_closed_by_the_run_has_its_notice_again(texts):
    body = weekly_pins.resolved(weekly_pins.waiting_notice(listed('seven')[0])['body'])
    decision = weekly_pins.decide(listed('one'), answer_of('one', 'seven'), texts, [{'number': 8, 'state': 'CLOSED', 'body': body}])
    assert [n['marker'] for n in decision['open']] == ['waiting 7'], decision


def test_notice_of_another_issue_is_not_closed(texts):
    """An issue labelled pins with no marker, or a marker of a case that holds, stays as it is."""
    holds = weekly_pins.waiting_notice(listed('seven')[0])['body']
    notices = [{'number': 3, 'state': 'OPEN', 'body': 'A question about the pins.'}, {'number': 8, 'state': 'OPEN', 'body': holds}]
    decision = weekly_pins.decide(listed('one'), answer_of('one', 'seven'), texts, notices)
    assert not decision['close'] and not decision['open'], decision


# ---------- a repository renamed ----------

RENAMED = 'https://github.com/forged-owner/project-one-renamed'


def test_renamed_repository_stays_under_its_old_address_with_one_notice(texts):
    """Recognised by its number: the list keeps the address that has the texts, and GitHub redirects it."""
    first = weekly_pins.decide(listed('one', 'two'), answer_of(node('one', url=RENAMED), 'two'), texts, [])
    assert first['pins'] is None, 'a renamed repository changed the list: %s' % first['pins']
    assert [n['marker'] for n in first['open']] == ['renamed 1 %s' % RENAMED], first['open']
    body = first['open'][0]['body']
    assert projects.address('one') in body and RENAMED in body and 'src/pins.toml' in body
    second = weekly_pins.decide(listed('one', 'two'), answer_of(node('one', url=RENAMED), 'two'), texts,
                                [{'number': 9, 'state': 'OPEN', 'body': body}])
    assert second['pins'] is None and not second['open'] and not second['close'], second


def test_renamed_repository_moved_in_reordered_pins_keeps_its_old_address(texts):
    decision = weekly_pins.decide(listed('one', 'two'), answer_of('two', node('one', url=RENAMED)), texts, [])
    assert decision['pins'] == listed('two', 'one'), decision


def test_renamed_notice_is_closed_once_the_address_changed(texts):
    """After the pull request that changes the address in the texts and in the list, the list is the same, and the notice closes."""
    body = weekly_pins.renamed_notice(projects.address('one'), projects.address('two'), 2)['body']
    decision = weekly_pins.decide(listed('two'), answer_of('two'), texts, [{'number': 9, 'state': 'OPEN', 'body': body}])
    assert decision['pins'] is None and [c['number'] for c in decision['close']] == [9], decision


def test_repository_renamed_again_has_a_notice_of_its_own(texts):
    old = weekly_pins.renamed_notice(projects.address('one'), RENAMED, 1)['body']
    again = RENAMED + '-again'
    decision = weekly_pins.decide(listed('one'), answer_of(node('one', url=again)), texts, [{'number': 9, 'state': 'OPEN', 'body': old}])
    assert [n['marker'] for n in decision['open']] == ['renamed 1 %s' % again] and [c['number'] for c in decision['close']] == [9], decision


# ---------- private repositories and gists ----------

def test_private_repositories_and_gists_are_dropped_as_the_answer_arrives():
    found, failure = weekly_pins.public_pins(graphql(node('one'), *HIDDEN, node('two')))
    assert failure is None and found == listed('one', 'two')


def run(argv, capsys):
    code = weekly_pins.main(argv)
    out, err = capsys.readouterr()
    return code, out + err


@pytest.mark.parametrize('week', [1, 2])
def test_nothing_of_a_private_repository_or_a_gist_is_written_or_printed(tmp_path, content_folder, capsys, monkeypatch, week):
    """The whole run, fetch and decide, on a forged answer with a private repository, an internal one and a gist among
    pins that change the list and one without texts: their names are in no file it writes and in nothing it prints."""
    summary = tmp_path / 'summary.md'
    monkeypatch.setenv('GITHUB_STEP_SUMMARY', str(summary))
    monkeypatch.setenv('GITHUB_OUTPUT', str(tmp_path / 'output'))
    (tmp_path / 'github.json').write_text(json.dumps(graphql(*HIDDEN[:2], node('two'), HIDDEN[2], node('seven'), node('one'), HIDDEN[3])), encoding='utf-8')
    notices = [] if week == 1 else [{'number': 8, 'state': 'OPEN', 'body': weekly_pins.waiting_notice(listed('seven')[0])['body']}]
    (tmp_path / 'notices.json').write_text(json.dumps(notices), encoding='utf-8')
    projects.pins_file(tmp_path / 'pins.toml', ['one'])
    said = run(['fetch', '--answer', str(tmp_path / 'github.json'), '--out', str(tmp_path / 'answer.json')], capsys)
    decided = run(['decide', '--answer', str(tmp_path / 'answer.json'), '--notices', str(tmp_path / 'notices.json'),
                   '--out', str(tmp_path / 'out'), '--pins', str(tmp_path / 'pins.toml'), '--content', content_folder], capsys)
    assert said[0] == 0 and decided[0] == 0, said[1] + decided[1]
    assert pins.load(tmp_path / 'pins.toml') == listed('two', 'one')
    written = {str(path): path.read_text(encoding='utf-8') for path in tmp_path.rglob('*') if path.is_file() and path.name != 'github.json'}
    assert (week == 1) == any('/open/' in path.replace('\\', '/') for path in written), sorted(written)
    named = [path for path, text in written.items() if SENTINEL in text] + (['the output of the run'] if SENTINEL in said[1] + decided[1] else [])
    assert not named, 'a private repository or a gist is named in: %s' % named


def test_run_that_changes_nothing_writes_nothing(tmp_path, content_folder, capsys, monkeypatch):
    monkeypatch.setenv('GITHUB_OUTPUT', str(tmp_path / 'output'))
    (tmp_path / 'answer.json').write_text(json.dumps(answer_of('one', 'two')), encoding='utf-8')
    (tmp_path / 'notices.json').write_text('[]', encoding='utf-8')
    before = projects.pins_file(tmp_path / 'pins.toml', ['one', 'two'])
    before.write_text(weekly_pins.toml_text(listed('one', 'two')), encoding='utf-8')
    stamp = before.stat().st_mtime_ns
    code, _ = run(['decide', '--answer', str(tmp_path / 'answer.json'), '--notices', str(tmp_path / 'notices.json'),
                   '--out', str(tmp_path / 'out'), '--pins', str(before), '--content', content_folder], capsys)
    assert code == 0 and before.stat().st_mtime_ns == stamp and not (tmp_path / 'out').exists()
    assert (tmp_path / 'output').read_text(encoding='utf-8') == 'changed=false\n'


@pytest.mark.parametrize('answer, code', [
    ({'failure': 'no answer from GitHub, or one that is not JSON'}, 1),
    ({'pins': []}, 0),
    ({'pins': [{'repository': projects.address('seven'), 'number': 7}]}, 0),
    ({'pins': [{'repository': 'https://github.com/forged-owner/project-one/extra', 'number': 1}]}, 1),
], ids=['no-answer', 'no-pins', 'none-with-texts', 'refused'])
def test_list_is_never_written_empty_nor_when_github_fails(tmp_path, content_folder, capsys, monkeypatch, answer, code):
    monkeypatch.setenv('GITHUB_OUTPUT', str(tmp_path / 'output'))
    (tmp_path / 'answer.json').write_text(json.dumps(answer), encoding='utf-8')
    (tmp_path / 'notices.json').write_text('[]', encoding='utf-8')
    path = projects.pins_file(tmp_path / 'pins.toml', ['one', 'two'])
    before = path.read_bytes()
    found, said = run(['decide', '--answer', str(tmp_path / 'answer.json'), '--notices', str(tmp_path / 'notices.json'),
                       '--out', str(tmp_path / 'out'), '--pins', str(path), '--content', content_folder], capsys)
    assert found == code, said
    assert path.read_bytes() == before and not (tmp_path / 'out' / 'pull-request.md').exists()


def test_pull_request_body_says_what_entered_left_and_moved():
    body = weekly_pins.pull_request_body(listed('one', 'two', 'three'), listed('three', 'one', 'four'))
    assert '- Enters: %s' % projects.address('four') in body and '- Leaves: %s' % projects.address('two') in body
    assert '- New order: ' in body and 'merges by itself' in body


# ---------- what merges by itself ----------

APP = 'forged-pins[bot]'
PUSHED, BASE = 'a' * 40, 'b' * 40


def pull_request(**changes):
    pull = {'state': 'open', 'user': {'login': APP},
            'head': {'ref': weekly_pins.BRANCH, 'sha': PUSHED, 'repo': {'full_name': 'forged-owner/site'}},
            'base': {'ref': 'main', 'repo': {'full_name': 'forged-owner/site'}}}
    for key, value in changes.items():
        part, _, field = key.partition('__')
        if field:
            pull[part] = dict(pull[part], **{field: value})
        else:
            pull[part] = value
    return pull


def validate(conclusion='success', status='completed', app='github-actions', sha=PUSHED, number=10, name='Validate'):
    return {'id': number, 'name': name, 'status': status, 'conclusion': conclusion, 'head_sha': sha, 'app': {'slug': app}}


def scan(conclusion='success', status='completed', app='github-advanced-security', sha=PUSHED, number=20, name='CodeQL'):
    """The check in which code scanning gives its result, as GitHub writes it on a pull request (ADR 20)."""
    return validate(conclusion, status, app, sha, number, name)


ONLY_THE_LIST = [{'filename': 'src/pins.toml', 'status': 'modified'}]
GREEN = [validate(), scan()]
# The jobs that run the analyses, from GitHub Actions: they say that CodeQL ran, not what it found.
ANALYSES = [validate(name='Analyze (%s)' % language, number=30 + i) for i, language in enumerate(('actions', 'javascript-typescript', 'python'))]


def verdict(pull=None, files=ONLY_THE_LIST, runs=GREEN, main=BASE, final=False):
    return weekly_pins.may_merge(pull or pull_request(), files, runs, APP, PUSHED, BASE, main, final)[0]


def test_pull_request_of_the_workflow_with_only_the_list_and_both_checks_green_merges():
    assert verdict() == weekly_pins.MERGE


@pytest.mark.parametrize('files', [
    ONLY_THE_LIST + [{'filename': 'src/content/en.toml', 'status': 'modified'}],
    [{'filename': 'src/content/en.toml', 'status': 'modified'}],
    [{'filename': 'src/pins.toml', 'status': 'renamed', 'previous_filename': 'src/other.toml'}],
    ONLY_THE_LIST + [{'filename': '.github/workflows/pins.yml', 'status': 'modified'}],
    [],
], ids=['the-list-and-a-text', 'a-text-only', 'renamed-into-the-list', 'the-list-and-a-workflow', 'no-file'])
def test_pull_request_with_any_file_besides_the_list_does_not_merge(files):
    assert verdict(files=files) == weekly_pins.NO


@pytest.mark.parametrize('pull', [
    pull_request(user={'login': 'arthurceicorrea'}),
    pull_request(user={'login': 'dependabot[bot]'}),
    pull_request(head__ref='claude/some-branch'),
    pull_request(head__repo={'full_name': 'someone/fork'}),
    pull_request(base__ref='other'),
    pull_request(state='closed'),
    pull_request(head__sha='c' * 40),
], ids=['opened-by-the-owner', 'opened-by-another-bot', 'another-branch', 'from-a-fork', 'into-another-branch', 'closed', 'pushed-after'])
def test_pull_request_the_workflow_did_not_open_as_it_is_does_not_merge(pull):
    assert verdict(pull=pull) == weekly_pins.NO


@pytest.mark.parametrize('runs, expected', [
    ([validate('failure')], weekly_pins.NO),
    ([validate('cancelled')], weekly_pins.NO),
    ([validate(None, 'in_progress')], weekly_pins.WAIT),
    ([], weekly_pins.WAIT),
    ([validate(app='forged-pins')], weekly_pins.WAIT),
    ([validate(sha='c' * 40)], weekly_pins.WAIT),
    ([validate(name='Audit dependencies')], weekly_pins.WAIT),
    ([validate(number=10), validate('failure', number=11)], weekly_pins.NO),
    ([validate('failure', number=10), validate(number=11)], weekly_pins.MERGE),
], ids=['red', 'cancelled', 'running', 'not-started', 'from-another-app', 'on-another-commit', 'another-check',
        'green-then-red', 'red-then-green'])
def test_pull_request_merges_only_with_validate_from_github_actions_green_on_its_head(runs, expected):
    assert verdict(runs=runs + [scan()]) == expected


@pytest.mark.parametrize('runs, expected', [
    ([], weekly_pins.WAIT),
    ([scan(None, 'queued')], weekly_pins.WAIT),
    ([scan(None, 'in_progress')], weekly_pins.WAIT),
    ([scan('failure')], weekly_pins.NO),
    ([scan('neutral')], weekly_pins.NO),
    ([scan('action_required')], weekly_pins.NO),
    ([scan()], weekly_pins.MERGE),
    ([scan(app='github-actions')], weekly_pins.WAIT),
    ([scan(app='forged-pins')], weekly_pins.WAIT),
    ([scan('failure'), scan(app='github-actions', number=21)], weekly_pins.NO),
    ([scan(sha='c' * 40)], weekly_pins.WAIT),
    (ANALYSES, weekly_pins.WAIT),
    ([scan(name='Code scanning results')], weekly_pins.WAIT),
    ([scan(number=20), scan('failure', number=21)], weekly_pins.NO),
    ([scan('neutral', number=20), scan(number=21)], weekly_pins.MERGE),
], ids=['missing', 'queued', 'running', 'red', 'neutral', 'action-required', 'green', 'from-github-actions', 'from-another-app',
        'red-with-a-green-one-from-another-app', 'on-another-commit', 'only-the-analyses', 'under-another-name',
        'green-then-red', 'neutral-then-green'])
def test_pull_request_merges_only_with_code_scanning_from_github_green_on_its_head(runs, expected):
    assert verdict(runs=[validate()] + runs) == expected


@pytest.mark.parametrize('runs, expected, words', [
    ([validate('failure'), scan(None, 'in_progress')], weekly_pins.NO, '**Validate** ended with failure'),
    ([validate(None, 'in_progress'), scan('failure')], weekly_pins.NO, '**CodeQL** check) ended with failure'),
    ([validate(None, 'in_progress'), scan('neutral')], weekly_pins.NO, '**CodeQL** check) ended with neutral'),
    ([validate(None, 'in_progress'), scan()], weekly_pins.WAIT, '**Validate** has not finished'),
    ([validate()], weekly_pins.WAIT, '**CodeQL** check) has not finished'),
], ids=['validate-red-scan-running', 'scan-red-validate-running', 'scan-neutral-validate-running', 'validate-running', 'scan-missing'])
def test_check_that_failed_is_a_no_at_once_and_the_reason_names_it(runs, expected, words):
    code, reason = weekly_pins.may_merge(pull_request(), ONLY_THE_LIST, runs, APP, PUSHED, BASE, BASE)
    assert code == expected and words in reason, reason


@pytest.mark.parametrize('runs, words', [
    ([validate(None, 'queued'), scan()], '**Validate** did not finish in time'),
    ([validate(), scan(None, 'queued')], '**CodeQL** check) did not finish in time'),
    ([validate()], '**CodeQL** check) did not finish in time'),
], ids=['validate', 'scan', 'scan-missing'])
def test_check_that_never_finishes_is_a_no_the_last_time(runs, words):
    code, reason = weekly_pins.may_merge(pull_request(), ONLY_THE_LIST, runs, APP, PUSHED, BASE, BASE, final=True)
    assert code == weekly_pins.NO and words in reason, reason


def test_branch_behind_main_waits_for_the_next_run():
    assert verdict(main='d' * 40) == weekly_pins.BEHIND


def test_may_merge_command_says_with_its_exit_code(tmp_path, capsys):
    paths = {}
    for key, value in (('pull', pull_request()), ('files', ONLY_THE_LIST + [{'filename': 'README.md'}]), ('checks', {'check_runs': GREEN})):
        paths[key] = tmp_path / (key + '.json')
        paths[key].write_text(json.dumps(value), encoding='utf-8')
    argv = ['may-merge', '--pull', str(paths['pull']), '--files', str(paths['files']), '--checks', str(paths['checks']), '--app', APP,
            '--pushed', PUSHED, '--base', BASE, '--main', BASE, '--out', str(tmp_path / 'verdict.md')]
    code, _ = run(argv, capsys)
    assert code == weekly_pins.NO and 'README.md' in (tmp_path / 'verdict.md').read_text(encoding='utf-8')


# ---------- the workflow ----------

@pytest.fixture(scope='module')
def workflow():
    with open(WORKFLOW, encoding='utf-8') as f:
        return yaml.safe_load(f)


def steps(workflow):
    return [step for job in workflow['jobs'].values() for step in job['steps']]


def step(workflow, words):
    found = [s for s in steps(workflow) if words in s.get('run', '')]
    assert len(found) == 1, 'pins.yml should have one step that runs %r, and has %d' % (words, len(found))
    return found[0]


def test_workflow_runs_every_week_and_by_hand(workflow):
    triggers = workflow.get('on', workflow.get(True))  # YAML 1.1 reads the key on as true
    assert set(triggers) == {'schedule', 'workflow_dispatch'} and len(triggers['schedule']) == 1, triggers


def test_workflow_uses_the_apps_key_only_on_main(workflow):
    for name, job in workflow['jobs'].items():
        assert job.get('environment') == 'github-pins' and job.get('if') == "github.ref == 'refs/heads/main'", name


def test_workflows_own_token_may_do_only_what_adr_19_leaves_to_it(workflow):
    assert workflow['permissions'] == {'contents': 'read', 'issues': 'write', 'pull-requests': 'read', 'checks': 'read', 'actions': 'write'}
    assert all('permissions' not in job for job in workflow['jobs'].values())


def test_apps_token_may_write_contents_and_pull_requests_and_nothing_else(workflow):
    made = [s for s in steps(workflow) if s.get('uses', '').startswith('actions/create-github-app-token@')]
    assert len(made) == 1
    asked = {key: value for key, value in made[0]['with'].items() if key.startswith('permission-')}
    assert asked == {'permission-contents': 'write', 'permission-pull-requests': 'write'}, asked


def test_apps_token_reaches_only_the_steps_that_read_push_open_and_merge(workflow):
    holding = sorted(s['name'] for s in steps(workflow) if 'steps.app.outputs.token' in json.dumps(s.get('env', {})))
    assert all('steps.app.outputs.token' not in json.dumps({k: v for k, v in s.items() if k != 'env'}) for s in steps(workflow))
    assert holding == sorted([
        'Read the pins (only the public repositories are kept)',
        "Close the workflow's pull request, if the pins are the same as on main again",
        'Commit the list, as the owner, and push its branch',
        'Open the pull request, or update the one already open',
        'Merge, with the App',
    ]), holding


def test_workflow_decides_nothing_itself(workflow):
    for words in ('weekly_pins.py fetch', 'weekly_pins.py decide', 'weekly_pins.py may-merge'):
        step(workflow, words)
    assert step(workflow, 'gh pr merge')['if'] == "steps.verdict.outcome == 'success' && steps.verdict.outputs.code == '0'"
    assert '--match-head-commit "$PUSHED"' in step(workflow, 'gh pr merge')['run']


def test_workflow_reads_every_check_of_the_commit_it_pushed(workflow):
    # may-merge needs Validate and CodeQL (ADR 20): asking GitHub for one check by its name would hide the other.
    asked = re.findall(r'gh api "(\S*check-runs\S*)"', step(workflow, 'weekly_pins.py may-merge')['run'])
    assert asked == ['repos/$GH_REPO/commits/$PUSHED/check-runs?per_page=100'], asked


def test_workflow_says_on_the_pull_request_when_github_refuses_the_merge(workflow):
    # A green CodeQL check is not the whole of the ruleset's rule (ADR 20): a merge refused leaves its reason, and fails the run.
    merge = step(workflow, 'gh pr merge')['run']
    assert re.search(r'if ! gh pr merge [^\n]+; then\n\s*gh pr comment "\$PULL" [^\n]+\n\s*exit 1\n\s*fi', merge), merge


def test_workflow_pushes_only_the_branch_of_its_pull_request(workflow):
    pushes = [s['run'] for s in steps(workflow) if 'git push' in s.get('run', '')]
    assert len(pushes) == 1 and pushes[0].count('git push') == 1 and 'HEAD:refs/heads/%s\n' % weekly_pins.BRANCH in pushes[0], pushes


def test_workflow_starts_the_publishing_if_the_merge_does_not(workflow):
    published = step(workflow, 'gh workflow run site.yml --ref main')
    assert published['if'] == "steps.merge.outcome == 'success'" and 'gh run list --workflow site.yml --event push' in published['run']


def test_workflow_fails_when_it_leaves_its_pull_request_open(workflow):
    last = [s for s in steps(workflow) if s.get('run', '').strip() == 'exit 1']  # the merge step has an exit 1 of its own
    assert len(last) == 1 and last[0]['if'] == "steps.verdict.outcome == 'success' && steps.verdict.outputs.code == '1'"


def test_workflow_reads_a_number_a_step_wrote_only_if_that_step_ran(workflow):
    # A skipped step's outputs are empty, and GitHub compares an empty value with '0' as two equal numbers:
    # in run 50378080313, with nothing changed, the merge step ran on the verdict that was never made.
    for s in steps(workflow):
        condition = str(s.get('if', ''))
        for found in re.finditer(r"steps\.([\w-]+)\.outputs\.[\w-]+ *[!=]= *'\d+'", condition):
            ran = "steps.%s.outcome == 'success' && " % found.group(1)
            assert condition.startswith(ran), '%s: %r reads a number from %s without asking first that it ran' % (s['name'], condition, found.group(1))
