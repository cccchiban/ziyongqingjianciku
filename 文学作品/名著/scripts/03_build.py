# -*- coding: utf-8 -*-
"""生成文学作品名著词库：每部一个 TSV + 合集，带读音核定与核验。"""
import os
import re
import sys
from collections import Counter

from pypinyin import pinyin, Style

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
OUT = BASE
sys.path.insert(0, HERE)

from catalog import WORKS, CATS
from data_cn4 import DATA as CN4
from data_cn_classic import DATA as CN_CLASSIC
from data_cn_modern import DATA as CN_MODERN
from data_foreign import DATA as FOREIGN

ALL = {}
ALL.update(CN4)
ALL.update(CN_CLASSIC)
ALL.update(CN_MODERN)
ALL.update(FOREIGN)

# 音译与多音字核定：只覆盖真正需要纠正的词/字，未列出的交给 pypinyin 词组消歧。
# 词级覆盖（整词读音）
OVERRIDE_WORD = {
    '阿Q': 'a1 q1', '阿Q正传': 'a1 q1 zhuan4',
    '单雄信': 'shan4 xiong2 xin4', '单廷秀': 'shan4 ting2 xiu4',
    '单扁郎': 'shan4 bian3 lang2', '令狐': 'ling4 hu2',
    '查理': 'zha1 li3', '查尔斯': 'zha1 er3 si1',
    '区桃': 'ou1 tao2', '仇': 'qiu2',
    '曾国藩': 'zeng1 guo2 fan1', '曾沧海': 'zeng1 cang3 hai3',
    '曾家驹': 'zeng1 jia1 ju1', '曾皓': 'zeng1 hao4',
    '曾思懿': 'zeng1 si1 yi4', '曾文清': 'zeng1 wen2 qing1',
    '曾愫方': 'zeng1 su4 fang1', '曾文彩': 'zeng1 wen2 cai3',
    '曾霆': 'zeng1 ting2', '曾府': 'zeng1 fu3',
    '繁漪': 'fan2 yi1', '蘩漪': 'fan2 yi1',
    '史湘云': 'shi3 xiang1 yun2', '曹雪芹': 'cao2 xue3 qin2',
    '罗贯中': 'luo2 guan4 zhong1', '施耐庵': 'shi1 nai4 an1',
    '吴承恩': 'wu2 cheng2 en1', '冯梦龙': 'feng2 meng4 long2',
    '凌濛初': 'ling2 meng2 chu1', '褚人获': 'chu3 ren2 huo4',
    '钱彩': 'qian2 cai3', '金丰': 'jin1 feng1',
    '孔尚任': 'kong3 shang4 ren4', '洪昇': 'hong2 sheng1',
    '王实甫': 'wang2 shi2 fu3', '汤显祖': 'tang1 xian3 zu3',
    '蒲松龄': 'pu2 song1 ling2', '吴敬梓': 'wu2 jing4 zi3',
    '李汝珍': 'li3 ru3 zhen1', '蔡元放': 'cai4 yuan2 fang4',
    '鲁迅': 'lu3 xun4', '茅盾': 'mao2 dun4', '巴金': 'ba1 jin1',
    '老舍': 'lao3 she3', '曹禺': 'cao2 yu2', '钱锺书': 'qian2 zhong1 shu1',
    '沈从文': 'shen3 cong2 wen2', '古华': 'gu3 hua2',
    '路遥': 'lu4 yao2', '陈忠实': 'chen2 zhong1 shi2',
    '莫言': 'mo4 yan2', '余华': 'yu2 hua2', '刘慈欣': 'liu2 ci2 xin1',
    '南派三叔': 'nan2 pai4 san1 shu1', '天下霸唱': 'tian1 xia4 ba4 chang4',
    '大仲马': 'da4 zhong4 ma3', '小仲马': 'xiao3 zhong4 ma3',
    '雨果': 'yu3 guo3', '司汤达': 'si1 tang1 da2',
    '巴尔扎克': 'ba1 er3 zha1 ke4', '福楼拜': 'fu2 lou2 bai4',
    '狄更斯': 'di2 geng1 si1', '勃朗特': 'bo2 lang3 te4',
    '夏洛蒂勃朗特': 'xia4 luo4 di4 bo2 lang3 te4',
    '艾米莉勃朗特': 'ai4 mi3 li4 bo2 lang3 te4',
    '奥斯汀': 'ao4 si1 ting1', '简奥斯汀': 'jian3 ao4 si1 ting1',
    '萨克雷': 'sa4 ke4 lei2', '哈代': 'ha1 dai4',
    '史蒂文森': 'shi3 di4 wen2 sen1', '笛福': 'di2 fu2',
    '斯威夫特': 'si1 wei1 fu4 te4', '歌德': 'ge1 de2',
    '席勒': 'xi2 le4', '海涅': 'hai3 nie4',
    '卡夫卡': 'ka3 fu1 ka3', '乔伊斯': 'qiao2 yi1 si1',
    '普鲁斯特': 'pu3 lu3 si1 te4', '凡尔纳': 'fan2 er3 na4',
    '马克吐温': 'ma3 ke4 tu3 wen1', '海明威': 'hai3 ming2 wei1',
    '福克纳': 'fu2 ke4 na4', '菲茨杰拉德': 'fei1 ci2 jie1 la1 de2',
    '斯坦贝克': 'si1 tan3 bei4 ke4', '欧亨利': 'ou1 heng1 li4',
    '霍桑': 'huo4 sang1', '斯托夫人': 'si1 tuo1 fu1 ren2',
    '米切尔': 'mi3 qie4 er3', '马尔克斯': 'ma3 er3 ke4 si1',
    '加西亚马尔克斯': 'jia1 xi1 ya4 ma3 er3 ke4 si1',
    '塞万提斯': 'sai1 wan4 ti2 si1', '薄伽丘': 'bo2 jia1 qiu1',
    '但丁': 'dan4 ding1', '荷马': 'he2 ma3',
    '索福克勒斯': 'suo3 fu2 ke4 le4 si1',
    '欧里庇得斯': 'ou1 li3 pi1 de4 si1',
    '埃斯库罗斯': 'ai1 si1 ku1 luo2 si1', '阿里斯托芬': 'a1 li3 si1 tuo2 fen1',
    '托尔斯泰': 'tuo1 er3 si1 tai4', '列夫托尔斯泰': 'lie4 fu1 tuo1 er3 si1 tai4',
    '陀思妥耶夫斯基': 'tuo2 si1 tuo3 ye1 fu1 si1 ji1',
    '奥斯特洛夫斯基': 'ao4 si1 te4 luo2 fu1 si1 ji1',
    '尼古拉奥斯特洛夫斯基': 'ni2 gu3 la1 ao4 si1 te4 luo2 fu1 si1 ji1',
    '高尔基': 'gao1 er3 ji1', '肖洛霍夫': 'xiao1 luo4 huo1 fu1',
    '法捷耶夫': 'fa3 jie2 ye1 fu1',
    '芥川龙之介': 'jie4 chuan1 long2 zhi1 jie4', '太宰治': 'tai4 zai3 zhi4',
    '村上春树': 'cun1 shang4 chun1 shu4', '川端康成': 'chuan1 duan1 kang1 cheng2',
    '紫式部': 'zi3 shi4 bu4', '青山刚昌': 'qing1 shan1 gang1 chang1',
    '江户川柯南': 'jiang1 hu4 chuan1 ke1 nan2', '工藤新一': 'gong1 teng2 xin1 yi1',
    '柯南道尔': 'ke1 nan2 dao4 er3', '柯南': 'ke1 nan2',
    '威廉': 'wei1 lian2', '威廉莎士比亚': 'wei1 lian2 sha1 shi4 bi4 ya4',
    '莎士比亚': 'sha1 shi4 bi4 ya4',
    '奥赛罗': 'ao4 sai4 luo2', '奥伯龙': 'ao4 bo2 long2',
    '维吉尔': 'wei2 ji2 er3', '奥维德': 'ao4 wei2 de2',
    '奥德赛': 'ao4 de2 sai4', '奥德修斯': 'ao4 de2 xiu1 si1',
    '奥菲莉亚': 'ao4 fei1 li4 ya4', '奥本尼': 'ao4 ben3 ni2',
    '奥古斯丁': 'ao4 gu3 si1 ding1', '奥利弗': 'ao4 li4 fu2',
    '奥梅': 'ao4 mei2', '奥尔良': 'ao4 er3 liang2',
    '奥斯特': 'ao4 si1 te4', '奥赛': 'ao4 sai4',
    '欧拉': 'ou1 la1', '欧阳修': 'ou1 yang2 xiu1',
    '欧阳': 'ou1 yang2', '欧文': 'ou1 wen2',
    '欧也妮': 'ou1 ye3 ni1', '欧也妮葛朗台': 'ou1 ye3 ni1 ge2 lang3 tai2',
    '欧亨利': 'ou1 heng1 li4', '欧罗巴': 'ou1 luo2 ba1',
    '亚里士多德': 'ya4 li3 shi4 duo1 de2', '亚历山大': 'ya4 li3 shan1 da4',
    '亚历山大一世': 'ya4 li3 shan1 da4 yi1 shi4',
    '亚哈': 'ya4 ha1', '亚瑟': 'ya4 se4', '亚当': 'ya4 dang1',
    '亚伯': 'ya4 bo2', '亚伯拉罕': 'ya4 bo2 la1 han3',
    '亚伦': 'ya4 lun2', '亚斯纳': 'ya4 si1 na4',
    '耶和华': 'ye1 he2 hua2', '耶稣': 'ye2 su1', '耶利米': 'ye1 li4 mi3',
    '耶路撒冷': 'ye1 lu4 sa4 leng3',
    '该隐': 'gai1 yin3', '挪亚': 'nuo2 ya4', '诺亚': 'nuo4 ya4',
    '以撒': 'yi3 sa1', '以利亚': 'yi3 li4 ya4', '以利沙': 'yi3 li4 sha1',
    '以赛亚': 'yi3 sai4 ya4', '以西结': 'yi3 xi1 jie2',
    '所罗门': 'suo3 luo2 men2', '所罗门王': 'suo3 luo2 men2 wang2',
    '耶罗波安': 'ye1 luo2 bo1 an1',
    '路加': 'lu4 jia1', '路德': 'lu4 de2', '路西法': 'lu4 xi1 fa3',
    '约翰': 'yue4 han4', '约瑟': 'yue1 se4', '约珥': 'yue1 er3',
    '约拿': 'yue1 na2', '约书亚': 'yue1 shu1 ya4',
    '雅各': 'ya3 ge4', '雅歌': 'ya3 ge1', '雅各书': 'ya3 ge4 shu1',
    '但以理': 'dan4 yi3 li3', '但以理书': 'dan4 yi3 li3 shu1',
    '哈拿': 'ha1 na2', '哈该': 'ha1 gai1', '哈巴谷': 'ha1 ba1 gu3',
    '拿俄米': 'na2 e2 mi3', '拿单': 'na2 dan1',
    '米迦勒': 'mi3 jia1 le4', '米开朗基罗': 'mi3 kai1 lang1 ji1 luo2',
    '加百列': 'jia1 bai3 lie4', '加西亚': 'jia1 xi1 ya4',
    '加尔文': 'jia1 er3 wen2', '加尼美德': 'jia1 ni2 mei3 de2',
    '卡罗尔': 'ka3 luo2 er3', '卡西': 'ka3 xi1', '卡门': 'ka3 men2',
    '卡捷琳娜': 'ka3 jie2 lin2 na4', '卡秋莎': 'ka3 qiu1 sha1',
    '卡列宁': 'ka3 lie4 ning2', '卡拉马佐夫': 'ka3 la1 ma3 zuo3 fu1',
    '卡夫卡': 'ka3 fu1 ka3', '卡西莫多': 'ka3 xi1 mo1 duo1',
    '卡德': 'ka3 de2', '卡尔': 'ka3 er3', '卡莱尔': 'ka3 lai2 er3',
    '卡斯特罗': 'ka3 si1 te4 luo2', '卡普': 'ka3 pu3',
    '拉辛': 'la1 xin1', '拉封丹': 'la1 feng1 dan1', '拉斐尔': 'la1 fei3 er3',
    '拉伯雷': 'la1 bo2 lei2', '拉萨尔': 'la1 sa1 er3',
    '拉斯柯尔尼科夫': 'la1 si1 ke4 er3 ni1 ke4 fu1',
    '拉斯蒂涅': 'la1 si1 di4 nie4', '拉格洛夫': 'la1 ge2 luo4 fu1',
    '拉美': 'la1 mei3', '拉丁': 'la1 ding1',
    '莱蒙托夫': 'lai2 meng2 tuo1 fu1', '莱昂': 'lai2 ang2',
    '莱昂纳多': 'lai2 ang2 na4 duo1', '莱特': 'lai2 te4',
    '雷那蒂': 'lei2 na4 di4', '雷迪亚兹': 'lei2 di4 ya4 zi1',
    '雷米': 'lei2 mi3', '雷欧提斯': 'lei2 ou1 ti2 si1',
    '雷斯垂德': 'lei2 si1 chui2 de2',
    '塞万提斯': 'sai1 wan4 ti2 si1', '塞纳河': 'sai1 na4 he2',
    '塞壬': 'sai1 ren2', '塞维利亚': 'sai1 wei2 li4 ya4',
    '塞缪尔': 'sai1 mou2 er3', '塞林格': 'sai1 lin2 ge2',
    '塞西尔': 'sai1 xi1 er3', '塞拉': 'sai1 la1',
    '蒂': 'di4', '蒂斯': 'di4 si1',
    '迪': 'di2', '迪安娜': 'di2 an1 na4', '迪更斯': 'di2 geng1 si1',
    '迪伦': 'di2 lun2', '迪奥': 'di2 ao4', '迪士尼': 'di2 shi4 ni2',
    '盖茨比': 'gai4 ci2 bi3', '盖乌斯': 'gai4 wu1 si1',
    '盖博': 'gai4 bo2', '盖格尔': 'gai4 ge2 er3',
    '福尔摩斯': 'fu2 er3 mo2 si1', '福楼拜': 'fu2 lou2 bai4',
    '福克纳': 'fu2 ke4 na4', '福格': 'fu2 ge2', '福特': 'fu2 te4',
    '福星': 'fu2 xing1',
    '莫里哀': 'mo4 li3 ai1', '莫泊桑': 'mo4 bo1 sang1',
    '莫扎特': 'mo4 zha1 te4', '莫奈': 'mo4 nai4',
    '莫里亚蒂': 'mo4 li3 ya4 di4', '莫雷尔': 'mo4 lei2 er3',
    '莫比迪克': 'mo4 bi3 di2 ke4', '莫文蔚': 'mo4 wen2 wei4',
    '莫尔': 'mo4 er3', '莫里斯': 'mo4 li3 si1',
    '墨菲斯托': 'mo4 fei1 si1 tuo1', '墨索里尼': 'mo4 suo3 li3 ni2',
    '墨子': 'mo4 zi3',
    '娜塔莉亚': 'na4 ta3 li4 ya4', '娜塔莎': 'na4 ta3 sha1',
    '娜拉': 'na4 la1', '娜娜': 'na4 na4',
    '苔丝': 'tai2 si1', '苔丝狄蒙娜': 'tai2 si1 di2 meng2 na4',
    '迪尔西': 'di2 er3 xi1', '苔丝德蒙娜': 'tai2 si1 de2 meng2 na4',
    '贝雅特丽齐': 'bei4 ya3 te4 li4 qi2',
    '贝克特': 'bei4 ke4 te4', '贝多芬': 'bei4 duo2 fen1',
    '贝多': 'bei4 duo1', '贝加尔': 'bei4 jia1 er3',
    '贝尼代托': 'bei4 ni2 dai4 tuo1',
    '戴维': 'dai4 wei2', '戴维斯': 'dai4 wei2 si1',
    '达西': 'da2 xi1', '达芬奇': 'da2 fen1 qi2',
    '达赖': 'da2 lai4', '达达尼昂': 'da2 da2 ni2 ang2',
    '达内': 'da2 nei4', '达萨': 'da2 sa4',
    '达芙妮': 'da2 fu2 ni1', '达里奥': 'da2 li3 ao4',
    '赛珍珠': 'sai4 zhen1 zhu1', '赛克斯': 'sai4 ke4 si1',
    '赛勒斯': 'sai4 le4 si1',
    '巴斯克维尔': 'ba1 si1 ke4 wei2 er3', '巴扎罗夫': 'ba1 zha1 luo2 fu1',
    '巴尔扎克': 'ba1 er3 zha1 ke4', '巴金': 'ba1 jin1',
    '巴赫': 'ba1 he4', '巴洛克': 'ba1 luo4 ke4',
    '巴士底狱': 'ba1 shi4 di4 yu4', '巴黎': 'ba1 li2',
    '巴巴拉': 'ba1 ba1 la1', '巴比伦': 'ba1 bi3 lun2',
    '巴勒斯坦': 'ba1 le4 si1 tan3', '巴伐利亚': 'ba1 fa2 li4 ya4',
    '巴塞尔': 'ba1 sai1 er3', '巴塞罗那': 'ba1 sai1 luo2 na4',
    '邦德': 'bang1 de2', '邦斯': 'bang1 si1',
    '包法利': 'bao1 fa3 li4', '包法利夫人': 'bao1 fa3 li4 fu1 ren2',
    '保尔': 'bao3 er3', '保尔柯察金': 'bao3 er3 ke1 cha2 jin1',
    '保罗': 'bao3 luo2',
    '比尔': 'bi3 er3', '比丘': 'bi3 qiu1', '比埃尔': 'bi3 ai1 er3',
    '比利': 'bi3 li4', '比特': 'bi3 te4', '比斯': 'bi3 si1',
    '毕加索': 'bi4 jia1 suo3', '毕达哥拉斯': 'bi4 da2 ge1 la1 si1',
    '彼埃尔': 'bi3 ai1 er3', '彼得': 'bi3 de2', '彼得堡': 'bi3 de2 bao3',
    '彼拉多': 'bi3 la1 duo1', '彼特拉克': 'bi3 te4 la1 ke4',
    '玛利亚': 'ma3 li4 ya4', '玛格丽特': 'ma3 ge2 li4 te4',
    '玛戈': 'ma3 ge1', '玛蒂尔德': 'ma3 di4 er3 de2',
    '玛丝洛娃': 'ma3 si1 luo4 wa2', '玛蒂尔达': 'ma3 di4 er3 da2',
    '玛丽': 'ma3 li4', '玛丽的': 'ma3 li4 de2',
    '马尔克斯': 'ma3 er3 ke4 si1', '马克思': 'ma3 ke4 si1',
    '马可': 'ma3 ke3', '马可福音': 'ma3 ke3 fu1 yin1',
    '马太': 'ma3 tai4', '马太福音': 'ma3 tai4 fu1 yin1',
    '马丁': 'ma3 ding1', '马赛': 'ma3 sai4',
    '马吕斯': 'ma3 lv3 si1', '马奈': 'ma3 nai4',
    '马基雅维利': 'ma3 ji1 ya4 wei2 li4',
    '马文才': 'ma3 wen2 cai2',
    '亚历山大': 'ya4 li3 shan1 da4',
    '亚里士多德': 'ya4 li3 shi4 duo1 de2',
    '伊阿宋': 'yi1 a1 song4', '伊丽莎白': 'yi1 li3 sha1 bai3',
    '伊凡': 'yi1 fan2', '伊朗': 'yi1 lang2', '伊拉克': 'yi1 la1 ke4',
    '伊斯兰': 'yi1 si1 lan2', '伊甸园': 'yi1 dian4 yuan2',
    '伊斯坦布尔': 'yi1 si1 tan3 bu4 er3', '伊豆': 'yi1 dou4',
    '伊阿古': 'yi1 a1 gu3', '伊莎贝拉': 'yi1 sha1 bei4 la1',
    '伊波': 'yi1 bo1', '伊壁鸠鲁': 'yi1 bi4 jiu1 lu3',
    '伊利': 'yi1 li4', '伊林': 'yi1 lin2',
    '伏尔泰': 'fu2 er3 tai4', '伏脱冷': 'fu2 tuo1 leng3',
    '伏特加': 'fu2 te4 jia1', '伏龙芝': 'fu2 long2 zhi1',
    '伏羲': 'fu2 xi1', '伏契克': 'fu2 qi4 ke4',
    '哈姆雷特': 'ha1 mu3 lei2 te4', '哈代': 'ha1 dai4',
    '哈利波特': 'ha1 li4 bo1 te4', '哈佛': 'ha1 fo2',
    '哈里': 'ha1 li3', '哈里顿': 'ha1 li3 dun4',
    '哈思': 'ha1 si1', '哈密': 'ha1 mi4',
    '哈迪斯': 'ha1 di2 si1', '哈姆': 'ha1 mu3',
    '海伦': 'hai3 lun2', '海明威': 'hai3 ming2 wei1',
    '海涅': 'hai3 nie4', '海黛': 'hai3 dai4',
    '海蒂': 'hai3 di4', '海丝特': 'hai3 si1 te4',
    '海丽娜': 'hai3 li4 na4', '海丽': 'hai3 li4',
    '海斯特': 'hai3 si1 te4',
    '于世': 'yu2 shi4',
    '福尔摩斯': 'fu2 er3 mo2 si1',
    '赫卡忒': 'he4 ka3 te4', '赫克托耳': 'he4 ke4 tuo1 er3',
    '赫拉': 'he4 la1', '赫拉克勒斯': 'he4 la1 ke4 le4 si1',
    '赫尔墨斯': 'he4 er3 mo4 si1', '赫菲斯托斯': 'he4 fei1 si1 tuo1 si1',
    '赫斯': 'he4 si1', '赫本': 'he4 ben3',
    '赫尔': 'he4 er3', '赫伯特': 'he4 bo4 te4',
    '赫鲁晓夫': 'he4 lu3 xiao3 fu1',
    '柏林': 'bo2 lin2', '柏拉图': 'bo2 la1 tu2',
    '柏辽兹': 'bo2 liao2 zi1', '柏树': 'bo3 shu4',
    '门捷列夫': 'men2 jie2 lie4 fu1', '门德尔松': 'men2 de2 er3 song1',
    '门采尔': 'men2 cai3 er3',
    '恩格斯': 'en1 ge2 si1', '恩格': 'en1 ge2',
    '爱德华': 'ai4 de2 hua2', '爱斯梅拉达': 'ai4 si1 mei2 la1 da2',
    '爱丽丝': 'ai4 li4 si1', '爱米莉': 'ai4 mi3 li4',
    '爱潘妮': 'ai4 pan1 ni1', '爱玛': 'ai4 ma3',
    '爱德蒙': 'ai4 de2 meng2', '爱尔维修': 'ai4 er3 wei2 xiu1',
    '爱因斯坦': 'ai4 yin1 si1 tan3',
    '奥斯卡': 'ao4 si1 ka3', '奥菲莉亚': 'ao4 fei1 li4 ya4',
    '奥古斯丁': 'ao4 gu3 si1 ding1', '奥利弗': 'ao4 li4 fu2',
    '奥莉薇亚': 'ao4 li4 wei1 ya4',
    '薄伽丘': 'bo2 jia1 qiu1', '薄暮': 'bo2 mu4',
    '契诃夫': 'qi4 he1 fu1', '契丹': 'qi4 dan1',
    '杰克伦敦': 'jie2 ke4 lun4 dun1', '杰克逊': 'jie2 ke4 xun4',
    '杰斐逊': 'jie2 fei3 xun4', '杰拉尔德': 'jie2 la1 er3 de2',
    '吉卜林': 'ji2 bu3 lin2', '吉普赛': 'ji2 pu3 sai4',
    '吉姆': 'ji2 mu3', '吉尔': 'ji2 er3',
    '吉诃德': 'ji2 he1 de2', '唐吉诃德': 'tang2 ji2 he1 de2',
    '堂吉诃德': 'tang2 ji2 he1 de2',
    '加西莫多': 'jia1 xi1 mo1 duo1',
    '加缪': 'jia1 miu4', '加西亚': 'jia1 xi1 ya4',
    '卡缪': 'ka3 miu4', '缪塞': 'miu4 sai4',
    '缪丽尔': 'miu4 li4 er3', '塞缪尔': 'sai1 mou2 er3',
    '左拉': 'zuo3 la1', '左岸': 'zuo3 an4',
    '果戈里': 'guo3 ge1 li3', '果戈理': 'guo3 ge1 li3',
    '屠格涅夫': 'tu2 ge2 nie4 fu1', '车尔尼雪夫斯基': 'che1 er3 ni2 xue1 fu1 si1 ji1',
    '别林斯基': 'bie2 lin2 si1 ji1', '赫尔岑': 'he4 er3 cen2',
    '普希金': 'pu3 xi1 jin1', '普鲁斯特': 'pu3 lu3 si1 te4',
    '普鲁士': 'pu3 lu3 shi4', '普罗': 'pu3 luo2',
    '普罗米修斯': 'pu3 luo2 mi3 xiu1 si1',
    '莱蒙托夫': 'lai2 meng2 tuo1 fu1',
    '肖洛霍夫': 'xiao1 luo4 huo1 fu1', '肖伯纳': 'xiao4 bo2 na4',
    '萧伯纳': 'xiao1 bo2 na4',
    '岛崎藤村': 'dao3 qi2 teng2 cun1', '夏目漱石': 'xia4 mu4 shu4 shi2',
    '芥川': 'jie4 chuan1', '太宰': 'tai4 zai3',
    '村上': 'cun1 shang4', '川端': 'chuan1 duan1',
    '三岛由纪夫': 'san1 dao3 you2 ji4 fu1',
    '谷崎润一郎': 'gu3 qi2 run4 yi1 lang2',
    '紫式部': 'zi3 shi4 bu4', '清少纳言': 'qing1 shao4 na4 yan2',
    '紫姬': 'zi3 ji1', '葵姬': 'kui2 ji1',
    '光源氏': 'guang1 yuan2 shi4', '藤壶': 'teng2 hu2',
    '塞万提斯': 'sai1 wan4 ti2 si1', '堂': 'tang2',
    '比尔博姆': 'bi3 er3 bo2 mu3',
    '纳博科夫': 'na4 bo2 ke4 fu1', '纳兰': 'na4 lan2',
    '纳训': 'na4 xun4', '纳瓦拉': 'na4 wa3 la1',
    '莫拉维亚': 'mo4 la1 wei1 ya4',
    '莫里亚克': 'mo4 li3 ya4 ke4',
    '莫洛亚': 'mo4 luo4 ya4',
    '莫迪亚诺': 'mo4 di2 ya4 nuo4',
    '尤奈斯库': 'you2 nai4 si1 ku1',
    '尤利西斯': 'you2 li4 xi1 si1',
    '尤塞': 'you2 sai4',
    '朗读者': 'lang3 du2 zhe3',
    '君特格拉斯': 'jun1 te4 ge2 la1 si1',
    '君特': 'jun1 te4',
    '布莱希特': 'bu4 lai3 xi1 te4',
    '布勒东': 'bu4 le4 dong1', '布丰': 'bu4 feng1',
    '布瓦洛': 'bu4 wa3 luo4', '布封': 'bu4 feng1',
    '布罗代尔': 'bu4 luo2 dai4 er3',
    '布鲁诺': 'bu4 lu3 nuo4', '布鲁塞尔': 'bu4 lu3 sai4 er3',
    '布朗': 'bu4 lang3', '布朗肖': 'bu4 lang3 xiao1',
    '布朗基': 'bu4 lang3 ji1',
    '斯宾诺莎': 'si1 bin1 nuo4 sha1', '斯宾塞': 'si1 bin1 sai4',
    '斯威夫特': 'si1 wei1 fu4 te4', '斯坦因': 'si1 tan3 yin1',
    '斯特林堡': 'si1 te4 lin2 bao3', '斯特劳斯': 'si1 te4 lao2 si1',
    '斯特凡': 'si1 te4 fan2', '斯佳丽': 'si1 jia1 li4',
    '斯嘉丽': 'si1 jia1 li4', '斯洛伐克': 'si1 luo4 fa2 ke4',
    '斯拉夫': 'si1 la1 fu1', '斯文': 'si1 wen2',
    '斯密': 'si1 mi4', '斯金纳': 'si1 jin1 na4',
    '肖': 'xiao4', '萧': 'xiao1',
    '纪德': 'ji4 de2', '纪伯伦': 'ji4 bo2 lun2',
    '纪晓岚': 'ji4 xiao3 lan2',
    '纪梵希': 'ji4 fan4 xi1',
    '维特': 'wei2 te4', '维特根斯坦': 'wei2 te4 gen1 si1 tan3',
    '维罗纳': 'wei2 luo2 na4', '维纳斯': 'wei2 na4 si1',
    '维吉尔': 'wei2 ji2 er3', '维克多': 'wei2 ke4 duo1',
    '维克托': 'wei2 ke4 tuo1', '维德': 'wei2 de2',
    '维多利亚': 'wei2 duo1 li4 ya4',
    '维廉': 'wei2 lian2',
    '萧乾': 'xiao1 qian2', '萧红': 'xiao1 hong2',
    '萧军': 'xiao1 jun1', '萧邦': 'xiao1 bang1',
    '戴望舒': 'dai4 wang4 shu1', '戴高乐': 'dai4 gao1 le4',
    '戴安娜': 'dai4 an1 na4', '戴尔': 'dai4 er3',
    '戴蒙德': 'dai4 meng2 de2',
    '桑丘': 'sang1 qiu1', '桑德': 'sang1 de2',
    '桑提亚哥': 'sang1 ti4 ya4 ge1',
    '圣地亚哥': 'sheng4 di4 ya4 ge1',
    '圣约翰': 'sheng4 yue4 han4', '圣母': 'sheng4 mu3',
    '圣诞节': 'sheng4 dan4 jie2', '圣徒': 'sheng4 tu2',
    '圣彼得堡': 'sheng4 bi3 de2 bao3',
    '马丁路德': 'ma3 ding1 lu4 de2',
    '路德维希': 'lu4 de2 wei2 xi1',
    '路易': 'lu4 yi4', '路易十三': 'lu4 yi4 shi2 san1',
    '路易十四': 'lu4 yi4 shi2 si4', '路易十一': 'lu4 yi4 shi2 yi1',
    '路易十五': 'lu4 yi4 shi2 wu3', '路易十六': 'lu4 yi4 shi2 liu4',
    '拿侬': 'na2 nong2', '拿破仑': 'na2 po4 lun2',
    '拿撒勒': 'na2 sa1 le4',
    '黎塞留': 'li2 sai1 liu2', '黎巴嫩': 'li2 ba1 nen4',
    '黎明': 'li2 ming2',
    '莫里哀': 'mo4 li3 ai1',
    '奥斯特洛夫斯基': 'ao4 si1 te4 luo2 fu1 si1 ji1',
    '车尔尼雪夫斯基': 'che1 er3 ni2 xue1 fu1 si1 ji1',
    '杜思妥也夫斯基': 'du4 si1 tuo3 ye3 fu1 si1 ji1',
    '妥思陀耶夫斯基': 'tuo3 si1 tuo2 ye1 fu1 si1 ji1',
    '屠格涅夫': 'tu2 ge2 nie4 fu1',
    '冈察洛夫': 'gang1 cha2 luo2 fu1',
    '格里鲍耶陀夫': 'ge2 li3 bao1 ye1 tuo1 fu1',
    '格里高尔': 'ge2 li3 gao1 er3',
    '格里高利': 'ge2 li3 gao1 li4',
    '格里菲斯': 'ge2 li3 fei1 si1',
    '格利佛': 'ge2 li4 fu2', '格列佛': 'ge2 lie4 fu2',
    '格林': 'ge2 lin2', '格林童话': 'ge2 lin2 tong2 hua4',
    '歌德': 'ge1 de2', '戈壁': 'ge1 bi4',
    '高尔基': 'gao1 er3 ji1', '高尔斯华绥': 'gao1 er3 si1 hua2 sui2',
    '高老庄': 'gao1 lao3 zhuang1',
    '龙沙': 'long2 sha1', '龙格': 'long2 ge2',
    '培根': 'pei2 gen1', '裴多菲': 'pei2 duo1 fei1',
    '裴斯泰洛齐': 'pei2 si1 tai4 luo4 qi2',
    '卢梭': 'lu2 suo1', '卢旺达': 'lu2 wang4 da2',
    '卢浮宫': 'lu2 fu2 gong1', '卢森堡': 'lu2 sen1 bao3',
    '卢瑟福': 'lu2 se4 fu1', '卢米埃尔': 'lu2 mi3 ai1 er3',
    '卢卡奇': 'lu2 ka3 qi2',
    '但丁': 'dan4 ding1', '但泽': 'dan4 ze2',
    '沙皇': 'sha1 huang2', '沙俄': 'sha1 e2',
    '沙汀': 'sha1 ting1', '沙月亮': 'sha1 yue4 liang4',
    '沙枣花': 'sha1 zao3 hua1',
    '沙威': 'sha1 wei1',
    '伏尔加': 'fu2 er3 jia1', '伏尔泰': 'fu2 er3 tai4',
    '第欧根尼': 'di4 ou1 gen1 ni2',
    '欧文': 'ou1 wen2', '欧也妮': 'ou1 ye3 ni1',
    '欧罗巴': 'ou1 luo2 ba1', '欧美': 'ou1 mei3',
    '欧姆': 'ou1 mu3', '欧共体': 'ou1 gong4 ti3',
    '巴宾': 'ba1 bin1',
    '伊里奇': 'yi1 li3 qi2',
    '海得堡': 'hai3 de2 bao3',
    '海德格尔': 'hai3 de2 ge2 er3',
    '海因里希': 'hai3 yin1 li3 xi1',
    '海因斯': 'hai3 yin1 si1',
    '席勒': 'xi2 le4', '席尔瓦': 'xi2 er3 wa1',
    '西塞罗': 'xi1 sai1 luo2', '西格蒙德': 'xi1 ge2 meng2 de2',
    '西奥多': 'xi1 ao4 duo1', '西奥多罗斯福': 'xi1 ao4 duo1 luo2 si1 fu2',
    '西班牙': 'xi1 ban1 ya2', '希腊': 'xi1 la4',
    '西伯利亚': 'xi1 bo2 li4 ya4', '西藏': 'xi1 zang4',
    '西门子': 'xi1 men2 zi1',
    '霍布斯': 'huo4 bu1 si1', '霍桑': 'huo4 sang1',
    '霍金': 'huo4 jin1', '霍乱': 'huo4 luan4',
    '霍尔': 'huo4 er3', '霍普金斯': 'huo4 pu3 jin1 si1',
    '哈泼': 'ha1 po1', '哈佛': 'ha1 fo2',
    '哈瓦那': 'ha1 wa3 na4', '哈克': 'ha1 ke4',
    '哈桑': 'ha1 sang1', '哈里发': 'ha1 li3 fa1',
    '加尔各答': 'jia1 er3 ge4 da2', '加尔文': 'jia1 er3 wen2',
    '加勒比': 'jia1 le4 bi3', '加利福尼亚': 'jia1 li4 fu2 ni2 ya4',
    '加拿大': 'jia1 na2 da4', '加泰罗尼亚': 'jia1 tai4 luo2 ni2 ya4',
    '加春': 'jia1 chun1',
    '利维坦': 'li4 wei2 tan3', '利希滕贝格': 'li4 xi1 teng2 bei4 ge2',
    '利奥': 'li4 ao4',
    '俄狄浦斯': 'e2 di2 pu3 si1', '俄亥俄': 'e2 hai4 e2',
    '俄罗斯': 'e2 luo2 si1', '俄克拉荷马': 'e2 ke4 la1 he2 ma3',
    '恩格斯': 'en1 ge2 si1',
    '儒勒': 'ru2 le4', '儒勒凡尔纳': 'ru2 le4 fan2 er3 na4',
    '纪尧姆': 'ji4 yao2 mu3',
    '阿方索': 'a1 fang1 suo3', '阿基里斯': 'a1 ji1 li3 si1',
    '阿喀琉斯': 'a1 ka1 liu2 si1', '阿伽门农': 'a1 jia1 men2 nong2',
    '阿佛洛狄忒': 'a1 fo2 luo4 di2 te4', '阿瑞斯': 'a1 rui4 si1',
    '阿尔忒弥斯': 'a1 er3 te4 mi2 si1', '阿尔及利亚': 'a1 er3 ji2 li4 ya4',
    '阿尔卑斯': 'a1 er3 bei1 si1', '阿尔巴尼亚': 'a1 er3 ba1 ni2 ya4',
    '阿拉伯': 'a1 la1 bo2', '阿联酋': 'a1 lian2 qiu2',
    '阿姆斯特丹': 'a1 mu3 si1 te4 dan1', '阿肯色': 'a1 ken3 se4',
    '阿黛勒': 'a1 dai4 le4', '阿德勒': 'a1 de2 le4',
    '阿龙纳克斯': 'a1 long2 na4 ke4 si1',
    '阿格拉娅': 'a1 ge2 la1 ya4', '阿辽沙': 'a1 liao2 sha1',
    '阿列克谢': 'a1 lie4 ke4 xie4', '阿列克谢卡拉马佐夫': 'a1 lie4 ke4 xie4 ka3 la1 ma3 zuo3 fu1',
    '阿娜斯塔齐': 'a1 na4 si1 ta3 qi2', '阿纳托利': 'a1 na4 tuo1 li4',
    '阿芙多季亚': 'a1 fu2 duo1 ji4 ya4',
    '阿龙': 'a1 long2', '阿方': 'a1 fang1', '阿福': 'a1 fu2',
    '阿珍': 'a1 zhen1', '阿珍': 'a1 zhen1', '阿福': 'a1 fu2',
    '阿Q': 'a1 q1',
}

# 单字读音核定（音译名里的常见误读）
CHAR_FIX = {}  # 读音按整词核定，逐字映射会破坏词组消歧

# 词面非法字符（清理数据文件里残留的非中文乱码）
JUNK = re.compile(r'[A-Za-z0-9]')


def pinyin_for(w):
    if w in OVERRIDE_WORD:
        return OVERRIDE_WORD[w]
    syll = pinyin(w, style=Style.TONE3, neutral_tone_with_five=True)
    out = []
    for ch, s in zip(w, syll):
        if ch in CHAR_FIX and len(syll) == len(w):
            out.append(CHAR_FIX[ch])
        else:
            out.append(s[0].replace('ü', 'v'))
    return ' '.join(out)


def clean_words(text):
    words = []
    for tok in text.split():
        if JUNK.search(tok):
            print('  [skip junk]', tok)
            continue
        # 只留汉字
        t = ''.join(c for c in tok if '㐀' <= c <= '鿿')
        if len(t) < 2:
            continue
        words.append(t)
    return list(dict.fromkeys(words))


def freq_for(w, cat):
    # 频次：四大名著最高，其余按作品级别与词长分档
    base = {0: 900, 1: 850, 2: 830, 3: 870}[cat]
    if len(w) >= 5:
        base -= 20
    elif len(w) <= 2:
        base -= 10
    return base


def build():
    # 校验每部作品都有数据
    missing = [w for w, _, _ in WORKS if w not in ALL]
    if missing:
        print('MISSING DATA:', missing)
    # 全局词面计数（跨库重复用于词频微调，不在此库去重）
    allrows = {}
    total_issues = 0
    for name, wiki, cat in WORKS:
        words = clean_words(ALL.get(name, ''))
        rows = []
        for w in words:
            p = pinyin_for(w)
            if len(p.split()) != len(w):
                print('  [ syllable mismatch ]', name, w, p)
                total_issues += 1
                continue
            rows.append((w, p, freq_for(w, cat)))
        rows.sort(key=lambda r: (-r[2], r[1], r[0]))
        allrows[name] = rows
        out = os.path.join(OUT, name + '词库.tsv')
        with open(out, 'w', encoding='utf-8', newline='\n') as f:
            for w, p, fr in rows:
                f.write('%s\t%s\t%d\n' % (w, p, fr))
    # 合集（按作品分类顺序，库内同词面只保留最高频一条，附作品名另见索引）
    merged = {}
    for name, wiki, cat in WORKS:
        for w, p, fr in allrows[name]:
            if w not in merged or fr > merged[w][1]:
                merged[w] = (p, fr)
    comb = sorted(((w, p, fr) for w, (p, fr) in merged.items()),
                  key=lambda r: (-r[2], r[1], r[0]))
    with open(os.path.join(OUT, '世界文学作品合集.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        for w, p, fr in comb:
            f.write('%s\t%s\t%d\n' % (w, p, fr))
    print('works:', len(WORKS), 'combined:', len(comb), 'issues:', total_issues)
    return allrows, comb


if __name__ == '__main__':
    build()
