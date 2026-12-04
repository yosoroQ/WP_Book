# -*- coding: utf-8 -*-
"""一次性改造：把版式里的硬编码颜色换成可配置主题，并修 19.xx.xx 的年份识别。"""
import io
import re
from pathlib import Path

root = Path(__file__).resolve().parent.parent
lay = root / 'mxzbook' / 'layout.py'
cfg = root / 'mxzbook' / 'config.py'
s = lay.read_text(encoding='utf-8')

# ---- 1. 颜色改用 cfg 字段 ----
pairs = [
    ('color:#4A4843', 'color:{cfg.text2}'),
    ('color:#22232A', 'color:{cfg.ink}'),
    ('color:#F0EBDF', 'color:{cfg.ghost}'),
    ('color:#9A958A', 'color:{cfg.muted}'),
    ('color:#3E3B36', 'color:{cfg.text2}'),
    ('color:#5A574F', 'color:{cfg.text2}'),
    ('border-bottom:0.3pt solid #EFEBE2', 'border-bottom:0.3pt solid {cfg.rule}'),
    ('line-height:1; color:#EFEADE', 'line-height:1; color:{cfg.tint}'),
    ('color:#6E6B64', 'color:{cfg.muted}'),
]
for a, b in pairs:
    s = s.replace(a, b)

# ---- 2. 年份识别：18/19/26 → 2018/2019/2026 ----
old = """    if '——' in title:
        left, right = title.split('——', 1)
        if re.match(r'^\\s*(20)?1[0-9][.\\-/]\\d{1,2}[.\\-/]\\d{1,2}', left):
            label = re.sub(r'^18[.\\-/]', '2018.', left.strip())
            return label, right.strip()"""
new = """    if '——' in title:
        left, right = title.split('——', 1)
        if re.match(r'^\\s*(?:20)?\\d{2}[.\\-/]\\d{1,2}[.\\-/]\\d{1,2}', left):
            label = left.strip()
            # 18.12.31 → 2018.12.31；已经是 2018.… 的不动
            label = re.sub(r'^(\\d{2})[.\\-/]',
                           lambda m: ('20%s.' % m.group(1)) if len(m.group(1)) == 2 else m.group(0),
                           label)
            return label, right.strip()"""
assert old in s, 'split_title 未匹配'
s = s.replace(old, new)

# ---- 3. 无日期文章：按 pid 就近插进时间线 ----
old2 = """    out.sort(key=lambda x: date_key(x['label'], x['id']), reverse=(cfg.order == 'desc'))
    return out"""
new2 = """    # 没写日期的文章（小说、纪录片等）：借用前一篇的日期排位，但不显示假日期
    dated = sorted((int(a['id']), a['label']) for a in out if a['label'])
    for a in out:
        if a['label'] or not dated:
            a['_sort'] = a['label']
            continue
        prev = [d for d in dated if d[0] <= int(a['id'])]
        a['_sort'] = (prev[-1][1] if prev else dated[0][1]) + '.%04d' % (int(a['id']) % 10000)

    out.sort(key=lambda x: date_key(x['_sort'], x['id']), reverse=(cfg.order == 'desc'))
    return out"""
assert old2 in s, '排序未匹配'
s = s.replace(old2, new2)

# date_key 需要能解析 '2019.09.13.0922' 这种带尾巴的
s = s.replace("m = re.search(r'(\\d{4})\\.(\\d{1,2})\\.(\\d{1,2})', label or '')",
              "m = re.search(r'(\\d{4})\\.(\\d{1,2})\\.(\\d{1,2})(?:\\.(\\d{1,4}))?', label or '')")
s = s.replace("return (int(m.group(1)), int(m.group(2)), int(m.group(3)), int(pid))",
              "tail = int(m.group(4)) if m.group(4) else 0\n        return (int(m.group(1)), int(m.group(2)), int(m.group(3)), tail or int(pid))")

lay.write_text(s, encoding='utf-8')
print('layout.py patched')

# ---- 4. config：主题色 ----
c = cfg.read_text(encoding='utf-8')
if 'THEMES' not in c:
    block = '''

# 主题配色：换个 accent 就是另一年的气质
THEMES = {
    # 2018：朱红 + 墨蓝，传统、热闹
    'crimson': dict(ink='#17181A', accent='#A33B2E', deep='#1E3350', gray='#8A857A',
                    muted='#9A958A', text2='#4A4843', rule='#D9D3C7',
                    ghost='#F0EBDF', tint='#EFEADE'),
    # 2019：深青绿 + 暖米，校园、夜色、安静
    'pine': dict(ink='#191B19', accent='#2C4544', deep='#24393A', gray='#7D817A',
                 muted='#9AA095', text2='#464A44', rule='#D5D2C5',
                 ghost='#E9E5D6', tint='#F0EBDE'),
    # 备用：靛蓝 + 米白
    'indigo': dict(ink='#1A1B22', accent='#2F3E63', deep='#263252', gray='#7C7F8C',
                   muted='#9A9CA6', text2='#464855', rule='#D6D4CB',
                   ghost='#E8E7DF', tint='#EFEEE6'),
}
'''
    c = c.replace('\n\n@dataclass\nclass Config:', block + '\n\n@dataclass\nclass Config:')
    c = c.replace("    rule: str = '#D9D3C7'",
                  "    rule: str = '#D9D3C7'\n    muted: str = '#9A958A'\n    text2: str = '#4A4843'\n    ghost: str = '#F0EBDF'\n    tint: str = '#EFEADE'")
    cfg.write_text(c, encoding='utf-8')
    print('config.py themed')
else:
    print('config.py already themed')
