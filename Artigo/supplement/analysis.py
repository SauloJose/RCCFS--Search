"""Reproduce the two post hoc analyses reported in the article.

1. Sensitivity of the top-50 selection to the ranking weights.
2. Number of primary-study abstracts that mention selected network terms.

Usage:
    python analysis.py <data_repository_dir> <main.bib>

<data_repository_dir> is a clone of the study's data repository (it must contain
PRE-TRIAGEM/DataBase.csv and the ranking notebook "Triagem - SAULO .ipynb").
Requires pandas, numpy and scikit-learn.
"""
import json
import re
import sys

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import MinMaxScaler

WEIGHTS = np.array([0.45, 0.35, 0.20])        # relevance, recency, citation density
SECONDARY = {  # surveys and method references; every other .bib entry is a primary study
    'verma2021multi', 'rizk2019cooperative', 'orr2023multi', 'mansoorFreshLookRouting2023',
    'lazaroiuCognitiveDigitalTwinbased2024', 'langasExploringSynergyHumanrobot2026',
    'm.adilEffectiveCommunicationManagement01Feb.12026', 'todt2000survey',
    'farinelli2004multirobot', 'yan2013survey', 'page2021prisma', 'kritzinger2018digital',
}
TERMS = {
    'packet loss or communication loss': r'packet loss|communication loss',
    'jitter': r'jitter',
    'latency or delay': r'latency|delay',
    'energy': r'energy',
    'bandwidth': r'bandwidth',
}


def sensitivity(repo):
    nb = json.load(open(f'{repo}/Triagem - SAULO .ipynb', encoding='utf-8'))
    scope = next(m.group(1) for c in nb['cells']
                 if (m := re.search(r'escopo = """(.*?)"""', ''.join(c['source']), re.S)))
    d = pd.read_csv(f'{repo}/PRE-TRIAGEM/DataBase.csv')
    records = len(d)
    d = d[d['num_paginas'].isna() | (d['num_paginas'] >= 4)].copy()
    text = d['titulo'].fillna('') + ' ' + d['abstract'].fillna('') + ' ' + d['manual_tags'].fillna('')
    m = TfidfVectorizer(stop_words='english', ngram_range=(1, 2)).fit_transform([scope] + text.tolist())
    d['relevance'] = cosine_similarity(m[0:1], m[1:]).flatten()
    d['density'] = d['citacoes'] / (2026 - d['ano'] + 1)
    X = MinMaxScaler().fit_transform(d[['relevance', 'ano', 'density']])

    def top50(w):
        return set(d['id_zotero'].iloc[np.argsort(-(X @ w), kind='stable')[:50]])

    base = top50(WEIGHTS)
    print(f'records {records}, scored {len(d)}')
    for i, name in enumerate(['relevance', 'recency', 'citation density']):
        kept = []
        for delta in (-0.10, -0.05, 0.05, 0.10):
            w = WEIGHTS.copy()
            w[i] += delta
            kept.append((delta, len(top50(w / w.sum()) & base)))
        print(f'{name:17s}', '  '.join(f'{dl:+.2f}: {k}' for dl, k in kept))
    print('equal weights    ', len(top50(np.ones(3) / 3) & base))


def term_counts(bibfile):
    bib = open(bibfile, encoding='utf-8').read()
    abstracts = {}
    for entry in re.split(r'(?m)^(?=@)', bib):
        key = re.match(r'@\w+\{([^,]+),', entry)
        abstract = re.search(r'(?ms)^\s*abstract\s*=\s*\{(.*?)\},?\s*$', entry)
        if key and key.group(1) not in SECONDARY:
            abstracts[key.group(1)] = abstract.group(1) if abstract else ''
    print(f'primary studies {len(abstracts)}, with abstract {sum(map(bool, abstracts.values()))}')
    for label, pattern in TERMS.items():
        hits = [k for k, a in abstracts.items() if re.search(pattern, a, re.I)]
        print(f'{label:35s} {len(hits):2d}', ', '.join(hits) if len(hits) < 4 else '')


if __name__ == '__main__':
    sensitivity(sys.argv[1])
    term_counts(sys.argv[2])
