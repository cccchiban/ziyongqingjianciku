# -*- coding: utf-8 -*-
"""把 raw3/贴吧/ 下三个新数据集规整成统一的 jsonl 文档流，供 count2.py 统计。

输出 raw3/贴吧/norm/<源>.jsonl，一行一个文档 {"text": ..., "src": ...}：

  kris_threads   threads 分片，标题 + 首楼正文
  kris_posts     posts 分片，楼层回复正文（7.8 百万条）
  kris_comments  comments 分片，楼中楼正文（8.5 百万条）
  kangya         抗压背锅吧，标题 + 楼主内容 + 回复列表
  hanv           四个吧的标题与最热回复

两条清洗约定：

* Hanversion 的 think 字段是 DeepSeek-v3 生成的思考链，不是贴吧原文，整段丢弃，
  只取 question / answer。
* 同一条正文在多个源重复出现时只留第一次（孙笑川吧两轮语料大面积重叠），
  既按本批内部去重，也对照 raw2/贴吧 的旧语料去重，避免同一段话被数两遍。

用法：python build3_tieba.py
"""
import csv
import glob
import hashlib
import io
import json
import os
import sys

import zstandard as zstd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW2 = os.path.join(ROOT, "raw2", "贴吧")
RAW3 = os.path.join(ROOT, "raw3", "贴吧")
NORM = os.path.join(RAW3, "norm")


def key(text):
    # 8 字节整数指纹，比 32 位十六进制串省三倍内存（本轮要去重 1600 万条正文）
    return int.from_bytes(hashlib.blake2b(text.encode("utf-8"), digest_size=8).digest(), "big")


def old_keys():
    """raw2/贴吧 旧语料的正文指纹，用于跨轮去重。"""
    seen = set()
    for path in sorted(glob.glob(os.path.join(RAW2, "*.jsonl"))):
        with io.open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                t = (d.get("text") if isinstance(d, dict) else str(d)) or ""
                t = t.strip()
                if t:
                    seen.add(key(t))
    for path in sorted(glob.glob(os.path.join(RAW2, "*.csv"))):
        with io.open(path, encoding="utf-8", errors="ignore", newline="") as f:
            for row in csv.DictReader(f):
                t = " ".join(v for v in (row.get("title"), row.get("detail")) if v).strip()
                if t:
                    seen.add(key(t))
    return seen


def zst_lines(path):
    dctx = zstd.ZstdDecompressor()
    with open(path, "rb") as fh:
        with dctx.stream_reader(fh) as reader:
            text = io.TextIOWrapper(reader, encoding="utf-8", errors="ignore")
            for line in text:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except Exception:
                    continue


def docs_kris():
    for path in sorted(glob.glob(os.path.join(RAW3, "kris", "shards", "threads", "*.jsonl.zst"))):
        for d in zst_lines(path):
            yield "kris_threads", " ".join(x for x in (d.get("title"), d.get("text")) if x)
    for path in sorted(glob.glob(os.path.join(RAW3, "kris", "shards", "posts", "*.jsonl.zst"))):
        for d in zst_lines(path):
            yield "kris_posts", d.get("text") or ""
    for path in sorted(glob.glob(os.path.join(RAW3, "kris", "shards", "comments", "*.jsonl.zst"))):
        for d in zst_lines(path):
            yield "kris_comments", d.get("text") or ""


def docs_kangya():
    for path in sorted(glob.glob(os.path.join(RAW3, "kangyabeiguo", "data", "**", "*.json"),
                                   recursive=True)):
        try:
            data = json.load(io.open(path, encoding="utf-8"))
        except Exception as e:
            sys.stderr.write("skip %s: %s\n" % (path, e))
            continue
        if not isinstance(data, list):
            continue
        for it in data:
            if not isinstance(it, dict):
                continue
            parts = [it.get("标题") or "", it.get("楼主内容") or ""]
            replies = it.get("回复列表") or []
            if isinstance(replies, list):
                parts.extend(str(r) for r in replies if r)
            yield "kangya", " ".join(p for p in parts if p)


def docs_hanv():
    for name in ("sunxiaochuan_train.json", "ruozhiba_train.json",
                 "mujian_train.json", "renkou_train.json"):
        path = os.path.join(RAW3, "hanversion", name)
        if not os.path.exists(path):
            continue
        try:
            data = json.load(io.open(path, encoding="utf-8"))
        except Exception as e:
            sys.stderr.write("skip %s: %s\n" % (path, e))
            continue
        for it in data:
            if not isinstance(it, dict):
                continue
            # think 字段是模型生成的思考链，不属于贴吧正文
            yield "hanv", " ".join(x for x in (it.get("question"), it.get("answer")) if x)


SOURCES = (("kris", docs_kris), ("kangya", docs_kangya), ("hanv", docs_hanv))


def main():
    os.makedirs(NORM, exist_ok=True)
    old = old_keys()
    seen = set(old)
    print("旧语料去重指纹 %d 条" % len(seen), flush=True)

    for name, gen in SOURCES:
        out = os.path.join(NORM, "%s.jsonl" % name)
        n = dup_old = dup_new = 0
        chars = 0
        with io.open(out, "w", encoding="utf-8", newline="\n") as f:
            for src, text in gen():
                text = " ".join((text or "").split())
                if len(text) < 2:
                    continue
                k = key(text)
                if k in seen:
                    if k in old:
                        dup_old += 1
                    else:
                        dup_new += 1
                    continue
                seen.add(k)
                f.write(json.dumps({"text": text, "src": src}, ensure_ascii=False) + "\n")
                n += 1
                chars += len(text)
        print("%-7s 文档 %8d 字 %10d 重复(旧语料 %d / 本批 %d) -> %s"
              % (name, n, chars, dup_old, dup_new, os.path.basename(out)), flush=True)


if __name__ == "__main__":
    main()
