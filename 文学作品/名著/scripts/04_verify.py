# -*- coding: utf-8 -*-
"""核验名著词库：字段、唯一性、音节数、排序，以及重点专名读音抽检。"""
import os
import re
import sys
from collections import Counter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catalog import WORKS

CN = re.compile(r'^[㐀-鿿]+$')
SYLL = re.compile(r'^[a-z0-9]+$')

# 重点读音抽检（含多音字、音译名），expected 为数字调拼音
CHECK = {
    '阿Q': 'a1 q1', '阿Q正传': 'a1 q1 zhuan4',
    '单雄信': 'shan4 xiong2 xin4', '查理': 'zha1 li3',
    '曾国藩': 'zeng1 guo2 fan1', '繁漪': 'fan2 yi1', '蘩漪': 'fan2 yi1',
    '大仲马': 'da4 zhong4 ma3', '狄更斯': 'di2 geng1 si1',
    '莎士比亚': 'sha1 shi4 bi4 ya4', '哈姆雷特': 'ha1 mu3 lei2 te4',
    '奥菲莉亚': 'ao4 fei1 li4 ya4', '乔特鲁德': 'qiao2 te4 lu3 de2',
    '唐吉诃德': 'tang2 ji2 he1 de2', '吉诃德': 'ji2 he1 de2',
    '塞万提斯': 'sai1 wan4 ti2 si1', '薄伽丘': 'bo2 jia1 qiu1',
    '但丁': 'dan4 ding1', '荷马': 'he2 ma3',
    '俄狄浦斯': 'e2 di2 pu3 si1', '索福克勒斯': 'suo3 fu2 ke4 le4 si1',
    '托尔斯泰': 'tuo1 er3 si1 tai4', '陀思妥耶夫斯基': 'tuo2 si1 tuo3 ye1 fu1 si1 ji1',
    '奥斯特洛夫斯基': 'ao4 si1 te4 luo2 fu1 si1 ji1',
    '保尔柯察金': 'bao3 er3 ke1 cha2 jin1', '冬妮娅': 'dong1 ni1 ya4',
    '朱赫来': 'zhu1 he4 lai2', '达达尼昂': 'da2 da2 ni2 ang2',
    '爱斯梅拉达': 'ai4 si1 mei2 la1 da2', '加西莫多': 'jia1 xi1 mo1 duo1',
    '卡西莫多': 'ka3 xi1 mo1 duo1', '冉阿让': 'ran3 a1 rang4',
    '米里哀主教': 'mi3 li3 ai1 zhu3 jiao4', '沙威': 'sha1 wei1',
    '福尔摩斯': 'fu2 er3 mo2 si1', '柯南道尔': 'ke1 nan2 dao4 er3',
    '江户川柯南': 'jiang1 hu4 chuan1 ke1 nan2',
    '村上春树': 'cun1 shang4 chun1 shu4', '川端康成': 'chuan1 duan1 kang1 cheng2',
    '芥川龙之介': 'jie4 chuan1 long2 zhi1 jie4', '太宰治': 'tai4 zai3 zhi4',
    '光源氏': 'guang1 yuan2 shi4', '紫式部': 'zi3 shi4 bu4',
    '长坂坡': 'chang2 ban3 po1', '单刀赴会': 'dan1 dao1 fu4 hui4',
    '诸葛亮': 'zhu1 ge3 liang4', '贾宝玉': 'jia3 bao3 yu4',
    '王熙凤': 'wang2 xi1 feng4', '林黛玉': 'lin2 dai4 yu4',
    '鲁智深': 'lu3 zhi4 shen1', '武松': 'wu3 song1',
}

errs = []
for name, wiki, cat in WORKS:
    p = os.path.join(BASE, name + '词库.tsv')
    if not os.path.exists(p):
        errs.append('missing file: ' + name)
        continue
    lines = open(p, encoding='utf-8').read().splitlines()
    words = set()
    keys = []
    for i, line in enumerate(lines, 1):
        parts = line.split('\t')
        if len(parts) != 3:
            errs.append('%s:%d fields' % (name, i)); continue
        w, py, fr = parts
        if not CN.match(w):
            errs.append('%s:%d non-hanzi %r' % (name, i, w))
        if w in words:
            errs.append('%s:%d duplicate %s' % (name, i, w))
        words.add(w)
        syll = py.split()
        if len(syll) != len(w):
            errs.append('%s:%d syll %s' % (name, i, w))
        for s in syll:
            if not SYLL.match(s):
                errs.append('%s:%d bad syll %r in %s' % (name, i, s, w))
        if not fr.isdigit():
            errs.append('%s:%d bad freq %s' % (name, i, fr))
        keys.append((-int(fr), py, w))
    if keys != sorted(keys):
        errs.append('%s sort order' % name)

# 抽检读音（在合集里查）
comb = {}
for line in open(os.path.join(BASE, '世界文学作品合集.tsv'), encoding='utf-8'):
    w, py, fr = line.rstrip('\n').split('\t')
    comb[w] = py
for w, expect in CHECK.items():
    if w in comb and comb[w] != expect:
        errs.append('PINYIN %s: got %s expect %s' % (w, comb[w], expect))

nfiles = sum(1 for nm, _, _ in WORKS
             if os.path.exists(os.path.join(BASE, nm + '词库.tsv')))
print('files:', nfiles, '/', len(WORKS))
print('combined:', len(comb))
print('checked pinyin:', len([w for w in CHECK if w in comb]))
if errs:
    print('FAIL', len(errs))
    for e in errs[:60]:
        print(' ', e)
    sys.exit(1)
print('ALL CHECKS PASSED')
