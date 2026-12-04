# -*- coding: utf-8 -*-
"""全局配置：想换年份、换分类、换风格，基本都在这里改。"""
from dataclasses import dataclass, field
from pathlib import Path
import os


def _default_chrome() -> str:
    cands = [
        os.environ.get('MXZ_CHROME', ''),
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
        r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
        os.path.expandvars(r'%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe'),
        r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
    ]
    for c in cands:
        if c and Path(c).exists():
            return c
    return ''


# 字体：Windows 自带 + 思源，按顺序回退；非 Windows 也能落到通用字族
FONT_SERIF = '"STSong","SimSun","Noto Serif CJK SC","Songti SC",serif'
FONT_DISPLAY = '"Source Han Serif SC","STZhongsong","STSong","Noto Serif CJK SC",serif'
FONT_SANS = '"Noto Sans SC","Microsoft YaHei","PingFang SC",sans-serif'
FONT_KAI = '"STKaiti","KaiTi","Kaiti SC",serif'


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
    # 2020：群青 + 暖米，毕业、离校、走进社会
    'prussian': dict(ink='#16181D', accent='#1F3A5F', deep='#1B2C46', gray='#7B7F86',
                     muted='#989CA3', text2='#464A52', rule='#D5D4CF',
                     ghost='#E8E7E1', tint='#EFEEE8'),
    # 2021：雾灰纸 + 石墨蓝，整页铺底；新校区、雾天、代码
    'fog': dict(ink='#1A1D21', accent='#33475B', deep='#2A3B4C', gray='#767D85',
                muted='#949BA3', text2='#464C53', rule='#D8DDE2',
                ghost='#E6EAED', tint='#ECF0F3', paper='#F4F6F8'),
    # 2022：浅灰纸 + 灰褐，整页铺底（用户改口要浅灰）
    'graphite': dict(ink='#191917', accent='#6B5B4E', deep='#4A4038', gray='#7A7570',
                     muted='#9A948E', text2='#45423D', rule='#DCD9D2',
                     ghost='#E6E3DA', tint='#EDEAE2', paper='#F2F2EF'),
    # 2023：更浅的灰纸 + 石板蓝（比 2022 的 #F2F2EF 再浅一档）
    'slate': dict(ink='#1A1A1A', accent='#5B6B78', deep='#3E4A54', gray='#7C8085',
                  muted='#9A9DA1', text2='#45484B', rule='#E2E2DE',
                  ghost='#EBEBE6', tint='#F0F0EB', paper='#F9F9F7'),
    # 2024：浅灰纸（介于 2022/2023 之间）+ 墨绿
    'moss': dict(ink='#1A1A19', accent='#4C5F52', deep='#3A4A40', gray='#7A7C79',
                 muted='#999B97', text2='#454744', rule='#E0E0DB',
                 ghost='#EAEAE4', tint='#EFEFEA', paper='#F6F6F3'),
    # 2025：暖象牙纸 + 梅紫（演唱会、旅行那年）
    'ivory': dict(ink='#1B1719', accent='#6E3F5C', deep='#4E2C41', gray='#7C7276',
                  muted='#9A9093', text2='#463F42', rule='#E5DCD2',
                  ghost='#EFE6DA', tint='#F2EAE0', paper='#FAF6EE'),
    # 备用：靛蓝 + 米白
    'indigo': dict(ink='#1A1B22', accent='#2F3E63', deep='#263252', gray='#7C7F8C',
                   muted='#9A9CA6', text2='#464855', rule='#D6D4CB',
                   ghost='#E8E7DF', tint='#EFEEE6'),
}


@dataclass
class Config:
    # ---------- 抓取 ----------
    base_url: str = 'http://xx.com/'
    cat: str = '34'                      # ?cat=34 → 2018
    post_ids: list = field(default_factory=list)   # 也可以直接指定 ?p= 编号
    post_urls: dict = field(default_factory=dict)  # 非常规链接：id -> 完整 URL
    user_agent: str = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                       '(KHTML, like Gecko) Chrome/124.0 Safari/537.36')
    timeout: int = 45
    binary_deadline: int = 75       # 单张图 / 视频的总下载时长上限（秒）
    retries: int = 2
    download_workers: int = 12
    force_refresh: bool = False
    request_delay: float = 0.15

    # ---------- 书 ----------
    site_name: str = '前行 连接'
    site_domain: str = 'XX.COM'
    year: str = '2018'
    year_cn: str = '二〇一八'
    subtitle: str = ''                   # 封面副标题，留空则用“首篇 / 末篇”自动生成
    order: str = 'asc'                   # asc=按时间正序，desc=倒序
    with_toc: bool = True
    cover_photos: int = 3
    output_name: str = ''                # 留空则自动
    outdir: str = ''                     # 输出子目录，空=output：2018_前行连接_年度文章合集.pdf

    # ---------- 版式 ----------
    page_margin_top: float = 18.0        # mm
    page_margin_side: float = 18.0
    page_margin_bottom: float = 20.0
    body_size: float = 10.6              # pt
    body_leading: float = 1.95
    title_size: float = 20.0             # pt
    essay_columns: int = 2               # 纯文字长文用几栏
    essay_min_chars: int = 700
    continuous: bool = False             # True=文章首尾相接，短篇不独占一页
    min_dpi: float = 150.0               # 图片显示不低于这个精度，低分辨率图不硬拉满版
    max_img_side: int = 1800             # 下载后压到这个长边
    jpeg_quality: int = 87

    # ---------- 环境 ----------
    chrome: str = field(default_factory=_default_chrome)
    stamp_font: str = ''                 # 页码字体文件；留空自动找宋体
    keep_build: bool = True

    # 颜色
    ink: str = '#17181A'
    accent: str = '#A33B2E'              # 朱红
    deep: str = '#1E3350'                # 墨蓝
    gray: str = '#8A857A'
    rule: str = '#D9D3C7'
    muted: str = '#9A958A'
    text2: str = '#4A4843'
    ghost: str = '#F0EBDF'
    tint: str = '#EFEADE'
    paper: str = '#FFFFFF'               # 整页背景色（封面和内页都铺）

    # 路径（运行时填充）
    root: Path = field(default_factory=Path.cwd)

    def __post_init__(self):
        self.root = Path(self.root)
        self.cache = self.root / 'cache'
        self.posts_dir = self.cache / 'posts'
        self.img_dir = self.cache / 'img'
        self.build_dir = self.root / 'build'
        self.out_dir = self.root / (self.outdir or 'output')
        for d in (self.posts_dir, self.img_dir, self.build_dir, self.out_dir):
            d.mkdir(parents=True, exist_ok=True)

    @property
    def category_url(self) -> str:
        return f'{self.base_url}?cat={self.cat}'

    def post_url(self, pid: str) -> str:
        return self.post_urls.get(str(pid)) or f'{self.base_url}?p={pid}'

    @property
    def pdf_path(self) -> Path:
        if self.output_name:
            return self.out_dir / self.output_name
        safe = f'{self.year}_{self.site_name}_年度文章合集.pdf'.replace(' ', '')
        return self.out_dir / safe
