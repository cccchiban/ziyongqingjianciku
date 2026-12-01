# -*- coding: utf-8 -*-
"""核验英语词典并入后的四份产物：零丢失、零降频、行数、排序、dict.yaml 对齐、新增词落地。"""
import hashlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE
while not os.path.exists(os.path.join(ROOT, '综合词库.qj')):
    ROOT = os.path.dirname(ROOT)
QJ = os.path.join(ROOT, '综合词库.qj')
TSV = os.path.join(ROOT, '综合词库.tsv')
TXT = os.path.join(ROOT, '综合词库.txt')
DICT = os.path.join(ROOT, '综合词库.dict.yaml')
OLD = os.path.join(ROOT, '.omnicrawl', '.agent_tmp', 'files', '综合词库.qj.pre_english_dict')
SRC = os.path.join(ROOT, '英语', '词典', '英语词典词库.tsv')


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def load(p):
    d = {}
    with io.open(p, encoding='utf-8') as f:
        for line in f:
            q = line.rstrip('\n').split('\t')
            if len(q) >= 3:
                d[q[0]] = (q[1], int(q[2]))
    return d


def main():
    err = 0
    print('md5 qj =', md5(QJ))
    for p in (TSV, TXT):
        same = md5(p) == md5(QJ)
        print('md5 %s %s' % (os.path.basename(p), '一致' if same else '不一致'))
        err += 0 if same else 1

    old = load(OLD)
    cur = load(QJ)
    src = load(SRC)
    print('旧库 %d 条，新库 %d 条，词典库 %d 条' % (len(old), len(cur), len(src)))

    lost = [w for w in old if w not in cur]
    lowered = [(w, old[w][1], cur[w][1]) for w in old if w in cur and cur[w][1] < old[w][1]]
    print('旧库丢失 %d，旧词频降低 %d' % (len(lost), len(lowered)))
    err += 1 if lost else 0
    err += 1 if lowered else 0
    for x in lowered[:5]:
        print('   ', x)

    missing = [w for w in src if w not in cur]
    print('词典库未落地 %d' % len(missing))
    err += 1 if missing else 0

    diff = []
    for w, (py, fr) in src.items():
        if w in old:
            continue
        cpy, cfr = cur[w]
        if cfr != fr:
            diff.append((w, fr, cfr))
    print('新增词词频被同码保护下调 %d 条：%s'
          % (len(diff), '、'.join('%s %d→%d' % d for d in diff)))
    err += 1 if len(diff) > 5 else 0

    with io.open(QJ, encoding='utf-8') as f:
        lines = f.read().split('\n')
    assert lines[-1] == ''
    lines = lines[:-1]
    print('行数 %d' % len(lines))
    err += 0 if len(lines) == len(cur) else 1

    bad_field = bad_freq = bad_order = dup = 0
    seen = set()
    prev = None
    for line in lines:
        p = line.split('\t')
        if len(p) != 3:
            bad_field += 1
            continue
        w, py, fr = p
        if not fr.isdigit() or int(fr) <= 0:
            bad_freq += 1
        if w in seen:
            dup += 1
        seen.add(w)
        key = (-int(fr), py, w)
        if prev is not None and key < prev:
            bad_order += 1
        prev = key
    print('字段数异常 %d，词频异常 %d，重复词面 %d，排序错位 %d'
          % (bad_field, bad_freq, dup, bad_order))
    err += bad_field + bad_freq + dup + bad_order

    with io.open(DICT, encoding='utf-8') as f:
        text = f.read().split('\n')
    entries = text[text.index('...') + 1:]
    if entries and entries[-1] == '':
        entries = entries[:-1]
    print('dict.yaml 词条 %d，tsv %d' % (len(entries), len(lines)))

    mismatch = 0
    di = 0
    for i, b in enumerate(lines):
        w, py, fr = b.split('\t')
        if '/' in py or w.startswith('#'):
            continue
        code = ' '.join(s.rstrip('012345') for s in py.split(' '))
        if di >= len(entries):
            mismatch += 1
            break
        a = entries[di]
        di += 1
        if a != '%s\t%s\t%s' % (w, code, fr):
            mismatch += 1
            if mismatch <= 5:
                print('   第 %d 条不符: %r vs %r' % (i + 1, a, b))
    print('dict.yaml 与 tsv 不符 %d' % mismatch)
    err += mismatch

    print('抽检：' + '、'.join('%s(%s)' % (w, cur[w][1]) for w in
                             ['the', 'is', 'hello', 'computer', 'abandons', 'China'] if w in cur))
    print('核验', '通过' if err == 0 else '失败（%d 项）' % err)
    return 1 if err else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.exit(main())
