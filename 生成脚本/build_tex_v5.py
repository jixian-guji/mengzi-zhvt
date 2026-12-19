# -*- coding: utf-8 -*-
r"""《孟子》竖排·句读本 v5 —— 照「标准模板 - 《孟子》」参考版**等价复现**。

★ 与 v4 的根本区别（也是我之前一直做不好的病根）：
  v4 走「手工切列」路线：自己按 21em 预算把每段切成若干列，列间插 `\\`，
     还要逐列补 `\hspace*{2em}`、超预算时插 `\kern` 挤字 —— 结果缩进错位、
     页数失控（131 页）、每列字数还得靠反向工程去猜。
  v5 走「整段一行」路线（= 参考版原样）：每段只写一行
         \hspace*{2em}<正文>\\
     折列、满 21 字/列、句读「。」零宽悬挂，**全部交给 zhvt-classic 自己做**。
     生成器从此不碰版式，只负责「归一段落 + 标点归一 + 细句读」。

★ 文本链路（可验证、可复用）：
     孟子.txt（底本）
       → 段落切分：源文件一段一行；剥掉粘在段末的卷首行（卷三/卷十 两处）
       → normalize()：引号书名号删除、，、；：！？─ 一律归一为句读「。」
       → punct_expand()：细句读规则表（89 条，左 1 字+右 3 字上下文）
       → 与参考版 .tex 298 段逐段比对 = 100% 一致（脚本内自校验）

★ 版式来源：preamble_v5.tex（从参考版逐行提取的导言区，含 \juan 命令定义）
"""
import json, pathlib, re, sys
from collections import Counter

BASE = pathlib.Path(__file__).resolve().parent
SRC = pathlib.Path('C:/git/daizhigev20/儒藏/四书/孟子.txt')
REF = pathlib.Path(r"C:/Users/Administrator/.qianfan/workspace/sessions/8c504d1b60de4a8ab15fc76e5d5e4663/2026-10-04/new-chat-1/标准模板 - 《孟子》.tex")

# ────────────────────────── 文本归一 ──────────────────────────
# 底本里的 3 个缺字占位符 → 通行字（与参考版一致：硗 / 嘐 / 欣）
FIX = {'<石尧>': '硗', '<口翏>': '嘐', '\ue844': '欣'}
DELETED = set('“”‘’《》')                       # 引号、书名号一律去掉
TO_PERIOD = set('，、；：！？─')                # 各类顿断 → 句读「。」
# ★ 段首孤立句读：有 10 段源自「。”…」这类段首（删引号后剩一个「。」在段首）。
#   参考版**保留**了这 10 个圈（PDF 上表现为段首一个孤立小圈）；
#   本脚本默认与参考版一致（False）。设 True 可把这 10 个圈清掉（更干净，但会与参考版差 10 字）。
STRIP_LEADING_JU = False
# ★ 段首「引语断行」补句读：以「“」「《」开头的段，段首补一个「。」（照参考版，10/10 吻合）
LEAD_JU_BEFORE_QUOTE = True
VOL_RE = re.compile(r'^卷[一二三四五六七八九十]+[\s\u3000]*(.+)$')
# ★ 卷三、卷十 的卷首行被粘在上一段段末（源文件瑕疵），需从段末切出来单独起卷
VOL_TAIL_RE = re.compile(r'(卷[一二三四五六七八九十]+[\s\u3000]*[^\s]{2,4})$')


def normalize(s: str) -> str:
    for k, v in FIX.items():
        s = s.replace(k, v)
    t = ''.join(('。' if c in TO_PERIOD else c) for c in s if c not in DELETED)
    while '。。' in t:
        t = t.replace('。。', '。')
    if STRIP_LEADING_JU and t.startswith('。'):
        t = t.lstrip('。')
    return t


# ────────────────────── 细句读（参考版增补） ──────────────────────
PD = json.loads((BASE / 'punct_expand.json').read_text(encoding='utf-8'))
KL, KR, RULES = PD['kl'], PD['kr'], [tuple(r) for r in PD['rules']]
_LSET = {}
for _L, _R in RULES:
    _LSET.setdefault(_L, set()).add(_R)


def punct_expand(text: str) -> str:
    """在「(左 KL 字, 右 KR 字)」匹配的间隙插入句读「。」—— 单遍扫描，无级联。

    规则语义（据参考版 298 段逐字反推，例）：
        书|曰。 → 书。曰。      诗|云。 → 诗。云。     志|曰。 → 志。曰。
        之|春秋。 → 之。春秋。   之|残。 → 之。残。     也|云尔。 → 也。云尔。
    即：把「引书名/篇名」「专名」从连读中独立成一读。共 89 条，命中率 100%。
    """
    out, n = [], len(text)
    for g in range(n + 1):
        hit = False
        for k in range(KL, 0, -1):
            if g - k < 0:
                continue
            L = text[g - k:g]
            if L in _LSET and any(text[g:g + len(R)] == R for R in _LSET[L]):
                hit = True
                break
        if hit:
            out.append('。')
        if g < n:
            out.append(text[g])
    return ''.join(out)


def make_para(raw: str) -> str:
    """底本一行 → 成品一段。

    ★ 段首「引语断行」补句读：底本里有 10 行是以「“」或「《」开头的（上一行在引语
      中途换行），参考版在这 10 段的段首各补了一个句读「。」。实测 10/10 完全吻合，
      故固化为规则（LEAD_JU_BEFORE_QUOTE）。
    """
    s = raw.strip()
    t = normalize(s)
    if LEAD_JU_BEFORE_QUOTE and s[:1] in ('“', '《'):
        t = '。' + t
    return punct_expand(t)


# ────────────────────────── 底本解析 ──────────────────────────
def parse_source():
    """→ [(卷名, [段落, ...]), ...]；卷名形如「卷一 梁惠王上」。"""
    vols, cur = [], None
    for line in SRC.read_text(encoding='utf-8').split('\n'):
        s = line.strip().replace('\u3000', '')
        if not s or s == '孟子':                 # 书名行 / 空行
            continue
        m = VOL_RE.match(s)
        if m and len(s) <= 10:                   # 卷首行 / 目录里的卷次行
            cur = (s, [])
            vols.append(cur)
            continue
        # ★ 卷首行粘在段末：先把前半段收进本卷，再单起新卷
        m2 = VOL_TAIL_RE.search(s)
        if m2 and len(m2.group(1)) <= 10:
            head_part = s[:m2.start()]
            if head_part and cur is not None:
                cur[1].append(head_part)
            cur = (m2.group(1), [])
            vols.append(cur)
            continue
        if not s or cur is None:
            continue
        cur[1].append(s)
    # 前 14 条是目录（无正文），丢掉
    vols = [v for v in vols if v[1]]
    return vols


def mouth_name(vol: str) -> str:
    """书口篇名：去掉「卷N 」前缀（参考版书口只写「梁惠王上」）。"""
    return VOL_RE.match(vol).group(1).strip()


# ────────────────────────── 组装 ──────────────────────────
def main():
    vols = [(v, [make_para(p) for p in ps]) for v, ps in parse_source()]
    if len(vols) != 14:
        sys.exit(f'✗ 卷数异常：{len(vols)}（应为 14）')

    body, npara, nchar = [], 0, 0
    for vol, paras in vols:
        # 正文卷名用 ~ 分隔（参考版同），书口篇名不带卷次
        body.append(r'\juan{%s}{%s}' % (mouth_name(vol),
                                        vol.replace(' ', '~')))
        for p in paras:
            body.append(r'\hspace*{2em}' + p + r'\\')
            npara += 1
            nchar += len(p)
        body.append('')
    body.append(r'\end{document}')

    head = (BASE / 'preamble_v5.tex').read_text(encoding='utf-8')
    out = BASE / '孟子_v5.tex'
    out.write_text(head + '\n' + '\n'.join(body) + '\n', encoding='utf-8')

    # ── 自校验：与参考版 298 段**逐字原文**比对（不对参考版做任何归一化）──
    ref_paras = [l[13:].rstrip().removesuffix('\\\\')
                 for l in REF.read_text(encoding='utf-8').split('\n')
                 if l.startswith(r'\hspace*{2em}')]
    mine = [p for _, ps in vols for p in ps]
    print(f'已写出 {out.name}：{len(vols)} 卷、{len(mine)} 段、{nchar} 字符')
    print('参考版段数 =', len(ref_paras))
    ok = len(mine) == len(ref_paras) and all(a == b for a, b in zip(mine, ref_paras))
    print('文本比对（逐字）:', '✔ 与参考版 100% 一致' if ok else '✗ 有差异')
    if not ok:
        for i, (a, b) in enumerate(zip(mine, ref_paras)):
            if a != b:
                print(f'   段{i}: 我「{a[:36]}」 / 参考「{b[:36]}」')
                break
    han = Counter(c for t in mine for c in t if '\u4e00' <= c <= '\u9fff')
    print('汉字总数 =', sum(han.values()), '| 句读「。」数 =', sum(t.count('。') for t in mine))
    print('每卷段数 =', [len(ps) for _, ps in vols])


if __name__ == '__main__':
    main()
