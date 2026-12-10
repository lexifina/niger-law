"""Appends the corrected text of the Charte de la Refondation to the niger-law repository (append-only: new commits on
top of main, nothing rewritten).

    python -X utf8 append.py --repo DIR [--base REF] [--offline] [--src DIR] [--committer-date EPOCH] [--dry-run]

The Charte de la Refondation (promulgated by décret n° 2025-160/P/CNSP of 26 March 2025, Journal officiel de la
République du Niger, édition spéciale n° 06 of 31 March 2025, pp. 1916-1921) has constitutional value (article 78)
and is in force since its promulgation; the Constitution of 25 November 2010 (constitution/) was suspended by
ordonnance n° 2023-01 of 28 July 2023. main first carried the Charte as the unreviewed OCR layer of a scanned copy
(commit 8f81a7a). This script replaces it with the text of the Journal officiel:

1. Without --offline it downloads the two copies of the JO pages (the Presidency's scan, the official source, and the
   FAOLEX copy) into --src and checks their sha256 against SOURCES. Neither has a usable text layer, so the text is
   read from charte-de-la-refondation.txt beside this script: a transcription of the JO pages, checked word by word
   against the page images and against the FAOLEX OCR layer. One line per paragraph, list items start with "- ";
   headings (TITRE ..., Chapitre ...) and article openings ("Article premier :", "Art. N :") as printed.
2. It parses that file into charte-de-la-refondation/: preambule.md, art-001.md ... art-078.md (78 articles, numbered
   1 to 78 with none missing), titre-NN.md and titre-NN-chapitre-NN.md (the headings), and README.md (act, source,
   sha256, plan).
3. It makes two commits on --base (default origin/main) with a temporary index, without touching the working tree:
   - the text, authored by the promulgating decree, dated noon Africa/Niamey (UTC+1) on 2025-03-26, with the
     correction trailers that tools/on.py reads (Kind: correction, Corrects, Supersedes, Reason, Act-path);
   - this script and the transcription (tools/constitution/), authored by Lexifina.
   Both are committed by Lexifina <niger-law@lexifina.com>; committer dates are --committer-date (default now), never
   earlier than the base's, one second apart. Nothing is pushed: the new head is printed, to push with
   `git push origin <sha>:refs/heads/main`. If the base already holds this text, nothing is made.
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRANSCRIPTION = HERE / 'charte-de-la-refondation.txt'
FOLDER = 'charte-de-la-refondation'
TOOLS = 'tools/constitution'
RETRIEVED = '2026-12-10'
SOURCES = [
    ('presidence-charte-de-la-refondation-2025.pdf',
     'https://www.presidence.ne/uploads/20260716_072647_charte-de-la-refondation-2025.pdf',
     '780fe2b4f9b979eed151e1f9118a083ea8fd459c0ab1d3306edb9be382b6b908',
     'Présidence de la République du Niger : fac-similé du JO (couverture + p. 1916-1921), source officielle'),
    ('faolex-ner242401.pdf',
     'https://faolex.fao.org/docs/pdf/ner242401.pdf',
     'd2ecd1ebfdde092761fe58e2e4381064f2b49a3bfbaf6635f4b9095d195f952e',
     'FAOLEX : copie des p. 1916-1921 du même JO, avec couche OCR'),
]
SUPERSEDES = '8f81a7a521e517f885ebb33469c39ba028de71c7'
AUTHOR = ('Décret n° 2025-160/P/CNSP du 26 mars 2025', 'decret-n-2025-160-p-cnsp@ne.invalid')
AUTHOR_DATE = '2025-03-26T12:00:00+01:00'
COMMITTER = ('Lexifina', 'niger-law@lexifina.com')
ROMAN = {'PREMIER': 1, 'premier': 1, 'I': 1, 'II': 2, 'III': 3, 'IV': 4, 'V': 5, 'VI': 6, 'VII': 7, 'VIII': 8}

TEXT_MESSAGE = """\
Charte de la Refondation : texte du Journal officiel (édition spéciale n° 06 du 31 mars 2025), à la place de la couche OCR non relue

Le texte publié d'abord (8f81a7a) reprenait la couche OCR d'une copie numérisée : mots fautifs, paragraphes déplacés
(préambule), en-têtes de page et intitulés de chapitre mêlés aux articles. Il est remplacé par la transcription des
pages 1916 à 1921 du Journal officiel, relue mot à mot sur les images de la copie de la Présidence de la République.
Préambule et 78 articles ; les intitulés des titres et chapitres sont dans des fichiers à part (titre-NN*.md).
Aucune révision de la Charte (article 75) n'a été publiée au {retrieved}.

In-force: 2025-03-26
In-force-evidence: article 78 : entre en vigueur dès sa promulgation (décret n° 2025-160/P/CNSP du 26 mars 2025) ; JO édition spéciale n° 06 du 31 mars 2025
Source: {source}
Source-copy: {copy}
Text-layer: transcribed
Kind: constitution
Kind: correction
Corrects: {folder} 2025-03-26..
Supersedes: {supersedes}
Reason: the first text was the unreviewed OCR layer of the scan; replaced by the JO text checked word by word on the page images
Act-path: {folder}
"""

TOOLS_MESSAGE = """\
tools/constitution: append.py and the transcription of the Charte de la Refondation

append.py rebuilds {folder}/ from charte-de-la-refondation.txt (the JO text, one paragraph per line) and makes the
commits; its docstring says how to run it.

Kind: tooling
"""


def git(repo, *args, env=None, data=None):
    r = subprocess.run(['git', *args], cwd=repo, input=data, capture_output=True, env=env)
    if r.returncode:
        raise SystemExit(f'git {" ".join(args[:3])}: {r.stderr.decode("utf-8", "replace").strip()}')
    return r.stdout.decode('utf-8')


def fetch(src: Path):
    src.mkdir(parents=True, exist_ok=True)
    for name, url, sha, _ in SOURCES:
        p = src / name
        if not p.exists():
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=120) as r:
                p.write_bytes(r.read())
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        if got != sha:
            raise SystemExit(f'{name}: sha256 {got}, expected {sha}')
        print(f'{name}: sha256 ok')


def number(word: str) -> int:
    return ROMAN[word] if word in ROMAN else int(word)


def parse(text: str) -> dict:
    """{'preamble': [lines], 'articles': {n: [lines]}, 'headings': [(file, heading, first article)]}."""
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    if lines[0] != 'PREAMBULE':
        raise SystemExit('the transcription must open with PREAMBULE')
    preamble, articles, headings = [], {}, []
    cur, titre = None, 0
    for line in lines[1:]:
        m_t = re.match(r'TITRE (PREMIER|[IVX]+) : ', line)
        m_c = re.match(r'Chapitre (premier|[IVX]+) : ', line)
        m_a = re.match(r'(?:Article (premier)|Art\. (\d+)) : (.*)$', line)
        if m_t:
            titre = number(m_t.group(1))
            headings.append((f'titre-{titre:02d}', line, len(articles) + 1))
            cur = 'heading'
        elif m_c:
            headings.append((f'titre-{titre:02d}-chapitre-{number(m_c.group(1)):02d}', line, len(articles) + 1))
            cur = 'heading'
        elif m_a:
            n = 1 if m_a.group(1) else int(m_a.group(2))
            if n != len(articles) + 1:
                raise SystemExit(f'article {n} follows article {len(articles)}')
            articles[n] = [m_a.group(3)]
            cur = n
        elif cur is None:
            preamble.append(line)
        elif cur == 'heading':
            raise SystemExit(f'text after a heading, before any article: {line[:60]}')
        else:
            articles[cur].append(line)
    return {'preamble': preamble, 'articles': articles, 'headings': headings}


def render(doc: dict) -> dict:
    files = {'preambule.md': '# Préambule\n\n' + '\n'.join(doc['preamble']) + '\n'}
    for n, body in doc['articles'].items():
        title = 'Article premier' if n == 1 else f'Article {n}'
        files[f'art-{n:03d}.md'] = f'# {title}\n\n' + '\n'.join(body) + '\n'
    for name, heading, _ in doc['headings']:
        files[f'{name}.md'] = f'# {heading}\n'
    return files


def plan(doc: dict) -> str:
    last = len(doc['articles'])
    hs = doc['headings']
    rows = []
    for i, (name, heading, first) in enumerate(hs):
        is_titre = '-chapitre-' not in name
        # a titre runs to the next titre; a chapter to the next heading of either kind
        nxt = next((f for nm, _, f in hs[i + 1:] if not is_titre or '-chapitre-' not in nm), last + 1)
        end = nxt - 1
        span = f'{first}' if end == first else f'{first} à {end}'
        label = heading if is_titre else f'&nbsp;&nbsp;{heading}'
        rows.append(f'| {label} | {span} | [{name}.md]({name}.md) |')
    return '\n'.join(['| Intitulé | Articles | Fichier |', '| --- | --- | --- |', *rows])


def readme(doc: dict) -> str:
    src = '\n'.join(f'  - {note} : <{url}> (sha256 `{sha}`)' for _, url, sha, note in SOURCES)
    return f"""# Charte de la Refondation (2025)

- Texte : Charte de la Refondation adoptée par les Assises nationales pour la Refondation, promulguée par le décret
  n° 2025-160/P/CNSP du 26 mars 2025 ; Journal officiel de la République du Niger, édition spéciale n° 06 du
  31 mars 2025, p. 1916 à 1921.
- Version : texte d'origine. Aucune révision (article 75) publiée au {RETRIEVED.split('-')[2].lstrip('0')} décembre {RETRIEVED[:4]}.
- Entrée en vigueur : dès sa promulgation (article 78), soit le 26 mars 2025. Valeur constitutionnelle (article 78) ;
  abroge l'ordonnance n° 2023-02 du 28 juillet 2023 portant organisation des pouvoirs publics pendant la période de
  transition.
- La Constitution du 25 novembre 2010 (dossier `constitution/`) a été suspendue par l'ordonnance n° 2023-01 du
  28 juillet 2023, après les événements du 26 juillet 2023 ; la Charte est le texte de valeur constitutionnelle en
  vigueur pendant la période de la Refondation (soixante mois, article 73).
- Sources, consultées le {RETRIEVED} :
{src}
- Couche texte : les deux copies sont des documents numérisés. Le texte est une transcription des pages du Journal
  officiel, relue mot à mot sur les images de la copie de la Présidence ; elle a été comparée à la couche OCR de la
  copie FAOLEX et chaque écart a été vérifié sur l'image. Elle remplace la couche OCR non relue publiée d'abord
  (commit {SUPERSEDES[:7]}). Transcription et script : `tools/constitution/`.
- Coquilles de l'original conservées telles quelles : « sauvegarde de la partie » (articles 65 et 75, pour
  « patrie »), « jouir de leus droits » (article 68), « l'article 38 ci-dessous » (article 39).
- Fichiers : `preambule.md` ; `art-001.md` à `art-{len(doc['articles']):03d}.md` ({len(doc['articles'])} articles) ;
  `titre-NN.md` et `titre-NN-chapitre-NN.md` : intitulés des titres et chapitres, placés selon le plan ci-dessous.

## Plan

{plan(doc)}
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', required=True, help='a clone of lexifina/niger-law (a blob-less clone is enough)')
    ap.add_argument('--base', default='origin/main')
    ap.add_argument('--offline', action='store_true', help='do not download or check the source PDFs')
    ap.add_argument('--src', default='src', help='where the source PDFs are kept (outside the repository)')
    ap.add_argument('--committer-date', type=int, default=None, help='epoch seconds; default now')
    ap.add_argument('--dry-run', action='store_true', help='write the files to --out and stop')
    ap.add_argument('--out', default=None, help='with --dry-run: folder to write the rendered files to')
    a = ap.parse_args()
    if not a.offline:
        fetch(Path(a.src))
    doc = parse(TRANSCRIPTION.read_text(encoding='utf-8'))
    files = render(doc)
    files['README.md'] = readme(doc)
    print(f'{len(doc["articles"])} articles, preamble {len(doc["preamble"])} paragraphs, {len(doc["headings"])} headings')
    if a.dry_run:
        if a.out:
            out = Path(a.out)
            out.mkdir(parents=True, exist_ok=True)
            for name, body in files.items():
                (out / name).write_bytes(body.encode('utf-8'))
        return
    repo = a.repo
    base = git(repo, 'rev-parse', a.base).strip()
    base_ct = int(git(repo, 'log', '-1', '--format=%ct', base).strip())
    ct = max(a.committer_date or int(time.time()), base_ct)
    have = {}
    for rec in git(repo, 'ls-tree', '-r', '-z', base, '--', FOLDER).split('\0'):
        if rec:
            meta, path = rec.split('\t', 1)
            have[path] = meta.split()[2]
    with tempfile.TemporaryDirectory() as td:
        env = {**os.environ, 'GIT_INDEX_FILE': str(Path(td) / 'index')}

        def blob(data: bytes) -> str:
            return git(repo, 'hash-object', '-w', '--no-filters', '--stdin', data=data).strip()

        want = {f'{FOLDER}/{n}': blob(b.encode('utf-8')) for n, b in files.items()}
        if want == have:
            print('the base already holds this text: nothing to do')
            return
        tool_files = {f'{TOOLS}/{p.name}': blob(p.read_bytes()) for p in sorted(HERE.iterdir())
                      if p.is_file() and p.suffix in ('.py', '.txt')}

        def commit(parent, changes, removes, author, adate, cdate, message):
            git(repo, 'read-tree', parent, env=env)
            info = ''.join(f'0 {"0" * 40}\t{p}\n' for p in removes)
            info += ''.join(f'100644 {o}\t{p}\n' for p, o in changes.items())
            git(repo, 'update-index', '--index-info', env=env, data=info.encode('utf-8'))
            tree = git(repo, 'write-tree', env=env).strip()
            cenv = {**env, 'GIT_AUTHOR_NAME': author[0], 'GIT_AUTHOR_EMAIL': author[1], 'GIT_AUTHOR_DATE': adate,
                    'GIT_COMMITTER_NAME': COMMITTER[0], 'GIT_COMMITTER_EMAIL': COMMITTER[1],
                    'GIT_COMMITTER_DATE': cdate}
            return git(repo, '-c', 'i18n.commitEncoding=UTF-8', 'commit-tree', tree, '-p', parent, '-F', '-',
                       env=cenv, data=message.encode('utf-8')).strip()

        text = commit(base, want, [p for p in have if p not in want], AUTHOR, AUTHOR_DATE, f'@{ct} +0000',
                      TEXT_MESSAGE.format(retrieved=RETRIEVED, source=SOURCES[0][1], copy=SOURCES[1][1],
                                          folder=FOLDER, supersedes=SUPERSEDES))
        tools = commit(text, tool_files, [], COMMITTER, f'@{ct + 1} +0000', f'@{ct + 1} +0000',
                       TOOLS_MESSAGE.format(folder=FOLDER))
    print(f'text commit  {text}\ntools commit {tools}\npush with: git push origin {tools}:refs/heads/main')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
