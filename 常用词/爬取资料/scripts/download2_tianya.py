# -*- coding: utf-8 -*-
"""抓取天涯社区帖子备份（gaoshilei/tianya-bak），落成 raw2/天涯/<板块>/<帖子>.txt。

该备份把每个帖子打包成 rar，内含 Word（.docx）正文与配图。流程：
GitHub 取文件树 → 按板块挑若干压缩包 → 下载 → tar 解包 → docx 取文字。
只取正文文字，图片与版式丢弃；每篇落一个 txt，便于按「帖」计文档频数。
"""
import http.client
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
RAW2 = os.path.join(os.path.dirname(HERE), "raw2", "天涯")
REPO = "gaoshilei/tianya-bak"
BRANCH = "master"
PER_BOARD = 20          # 每个板块挑多少个压缩包
MAX_BYTES = 12 * 1024 * 1024   # 单个压缩包上限，过大的多为图册
UA = "qingjian-corpus/1.0"


def http_get(url, timeout=180):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def repo_tree():
    d = json.loads(http_get("https://api.github.com/repos/%s/git/trees/%s?recursive=1"
                            % (REPO, BRANCH), timeout=60))
    return [x for x in d["tree"] if x["type"] == "blob" and x["path"].endswith(".rar")]


def docx_text(data):
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        xml = z.read("word/document.xml").decode("utf-8", "ignore")
    except Exception:
        return ""
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab[^>]*/>", " ", xml)
    xml = re.sub(r"<[^>]+>", "", xml)
    import html
    txt = html.unescape(xml)
    txt = re.sub(r"[ \t\u3000]+", " ", txt)
    txt = re.sub(r"\n{2,}", "\n", txt)
    return txt.strip()


def pdf_text(path):
    """这些 PDF 多为网页转存，带文字层；纯扫描件取不出字，直接跳过。"""
    try:
        from pypdf import PdfReader
        reader = PdfReader(path)
        parts = []
        for pg in reader.pages:
            parts.append(pg.extract_text() or "")
        txt = "\n".join(parts)
    except Exception as e:
        sys.stderr.write("   pdf failed: %s\n" % e)
        return ""
    txt = re.sub(r"[ \t\u3000]+", " ", txt)
    return txt.strip()


def rar_to_texts(path):
    """用 bsdtar 解到临时目录，再按扩展名抽文字。"""
    out = []
    with tempfile.TemporaryDirectory() as td:
        try:
            subprocess.run(["tar", "-xf", path, "-C", td],
                           check=True, capture_output=True, timeout=600)
        except Exception as e:
            sys.stderr.write("   untar failed: %s\n" % e)
            return out
        for root, _, files in os.walk(td):
            for fn in files:
                fp = os.path.join(root, fn)
                low = fn.lower()
                if low.endswith(".docx"):
                    txt = docx_text(open(fp, "rb").read())
                elif low.endswith(".pdf"):
                    txt = pdf_text(fp)
                elif low.endswith(".txt"):
                    try:
                        txt = open(fp, encoding="utf-8", errors="ignore").read()
                    except Exception:
                        continue
                else:
                    continue
                if len(txt) > 500:
                    out.append((os.path.splitext(fn)[0], txt))
    return out


def safe(name, limit=80):
    name = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", name).strip(" .")
    return name[:limit] or "untitled"


def main():
    os.makedirs(RAW2, exist_ok=True)
    blobs = repo_tree()
    boards = {}
    for b in blobs:
        board = b["path"].split("/")[0]
        boards.setdefault(board, []).append(b)
    print("板块：%s" % {k: len(v) for k, v in boards.items()})

    manifest, total_chars, total_docs = [], 0, 0
    cachedir = os.path.join(RAW2, "_rar")
    os.makedirs(cachedir, exist_ok=True)
    for board, items in sorted(boards.items()):
        cand = [x for x in items if x["size"] <= MAX_BYTES]
        # 取中等体量、按大小排序后均匀抽样，避免全是大部头或全是短帖
        cand.sort(key=lambda x: x["size"])
        step = max(1, len(cand) // PER_BOARD)
        pick = cand[::step][:PER_BOARD]
        if not pick:
            pick = sorted(items, key=lambda x: x["size"])[:PER_BOARD]
        outdir = os.path.join(RAW2, safe(board))
        os.makedirs(outdir, exist_ok=True)
        print("[%s] %d 个包" % (board, len(pick)), flush=True)
        for it in pick:
            stem = safe(os.path.splitext(os.path.basename(it["path"]))[0], 60)
            tmp = os.path.join(cachedir, stem + ".rar")
            if not os.path.exists(tmp) or os.path.getsize(tmp) == 0:
                enc = "/".join(urllib.parse.quote(s) for s in it["path"].split("/"))
                url = "https://raw.githubusercontent.com/%s/%s/%s" % (REPO, BRANCH, enc)
                try:
                    open(tmp, "wb").write(http_get(url))
                except Exception as e:
                    sys.stderr.write("   get failed %s: %s\n" % (it["path"], e))
                    time.sleep(2)
                    continue
                time.sleep(0.4)
            texts = rar_to_texts(tmp)
            if not texts:
                sys.stderr.write("   no text in %s\n" % it["path"])
            for i, (name, txt) in enumerate(texts):
                fn = stem + ("" if len(texts) == 1 else "_%02d" % (i + 1)) + ".txt"
                with open(os.path.join(outdir, fn), "w", encoding="utf-8",
                          newline="\n") as f:
                    f.write(txt + "\n")
                total_chars += len(txt)
                total_docs += 1
        manifest.append({"board": board, "archives": len(pick)})

    meta = {"repo": REPO, "archives": len(manifest),
            "docs": total_docs, "chars": total_chars, "boards": manifest}
    with open(os.path.join(RAW2, "_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print("天涯：%d 篇 %d 字" % (total_docs, total_chars))


if __name__ == "__main__":
    main()
