# -*- coding: utf-8 -*-
"""把新版 常用词/常用词.tsv 并入 综合词库.qj / .tsv / .txt。

合并规则：
  * 词面去重，词频取两库最大值（只提不降）；
  * 新词按常用词库拼音入库；
  * 已存在的词条一律沿用综合库读音，不覆盖——本轮新增词条多是 pypinyin
    直出的低频词，多音字把握不如人工校过的综合库；确需改读音的，走
    PINYIN_FIX 核定表显式列出（上一轮 47 条继续生效）。
  * 与综合库同名但读音不同的条目全部记到 stats2/pinyin_conflicts2.txt 备查。
"""
import io
import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]      # 词库/
QJ = ROOT / "综合词库.qj"
TSV = ROOT / "综合词库.tsv"
TXT = ROOT / "综合词库.txt"
SRC = ROOT / "常用词" / "常用词.tsv"
STATS2 = ROOT / "常用词" / "爬取资料" / "stats2"

# 上一轮核定过的 47 条读音（常用词库正确、综合库错误），本轮继续强制生效
PINYIN_FIX = {
    "不间断": "bu4 jian4 duan4", "中奖": "zhong4 jiang3", "为主": "wei2 zhu3",
    "产假": "chan3 jia4", "人为": "ren2 wei2", "人为因素": "ren2 wei2 yin1 su4",
    "供应": "gong1 ying4", "关系": "guan1 xi5", "副本": "fu4 ben3",
    "好处": "hao3 chu5", "妖精": "yao1 jing5", "少爷": "shao4 ye2",
    "差异": "cha1 yi4", "带子": "dai4 zi5", "应用": "ying4 yong4",
    "成分": "cheng2 fen4", "折腾": "zhe1 teng5", "抹布": "ma1 bu4",
    "数码相机": "shu4 ma3 xiang4 ji1", "格子": "ge2 zi5", "模板": "mu2 ban3",
    "灾难": "zai1 nan4", "熟练": "shu2 lian4",
    "电子商务": "dian4 zi3 shang1 wu4", "电钻": "dian4 zuan4",
    "相位": "xiang4 wei4", "相机": "xiang4 ji1", "知识": "zhi1 shi5",
    "神曲": "shen2 qu3", "种树": "zhong4 shu4", "称为": "cheng1 wei2",
    "答应": "da1 ying5", "调和": "tiao2 he2", "转盘": "zhuan4 pan2",
    "较差": "jiao4 cha4", "适应": "shi4 ying4", "部署": "bu4 shu3",
    "重来": "chong2 lai2", "间隔": "jian4 ge2", "间隙": "jian4 xi4",
    "阵子": "zhen4 zi5", "静静地": "jing4 jing4 de5",
    "音乐": "yin1 yue4", "默默地": "mo4 mo4 de5",
    "分子": "fen4 zi3", "公差": "gong1 chai1", "倒数": "dao4 shu3",
}


def load(path):
    d = {}
    with io.open(path, encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 3 and p[0]:
                d[p[0]] = (p[1], int(p[2]))
    return d


def main():
    base = load(QJ)
    src = load(SRC)
    n0 = len(base)
    print("综合库原有 %d 条，常用词 %d 条" % (n0, len(src)))

    conflicts = [(w, base[w][0], src[w][0]) for w in src
                 if w in base and base[w][0] != src[w][0]
                 and w not in PINYIN_FIX]
    os.makedirs(STATS2, exist_ok=True)
    with io.open(STATS2 / "pinyin_conflicts2.txt", "w", encoding="utf-8",
                 newline="\n") as f:
        f.write("# 常用词库与综合库同名异读 %d 条（已存在词条一律沿用综合库读音）\n"
                % len(conflicts))
        for w, a, b in sorted(conflicts):
            f.write("%s\t综合库:%s\t常用词:%s\n" % (w, a, b))
    print("同名异读 %d 条，已沿用综合库读音并记入 pinyin_conflicts2.txt"
          % len(conflicts))

    added = 0
    raised = 0
    fixed = 0
    for w, (py, fq) in src.items():
        if w in base:
            old_py, old_fq = base[w]
            if w in PINYIN_FIX:
                py = PINYIN_FIX[w]
                if py != old_py:
                    fixed += 1
            else:
                py = old_py
            new_fq = max(old_fq, fq)
            raised += 1 if new_fq > old_fq else 0
            base[w] = (py, new_fq)
        else:
            base[w] = (PINYIN_FIX.get(w, py), fq)
            added += 1
    print("新增 %d 条，已存在 %d 条（其中被提频 %d），核定表改读音 %d 条"
          % (added, len(src) - added, raised, fixed))

    bad = [(w, py, base[w][0]) for w, py in PINYIN_FIX.items()
           if w not in base or base[w][0] != py]
    assert not bad, "核定读音未生效：%s" % bad[:5]
    print("%d 条核定读音全部生效" % len(PINYIN_FIX))

    assert len(base) == n0 + added, "词面数不符"
    assert added > 0, "未新增任何词条，拒绝写出"

    lines = ["%s\t%s\t%d" % (w, py, fq) for w, (py, fq) in base.items()]
    lines.sort(key=lambda s: (lambda p: (-int(p[2]), p[1], p[0]))(s.split("\t")))
    body = "\n".join(lines) + "\n"
    for path in (QJ, TSV, TXT):
        with io.open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(body)
    print("写出 %s / %s / %s：%d 条" % (QJ.name, TSV.name, TXT.name, len(lines)))

    top = max(src.items(), key=lambda kv: kv[1][1])[0]
    print("常用词库词频最高：%s %d" % (top, src[top][1]))
    newest = sorted([w for w in src if w in base and base[w][1] == src[w][1] and w not in PINYIN_FIX])[:0]
    print("提频幅度最大的 10 条：")
    for w, (py, fq) in sorted(src.items(), key=lambda kv: -kv[1][1])[:10]:
        print("   %-10s %-22s %d" % (w, py, fq))


if __name__ == "__main__":
    main()
