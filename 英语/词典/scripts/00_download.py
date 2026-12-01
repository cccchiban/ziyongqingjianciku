"""下载英语词典词库的原始数据：ECDICT 词条表。

ECDICT 是开源英汉双解词典数据库，词条合并自 cdict 开源词典（Linux 版 StarDict 主词库），
并按 BNC 与当代语料库校对补全，同时带柯林斯星级、牛津三千核心词标记与各类考试大纲标签。

用法：python 00_download.py
输出：data/ecdict.csv（约 63 MiB，已列入 .gitignore，可随时重拉）
"""

import hashlib
import os
import urllib.request

URL = "https://raw.githubusercontent.com/skywind3000/ECDICT/master/ecdict.csv"
HERE = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.join(HERE, "data", "ecdict.csv")
EXPECT_SIZE = 66009548


def main():
    os.makedirs(os.path.dirname(DEST), exist_ok=True)
    if os.path.exists(DEST) and os.path.getsize(DEST) == EXPECT_SIZE:
        print("已存在，大小一致，跳过下载：%s" % DEST)
    else:
        print("下载 %s" % URL)
        with urllib.request.urlopen(URL, timeout=120) as resp, open(DEST, "wb") as f:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
    size = os.path.getsize(DEST)
    print("大小 %d 字节%s" % (size, "" if size == EXPECT_SIZE else "（与预期 %d 不符）" % EXPECT_SIZE))
    digest = hashlib.md5(open(DEST, "rb").read()).hexdigest()
    print("md5 %s" % digest)


if __name__ == "__main__":
    main()
