# -*- coding: utf-8 -*-
"""下载开源成语词典数据到 raw/，带 sha256 与来源记录。"""
import hashlib
import json
import os
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
RAW = os.path.join(BASE, 'raw')
os.makedirs(RAW, exist_ok=True)

SOURCES = [
    ('xinhua_idiom.json',
     'https://raw.githubusercontent.com/pwxcoo/chinese-xinhua/master/data/idiom.json'),
    ('fixed_phrases.json',
     'https://raw.githubusercontent.com/jaaack-wang/Chinese-fixed-phrases-idioms/main/%E6%88%90%E8%AF%AD%E5%8F%8A%E4%BF%97%E8%AF%AD%E8%AF%8D%E5%85%B8.json'),
    ('idiom_dict_smeteor.json',
     'https://raw.githubusercontent.com/smeteor/idiom-dict/main/file/idiom.json'),
    ('idiom_database.json',
     'https://raw.githubusercontent.com/crazywhalecc/idiom-database/master/data/idiom.json'),
]

manifest = []
for name, url in SOURCES:
    dest = os.path.join(RAW, name)
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        with open(dest, 'rb') as f:
            data = f.read()
        print(name, 'cached', len(data))
        manifest.append({'file': name, 'url': url, 'bytes': len(data),
                         'sha256': hashlib.sha256(data).hexdigest()})
        continue
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    with open(dest, 'wb') as f:
        f.write(data)
    sha = hashlib.sha256(data).hexdigest()
    manifest.append({'file': name, 'url': url, 'bytes': len(data), 'sha256': sha})
    print(name, len(data), sha[:16])

with open(os.path.join(RAW, 'manifest.json'), 'w', encoding='utf-8') as f:
    json.dump(manifest, f, ensure_ascii=False, indent=2)
    f.write('\n')
