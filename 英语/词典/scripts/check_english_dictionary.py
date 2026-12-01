"""校验 英语/词典/英语词典词库.tsv：格式、排序、词面合法性，以及每条词面能否回溯到 ECDICT 源。

退出码 0 表示全部通过，1 表示有失败项。
"""

import csv
import os
import re
import sys
from collections import Counter

from wordfreq import zipf_frequency

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "data", "ecdict.csv")
TSV = os.path.abspath(os.path.join(HERE, "..", "英语词典词库.tsv"))

WORD_RE = re.compile(r"^[A-Za-z]+$")
FREQ_BASE, FREQ_TOP, ZIPF_SPAN, FREQ_STEP = 560, 1150, 75.6, 5
COLLINS_FLOOR = {"5": 900, "4": 850, "3": 800, "2": 750, "1": 700}
TAG_FLOOR = [({"zk", "gk", "cet4"}, 800), ({"cet6", "ky"}, 740),
             ({"toefl", "ielts"}, 680), ({"gre"}, 620)]
OXFORD_FLOOR = 900

failures = []


def fail(msg):
    failures.append(msg)


def band(word):
    z = zipf_frequency(word.lower(), "en")
    if z <= 0:
        return None
    value = FREQ_BASE + z * ZIPF_SPAN
    value = FREQ_BASE + round((value - FREQ_BASE) / FREQ_STEP) * FREQ_STEP
    return int(max(FREQ_BASE, min(FREQ_TOP, value)))


def tag_floor(rec):
    floor = OXFORD_FLOOR if rec["oxford"].strip() == "1" else 0
    star = rec["collins"].strip()
    if star in COLLINS_FLOOR:
        floor = max(floor, COLLINS_FLOOR[star])
    tags = set(rec["tag"].split())
    for wanted, value in TAG_FLOOR:
        if tags & wanted:
            floor = max(floor, value)
    return floor


# 1. 结构检查
raw = open(TSV, "rb").read()
if raw.startswith(b"\xef\xbb\xbf"):
    fail("文件带 BOM")
if b"\r\n" in raw:
    fail("存在 CRLF 行尾")
if not raw.endswith(b"\n"):
    fail("末行缺换行")

lines = raw.decode("utf-8").split("\n")[:-1]
rows = []
for i, line in enumerate(lines, 1):
    parts = line.split("\t")
    if len(parts) != 3:
        fail("第 %d 行字段数不是 3：%r" % (i, line))
        continue
    word, code, freq = parts
    rows.append((word, code, freq))
    if not WORD_RE.match(word):
        fail("第 %d 行词面含非拉丁字母或长度非法：%r" % (i, word))
    if code != " ".join(word):
        fail("第 %d 行拼音与词面不逐字符对应：%r / %r" % (i, word, code))
    if not freq.isdigit() or int(freq) <= 0:
        fail("第 %d 行词频不是正整数：%r" % (i, freq))

# 2. 词面唯一、排序
words = [r[0] for r in rows]
dups = [w for w, n in Counter(words).items() if n > 1]
if dups:
    fail("词面重复 %d 个：%s" % (len(dups), " ".join(dups[:20])))

keys = [(-int(r[2]), r[1], r[0]) for r in rows]
bad_order = sum(1 for a, b in zip(keys, keys[1:]) if a > b)
if bad_order:
    fail("排序不符合「词频降序 → 拼音升序 → 词面升序」，%d 处逆序" % bad_order)

# 3. 回溯源词典：每条词面都要能在 ECDICT 里找到，且词频可按规则复现
csv.field_size_limit(10 ** 9)
core = {}
forms = {}
with open(SRC, encoding="utf-8", newline="") as f:
    for rec in csv.DictReader(f):
        w = rec["word"].strip()
        if not WORD_RE.match(w) or w in core:
            continue
        if len(w) == 1 and w.lower() not in ("a", "i"):
            continue
        floor = tag_floor(rec)
        ranked = rec["bnc"].strip() not in ("", "0") or rec["frq"].strip() not in ("", "0")
        if ranked or floor:
            core[w] = max(band(w) or FREQ_BASE, floor)
            continue
        m = re.search(r"(?:^|/)0:([A-Za-z]+)", rec["exchange"])
        if m:
            forms.setdefault(w, m.group(1).lower())

lower_core = {}
for w, freq in core.items():
    lower_core.setdefault(w.lower(), freq)

untraced = []
freq_bad = []
for word, _code, freq in rows:
    expect = None
    if word in core:
        expect = core[word]
    else:
        lemma = forms.get(word)
        if lemma and lemma in lower_core:
            expect = band(word) or max(lower_core[lemma] - 40, FREQ_BASE)
    if expect is None:
        untraced.append(word)
    elif int(freq) != expect:
        freq_bad.append((word, freq, expect))

if untraced:
    fail("有 %d 条词面无法回溯到 ECDICT 主词条或变形关系：%s"
         % (len(untraced), " ".join(untraced[:20])))
if freq_bad:
    fail("有 %d 条词频与规则不符：%s"
         % (len(freq_bad), " ".join("%s(%s≠%s)" % t for t in freq_bad[:10])))

# 4. 汇总
dist = Counter(int(r[2]) for r in rows)
print("行数 %d，词面唯一 %s，排序 %s，字段与拼音 %s"
      % (len(rows), "通过" if not dups else "失败",
         "通过" if not bad_order else "失败",
         "通过" if not failures else "见下"))
print("词频区间 %d—%d，共 %d 档" % (min(dist), max(dist), len(dist)))
print("前 10 条：" + "、".join("%s(%s)" % (w, f) for w, _, f in rows[:10]))
print("回溯源词典：%s" % ("全部命中" if not untraced else "%d 条未命中" % len(untraced)))

if failures:
    print("\n失败 %d 项：" % len(failures))
    for msg in failures[:20]:
        print(" - " + msg)
    sys.exit(1)
print("\n全部通过。")
