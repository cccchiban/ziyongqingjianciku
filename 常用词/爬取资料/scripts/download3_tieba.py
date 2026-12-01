# -*- coding: utf-8 -*-
"""第三轮：补抓百度贴吧公开数据集到 raw3/贴吧/。

第一轮的贴吧语料只有三个源（kirp/ruozhiba-raw、
Orphanage/Baidu_Tieba_SunXiaochuan、roycehe/tieba），合计 1341.63 万字。
本轮补三个源：

  kris    KrisTHL181/tieba-sunxiaochuan-ruozhi  孙笑川吧与弱智吧 2026-11 快照
          主题帖 17.2 万、楼层 778.7 万、楼中楼 851.5 万，正文 2.20 亿字符
  kangya  Orphanage/Baidu_Tieba_KangYaBeiGuo    抗压背锅吧 106 页帖子详情
  hanv    Hanversion/Tieba-SomeInteresting      孙笑川、弱智、航空母舰、中国人口四吧
          的标题与最热回复，2025-03-05

源文件全部来自 HuggingFace（robots 为 Allow: /）。下载按 API 返回的字节数校验，
已存在且大小相符的文件直接跳过，可重复运行。

用法：python download3_tieba.py [--only kris|kangya|hanv]
"""
import argparse
import json
import os
import sys
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                     # 常用词/爬取资料
RAW3 = os.path.join(ROOT, "raw3", "贴吧")

REPOS = {
    "kris": {
        "repo": "KrisTHL181/tieba-sunxiaochuan-ruozhi",
        "sub": "kris",
        "keep": ("shards/threads/", "shards/posts/", "shards/comments/", "meta/"),
        "note": "孙笑川吧与弱智吧 2007-04 至 2026-11 快照，正文 2.20 亿字符",
    },
    "kangya": {
        "repo": "Orphanage/Baidu_Tieba_KangYaBeiGuo",
        "sub": "kangyabeiguo",
        "keep": ("data/",),
        "note": "抗压背锅吧帖子详情 106 页",
    },
    "hanv": {
        "repo": "Hanversion/Tieba-SomeInteresting",
        "sub": "hanversion",
        "keep": ("mujian_train.json", "renkou_train.json", "ruozhiba_train.json",
                 "sunxiaochuan_train.json"),
        "note": "孙笑川、弱智、航空母舰、中国人口四吧标题与最热回复（2025-03-05）",
    },
}

SESS = requests.Session()
SESS.trust_env = False


def listing(repo):
    r = SESS.get("https://huggingface.co/api/datasets/%s?blobs=true" % repo, timeout=60)
    r.raise_for_status()
    return [(s["rfilename"], s.get("size") or 0) for s in r.json()["siblings"]]


def download(repo, path, size, target):
    url = "https://huggingface.co/datasets/%s/resolve/main/%s" % (repo, path)
    if os.path.exists(target) and size and os.path.getsize(target) == size:
        return "skip"
    os.makedirs(os.path.dirname(target), exist_ok=True)
    tmp = target + ".part"
    for attempt in range(4):
        try:
            with SESS.get(url, stream=True, timeout=300) as r:
                r.raise_for_status()
                done = 0
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
                        done += len(chunk)
            if size and done != size:
                raise IOError("字节数不符 %d != %d" % (done, size))
            os.replace(tmp, target)
            return "ok"
        except Exception as e:
            sys.stderr.write("  重试 %s：%s\n" % (path, e))
            time.sleep(3 * (attempt + 1))
    raise SystemExit("下载失败：%s" % url)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    args = ap.parse_args()

    manifest = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "files": []}
    names = [args.only] if args.only else list(REPOS)
    for name in names:
        cfg = REPOS[name]
        files = [(p, s) for p, s in listing(cfg["repo"])
                 if p.startswith(cfg["keep"]) or p in cfg["keep"]]
        total = sum(s for _, s in files)
        print("%-7s %-46s %3d 个文件 %.1f MB" % (name, cfg["repo"], len(files), total / 1e6),
              flush=True)
        for path, size in files:
            target = os.path.join(RAW3, cfg["sub"], path.replace("/", os.sep))
            st = download(cfg["repo"], path, size, target)
            manifest["files"].append({
                "source": cfg["repo"], "path": path, "bytes": size,
                "target": os.path.relpath(target, RAW3).replace(os.sep, "/"),
                "note": cfg["note"],
            })
            print("   %-4s %-58s %8.2f MB" % (st, path, size / 1e6), flush=True)

    os.makedirs(RAW3, exist_ok=True)
    with open(os.path.join(RAW3, "_manifest3.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print("清单写入 raw3/贴吧/_manifest3.json，共 %d 个文件 %.1f MB"
          % (len(manifest["files"]), sum(x["bytes"] for x in manifest["files"]) / 1e6))


if __name__ == "__main__":
    main()
