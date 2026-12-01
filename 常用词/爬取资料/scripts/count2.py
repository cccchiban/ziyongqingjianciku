# -*- coding: utf-8 -*-
"""对 raw2/ 下四类语料分源做 jieba 分词与词频统计。

语域与文档切分：
  名著  books   一个回/节一个文档（文件内以空行分段）
  小说  novel   一份小说片段一个文档
  天涯  tianya  一个帖子一个文档
  贴吧  tieba   一个帖子一个文档

输出 stats2/src_<语域>.csv（word, df, tf）与 stats2/stats_meta.json。
df 是文档频数，tf 是总出现次数；后续分档按 df，避免长帖灌水。
"""
import csv
import glob
import json
import os
import re
import sys

import jieba

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW2 = os.path.join(ROOT, "raw2")
RAW3 = os.path.join(ROOT, "raw3")
OUT = os.path.join(ROOT, "stats2")

CJK = re.compile(r"^[\u3400-\u9fff]+$")
URL = re.compile(r"(https?://\S+|www\.\S+)")
AT = re.compile(r"@[\w\-\u4e00-\u9fff]+")
TOPIC = re.compile(r"#([^#\n]{1,30})#")
BRACKET = re.compile(r"\[[^\]\n]{1,8}\]")
HTML = re.compile(r"&[a-zA-Z]+;|&#\d+;")
SPACE = re.compile(r"[\s\u3000\xa0]+")
# 数据集与论坛页面自带的格式标记，不是正文。
# 贴吧语料是「帖子：标题+正文 回复：跟帖」的拼接格式，这两个冒号是分隔符，
# 整条剔掉，否则「回复」会凭格式标记冲到词频榜首。
MARK = re.compile(r"<\|im_(start|end)\|>|(?:^|\s)(?:帖子|回复|标题|楼主)\s*[:：]")
# 天涯帖子页眉页脚的固定串：作者、日期、客户端签名、编辑记录
BOILER = re.compile(
    r"^.*(作者\s*[:：]|日期\s*[:：]|来自天涯社区|本帖最后由|编辑于|回复日期|"
    r"点击\s*[:：]|举报\s*\d|赞\s*\(\d+\)|收藏\s*\(\d+\)).*$", re.M)


def clean(text):
    text = URL.sub(" ", text)
    text = AT.sub(" ", text)
    text = TOPIC.sub(r"\1", text)
    text = BRACKET.sub(" ", text)
    text = HTML.sub(" ", text)
    text = MARK.sub(" ", text)
    text = BOILER.sub(" ", text)
    text = SPACE.sub(" ", text)
    return text.strip()


def docs_books():
    for path in sorted(glob.glob(os.path.join(RAW2, "名著", "*.txt"))):
        txt = open(path, encoding="utf-8").read()
        for chunk in txt.split("\n\n"):
            if len(chunk) >= 50:
                yield chunk


def docs_novel():
    for path in sorted(glob.glob(os.path.join(RAW2, "小说", "*.json"))):
        if os.path.basename(path) == "_manifest.json":
            continue
        try:
            data = json.load(open(path, encoding="utf-8"))
        except Exception as e:
            sys.stderr.write("skip %s: %s\n" % (path, e))
            continue
        if not isinstance(data, list):
            continue
        for item in data:
            if isinstance(item, dict):
                txt = " ".join(str(item.get(k, "")) for k in ("input", "output", "text", "content"))
            else:
                txt = str(item)
            if len(txt) >= 50:
                yield txt


def docs_tianya():
    for path in sorted(glob.glob(os.path.join(RAW2, "天涯", "**", "*.txt"), recursive=True)):
        txt = open(path, encoding="utf-8", errors="ignore").read()
        if len(txt) >= 50:
            yield txt


def docs_tieba():
    for path in sorted(glob.glob(os.path.join(RAW2, "贴吧", "*.jsonl"))):
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                txt = d.get("text") if isinstance(d, dict) else str(d)
                if txt and len(txt) >= 2:
                    yield txt
    for path in sorted(glob.glob(os.path.join(RAW2, "贴吧", "*.csv"))):
        with open(path, encoding="utf-8", errors="ignore") as f:
            r = csv.DictReader(f)
            for row in r:
                txt = " ".join(v for v in (row.get("title"), row.get("detail")) if v)
                if len(txt) >= 2:
                    yield txt
    # 第三轮补抓的贴吧数据集，已由 build3_tieba.py 规整为一行一个文档
    for path in sorted(glob.glob(os.path.join(RAW3, "贴吧", "norm", "*.jsonl"))):
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                txt = d.get("text") if isinstance(d, dict) else str(d)
                if txt and len(txt) >= 2:
                    yield txt


SOURCES = {
    "books": docs_books,
    "novel": docs_novel,
    "tianya": docs_tianya,
    "tieba": docs_tieba,
}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--domains", default=",".join(SOURCES),
                    help="只重算指定语域，逗号分隔，默认全部")
    args = ap.parse_args()
    wanted = [x.strip() for x in args.domains.split(",") if x.strip()]
    unknown = [x for x in wanted if x not in SOURCES]
    if unknown:
        raise SystemExit("未知语域：%s" % unknown)

    os.makedirs(OUT, exist_ok=True)
    meta = {"per_source": {}}
    meta_path = os.path.join(OUT, "stats_meta.json")
    if os.path.exists(meta_path):
        # 只重算部分语域时，其余语域的统计结果原样保留
        meta["per_source"] = json.load(open(meta_path, encoding="utf-8")).get("per_source", {})

    for name in wanted:
        gen = SOURCES[name]
        df, tf = {}, {}
        docs = chars = 0
        for text in gen():
            docs += 1
            text = clean(text)
            chars += len(text)
            seen = set()
            for w in jieba.cut(text):
                if len(w) < 2 or not CJK.match(w):
                    continue
                tf[w] = tf.get(w, 0) + 1
                if w not in seen:
                    seen.add(w)
                    df[w] = df.get(w, 0) + 1
        rows = sorted(df.items(), key=lambda x: (-x[1], -tf[x[0]], x[0]))
        path = os.path.join(OUT, "src_%s.csv" % name)
        with open(path, "w", encoding="utf-8", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(["word", "df", "tf"])
            for w, d in rows:
                wr.writerow([w, d, tf[w]])
        meta["per_source"][name] = {"docs": docs, "chars": chars, "vocab": len(df)}
        print("%-8s %7d 篇 %10d 字 %7d 词" % (name, docs, chars, len(df)), flush=True)

    meta["sources"] = {
        "books": "中文维基文库 24 部古典与近代白话小说（繁体转简体）",
        "novel": "HuggingFace honghaier/chinese-novel-dataset 小说续写语料（原书片段）",
        "tianya": "GitHub gaoshilei/tianya-bak 天涯帖子备份（docx/pdf 抽文字）",
        "tieba": "HuggingFace kirp/ruozhiba-raw、Orphanage/Baidu_Tieba_SunXiaochuan、roycehe/tieba、"
                 "KrisTHL181/tieba-sunxiaochuan-ruozhi、Orphanage/Baidu_Tieba_KangYaBeiGuo、"
                 "Hanversion/Tieba-SomeInteresting",
    }
    with open(os.path.join(OUT, "stats_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(json.dumps(meta["per_source"], ensure_ascii=False))


if __name__ == "__main__":
    main()
