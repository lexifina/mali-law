"""Appends the Charte de la Transition (Charter of the Transition) of Mali to the mali-law repository, one commit per
version, in its own folder beside constitution/ (append-only: new commits on top of origin/main).

    python -X utf8 tools/constitution/append.py --repo DIR --src DIR [--date ISO] [--dry-run]

What it does:

1. Reads three issues of the Journal officiel de la République du Mali from --src (downloads them from sgg-mali.ml
   when missing) and checks their sha256 (SOURCES below):
   - n°2020-17 spécial (1 Oct 2020): décret n°2020-0072/PT-RM promulgating the Charte de la Transition adopted on
     12 September 2020, with the Charter annexed (preamble, 26 articles);
   - n°2022-06 (25 Feb 2022): loi n°2022-001 du 25 février 2022 portant révision de la Charte de la Transition
     (a new penultimate paragraph of the preamble, new arts 2, 7, 8, 9, 10, 11, 13, 19, 22, 23, Title III chapter IV
     renamed);
   - n°2025-08 spécial (11 Jul 2025): loi n°2025-029 du 8 juillet 2025 portant révision de la Charte de la Transition
     (a new preamble and new arts 1, 2, 4, 5, 9, 11, 12, 13, 22, 25, 26).
2. Extracts their text with `pdftotext -raw` (poppler), mends the spaces that reading order drops by checking each
   joined word against `pdftotext`'s default output, and parses the Charter and the two laws' new texts.
3. Writes textes-constitutionnels/charte-de-la-transition/ (preambule.md, plan.md, art-NNN.md, README.md) as each version stood and commits it:
   the 2020 Charter (in force on adoption, art. 24), then as revised in 2022 and in 2025. Authors are the instruments,
   with addresses that cannot exist; author dates are noon Africa/Bamako (UTC) on the in-force day. Committer:
   Lexifina <mali-law@lexifina.com> at --date (default now), one second apart. Nothing is pushed.

Only the Python standard library is used (plus git and pdftotext).
"""
import argparse
import collections
import datetime as dt
import hashlib
import os
import re
import subprocess
import urllib.request

FOLDER = 'textes-constitutionnels/charte-de-la-transition'
SOURCES = {  # Journal officiel issue: (url, sha256 of the file as retrieved on 2026-12-10)
    '2020': ('https://sgg-mali.ml/JO/2020/mali-jo-2020-17-sp.pdf', '899db93deeca7c7bc16578f5befb46092a920aff8c4084e1ba60f1246685e666'),
    '2022': ('https://sgg-mali.ml/JO/2022/mali-jo-2022-06.pdf', '90ec3a2ae0de46de96e26c121d18118d762b48373de6ca7945fad25f395bde2b'),
    '2025': ('https://sgg-mali.ml/JO/2025/mali-jo-2025-08-sp.pdf', '3662b3dc1e69469c6bf4de4ebbd12cc2523cde4ce9f6a5cbc1c829075c38eda6'),
}
PAGE_JUNK = re.compile(r'^(\d+|.*JOURNAL OFFICIEL DE LA REPUBLIQUE DU MALI.*)$')
ART = re.compile(r'^«?\s*Article\s+(\d+)\s*(er)?\s*,?\s*(?:\(nouveau\)|nouveau)?\s*:\s*')
HEAD = re.compile(r'^(TITRE|CHAPITRE)\s+[IVX]+\s*:')
BULLET = re.compile(r'^[-–•]\s*')


def fetch(src, key):
    url = SOURCES[key][0]
    path = os.path.join(src, os.path.basename(url))
    if not os.path.exists(path):
        urllib.request.urlretrieve(url, path)
    sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
    if sha != SOURCES[key][1]:
        raise SystemExit('%s: sha256 %s, expected %s (the publisher may have replaced the file)'
                         % (path, sha, SOURCES[key][1]))
    return path, sha


def pdftext(path, raw):
    args = ['pdftotext', '-enc', 'UTF-8'] + (['-raw'] if raw else []) + [path, '-']
    return subprocess.run(args, check=True, capture_output=True).stdout.decode('utf-8')


def mend_spaces(raw, plain):
    words = plain.split()
    vocab = set(words)
    pairs = set(zip(words, words[1:]))

    def split(t):
        if t in vocab:
            return [t]
        for i in range(1, len(t)):
            if t[:i] in vocab:
                rest = split(t[i:])
                if rest and (t[:i], rest[0]) in pairs:
                    return [t[:i]] + rest
        return None

    return re.sub(r'\S+', lambda m: ' '.join(split(m.group(0)) or [m.group(0)]), raw)


def lines_of(text):
    out = []
    for ln in text.replace('\f', '\n').split('\n'):
        ln = ln.strip()
        if ln and not PAGE_JUNK.match(ln):
            out.append(ln)
    return out


def paragraphs(lines):
    """Joins wrapped lines into paragraphs."""
    paras = []
    for ln in lines:
        bullet = BULLET.match(ln)
        if bullet:
            ln = '- ' + ln[bullet.end():]
        if not paras or bullet or re.search(r'[.;:!?»]$', paras[-1]):
            paras.append(ln)
        elif paras[-1].endswith('-') and not paras[-1].endswith(' -'):
            paras[-1] += ln
        else:
            paras[-1] += ' ' + ln
    return paras


def art_name(num, er):
    return 'Article %s%s' % (num, 'er' if er or num == '1' else '')


def parse_charter(lines):
    """Charter of 2020: returns preamble paragraphs, plan entries, {num: paragraphs}."""
    start = lines.index('TITRE I : PREAMBULE')
    end = next(i for i in range(start, len(lines)) if lines[i].startswith('Bamako, le'))
    body = lines[start:end]
    pre, plan, arts, cur, i = [], [], collections.OrderedDict(), None, 0
    while i < len(body):
        ln = body[i]
        if HEAD.match(ln):
            head = ln
            while i + 1 < len(body) and body[i + 1].isupper() and not HEAD.match(body[i + 1]):
                i += 1
                head += ' ' + body[i]
            plan.append(head)
            cur = None if head.startswith('TITRE I :') else cur
            i += 1
            continue
        m = ART.match(ln)
        if m:
            cur = m.group(1)
            arts[cur] = [ln[m.end():]]
        elif cur is None:
            pre.append(ln)
        else:
            arts[cur].append(ln)
        i += 1
    plan_full = []
    for k, v in arts.items():
        arts[k] = paragraphs(v)
    # attach each heading to the first article after it
    order = []
    for ln in body:
        if HEAD.match(ln):
            order.append(('h', None))
        m = ART.match(ln)
        if m:
            order.append(('a', m.group(1)))
    hi, pending = 0, []
    for kind, num in order:
        if kind == 'h':
            pending.append(plan[hi])
            hi += 1
        else:
            plan_full += [(h, num) for h in pending]
            pending = []
    return paragraphs(pre), plan_full, arts


def law_segment(lines, first, stop):
    s = next(i for i, ln in enumerate(lines) if ln.startswith(first))
    e = next(i for i in range(s + 1, len(lines)) if lines[i].startswith(stop))
    return lines[s:e]


def new_articles(seg):
    """Splits a law's quoted new articles: {num: paragraphs}."""
    out, cur = collections.OrderedDict(), None
    for ln in seg:
        m = ART.match(ln)
        if m and (ln.startswith('«') or 'nouveau' in ln[:m.end()] or cur is not None):
            cur = m.group(1)
            out[cur] = [ln[m.end():]]
        elif cur is not None:
            out[cur].append(ln)
    for k, v in out.items():
        text = '\n'.join(v).rstrip()
        if text.endswith('».'):
            text = text[:-2].rstrip() + '.'
        elif text.endswith('»'):
            text = text[:-1].rstrip()
        out[k] = paragraphs(text.split('\n'))
    return out


def quoted(seg):
    text = '\n'.join(seg)
    a, b = text.index('«'), text.rindex('»')
    return paragraphs(text[a + 1:b].strip().split('\n'))


def write_version(folder, pre, plan, arts, readme):
    os.makedirs(folder, exist_ok=True)
    for f in os.listdir(folder):
        os.remove(os.path.join(folder, f))
    w = lambda name, s: open(os.path.join(folder, name), 'w', encoding='utf-8', newline='\n').write(s)
    w('preambule.md', '# Préambule\n' + '\n'.join(pre) + '\n')
    w('plan.md', '# Plan\n' + '\n'.join('%s (%s)' % (h, art_name(n, None)) for h, n in plan) + '\n')
    for num, paras in arts.items():
        w('art-%03d.md' % int(num), '# %s\n%s\n' % (art_name(num, None), '\n'.join(paras)))
    w('README.md', readme)


def readme(version, shas, in_force, n):
    rows = '\n'.join('- %s: <%s>, sha256 `%s`' % (k, SOURCES[k][0], shas[k]) for k in sorted(shas))
    return ('# Charte de la Transition (Mali)\n\n'
            'The Charter of the Transition adopted on 12 September 2020 by the Forces vives de la Nation and promulgated '
            'by décret n°2020-0072/PT-RM du 1er octobre 2020. It sits beside the Constitution of 22 July 2023 '
            '(constitution/); under its art. 25, the Constitution prevails where the two conflict.\n\n'
            '- Version: %s\n- In force: %s\n- Units: preamble and %d articles (art-NNN.md), plan.md lists its titles '
            'and chapters\n- Text: official text from the Journal officiel de la République du Mali, retrieved '
            '2026-12-10\n%s\n\nRecreate with `python -X utf8 tools/constitution/append.py --repo . --src <dir>`.\n'
            % (version, in_force, n, rows))


VERSIONS = [
    dict(key='2020', author='Charte de la Transition du 12 septembre 2020', email='charte-transition-2020',
         in_force='2020-09-12', subject='Charte de la Transition du 12 septembre 2020: the Charter as adopted',
         version='as adopted on 12 September 2020 (Journal officiel n°2020-17 spécial du 1er octobre 2020)',
         trailers=['Law: Charte de la Transition', 'Kind: constitution', 'Enacted: 2020-09-12',
                   'Published: 2020-10-01', 'In-force: 2020-09-12',
                   'In-force-basis: art. 24 (en vigueur dès son adoption par les Forces vives de la Nation); '
                   'promulguée par décret n°2020-0072/PT-RM du 1er octobre 2020',
                   'Source: https://sgg-mali.ml/JO/2020/mali-jo-2020-17-sp.pdf']),
    dict(key='2022', author='Loi n°2022-001 du 25 février 2022', email='loi-2022-001', in_force='2022-02-25',
         subject='Charte de la Transition: revised by loi n°2022-001 du 25 février 2022',
         version='as revised by loi n°2022-001 du 25 février 2022 (Journal officiel n°2022-06 du 25 février 2022)',
         trailers=['Law: Loi n°2022-001 du 25 février 2022 portant révision de la Charte de la Transition',
                   'Kind: constitution', 'Enacted: 2022-02-25', 'Published: 2022-02-25', 'In-force: 2022-02-25',
                   'In-force-basis: publication au Journal officiel n°2022-06 du 25 février 2022',
                   'Source: https://sgg-mali.ml/JO/2022/mali-jo-2022-06.pdf']),
    dict(key='2025', author='Loi n°2025-029 du 8 juillet 2025', email='loi-2025-029', in_force='2025-07-11',
         subject='Charte de la Transition: revised by loi n°2025-029 du 8 juillet 2025',
         version='as revised by loi n°2022-001 du 25 février 2022 and loi n°2025-029 du 8 juillet 2025 '
                 '(Journal officiel n°2025-08 spécial du 11 juillet 2025)',
         trailers=['Law: Loi n°2025-029 du 8 juillet 2025 portant révision de la Charte de la Transition',
                   'Kind: constitution', 'Enacted: 2025-07-08', 'Published: 2025-07-11', 'In-force: 2025-07-11',
                   'In-force-basis: publication au Journal officiel n°2025-08 spécial du 11 juillet 2025',
                   'Source: https://sgg-mali.ml/JO/2025/mali-jo-2025-08-sp.pdf']),
]


def build(src):
    shas, texts = {}, {}
    for k in SOURCES:
        path, shas[k] = fetch(src, k)
        texts[k] = lines_of(mend_spaces(pdftext(path, True), pdftext(path, False)))
    pre, plan, arts = parse_charter(texts['2020'])
    states = [(dict(arts), list(pre), list(plan))]
    seg = law_segment(texts['2022'], 'Article 1er : Il est inséré', 'Bamako, le 25')
    ins = quoted(law_segment(seg, 'Article 1er', 'Article 2 :'))
    arts22 = dict(arts)
    arts22.update(new_articles(law_segment(seg, 'Article 2 :', 'Article 3 :')))
    pre22 = pre[:-1] + ins + pre[-1:]
    plan22 = [(('CHAPITRE IV : DES DISPOSITIONS SPECIFIQUES' if h.startswith('CHAPITRE IV') else h), n)
              for h, n in plan]
    states.append((arts22, pre22, plan22))
    seg = law_segment(texts['2025'], 'Article 1er : Il est substitué', 'Bamako, le 08')
    pre25 = quoted(law_segment(seg, 'Article 1er', 'Article 2 :'))
    arts25 = dict(arts22)
    arts25.update(new_articles(law_segment(seg, 'Article 2 :', 'Article 3 :')))
    states.append((arts25, pre25, plan22))
    return shas, texts, states


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--src', required=True)
    ap.add_argument('--date')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    shas, _, states = build(a.src)
    when = dt.datetime.fromisoformat(a.date) if a.date else dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    folder = os.path.join(a.repo, FOLDER)
    for i, (v, (arts, pre, plan)) in enumerate(zip(VERSIONS, states)):
        arts = collections.OrderedDict(sorted(arts.items(), key=lambda kv: int(kv[0])))
        used = {k: shas[k] for k in shas if k <= v['key']}
        write_version(folder, pre, plan, arts, readme(v['version'], used, v['in_force'], len(arts)))
        if a.dry_run:
            print(v['key'], len(arts), 'articles')
            continue
        paths = [FOLDER] + (['tools/constitution'] if i == len(VERSIONS) - 1 else [])
        subprocess.run(['git', '-C', a.repo, 'add', '-A', '--sparse'] + paths, check=True)
        env = dict(os.environ, GIT_AUTHOR_NAME=v['author'], GIT_AUTHOR_EMAIL=v['email'] + '@sgg-mali.ml.invalid',
                   GIT_AUTHOR_DATE=v['in_force'] + 'T12:00:00+00:00',
                   GIT_COMMITTER_DATE=(when + dt.timedelta(seconds=i)).isoformat())
        msg = v['subject'] + '\n\n' + '\n'.join(v['trailers']) + '\n'
        subprocess.run(['git', '-C', a.repo, '-c', 'user.name=Lexifina', '-c', 'user.email=mali-law@lexifina.com',
                        'commit', '-q', '-m', msg], check=True, env=env)


if __name__ == '__main__':
    main()
