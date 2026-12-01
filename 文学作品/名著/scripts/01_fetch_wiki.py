# -*- coding: utf-8 -*-
"""抓取每部作品维基条目的 wikitext 到 raw/，带礼貌延迟与断点续跑。"""
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
RAW = os.path.join(BASE, 'raw')
os.makedirs(RAW, exist_ok=True)

sys.path.insert(0, HERE)
from catalog import WORKS


def fetch(title):
    url = ('https://zh.wikipedia.org/zh-hans/'
           + urllib.parse.quote(title, safe='') + '?action=raw')
    req = urllib.request.Request(url, headers={
        'User-Agent': 'ZiyouQingjianCikuBot/1.0 (literary wordlist research; contact: local)'})
    with urllib.request.urlopen(req, timeout=40) as r:
        text = r.read().decode('utf-8')
    # action=raw 不跟随重定向，手动展开 #REDIRECT [[目标]]
    for _ in range(4):
        m = re.match(r'\s*#REDIRECT\s*\[\[([^\]|#]+)', text, re.I)
        if not m:
            break
        target = m.group(1).strip()
        url = ('https://zh.wikipedia.org/zh-hans/'
               + urllib.parse.quote(target, safe='') + '?action=raw')
        req = urllib.request.Request(url, headers={
            'User-Agent': 'ZiyouQingjianCikuBot/1.0 (literary wordlist research)'})
        with urllib.request.urlopen(req, timeout=40) as r:
            text = r.read().decode('utf-8')
        time.sleep(0.2)
    return text


def main():
    ok = fail = cached = 0
    for i, (name, title, cat) in enumerate(WORKS, 1):
        dest = os.path.join(RAW, name + '.wiki')
        if os.path.exists(dest) and os.path.getsize(dest) > 100:
            cached += 1
            continue
        try:
            text = fetch(title)
            if len(text) < 100:
                raise ValueError('too short: %d' % len(text))
            with open(dest, 'w', encoding='utf-8') as f:
                f.write(text)
            ok += 1
            print('%3d/%d %s <- %s (%d chars)' % (i, len(WORKS), name, title, len(text)))
        except Exception as e:
            fail += 1
            print('%3d/%d FAIL %s: %s' % (i, len(WORKS), name, e))
        time.sleep(0.35)
    print('done ok=%d cached=%d fail=%d' % (ok, cached, fail))


if __name__ == '__main__':
    main()
