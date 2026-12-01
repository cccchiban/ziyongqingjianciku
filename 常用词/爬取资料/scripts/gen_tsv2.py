# -*- coding: utf-8 -*-
"""由 stats2/src_*.csv 生成 常用词/常用词.tsv（词\t拼音\t词频），不截断、不弃低词频。

判据（沿用 常用词 旧轮的语域思路，去掉「TOP_N 截断」这一条）：
  1. 词面纯汉字、长度 2—4；
  2. 收 jieba 词典内的词（挡分词残片）；
  3. 虚词、指示词起头的短语残片剔除；
  4. 每个语域按「百万字出现次数」归一，跨语域取对数加权和作 salience；
     低词频词照收，只按 salience 排位映射词频。

词频映射：salience 在对数刻度上线性映射到 59—1000。59 是综合库的既有下界，
1000 与上一轮常用词榜首持平；档位与仓库其它词库同量纲。
"""
import csv
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)          # 常用词/爬取资料
WARD = os.path.dirname(ROOT)          # 常用词
STATS = os.path.join(ROOT, "stats2")
OUT = os.path.join(WARD, "常用词.tsv")
OLD = os.path.join(WARD, "常用词.tsv")
HOT_FILE = os.path.join(HERE, "data", "hotwords.txt")
HOT_STATS = os.path.join(STATS, "hotwords.csv")

from pypinyin import Style, lazy_pinyin

DOMAINS = {
    "books": 1.0,
    "novel": 1.0,
    "tianya": 1.0,
    "tieba": 0.9,
}

FREQ_HI, FREQ_LO = 1000, 59
MIN_LEN, MAX_LEN = 2, 4
RATE_FLOOR = 0.0        # 百万字出现次数，>0 才计分

STOP = set("""
这个 那个 什么 怎么 这样 那样 这么 那么 这些 那些 这里 那里 哪里 哪些 这种 那种
一个 一些 一样 一直 一下 一点 一起 一定 一般 一边 一次 一件 一条 一天 一切
我们 你们 他们 她们 它们 咱们 大家 自己 别人 人家
就是 不是 但是 可是 还是 只是 也是 都是 于是 而是 并且 或者 虽然 不过 因为 所以
如果 而且 然而 然后 因此 否则 不然 要不 要么 要是 这就 那是 这是 还会 还能
可以 可能 应该 需要 必须 能够 不能 不会 不要 不用 不行 不少 不断 不管 不仅
知道 觉得 认为 感觉 希望 想要 打算 准备 开始 继续 结束 完成
已经 正在 曾经 刚刚 刚才 现在 当时 以后 以前 之后 之前 之间 之中 其中
真的 确实 其实 当然 好像 似乎 也许 大概 差不多 几乎 简直 实在 的确
有点 有些 很多 多少 几个 两个 三个 每个 整个 全部 所有 任何 其他
出来 起来 上来 下来 过来 回来 进去 出去 回去 过去 得到 收到 找到
看看 想想 说说 试试 走走 听听 讲讲 问问 用了 看了 说了 做了 想了
的话 时候 东西 事情 问题 地方 方面 情况 意思 意义 方式 方法
什么样 为什么 是不是 有没有 能不能 会不会 要不要 怎么样 怎么办
哈哈 哈哈哈 哈哈哈哈 呵呵 嘿嘿 嘻嘻 呜呜 啊啊 啊啊啊 哇哇 哎呀 哎呦 哦哦 嗯嗯
不了 不到 不好 不如 不想 不像 不少 不能 不会 不要 不用 不行 不过 不断
""".split())

AFFIX_ONLY = set("""
不 没 很 太 更 最 都 也 就 还 又 才 再 却 并 且 或 及 与 和 的 了 着 过 吗 呢 吧 啊 呀 哦 嘛 啦
""".split())

FRAG_HEAD = ("这么", "那么", "怎样", "比较", "从此", "就是", "也就是", "不能", "不要", "不会",
             "不管", "非常", "特别", "有点", "一些", "一个", "一样", "一直", "已经", "应该",
             "可以", "还是", "不是", "只是", "什么", "怎么", "这个", "那个", "这种", "那种",
             "再", "绝不", "根本", "仅仅", "整一", "从今", "需要", "怎样才能", "哪有什么")

# 粗俗、侮辱性词不入库：贴吧与天涯语料里这类词出现率高，
# 但输入法词库不需要，按词表整条剔除（不影响其它词）。
VULGAR = set("""
屌丝 傻逼 傻比 沙比 煞笔 傻B 尼玛 你妈 他妈 妈的 妈的 卧槽 我操 我草 草泥马 操你妈
妈的 婊子 贱人 贱货 骚货 荡妇 淫妇 妓女 嫖娼 卖淫 强奸 轮奸 性交 口交 肛交 射精
阴茎 阴道 龟头 阴蒂 睾丸 自慰 手淫 鸡巴 屌 逼 屄 卵子 精子 淫荡 淫秽 色情 黄片 毛片
""".split())

CJK = re.compile(r"^[\u3400-\u9fff]+$")

DE_PARTICLE_WORDS = set("""
快乐地 慢慢地 默默地 认真地 好好地 开心地 静静地 轻轻地 努力地 用力地 大声地 小声地
飞快地 迅速地 悄悄地 偷偷地 紧紧地 深深地 远远地 高高地
跑得快 说得好 做得好 长得好 干得漂亮 干得好 唱得好 打得好 玩得好
""".split())

TONE_FIX = {
    "好处": "hao3 chu5", "关系": "guan1 xi5", "答应": "da1 ying5",
    "多少": "duo1 shao5", "认识": "ren4 shi5", "知识": "zhi1 shi5",
    "电子": "dian4 zi3", "原子": "yuan2 zi3", "分子": "fen4 zi3",
    "离子": "li2 zi3", "因子": "yin1 zi3", "棋子": "qi2 zi3",
    "双子": "shuang1 zi3", "西门子": "xi1 men2 zi3",
    "电子竞技": "dian4 zi3 jing4 ji4", "电子商务": "dian4 zi3 shang1 wu4",
    "加长": "jia1 chang2", "超长": "chao1 chang2", "变长": "bian4 chang2",
    "重装": "chong2 zhuang1", "重装系统": "chong2 zhuang1 xi4 tong3",
    "重发": "chong2 fa1", "重构": "chong2 gou4", "重启": "chong2 qi3",
    "重置": "chong2 zhi4", "重做": "chong2 zuo4", "重来": "chong2 lai2",
    "重建": "chong2 jian4", "重修": "chong2 xiu1", "重开": "chong2 kai1",
    "发帖": "fa1 tie3", "微调": "wei1 tiao2", "老子": "lao3 zi3",
    "知识产权": "zhi1 shi5 chan3 quan2", "干饭": "gan4 fan4", "干饭人": "gan4 fan4 ren2",
    "妖精": "yao1 jing5",
}


def load_dict_words():
    import jieba
    words = set()
    with open(jieba.get_dict_file().name, encoding="utf-8") as f:
        for line in f:
            p = line.split()
            if p:
                words.add(p[0])
    return words


def load_source(name):
    p = os.path.join(STATS, "src_%s.csv" % name)
    d = {}
    with open(p, encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        next(r)
        for w, df, tf in r:
            d[w] = (int(df), int(tf))
    return d


def load_hotwords():
    """读人工核定的热词表与它在语料里的整串计数。

    热词是「jieba 词典之外」的第二条通道：只放行这张表里的词，表外的非词典词
    仍按老规矩挡掉（它们九成是「有个」「一看」「找个」这类分词残片，试过用
    结构判据自动筛，921 条里挑不出几条真词，不可靠）。
    """
    words = set()
    if os.path.exists(HOT_FILE):
        with open(HOT_FILE, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    words.add(line)
    stats = {}
    if os.path.exists(HOT_STATS):
        with open(HOT_STATS, encoding="utf-8", newline="") as f:
            r = csv.reader(f)
            next(r)
            for w, df, tf in r:
                stats[w] = (int(df), int(tf))
    return words, stats


def pinyin_of(word):
    if word in TONE_FIX:
        return TONE_FIX[word]
    py = lazy_pinyin(word, style=Style.TONE3, neutral_tone_with_five=True,
                     errors=lambda x: [""] * len(x))
    if word in DE_PARTICLE_WORDS and py and py[-1] in ("di4", "de2"):
        py[-1] = "de5"
    # pypinyin 会给「一」「不」做变调（一派胡言 yí pài、吃不住 chī bú zhù），
    # 综合库按本调记，这里统一还原成 yi1 / bu4，与库内其它部分对齐。
    for i, ch in enumerate(word[:len(py)]):
        if ch == "一" and py[i] in ("yi1", "yi2", "yi4"):
            py[i] = "yi1"
        elif ch == "不" and py[i] in ("bu2", "bu4"):
            py[i] = "bu4"
    return " ".join(py)


def is_fragment(word):
    for h in FRAG_HEAD:
        if word.startswith(h) and len(word) > len(h):
            return True
    return False


def main():
    meta = json.load(open(os.path.join(STATS, "stats_meta.json"), encoding="utf-8"))
    per = meta["per_source"]
    dictwords = load_dict_words()
    tables = {k: load_source(k) for k in DOMAINS if k in per}

    # 每语域「百万字出现次数」，跨语域取对数加权和
    score, tf_sum, df_sum, spans = {}, {}, {}, {}
    for name, table in tables.items():
        chars = per[name]["chars"]
        w = DOMAINS[name]
        for word, (df, tf) in table.items():
            if len(word) < MIN_LEN or len(word) > MAX_LEN or not CJK.match(word):
                continue
            rate = tf / chars * 1e6
            if rate <= RATE_FLOOR:
                continue
            score[word] = score.get(word, 0.0) + w * math.log10(1.0 + rate)
            tf_sum[word] = tf_sum.get(word, 0) + tf
            df_sum[word] = df_sum.get(word, 0) + df
            spans[word] = spans.get(word, 0) + 1

    cand = []
    hot, hotstats = load_hotwords()

    # 热词通道：热词一律按整串计数定档，切得出来与否用同一把尺子。
    # 整串计数会把「笑死了」算进「笑死」，略高于真实词频，故只用于这张 85 条的表。
    injected = overridden = 0
    for word, (hdf, htf) in hotstats.items():
        if word not in hot or not htf:
            continue
        if len(word) < MIN_LEN or len(word) > MAX_LEN or not CJK.match(word):
            continue
        rate = htf / per["tieba"]["chars"] * 1e6
        if word in score:
            overridden += 1
        else:
            injected += 1
        score[word] = DOMAINS["tieba"] * math.log10(1.0 + rate)
        tf_sum[word] = htf
        df_sum[word] = hdf
        spans[word] = 1

    for word, s in score.items():
        if word in hot:
            # 人工核定的热词不受分词词典、虚词、残片三条限制
            if word in VULGAR:
                continue
        else:
            if word in STOP or word in AFFIX_ONLY or word in VULGAR:
                continue
            if is_fragment(word):
                continue
            if word not in dictwords:
                continue
        cand.append((word, s, tf_sum[word], df_sum[word], spans[word]))
    print("热词表 %d 条，其中整串补入 %d 条、按整串重算 %d 条，进入候选 %d 条"
          % (len(hot), injected, overridden, sum(1 for c in cand if c[0] in hot)))
    missing = sorted(w for w in hot if w not in score)
    if missing:
        print("热词表里语料零命中的 %d 条，未入库：%s" % (len(missing), "、".join(missing)))

    if not cand:
        raise SystemExit("没有候选词，拒绝写出空库")

    cand.sort(key=lambda x: (-x[1], -x[2], x[0]))
    smax = cand[0][1]
    smin = min(c[1] for c in cand)
    lo, hi = math.log10(1.0 + smin), math.log10(1.0 + smax)

    rows = []
    for word, s, tf, df, sp in cand:
        py = pinyin_of(word)
        parts = py.split(" ")
        if len(parts) != len(word) or any(not p for p in parts):
            continue
        t = (math.log10(1.0 + s) - lo) / max(hi - lo, 1e-9)
        fq = int(round(FREQ_LO + (FREQ_HI - FREQ_LO) * t))
        rows.append((word, py, fq))

    # 与上一轮常用词并集：同词取词频较大者，拼音沿用本表
    if os.path.exists(OLD):
        old = {}
        with open(OLD, encoding="utf-8") as f:
            for line in f:
                p = line.rstrip("\n").split("\t")
                if len(p) >= 3:
                    old[p[0]] = (p[1], int(p[2]))
        have = {r[0] for r in rows}
        merged = []
        for word, py, fq in rows:
            if word in old and old[word][1] > fq:
                fq = old[word][1]
            merged.append((word, py, fq))
        for word, (py, fq) in old.items():
            if word not in have:
                merged.append((word, py, fq))
        rows = merged

    rows.sort(key=lambda x: (-x[2], x[1], x[0]))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        for w, py, fq in rows:
            f.write("%s\t%s\t%d\n" % (w, py, fq))

    print("写出 %s：%d 条，词频 %d—%d" % (OUT, len(rows), rows[-1][2], rows[0][2]))
    print("词长分布", sorted({l: sum(1 for r in rows if len(r[0]) == l) for l in (2, 3, 4)}.items()))
    print("前 30：")
    for w, py, fq in rows[:30]:
        print("   %-8s %-24s %d" % (w, py, fq))
    print("尾 10：")
    for w, py, fq in rows[-10:]:
        print("   %-8s %-24s %d" % (w, py, fq))


if __name__ == "__main__":
    main()
