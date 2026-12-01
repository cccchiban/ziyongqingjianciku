"""从 ECDICT 词典数据生成英语词典词库。

输入：scripts/data/ecdict.csv（ECDICT 原始词条表，77 万行）
输出：英语/词典/英语词典词库.tsv

收录口径：
  1. 词面纯拉丁字母、单 token（不含空格、连字符、撇号），长度不限，单字母 a / I 照收；
  2. 主词条：ECDICT 中带 BNC/COCA 语料名次，或带柯林斯星级、牛津三千、考试大纲标签的词条；
  3. 词形变化：exchange 字段标明是某主词条变形的（复数、过去式、现在分词等），
     且该主词条已收录；
  4. 词频：由 wordfreq 的 Zipf 频度线性映射到 560—1145，取 5 的整数倍分档；
     词频缺失的按考试大纲标签设下限，仍缺的取 560；变形词优先用自身频度，
     查不到时按主词条下调 40。

用法：
  python gen_english_dictionary.py            # 写出词库
  python gen_english_dictionary.py --report   # 只打印统计与抽样，不写盘
"""

import csv
import os
import re
import sys
from collections import Counter

from wordfreq import zipf_frequency

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "data", "ecdict.csv")
OUT = os.path.abspath(os.path.join(HERE, "..", "英语词典词库.tsv"))

WORD_RE = re.compile(r"^[A-Za-z]+$")

FREQ_BASE = 560      # 词频下限
FREQ_TOP = 1150      # 词频上限（Zipf 7.8 附近）
ZIPF_SPAN = 75.6     # 每 1.0 Zipf 对应的词频跨度
FREQ_STEP = 5

# 词典标签 → 词频下限。词条同时命中多个标签时取最高的一项。
COLLINS_FLOOR = {"5": 900, "4": 850, "3": 800, "2": 750, "1": 700}
TAG_FLOOR = [
    ({"zk", "gk", "cet4"}, 800),
    ({"cet6", "ky"}, 740),
    ({"toefl", "ielts"}, 680),
    ({"gre"}, 620),
]
OXFORD_FLOOR = 900

FORM_PENALTY = 40
FORM_FLOOR = 560


def band(zipf):
    """Zipf 频度 → 词频分档；0 表示该词不在统计语料里，返回 None。"""
    if zipf <= 0:
        return None
    value = FREQ_BASE + zipf * ZIPF_SPAN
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


def has_rank(rec):
    return rec["bnc"].strip() not in ("", "0") or rec["frq"].strip() not in ("", "0")


def read_entries():
    csv.field_size_limit(10 ** 9)
    with open(SRC, encoding="utf-8", newline="") as f:
        for rec in csv.DictReader(f):
            yield rec


def build():
    core = {}        # 词面 → (词面, 词频)
    forms = []       # (词面, 主词条小写)
    stats = Counter()
    case_seen = {}

    for rec in read_entries():
        stats["rows"] += 1
        word = rec["word"].strip()
        if not WORD_RE.match(word):
            stats["shape_skip"] += 1
            continue
        if len(word) == 1 and word.lower() not in ("a", "i"):
            stats["single_skip"] += 1
            continue

        floor = tag_floor(rec)
        if has_rank(rec) or floor:
            if word in core:
                stats["core_dup"] += 1
                continue
            stats["core_ranked" if has_rank(rec) else "core_tagged"] += 1
            freq = band(zipf_frequency(word.lower(), "en")) or FREQ_BASE
            core[word] = (word, max(freq, floor))
            case_seen.setdefault(word.lower(), set()).add(word)
            continue

        m = re.search(r"(?:^|/)0:([A-Za-z]+)", rec["exchange"])
        if m:
            forms.append((word, m.group(1).lower()))
            stats["form_total"] += 1

    stats["case_pairs"] = sum(1 for v in case_seen.values() if len(v) > 1)

    lower_core = {}
    for word, freq in core.values():
        lower_core.setdefault(word.lower(), freq)

    merged = dict(core)
    for word, lemma in forms:
        if lemma not in lower_core:
            continue
        if word in merged or word.lower() in lower_core:
            continue
        freq = band(zipf_frequency(word.lower(), "en"))
        if freq is None:
            freq = max(lower_core[lemma] - FORM_PENALTY, FORM_FLOOR)
        merged[word] = (word, freq)
        stats["form_kept"] += 1

    rows = [(word, " ".join(word), freq) for word, freq in merged.values()]
    rows.sort(key=lambda r: (-r[2], r[1], r[0]))
    return rows, stats


def main():
    report_only = "--report" in sys.argv
    rows, stats = build()

    print("源词条 %d 条，词面不合规剔除 %d 条，单字母剔除 %d 条"
          % (stats["rows"], stats["shape_skip"], stats["single_skip"]))
    print("主词条：有语料名次 %d 条，仅有词典标签 %d 条，重复词面 %d 条"
          % (stats["core_ranked"], stats["core_tagged"], stats["core_dup"]))
    print("大小写同形词面 %d 组" % stats["case_pairs"])
    print("变形词候选 %d 条，挂靠主词条保留 %d 条" % (stats["form_total"], stats["form_kept"]))
    print("合计 %d 条" % len(rows))
    print()
    print("词频分布（前 12 档）：")
    dist = Counter(r[2] for r in rows)
    for freq in sorted(dist, reverse=True)[:12]:
        print("  %4d  %6d" % (freq, dist[freq]))
    print()
    print("前 20 条：")
    for r in rows[:20]:
        print("  %s\t%s\t%d" % r)
    print("后 20 条：")
    for r in rows[-20:]:
        print("  %s\t%s\t%d" % r)

    if report_only:
        return

    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        for word, code, freq in rows:
            f.write("%s\t%s\t%d\n" % (word, code, freq))
    print("\n写出 %s" % OUT)


if __name__ == "__main__":
    main()
