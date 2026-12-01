# -*- coding: utf-8 -*-
"""由四份开源成语词典数据生成 成语词库.tsv。

词面只保留纯汉字；拼音优先取各源自带且与字数相等者，转数字声调（ü 写 v、
轻声写 5），否则用 pypinyin 词组读音；词频取语料 df（有则锚定 900）或按
「词典共识数 + 词长」分档。
"""
import csv
import json
import os
import re
import unicodedata
from collections import Counter

from pypinyin import pinyin, Style

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, 'raw')
CORPUS = os.path.join(os.path.dirname(os.path.dirname(BASE)),
                      '常用词', '爬取资料', 'stats', 'wordfreq.csv')
OUT = os.path.join(os.path.dirname(BASE), '成语词库.tsv')

HANZI = re.compile(r'^[㐀-鿿]+$')
TONE = {'\u0304': '1', '\u0301': '2', '\u030c': '3', '\u0300': '4'}


def load(name):
    with open(os.path.join(RAW, name), encoding='utf-8') as f:
        return json.load(f)


def tokenize_pinyin(raw):
    """把无空格的数字调拼音 ('shen1si1shu2lv4') 切成音节列表；空格分隔的原样返回。"""
    if ' ' in raw.strip():
        return raw.strip().split()
    # 无空格：每个音节以数字结尾，n 可以是声母也可在 en/eng/in/ing 后
    toks = re.findall(r'[a-z]+[0-5]', raw.lower())
    return toks if toks else raw.split()


def hanzi_pinyin(raw):
    """把 'huà shé tiān zú' 或 'shen1si1shu2lv4' 转成 'shen1 si1 shu2 lv4'。"""
    if not raw:
        return ''
    out = []
    for tok in tokenize_pinyin(raw):
        if not tok:
            continue
        # 已经是数字调音节（shen1、lv4），直接归一后收下
        m = re.fullmatch(r'([a-z]+)([0-5])', tok.lower())
        if m:
            out.append(m.group(1).replace('ü', 'v') + m.group(2))
            continue
        n = unicodedata.normalize('NFKD', tok)
        # ǜ/ǚ 等分解后丢掉变音符会变成 lu/nu，先从原 token 记下是否需要 v
        need_v = any(c in 'üǖǘǚǜ' for c in tok)
        tone = '5'
        for c in n:
            if c in TONE:
                tone = TONE[c]
                break
        base = ''.join(c for c in n if not unicodedata.combining(c))
        base = base.lower()
        if need_v:
            base = re.sub(r'([ln])u$', r'\1v', base)
        base = re.sub(r'[^a-z]', '', base)
        if not base:
            return ''
        out.append(base + tone)
    return ' '.join(out)


# 合法拼音音节：挡住 bui/roo/boi 这类明显拼写错误
INITIAL = ''.join(chr(c) for c in
                  [98,112,109,102,100,116,110,108,103,107,104,106,113,120,122,99,115,114,121,119])
FINAL = ('a|o|e|ai|ei|ao|ou|an|en|ang|eng|ong|er|'
         'i|ia|ie|iao|iu|ian|in|iang|ing|iong|'
         'u|ua|uo|uai|ui|uan|un|uang|ueng|'
         'v|ve|van|vn')
VALID_SYLL = re.compile(
    r'^(?:zh|ch|sh|[%s])?(?:%s|ng|n|m)[0-5]$' % (INITIAL, FINAL))


def valid_pinyin(p):
    return all(VALID_SYLL.match(s) for s in p.split())


def pypinyin_for(word):
    syll = pinyin(word, style=Style.TONE3, neutral_tone_with_five=True)
    return ' '.join(x[0].replace('ü', 'v') for x in syll)


def main():
    # 词典来源。xinhua 与 idiom_database 同源，后者只作交叉校验不算独立共识。
    smeteor = {e['Word']: (e.get('PinYinNumber', '') or e.get('PinYin', ''))
               for e in load('idiom_dict_smeteor.json') if e.get('Word')}
    xinhua = {e['word']: e.get('pinyin', '') for e in load('xinhua_idiom.json')}
    fixed = {w: (v.get('拼音') or '') for w, v in load('fixed_phrases.json').items()}
    sources = [smeteor, xinhua, fixed]

    # corpus df
    df = {}
    with open(CORPUS, encoding='utf-8') as f:
        for row in csv.DictReader(f):
            df[row['word']] = int(row['df'])

    words = set().union(*[set(s) for s in sources])
    words = {w for w in words if HANZI.match(w) and 2 <= len(w) <= 15}
    print('after hanzi filter:', len(words))

    # 丢弃词面被截断的脏词条：xinhua 里有「沧横流」（拼音却是 cāng hǎi
    # héng liú 4 音节）这类残词，正确全形通常在别的源里。判据：任一源的
    # 原始拼音音节数 > 词面字数。带逗号的俗语是音节数 == 汉字数，不受影响。
    def trunc(w):
        for s in sources:
            if w in s and s[w] and len(tokenize_pinyin(s[w])) > len(w):
                return True
        return False

    words = {w for w in words if not trunc(w)}
    print('after trunc filter:', len(words))

    # 拼音：优先选与汉字数相等、能正确转换的源，按 smeteor>xinhua>fixed 顺序
    pys = {}
    stat = Counter()
    for w in words:
        chosen = ''
        for s in sources:
            if w not in s:
                continue
            cand = hanzi_pinyin(s[w])
            # 源里有些拼音完全无声调（bushi、zhubi），转出来全是 5，不能要
            if cand and all(x.endswith('5') for x in cand.split()) and len(w) > 1:
                continue
            if cand and len(cand.split()) == len(w) and valid_pinyin(cand):
                chosen = cand
                break
        if not chosen:
            chosen = pypinyin_for(w)
            stat['pypinyin'] += 1
        elif not valid_pinyin(chosen):
            chosen = pypinyin_for(w)
            stat['pypinyin'] += 1
        else:
            stat['source'] += 1
        pys[w] = chosen
    print('pinyin source:', dict(stat))

    # 独立词典共识数（smeteor、xinhua、fixed 三份）
    consensus = Counter()
    for s in sources:
        for w in words:
            if w in s:
                consensus[w] += 1

    # 词频：三份独立词典都收的「核心成语」进高档，语料 df 只在同一档内微调；
    # 单源/双源的冷僻成语按共识数与词长降档。这样「画蛇添足」「守株待兔」
    # 这类经典不会被「对不起」「不好意思」等日常短语（语料 df 极高）压过。
    def freq(w):
        c = consensus[w]
        v = df.get(w) or 0
        if c >= 3:
            # 核心成语 830—880，语料 df 每 60 加 1 分，封顶 880
            return min(880, 830 + min(50, v // 60))
        if c == 2:
            return min(790, 740 + min(50, v // 30))
        # 单源：700 左右，长词递减
        return max(600, 700 - max(0, len(w) - 4) * 12)

    rows = sorted(((w, pys[w], freq(w)) for w in words),
                  key=lambda r: (-r[2], r[1], r[0]))
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        for w, p, fr in rows:
            f.write('%s\t%s\t%d\n' % (w, p, fr))
    print('wrote', OUT, len(rows))
    print('length dist', dict(sorted(Counter(len(w) for w in words).items())))
    print('top 15:', rows[:15])


if __name__ == '__main__':
    main()
