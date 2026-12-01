# -*- coding: utf-8 -*-
"""生成 文学作品/名著/词库列表.md。"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catalog import WORKS, CATS

lines = [
    '# 世界文学名著词库',
    '',
    '每部作品一个 TSV，三列「词 \t 拼音 \t 词频」，按词频降序 → 拼音升序 → 词面升序。',
    f'共 {len(WORKS)} 部作品，另附 `世界文学作品合集.tsv`（跨作品去重，同词面取最高词频）。',
    '',
    '来源为中文维基百科各作品条目的通行中文译名，辅以通行译本的人物译名；'
    '音译专名读音人工核定，详见 `AGENT.md`「世界文学名著词库」节。',
    '',
]

for ci, cat in enumerate(CATS):
    works = [w for w in WORKS if w[2] == ci]
    lines.append('## ' + cat)
    lines.append('')
    lines.append('| 文件 | 词条数 | 维基条目 |')
    lines.append('| --- | ---: | --- |')
    for name, title, _ in works:
        p = os.path.join(BASE, name + '词库.tsv')
        n = sum(1 for _ in open(p, encoding='utf-8')) if os.path.exists(p) else 0
        lines.append(f'| `{name}词库.tsv` | {n} | {title} |')
    lines.append('')

out = os.path.join(BASE, '词库列表.md')
with open(out, 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(lines) + '\n')
print('wrote', out, len(lines), 'lines')
