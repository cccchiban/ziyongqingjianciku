# -*- coding: utf-8 -*-
"""把成语库与世界文学名著合集并入 综合词库.qj，并同步 .tsv/.txt/.dict.yaml。

沿用植物库并行的三条规矩：
1. 词频重定档：源库独立档位不能直接用（成语 616—880、文学 810—900），
   净新增按语料 df 插值、无 df 按词长落 296—380，避免整批挤进高分档。
2. 同码保护：去声调后编码相同的既有日常词（常用词白名单）不许被新增词压过。
3. 读音：既有词一律保留综合库读音。1432 条成语冲突里 1430 条综合库正确
   （语流变调、轻声都对，新库是未变调的引用式且源数据有大量拼写错误）；
   文学专名 31 条冲突逐条查维基词典后发现两库各有对错，无可靠依据批量覆盖。
   新库的核定读音只用于新增词面。
"""
import csv
import hashlib
import io
import math
import os
import shutil
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE
while not os.path.exists(os.path.join(ROOT, '综合词库.qj')):
    ROOT = os.path.dirname(ROOT)
QJ = os.path.join(ROOT, '综合词库.qj')
COPIES = [os.path.join(ROOT, '综合词库.tsv'), os.path.join(ROOT, '综合词库.txt')]
DICT = os.path.join(ROOT, '综合词库.dict.yaml')
IDIOM = os.path.join(ROOT, '成语', '成语词库.tsv')
LIT = os.path.join(ROOT, '文学作品', '名著', '世界文学作品合集.tsv')
COMMON = os.path.join(ROOT, '常用词', '常用词.tsv')
WORDFREQ = os.path.join(ROOT, '常用词', '爬取资料', 'stats', 'wordfreq.csv')
REPORT = os.path.join(HERE, 'stats', 'merge_report.txt')

LADDER = {2: 380, 3: 365, 4: 352, 5: 340, 6: 330, 7: 322, 8: 315,
          9: 310, 10: 305, 11: 300, 12: 296}
DF_ANCHORS = [(1, 214), (30, 217), (60, 228), (100, 253), (200, 288),
              (400, 333), (800, 401), (1600, 480), (3200, 571),
              (10000, 702), (50000, 853)]

# 读音：既有词一律保留综合库读音。预检显示成语 1430/1432 条冲突里综合库正确
# （语流变调、轻声都对，新库引用式且源数据大量拼写错误）；文学专名 31 条冲突
# 里逐条查维基词典后发现两库各有对错（波塞冬应 bo1 sai4 综合库对、伊丽莎白应
# yi1 li4 sha1 bai2 也是综合库对），没有可靠依据批量覆盖，故一律不动旧读音。
# 新库的核定读音只用于新增词面。

# 剔除：新增词面里没有需要剔除的——二字新增词（不世/卒然/横失/磨动/祛累/驻跸）
# 都是文言成语用词，不与日常高频含义冲突；故本轮剔除为空。
DROP = {}


def bare(py):
    return ' '.join(s.rstrip('012345') for s in py.split(' '))


def load3(p):
    d = {}
    with io.open(p, encoding='utf-8') as f:
        for line in f:
            q = line.rstrip('\n').split('\t')
            if len(q) >= 3 and q[0]:
                d[q[0]] = (q[1], int(q[2]))
    return d


def load_set(p):
    s = set()
    with io.open(p, encoding='utf-8') as f:
        for line in f:
            q = line.rstrip('\n').split('\t')
            if len(q) >= 3:
                s.add(q[0])
    return s


def load_df():
    d = {}
    with io.open(WORDFREQ, encoding='utf-8') as f:
        r = csv.reader(f)
        next(r)
        for row in r:
            if len(row) >= 3:
                d[row[0]] = int(row[1])
    return d


def df_to_freq(d):
    if d <= DF_ANCHORS[0][0]:
        return DF_ANCHORS[0][1]
    for (x0, y0), (x1, y1) in zip(DF_ANCHORS, DF_ANCHORS[1:]):
        if d <= x1:
            t = (math.log10(d) - math.log10(x0)) / (math.log10(x1) - math.log10(x0))
            return int(round(y0 + t * (y1 - y0)))
    return DF_ANCHORS[-1][1]


def tier(w, df):
    if len(w) == 1:
        return 600
    if w in df:
        return df_to_freq(df[w])
    return LADDER.get(len(w), 296)


def main(preview=False):
    base = load3(QJ)
    idiom = load3(IDIOM)
    lit = load3(LIT)
    common = load_set(COMMON)
    df = load_df()
    before = len(base)
    print('综合库原有 %d，成语库 %d，文学合集 %d' % (before, len(idiom), len(lit)))

    # 同码对手：既有词里每个编码词频最高者
    best = {}
    for w, (py, f) in base.items():
        c = bare(py)
        if c not in best or f > best[c][1]:
            best[c] = (w, f)

    added = unchanged = guarded = dropped = 0
    idiom_new = lit_new = 0
    for src, name in [(idiom, '成语'), (lit, '文学')]:
        for w, (py, fr) in src.items():
            if w in DROP:
                dropped += 1
                continue
            if w in base:
                # 既有词：读音与词频一律不动，以综合库为准
                unchanged += 1
                continue

            # 新词：重定档 + 同码保护
            nf = tier(w, df)
            c = bare(py)
            if c in best:
                rival, rf = best[c]
                # 日常词白名单：压到对手之下（原规则）
                if rival in common and nf > rf:
                    nf = max(rf - 1, 51)
                    guarded += 1
                # 通用同码保护：任何既有词只要词频更高，新增词一律不许反超，
                # 哪怕新词有 df——低频段的 df 插值（df=2→215）会高于综合库里
                # 标准写法原有的低词频（趋之若鹜 74），导致异体字排到正字前面。
                elif rival not in common and nf >= rf:
                    nf = max(rf - 1, 51)
                    guarded += 1
            base[w] = (py, nf)
            added += 1
            if name == '成语':
                idiom_new += 1
            else:
                lit_new += 1

    print('新增 %d（成语 %d，文学 %d），保持原值 %d，同码保护 %d，剔除 %d'
          % (added, idiom_new, lit_new, unchanged, guarded, dropped))
    print('合并后 %d 条，预期增量 %d' % (len(base), added))
    assert len(base) == before + added

    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with io.open(REPORT, 'w', encoding='utf-8', newline='\n') as f:
        f.write('综合库 %d -> %d，新增 %d（成语 %d，文学 %d）\n'
                % (before, len(base), added, idiom_new, lit_new))
        f.write('保持原值 %d，同码保护 %d，剔除 %d\n'
                % (unchanged, guarded, dropped))
        f.write('读音：既有词一律保留综合库读音（冲突逐条核查后两库各有对错，不批量覆盖）\n\n')

    if preview:
        print('预检模式，未写盘')
        return

    lines = ['%s\t%s\t%d' % (w, py, fr) for w, (py, fr) in base.items()]
    lines.sort(key=lambda s: (lambda p: (-int(p[2]), p[1], p[0]))(s.split('\t')))
    with io.open(QJ, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    for c in COPIES:
        shutil.copyfile(QJ, c)
    print('写出 %s 及 %d 份副本，共 %d 条' % (QJ, len(COPIES), len(lines)))

    # 重新生成 dict.yaml
    HEADER = ('# Rime dictionary\n# encoding: utf-8\n#\n'
              '# 由 综合词库.tsv 转换：编码为源拼音去声调，权重为源词频，词面未改动。\n'
              '# 单独挂载：把 schema 的 translator/dictionary 指向本文件；\n'
              '# 与 rime_ice 合用时在 rime_ice.dict.yaml 的 import_tables 里按权重顺序追加本词典。\n'
              '#\n---\nname: 综合词库\nversion: "1.0"\nsort: by_weight\n...\n')
    dlines = []
    skipped = []
    for s in lines:
        w, py, fr = s.split('\t')
        if '/' in py or w.startswith('#'):
            skipped.append(w)
            continue
        code = ' '.join(x.rstrip('012345') for x in py.split(' '))
        dlines.append('%s\t%s\t%s' % (w, code, fr))
    with io.open(DICT, 'w', encoding='utf-8', newline='\n') as f:
        f.write(HEADER)
        f.write('\n'.join(dlines) + '\n')
    print('写出 %s，词条 %d，剔除 %d' % (DICT, len(dlines), len(skipped)))


if __name__ == '__main__':
    main(preview='--preview' in sys.argv)
