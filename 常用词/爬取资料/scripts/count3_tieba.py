# -*- coding: utf-8 -*-
"""第三轮贴吧语料的分片并行统计，产出 stats2/src_tieba.csv。

口径与 count2.py 的 docs_tieba 完全一致（jieba 精确分词、词面只留纯汉字、长度 ≥2、
df 记文档频数、tf 记总次数），只是把工作按字节切成片丢给多进程，因为本轮贴吧语料
从 1341.63 万字涨到 2 亿字以上，单进程要跑一小时。

输入：raw2/贴吧 的三个旧数据集 + raw3/贴吧/norm 的规整结果。
输出：stats2/src_tieba.csv（word, df, tf），并把 stats_meta.json 里 tieba 一节改成新值，
其余语域保持不动。

用法：python count3_tieba.py [--jobs 8]
"""
import argparse
import csv
import glob
import io
import json
import os
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW2 = os.path.join(ROOT, "raw2", "贴吧")
RAW3 = os.path.join(ROOT, "raw3", "贴吧", "norm")
OUT = os.path.join(ROOT, "stats2")

sys.path.insert(0, HERE)
import count2  # noqa: E402  复用同一套清洗与词面判据


def tasks(chunk_bytes=8 << 20):
    """把每个输入文件按字节切片，返回 [(path, start, end, kind)]。"""
    out = []
    for path in sorted(glob.glob(os.path.join(RAW2, "*.jsonl"))) + \
            sorted(glob.glob(os.path.join(RAW3, "*.jsonl"))):
        size = os.path.getsize(path)
        n = max(1, size // chunk_bytes)
        for k in range(n):
            out.append((path, size * k // n, size * (k + 1) // n, "jsonl"))
    for path in sorted(glob.glob(os.path.join(RAW2, "*.csv"))):
        out.append((path, 0, os.path.getsize(path), "csv"))
    return out


def iter_slice(path, start, end):
    """取 [start, end) 内的完整行，不重不漏。

    切点落在行中间时，前半行归上一片、后半行归下一片：先看 start 前一个字节是不是
    换行，据此决定要不要丢掉首行；末行同理只在 end 未到文件尾时丢弃。
    按 b"\\n" 切字节是安全的——UTF-8 多字节序列里不会出现 0x0A。
    """
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        if start > 0:
            f.seek(start - 1)
            prev = f.read(1)
        else:
            prev = b"\n"
        f.seek(start)
        buf = f.read(end - start)
    lines = buf.split(b"\n")
    if prev != b"\n":
        lines = lines[1:]
    if end < size:
        lines = lines[:-1]
    return [x.decode("utf-8", "ignore") for x in lines]


def count_chunk(task):
    path, start, end, kind = task
    import jieba  # 每个进程各建一次前缀词典
    df, tf = {}, {}
    docs = chars = 0
    if kind == "csv":
        with io.open(path, encoding="utf-8", errors="ignore", newline="") as f:
            rows = list(csv.DictReader(f))
        texts = [" ".join(v for v in (r.get("title"), r.get("detail")) if v) for r in rows]
    else:
        texts = []
        for line in iter_slice(path, start, end):
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            texts.append(d.get("text") if isinstance(d, dict) else str(d))
    for text in texts:
        if not text or len(text) < 2:
            continue
        docs += 1
        text = count2.clean(text)
        chars += len(text)
        seen = set()
        for w in jieba.cut(text):
            if len(w) < 2 or not count2.CJK.match(w):
                continue
            tf[w] = tf.get(w, 0) + 1
            if w not in seen:
                seen.add(w)
                df[w] = df.get(w, 0) + 1
    return df, tf, docs, chars


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=8)
    args = ap.parse_args()

    todo = tasks()
    print("切片 %d 个，%d 进程" % (len(todo), args.jobs), flush=True)
    df, tf = {}, {}
    docs = chars = 0
    t0 = time.time()
    with Pool(args.jobs) as pool:
        for k, (d1, t1, n1, c1) in enumerate(pool.imap_unordered(count_chunk, todo, chunksize=1), 1):
            docs += n1
            chars += c1
            for w, v in t1.items():
                tf[w] = tf.get(w, 0) + v
            for w, v in d1.items():
                df[w] = df.get(w, 0) + v
            if k % 10 == 0 or k == len(todo):
                print("  %3d/%d 篇 %8d 字 %8d 词 %8d 用时 %.1f 分钟"
                      % (k, len(todo), docs, chars, len(df), (time.time() - t0) / 60), flush=True)

    rows = sorted(df.items(), key=lambda x: (-x[1], -tf.get(x[0], 0), x[0]))
    os.makedirs(OUT, exist_ok=True)
    with io.open(os.path.join(OUT, "src_tieba.csv"), "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["word", "df", "tf"])
        for w, d in rows:
            wr.writerow([w, d, tf.get(w, 0)])

    meta_path = os.path.join(OUT, "stats_meta.json")
    meta = json.load(io.open(meta_path, encoding="utf-8")) if os.path.exists(meta_path) else {"per_source": {}}
    meta.setdefault("per_source", {})["tieba"] = {"docs": docs, "chars": chars, "vocab": len(df)}
    meta.setdefault("sources", {})["tieba"] = (
        "HuggingFace kirp/ruozhiba-raw、Orphanage/Baidu_Tieba_SunXiaochuan、roycehe/tieba、"
        "KrisTHL181/tieba-sunxiaochuan-ruozhi、Orphanage/Baidu_Tieba_KangYaBeiGuo、"
        "Hanversion/Tieba-SomeInteresting")
    with io.open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print("贴吧语域：%d 篇 %d 字 %d 词，用时 %.1f 分钟"
          % (docs, chars, len(df), (time.time() - t0) / 60))
    print("前 20：", "、".join("%s(%d)" % (w, d) for w, d in rows[:20]))


if __name__ == "__main__":
    main()
