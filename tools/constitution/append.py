"""Ordonnance n° 2023-02 du 28 juillet 2023 portant organisation des pouvoirs publics pendant la période de transition
(Niger), repealed by Art. 78 of the Charte de la Refondation (2025), appended under
ordonnances/2023/2023-02-portant-organisation-des-pouvoirs-publics-pendant-la-periode/.

    python tools/constitution/append.py --src DIR [--commit]

No official online copy (Journal officiel / sgg.gouv.ne) was reachable; the text is taken from the Digithèque MJP
(Université de Perpignan, https://mjp.univ-perp.fr/constit/ne2023b.htm), which cites the Office national d'édition
et de presse as its source. Visas from the page up to "ORDONNE :", one file per article (<h4> headings, lines split
at <br>), title headings recorded in the README, signatures from "Fait à Niamey". Standard library only.
"""
import hashlib, html, os, re, subprocess, sys, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
URL = 'https://mjp.univ-perp.fr/constit/ne2023b.htm'
D = 'ordonnances/2023/2023-02-portant-organisation-des-pouvoirs-publics-pendant-la-periode'


def clean(x):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', x))).strip()


def main():
    src = sys.argv[sys.argv.index('--src') + 1]
    p = os.path.join(src, 'ne2023b.htm')
    if not os.path.exists(p):
        with urllib.request.urlopen(urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60) as r:
            open(p, 'wb').write(r.read())
    raw = open(p, 'rb').read(); t = raw.decode('latin-1')
    a = t.find('Le Pr&eacute;sident du Conseil National'); o = t.find('ORDONNE'); f = t.find('Fait à Niamey'.encode('latin-1').decode('latin-1'))
    f = t.find('Fait &agrave; Niamey') if f < 0 else f
    end = t.find('Pour obtenir davantage')
    folder = os.path.join(ROOT, D); os.makedirs(folder, exist_ok=True)
    visas = [clean(x) for x in re.split(r'<br\s*/?>|</p>|<p[^>]*>', t[a:o]) if clean(x)]
    body = re.sub(r'(?<=>)\s*(Article \d+ ?:)\s*<br\s*/?>', r'<h4>\1</h4>', t[o:f])  # one heading printed without <h4>
    parts = re.split(r'(<h3[^>]*>.*?</h3>|<h4>.*?</h4>)', body, flags=re.S)
    arts, struct, head, cur = [], [], None, None
    for part in parts:
        if part.startswith('<h3'):
            head = clean(part)
        elif part.startswith('<h4>'):
            title = clean(part).rstrip('.: ')
            n = 1 if 'premier' in title else int(re.search(r'\d+', title).group())
            cur = [n, title, []]; arts.append(cur)
            if head:
                struct.append((head, n)); head = None
        elif cur:
            cur[2] += [clean(x) for x in re.split(r'<br\s*/?>|</p>|<p[^>]*>', part) if clean(x)]
    def w(name, s):
        with open(os.path.join(folder, name), 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(s)
    w('visas.md', '# Visas\n\n' + '\n'.join(visas) + '\n')
    for n, title, lines in arts:
        w('art-%03d.md' % n, '# %s\n\n%s\n' % (title, '\n'.join(lines)))
    sig = [clean(x) for x in re.split(r'<br\s*/?>|</p>|<p[^>]*>', t[f:end]) if clean(x)]
    w('signatures.md', '# Signatures\n\n' + '\n'.join(sig) + '\n')
    w('README.md', '# Ordonnance n° 2023-02 du 28 juillet 2023 portant organisation des pouvoirs publics pendant la période '
      'de transition\n\n- Source : Digithèque MJP (Université de Perpignan), <%s> (sha256 `%s`), d\'après l\'Office national '
      'd\'édition et de presse ; aucune copie officielle en ligne n\'a pu être consultée\n- Date : 2023-07-28 (art. 23 : publiée '
      'selon la procédure d\'urgence) ; valeur constitutionnelle (art. 22)\n- Abrogée par l\'article 78 de la Charte de la '
      'Refondation (2025-03-26), voir textes-constitutionnels/charte-de-la-refondation/\n- Unités : %d articles\n\n| Titre | Premier article |\n| --- | ---: |\n'
      % (URL, hashlib.sha256(raw).hexdigest(), len(arts)) + ''.join('| %s | %d |\n' % s for s in struct))
    print(len(arts), 'articles')
    if '--commit' in sys.argv:
        env = dict(os.environ, GIT_AUTHOR_NAME='Ordonnance n° 2023-02', GIT_AUTHOR_EMAIL='ordonnance-2023-02@mjp.univ-perp.fr.invalid',
                   GIT_AUTHOR_DATE='2023-07-28T12:00:00+0100', GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL='niger-law@lexifina.com')
        env.pop('GIT_COMMITTER_DATE', None)
        msg = ('Ordonnance n° 2023-02 du 28 juillet 2023 (pouvoirs publics de la transition)\n\nTexte de valeur constitutionnelle '
               'abrogé par l\'article 78 de la Charte de la Refondation ; %d articles, d\'après la Digithèque MJP (source citée : '
               'Office national d\'édition et de presse).\n\nIn-force: 2023-07-28\nSource: %s\nKind: constitution\n' % (len(arts), URL))
        git = ['git', '-C', ROOT, '-c', 'user.name=Lexifina', '-c', 'user.email=niger-law@lexifina.com']
        subprocess.run(git + ['add', '--sparse', D, 'tools/constitution/append.py'], check=True)
        subprocess.run(git + ['commit', '-q', '-m', msg], check=True, env=env)


if __name__ == '__main__':
    main()
