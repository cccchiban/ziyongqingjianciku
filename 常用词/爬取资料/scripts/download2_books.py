# -*- coding: utf-8 -*-
"""抓取中文维基文库的古典白话小说（名著）全文，落成 raw2/名著/<书名>.txt。

只取「书名/第xxx回」「书名/卷xxx」这类正文子页，跳过凡例、序、目录。
维基文库原文多为繁体，入库前统一转简体（OpenCC t2s），与词库其余部分一致。
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

import opencc

HERE = os.path.dirname(os.path.abspath(__file__))
RAW2 = os.path.join(os.path.dirname(HERE), "raw2", "名著")
API = "https://zh.wikisource.org/w/api.php"
UA = "qingjian-corpus/1.0 (personal input-method dictionary; contact: local user)"

BOOKS = [
    "紅樓夢", "三國演義", "西遊記", "儒林外史", "聊齋志異",
    "封神演義", "鏡花緣", "老殘遊記", "官場現形記", "二十年目睹之怪現狀",
    "孽海花", "醒世恆言", "喻世明言", "警世通言", "初刻拍案驚奇",
    "東周列國志", "隋唐演義", "說岳全傳", "兒女英雄傳", "三俠五義",
    "世說新語", "浮生六記", "駱駝祥子", "呼蘭河傳",
]

# 子页里属于出版说明、校勘、目录一类，不进正文
SKIP_SEG = ("凡例", "序", "目錄", "目录", "小引", "後記", "后记", "前言",
            "附錄", "附录", "作者", "校勘", "說明", "说明", "導讀", "导读",
            "題詞", "题词", "緣起", "缘起")

SLEEP = 3.0
t2s = opencc.OpenCC("t2s")


def api(params, tries=6):
    params = dict(params, format="json", formatversion="2")
    url = API + "?" + urllib.parse.urlencode(params)
    delay = 10
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # 429/5xx 一律退避重试
            if i == tries - 1:
                raise
            sys.stderr.write("  retry %d after %ss (%s)\n" % (i + 1, delay, e))
            time.sleep(delay)
            delay = min(delay * 2, 120)


def list_pages(prefix):
    out, cont = [], None
    while True:
        p = {"action": "query", "list": "allpages", "apprefix": prefix,
             "aplimit": "200", "apnamespace": "0"}
        if cont:
            p["apcontinue"] = cont
        d = api(p)
        out += [x["title"] for x in d["query"]["allpages"]]
        cont = d.get("continue", {}).get("apcontinue")
        if not cont:
            return out
        time.sleep(SLEEP)


def clean(wikitext):
    s = wikitext
    s = re.sub(r"-\{(.*?)\}-", r"\1", s, flags=re.S)          # 繁简转换标记
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S)      # 脚注
    s = re.sub(r"<[^>]+>", "", s)                             # 其余 HTML
    s = re.sub(r"\{\{[^{}]*\}\}", strip_tpl, s)               # 模板（由内向外）
    s = re.sub(r"\{\{[^{}]*\}\}", strip_tpl, s)
    s = re.sub(r"\[\[[^\[\]]*?\|([^\[\]]*?)\]\]", r"\1", s)    # [[a|b]] → b
    s = re.sub(r"\[\[([^\[\]]*?)\]\]", r"\1", s)               # [[a]] → a
    s = re.sub(r"\[https?://\S+\s*([^\]]*)\]", r"\1", s)       # 外链
    s = re.sub(r"^=+.*?=+\s*$", "", s, flags=re.M)             # 标题行
    s = re.sub(r"'{2,}", "", s)                               # 粗斜体
    s = re.sub(r"^[*#:;]+\s*", "", s, flags=re.M)              # 列表/缩进符号
    # 回目导航行（「回目录 下一回」「上一回 回目录」）不是正文
    s = "\n".join(ln for ln in s.split("\n")
                  if not re.fullmatch(r"[\s回目录上下第前後后]*", ln))
    s = re.sub(r"[ \t\u3000]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


TPL_KEEP = re.compile(r"[\u3400-\u9fff]")


def strip_tpl(m):
    """{{center|正文}} / {{~~|正文}} 保留正文，纯样式模板整体丢掉。"""
    body = m.group(0)[2:-2]
    parts = body.split("|")
    if len(parts) >= 2:
        cand = parts[-1].strip()
        if cand and TPL_KEEP.search(cand) and "=" not in parts[0]:
            return cand
    return ""


def fetch_pages(titles):
    """按 20 个一页批量取 wikitext。"""
    got = {}
    for i in range(0, len(titles), 20):
        batch = titles[i:i + 20]
        d = api({"action": "query", "prop": "revisions", "rvslots": "main",
                 "rvprop": "content", "titles": "|".join(batch), "redirects": "1"})
        for p in d["query"]["pages"]:
            if "missing" in p or "revisions" not in p:
                continue
            got[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
        time.sleep(SLEEP)
    return got


def main():
    os.makedirs(RAW2, exist_ok=True)
    only = sys.argv[1:]
    manifest = []
    for book in BOOKS:
        if only and book not in only:
            continue
        pages = [t for t in list_pages(book + "/")
                 if t.startswith(book + "/")]
        body = [t for t in pages
                if not any(k in t.split("/", 1)[1] for k in SKIP_SEG)]
        if len(body) < 3:
            sys.stderr.write("skip %s: only %d chapter pages\n" % (book, len(body)))
            continue
        texts = fetch_pages(body)
        chunks = []
        for t in body:
            if t not in texts:
                continue
            txt = t2s.convert(clean(texts[t]))
            if len(txt) > 200:
                chunks.append(txt)
        joined = "\n\n".join(chunks)
        out = os.path.join(RAW2, book + ".txt")
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(joined + "\n")
        manifest.append((book, len(chunks), len(joined)))
        print("%-12s %3d 章 %8d 字" % (book, len(chunks), len(joined)), flush=True)
        time.sleep(SLEEP)

    mpath = os.path.join(RAW2, "_manifest.json")
    old = []
    if os.path.exists(mpath):
        old = json.load(open(mpath, encoding="utf-8"))
    merged = {x["book"]: x for x in old}
    for b, c, n in manifest:
        merged[b] = {"book": b, "chapters": c, "chars": n}
    rows = [merged[k] for k in BOOKS if k in merged]
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print("合计 %d 部 %d 字" % (len(rows), sum(x["chars"] for x in rows)))


if __name__ == "__main__":
    main()
