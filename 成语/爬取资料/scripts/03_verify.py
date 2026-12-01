# -*- coding: utf-8 -*-
"""核验 成语词库.tsv：字段、词面、拼音、词频、排序、音节数。"""
import os
import re
import sys
from collections import Counter

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), '成语词库.tsv')
HANZI = re.compile(r'^[㐀-鿿]+$')
SYLL = re.compile(r'^[a-z0-9]+$')

# 人工核定的读音抽检（含多音字与易错字）
CHECK = {
    '画蛇添足': 'hua4 she2 tian1 zu2',
    '守株待兔': 'shou3 zhu1 dai4 tu4',
    '一鸣惊人': 'yi1 ming2 jing1 ren2',
    '阿弥陀佛': 'e1 mi2 tuo2 fo2',
    '阿鼻地狱': 'a1 bi2 di4 yu4',
    '差强人意': 'cha1 qiang2 ren2 yi4',
    '参差不齐': 'cen1 ci1 bu4 qi2',
    '图穷匕见': 'tu2 qiong2 bi3 xian4',
    '叶公好龙': 'ye4 gong1 hao4 long2',
    '叶落归根': 'ye4 luo4 gui1 gen1',
    '一国两制': 'yi1 guo2 liang3 zhi4',
    '一衣带水': 'yi1 yi1 dai4 shui3',
    '了如指掌': 'liao3 ru2 zhi3 zhang3',
    '了不得': 'liao3 bu4 de2',
}


def main():
    with open(OUT, encoding='utf-8') as f:
        lines = f.read().splitlines()
    errs = []
    rows = []
    for i, line in enumerate(lines, 1):
        parts = line.split('\t')
        if len(parts) != 3:
            errs.append('line %d: %d fields' % (i, len(parts)))
            continue
        w, p, fr = parts
        rows.append((w, p, fr, i))
        if not HANZI.match(w):
            errs.append('line %d: non-hanzi word %r' % (i, w))
        syll = p.split()
        if len(syll) != len(w):
            errs.append('line %d %s: syllables %d != chars %d' %
                        (i, w, len(syll), len(w)))
        for s in syll:
            if not SYLL.match(s):
                errs.append('line %d %s: bad syllable %r' % (i, w, s))
        if not fr.isdigit() or not (600 <= int(fr) <= 900):
            errs.append('line %d %s: bad freq %r' % (i, w, fr))

    words = [r[0] for r in rows]
    dup = [w for w, c in Counter(words).items() if c > 1]
    if dup:
        errs.append('duplicate words: %d e.g. %s' % (len(dup), dup[:5]))

    keys = [(-int(r[2]), r[1], r[0]) for r in rows]
    if keys != sorted(keys):
        errs.append('sort order wrong')

    lut = {r[0]: r[1] for r in rows}
    checked = 0
    for w, expect in CHECK.items():
        if w in lut:
            checked += 1
            if lut[w] != expect:
                errs.append('pinyin check %s: got %s expect %s' %
                            (w, lut[w], expect))

    print('rows:', len(rows))
    print('length dist:', dict(sorted(Counter(len(w) for w in words).items())))
    print('freq range:', min(int(r[2]) for r in rows), max(int(r[2]) for r in rows))
    print('checked pinyin:', checked)
    if errs:
        print('FAIL:')
        for e in errs[:60]:
            print(' ', e)
        sys.exit(1)
    print('ALL CHECKS PASSED')


if __name__ == '__main__':
    main()
