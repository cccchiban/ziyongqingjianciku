# -*- coding: utf-8 -*-
"""挤压回归：逐编码比对合并前后第一名，确认日常词没被新词顶掉。"""
import io
import os
from collections import Counter

ROOT = os.getcwd()
NEW = os.path.join(ROOT, '综合词库.qj')
OLD = os.path.join(ROOT, '.omnicrawl/.agent_tmp/files/综合词库.qj.pre_idiom_lit')
COMMON = os.path.join(ROOT, '常用词/常用词.tsv')

def load(p):
    d = {}
    for line in io.open(p, encoding='utf-8'):
        q = line.rstrip('\n').split('\t')
        if len(q) >= 3 and q[0]:
            d[q[0]] = (q[1], int(q[2]))
    return d

def bare(py): return ' '.join(s.rstrip('012345') for s in py.split(' '))

old, new = load(OLD), load(NEW)
common = set()
for line in io.open(COMMON, encoding='utf-8'):
    q = line.rstrip('\n').split('\t')
    if len(q) >= 3: common.add(q[0])

def top(d):
    best = {}
    for w, (py, f) in d.items():
        c = bare(py)
        if c not in best or f > best[c][1]:
            best[c] = (w, f)
    return best

bo, bn = top(old), top(new)
# 合并前后每个编码的第一名变化
changed = []
for c, (w, f) in bo.items():
    nc = bn.get(c)
    if nc and nc[0] != w:
        changed.append((c, w, f, nc[0], nc[1]))
print('编码第一名变化 %d' % len(changed))
# 其中旧第一名是常用词的
bad = [x for x in changed if x[1] in common]
print('日常词被顶掉 %d' % len(bad))
for x in bad[:30]: print('   ', x)

# >=600 档净增
h0 = sum(1 for w,(p,f) in old.items() if f>=600)
h1 = sum(1 for w,(p,f) in new.items() if f>=600)
print('>=600 档 %d -> %d，净增 %d' % (h0,h1,h1-h0))
m0 = sum(1 for w,(p,f) in old.items() if f>=400)
m1 = sum(1 for w,(p,f) in new.items() if f>=400)
print('>=400 档 %d -> %d，净增 %d' % (m0,m1,m1-m0))
# 新增词词频分布
newfreq = Counter()
for w in new:
    if w not in old:
        f = new[w][1]
        newfreq[f//100*100]+=1
print('新增词词频分布', dict(sorted(newfreq.items())))
