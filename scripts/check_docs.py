"""Validate the central catalog, local Markdown references and optional source clones."""
import argparse
import re
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
BASE = '81364c540223e0943305956cc5df97d940b2711f'
ORIGINAL = f'https://github.com/fincore-lang/ecosystem/blob/{BASE}/'
errors = []


def require(condition, message):
    if not condition:
        errors.append(message)


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True)


def check_links():
    count = 0
    docs = {p.resolve(): p.read_text(encoding='utf-8') for p in ROOT.rglob('*.md')
            if '.git' not in p.parts}
    anchors = {}
    for p, text in docs.items():
        ids = set(re.findall(r'<a (?:id|name)="([^"]+)"', text))
        for title in re.findall(r'^#+ +(.+)$', text, re.M):
            ids.add(re.sub(r'[^\w -]', '', title.lower()).replace(' ', '-'))
        anchors[p] = ids
    for p, text in docs.items():
        relative = p.relative_to(ROOT)
        fence = None
        for line_no, line in enumerate(text.splitlines(), 1):
            marker = re.match(r'^\s*(`{3,}|~{3,})', line)
            if marker:
                if fence is None:
                    fence = marker[1]
                elif marker[1].startswith(fence):
                    fence = None
                continue
            if fence:
                continue
            line = re.sub(r'`[^`]*`', '', line)
            for url in re.findall(r'\]\(([^\s()]+)\)', line):
                if re.match(r'^\w+:', url):
                    continue
                path, _, fragment = unquote(url).partition('#')
                dest = (p.parent / path).resolve() if path else p
                count += 1
                require(dest.is_relative_to(ROOT) and dest.is_file(),
                        f'{relative}:{line_no}: missing {url}')
                if fragment:
                    require(fragment in anchors.get(dest, set()),
                            f'{relative}:{line_no}: missing anchor {url}')
        require(fence is None, f'{relative}: unclosed code block')
    print(f'{len(docs)} Markdown documents, {count} local references')


def check_catalog():
    catalog = read('archive/README.md')
    originals = git('ls-tree', '-r', '--name-only', BASE, 'projects').splitlines()
    for path in originals:
        require(f'({ORIGINAL}{path})' in catalog and f'(../{path})' in catalog,
                f'Lost mapping for {path}')
    handoff = 'projects/fincore/HANDOFF.md'
    lines = git('show', BASE + ':' + handoff).splitlines()
    index = read('proposals/FINCORE.md')
    ids = []
    for no, line in enumerate(lines, 1):
        m = re.match(r'^### ([A-M]\d+)\.', line)
        if m:
            ids.append(m[1])
            require(f'[FC-{m[1]}]({ORIGINAL}{handoff}#L{no}-' in index,
                    f'Missing or misplaced idea FC-{m[1]}')
    require(Counter(ids) == Counter(re.findall(r'\[FC-([A-M]\d+)\]', index)),
            'Duplicate or missing FinCore idea')
    prd = read('projects/zerogo/docs/PRD.md')
    packages = re.findall(r'^### (M\d+)\.', prd, re.M)
    require(Counter(packages) == Counter(f'M{i}' for i in range(10)),
            'Expected one PRD section per package M0–M9')
    print(f'{len(originals)} originals, {len(ids)} ideas, {len(packages)} work packages')


def check_stages():
    stages = [f'A{i}' for i in range(10)]
    sections = re.findall(r'^## (A\d+)\. ', read('IMPLEMENTATION.md'), re.M)
    require(Counter(sections) == Counter(stages), 'Expected one section per stage A0–A9')
    rows = re.findall(r'^\| \[(A\d+)\]\(IMPLEMENTATION.md#(a\d+)\) \| ([^|]+) \|',
                      read('ROADMAP.md'), re.M)
    require([row[0] for row in rows] == stages, 'Expected one roadmap row per stage A0–A9')
    seen = set()
    for stage, anchor, deps in rows:
        require(anchor == stage.lower(), f'Wrong link for {stage}')
        for dep in deps.split(', '):
            require(dep in seen or (stage == 'A0' and dep == '—'),
                    f'Unexpected or circular prerequisite {dep} for {stage}')
        seen.add(stage)
    print(f'{len(rows)} architecture stages')


def check_workspace(folder):
    report = read('STATUS.md')
    for project in sorted((ROOT / 'projects').iterdir()):
        name = project.name
        repo = folder / name
        link = f'https://github.com/fincore-lang/ecosystem/blob/main/projects/{name}/README.md'
        files = subprocess.check_output(['git', 'ls-files', '*.md'], cwd=repo,
                                        text=True).splitlines()
        require(files == ['README.md'] and link in (repo / 'README.md').read_text(),
                f'{name}: expected only a documentation pointer')
    for file, key in [('fincore/compiler/version/version.fc', 'Current'),
                      ('zerogo/main.fc', 'Version')]:
        match = re.search(rf'const {key} = "([^"]+)"', (folder / file).read_text())
        require(match and match[1] in report, f'Review version in {file}')
    for file in ['zerogo/finc.mod', 'fincore/compiler/finc.mod']:
        deps = re.findall(r'github.com/fincore-lang/(\w+) v([\d.]+)', (folder / file).read_text())
        require(bool(deps), f'No versions found in {file}')
        for name, version in deps:
            require(f'{name} {version}' in report, f'Review {file}: {name} {version}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path)
    args = parser.parse_args()
    check_links()
    check_catalog()
    check_stages()
    if args.workspace:
        check_workspace(args.workspace)
    if errors:
        raise SystemExit('\n'.join(errors))
    print('OK')
