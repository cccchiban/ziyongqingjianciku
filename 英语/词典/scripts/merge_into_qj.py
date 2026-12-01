# -*- coding: utf-8 -*-
"""把英语词典词库并入 综合词库.qj，并同步 .tsv/.txt/.dict.yaml。

规矩沿用成语、植物两轮：
1. 既有词一律保留综合库的读音与词频，只新增词面——英文词条与中文拼音码位不重叠，
   但 `meme`、`nsfw`、`APP` 这类既有英文条目仍以综合库为准，避免覆盖旧库的人工档位。
2. 新增词沿用词典库自身的 560—1145 档，不重定档：这一档是按既有英文条目
   （软件名 1120、流行词 900、文学专名 790—900）对齐的，英文码位 "t h e" 与
   中文拼音 "the" 不同串，不会挤占中文候选。
3. 同码保护：去声调后编码完全相同的既有词若词频更高，新增词压到对手之下。

用法：
  python merge_into_qj.py --preview   # 只读预检
  python merge_into_qj.py            # 写盘
"""
import hashlib
import io
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE
while not os.path.exists(os.path.join(ROOT, '综合词库.qj')):
    ROOT = os.path.dirname(ROOT)
QJ = os.path.join(ROOT, '综合词库.qj')
COPIES = [os.path.join(ROOT, '综合词库.tsv'), os.path.join(ROOT, '综合词库.txt')]
DICT = os.path.join(ROOT, '综合词库.dict.yaml')
SRC = os.path.join(ROOT, '英语', '词典', '英语词典词库.tsv')
BACKUP = os.path.join(ROOT, '.omnicrawl', '.agent_tmp', 'files', '综合词库.qj.pre_english_dict')

HEADER = ('# Rime dictionary\n# encoding: utf-8\n#\n'
          '# 由 综合词库.tsv 转换：编码为源拼音去声调，权重为源词频，词面未改动。\n'
          '# 单独挂载：把 schema 的 translator/dictionary 指向本文件；\n'
          '# 与 rime_ice 合用时在 rime_ice.dict.yaml 的 import_tables 里按权重顺序追加本词典。\n'
          '#\n---\nname: 综合词库\nversion: "1.0"\nsort: by_weight\n...\n')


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


def main(preview=False):
    base = load3(QJ)
    src = load3(SRC)
    before = len(base)
    print('综合库原有 %d，英语词典 %d' % (before, len(src)))

    best = {}
    for w, (py, f) in base.items():
        c = bare(py)
        if c not in best or f > best[c][1]:
            best[c] = (w, f)

    added = kept = guarded = 0
    raised = []
    code_clash = []
    for w, (py, fr) in src.items():
        if w in base:
            opy, ofr = base[w]
            kept += 1
            if ofr < fr:
                raised.append((w, ofr, fr))
            if opy != py:
                code_clash.append((w, opy, py))
            continue

        nf = fr
        c = bare(py)
        if c in best:
            rival, rf = best[c]
            if nf >= rf:
                nf = max(rf - 1, 51)
                guarded += 1
        base[w] = (py, nf)
        added += 1
        if c not in best or nf > best[c][1]:
            best[c] = (w, nf)

    print('新增 %d，已存在保持原值 %d，同码保护 %d' % (added, kept, guarded))
    print('合并后 %d 条，预期增量 %d' % (len(base), added))
    assert len(base) == before + added

    if code_clash:
        print('\n既有词面但编码不同（保留综合库编码）%d 条，前 10：' % len(code_clash))
        for w, opy, npy in code_clash[:10]:
            print('  %-16s 综合库 %-24s 词典库 %s' % (w, opy, npy))
    if raised:
        print('\n既有词面但词典库词频更高（保持原值，不提频）%d 条，前 10：' % len(raised))
        for w, ofr, nfr in raised[:10]:
            print('  %-16s 综合库 %-5d 词典库 %d' % (w, ofr, nfr))

    if preview:
        print('\n预检模式，未写盘')
        return

    lines = ['%s\t%s\t%d' % (w, py, fr) for w, (py, fr) in base.items()]
    lines.sort(key=lambda s: (lambda p: (-int(p[2]), p[1], p[0]))(s.split('\t')))

    os.makedirs(os.path.dirname(BACKUP), exist_ok=True)
    if not os.path.exists(BACKUP):
        shutil.copyfile(QJ, BACKUP)
        print('备份 %s' % BACKUP)

    with io.open(QJ, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    for c in COPIES:
        shutil.copyfile(QJ, c)
    print('写出 %s 及 %d 份副本，共 %d 条' % (QJ, len(COPIES), len(lines)))

    dlines = []
    skipped = []
    for s in lines:
        w, py, fr = s.split('\t')
        if '/' in py or w.startswith('#'):
            skipped.append(w)
            continue
        dlines.append('%s\t%s\t%s' % (w, ' '.join(x.rstrip('012345') for x in py.split(' ')), fr))
    with io.open(DICT, 'w', encoding='utf-8', newline='\n') as f:
        f.write(HEADER)
        f.write('\n'.join(dlines) + '\n')
    print('写出 %s，词条 %d，剔除 %d' % (DICT, len(dlines), len(skipped)))

    for p in [QJ] + COPIES:
        print('%s md5 %s' % (os.path.basename(p),
                             hashlib.md5(open(p, 'rb').read()).hexdigest()))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    main(preview='--preview' in sys.argv)
