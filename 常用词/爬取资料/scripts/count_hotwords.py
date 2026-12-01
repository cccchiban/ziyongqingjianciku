# -*- coding: utf-8 -*-
"""给「词典外热词白名单」算语料证据：整串出现的文档数与总次数。

热词表里的词大多切不出来（jieba 把「笑死我了」切成 笑 / 死 / 我 / 了），
拿不到分词统计，所以统一按整串在贴吧语料里扫一遍：df 是含该串的文档数，
tf 是出现总次数。切得出来的词仍以 count3_tieba.py 的分词统计为准，见 gen_tsv2.py。

输入：scripts/data/hotwords.txt（# 开头为注释）
      raw2/贴吧 + raw3/贴吧/norm（与 tieba 语域同一批语料）
输出：stats2/hotwords.csv（word, df, tf）

用法：python count_hotwords.py [--jobs 8]
"""
import argparse
import csv
import io
import json
import os
import re
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "stats2")
WORDS = os.path.join(HERE, "data", "hotwords.txt")

sys.path.insert(0, HERE)
import count3_tieba  # noqa: E402  复用同一套切片与语料清单

PATTERN = None
WORDSET = None


def load_words():
    words = []
    with io.open(WORDS, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            words.append(line)
    return sorted(set(words), key=len, reverse=True)


def init_worker(words):
    global PATTERN, WORDSET
    PATTERN = re.compile("|".join(map(re.escape, words)))
    WORDSET = set(words)


def scan_chunk(task):
    path, start, end, kind = task
    df, tf = {}, {}
    if kind == "csv":
        with io.open(path, encoding="utf-8", errors="ignore", newline="") as f:
            rows = list(csv.DictReader(f))
        texts = [" ".join(v for v in (r.get("title"), r.get("detail")) if v) for r in rows]
    else:
        texts = []
        for line in count3_tieba.iter_slice(path, start, end):
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            texts.append(d.get("text") if isinstance(d, dict) else str(d))
    for text in texts:
        if not text:
            continue
        hit = set()
        for m in PATTERN.finditer(text):
            w = m.group(0)
            tf[w] = tf.get(w, 0) + 1
            hit.add(w)
        for w in hit:
            df[w] = df.get(w, 0) + 1
    return df, tf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=8)
    args = ap.parse_args()

    words = load_words()
    todo = count3_tieba.tasks()
    print("热词 %d 条，语料 %d 片，%d 进程" % (len(words), len(todo), args.jobs), flush=True)

    df, tf = {}, {}
    with Pool(args.jobs, initializer=init_worker, initargs=(words,)) as pool:
        for d1, t1 in pool.imap_unordered(scan_chunk, todo, chunksize=1):
            for w, v in t1.items():
                tf[w] = tf.get(w, 0) + v
            for w, v in d1.items():
                df[w] = df.get(w, 0) + v

    os.makedirs(OUT, exist_ok=True)
    with io.open(os.path.join(OUT, "hotwords.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["word", "df", "tf"])
        for w in sorted(words, key=lambda x: (-tf.get(x, 0), x)):
            wr.writerow([w, df.get(w, 0), tf.get(w, 0)])

    miss = [w for w in words if not tf.get(w)]
    print("有命中 %d 条，零命中 %d 条 %s" % (len(words) - len(miss), len(miss), miss))
    print("命中前 25：")
    for w in sorted(words, key=lambda x: -tf.get(x, 0))[:25]:
        print("   %-6s df=%-7d tf=%-7d" % (w, df.get(w, 0), tf.get(w, 0)))


if __name__ == "__main__":
    main()
