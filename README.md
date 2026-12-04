# WP_Book

把 WordPress 博客某个分类下的文章一次性抓下来，排成一册可以直接打印的 A4 PDF：自动生成封面、目录、页眉页码和书签，图片本地化，视频截帧并附二维码。

默认站点地址是占位的 `http://xx.com/`，用 `--base` 或修改 `Config.base_url` 换成你自己的站点即可。

一条命令产出一本书：

```bash
python run.py --cat 35 --theme ivory --flow --outdir output3
```

![预览](examples/preview.jpg)

## 特性

- **按分类抓取**：自动翻页（`?cat=N&paged=2,3...`），也支持只抓若干篇（`--posts`）或直接给 URL（`--url`）
- **正文解析**：把 WordPress 正文拆成段落 / 小标题 / 引用 / 图片 / 视频 / 嵌入页五类块
- **图片本地化**：按 URL 的 md5 命名缓存，长边压到 1800px 后以 JPEG 存盘，重复构建不重下
- **视频封面**：不依赖 ffmpeg，用无头 Chrome 定位到 35% 处截帧，并自动裁掉画布黑边
- **二维码**：每个视频 / 嵌入页在链接旁印 22mm 二维码，扫码直达原地址
- **两遍排版**：先渲染一遍拿到真实页码，回填目录再渲染，迭代到稳定
- **流式排版**：`--flow` 让短文章首尾相接，页尾不留大片空白
- **九套配色**：一年一个色调，纸色可选整页铺底

## 工作流程

```
分类页 (?cat=N&paged=2..)                      netio / cli
        │
        ├─ 文章 HTML → cache/posts/<pid>.html
        │
        ▼
   解析成块序列 (p / h2 / blockquote / img / embed)      parse
        │
        ▼
   资源处理                                              assets
        ├─ 图片：下载 → 限宽压缩 → cache/img/<pid>_<md5>.jpg
        ├─ 视频：下载 mp4 → Chrome 截帧 → 裁黑边 → video_<pid>.jpg
        └─ 二维码：segno 生成 → qr_<md5>.png
        │
        ▼
   排版：cover.html + body.html（@page A4，CSS 分页规则）  layout
        │
        ▼
   Chrome --headless --print-to-pdf                      render
        │
        ├─ 第一遍：拿到每篇文章的实际页码
        ├─ 回填目录 → 再渲染（最多 4 次，直到页码稳定）
        ▼
   合并封面与正文 → 盖页眉/页码 → 写书签与元数据         render
        │
        ▼
   output/<年份>_<站名>_年度文章合集.pdf
```

## 环境要求

| 依赖 | 说明 |
|---|---|
| Python 3.10+ | 只在 Windows 上验证过 |
| Chrome 或 Edge | 用于打印 PDF 和视频截帧；路径可用 `--chrome` 指定 |
| Pillow | 图像缩放与压缩 |
| PyMuPDF | 合并、盖页眉页码、写书签 |
| segno | 生成二维码 |

```bash
pip install -r requirements.txt
```

Chrome 会按常见安装路径自动探测，也可用环境变量 `MXZ_CHROME` 指定。

## 用法

```bash
# 构建 2025 年（cat=35），暖象牙配色，流式排版
python run.py --cat 35 --theme ivory --flow

# 只导出指定文章
python run.py --posts 83,84 --theme crimson

# 直接给文章 URL，输出到自定义目录
python run.py --url http://xx.com/?p=5090 --outdir output3

# 忽略缓存，全部重新抓取与下载
python run.py --cat 29 --refresh
```

### 命令行参数

| 参数 | 说明 |
|---|---|
| `--cat` | 分类 ID，对应 `?cat=34`，默认 34（2018） |
| `--posts` | 只抓指定文章，`?p=` 后的编号，逗号分隔 |
| `--url` | 直接粘贴分类页或文章页地址，可多个 |
| `--theme` | 配色主题，见下表，默认 `crimson` |
| `--year` / `--year-cn` | 覆盖封面年份与中文写法（默认由 `--cat` 推断） |
| `--subtitle` | 封面副标题，支持 `<br>`；留空则用「首篇 / 末篇」自动生成 |
| `--order` | `asc` 按时间正序（默认），`desc` 倒序 |
| `--no-toc` | 不生成目录页 |
| `--flow` | 流式排版：文章首尾相接，短篇不再独占一页 |
| `--out` | 输出文件名 |
| `--outdir` | 输出目录，默认 `output`；用 `output3` 之类可保留旧版 |
| `--chrome` | Chrome / Edge 可执行文件路径 |
| `--refresh` | 忽略缓存，重新抓取与下载 |
| `--root` | 工作目录，默认当前目录 |

## 配色主题

| 主题 | 纸色 | 主色 | 用于 |
|---|---|---|---|
| `crimson` | 白 | 朱红 `#A33B2E` | 2018 |
| `pine` | 白 | 深青 `#2C4544` | 2019 |
| `prussian` | 白 | 群青 `#1F3A5F` | 2020 |
| `fog` | 雾灰 `#F4F6F8` | 石墨蓝 `#33475B` | 2021 |
| `graphite` | 浅灰 `#F2F2EF` | 灰褐 `#6B5B4E` | 2022 |
| `slate` | 更浅灰 `#F9F9F7` | 石板蓝 `#5B6B78` | 2023 |
| `moss` | 浅灰 `#F6F6F3` | 墨绿 `#4C5F52` | 2024 |
| `ivory` | 暖象牙 `#FAF6EE` | 梅紫 `#6E3F5C` | 2025 |
| `indigo` | 白 | 靛蓝 `#2F3E63` | 备用 |

新增主题只需在 `wpbook/config.py` 的 `THEMES` 里加一项，再把它登记进 `cli.py` 的参数可选项。

## 常用配置

都在 `wpbook/config.py` 的 `Config` 里，命令行能覆盖的部分见上表。

| 字段 | 默认 | 作用 |
|---|---|---|
| `continuous` | `False` | 流式排版，等价于 `--flow` |
| `min_dpi` | `150` | 图片显示精度下限，低分辨率图不会被硬拉成满版 |
| `max_img_side` | `1800` | 压缩后的长边像素 |
| `jpeg_quality` | `87` | JPEG 质量 |
| `download_workers` | `12` | 图片并发下载数 |
| `binary_deadline` | `75` | 单张图片 / 视频的下载时长上限（秒） |
| `body_size` / `body_leading` | `10.6` / `1.95` | 正文字号与行距 |
| `page_margin_*` | `18 / 18 / 20` mm | 页边距 |
| `paper` | `#FFFFFF` | 整页背景色，主题里带 `paper` 的会满版铺底 |

## 目录结构

```
WP_Book/
├─ run.py                入口
├─ requirements.txt
├─ wpbook/
│  ├─ config.py          配置、字体回退、九套配色
│  ├─ dom.py             迷你 DOM（标准库 html.parser）
│  ├─ netio.py           抓取：重试、编码、URL 转义、403 兜底
│  ├─ parse.py           文章 HTML → 块序列
│  ├─ assets.py          图片压缩、视频截帧、黑边裁剪、二维码
│  ├─ layout.py          HTML 与分页 CSS、封面、目录、文章卡片
│  ├─ render.py          Chrome 打印、两遍目录、页眉页码、书签
│  └─ cli.py             命令行与流水线编排
├─ tools/                辅助脚本（见下）
├─ cache/                文章快照与图片缓存（不入库）
├─ build/                中间 HTML/PDF
└─ output/               成品 PDF
```

## 缓存与状态

| 路径 | 内容 | 删了会怎样 |
|---|---|---|
| `cache/posts/<pid>.html` | 文章原始 HTML | 会重新抓取 |
| `cache/img/<pid>_<md5>.jpg` | 压缩后的图片 | 会重新下载 |
| `cache/img/video_<pid>.jpg` | 视频封面 | 会重新截帧 |
| `cache/img/qr_<md5>.png` | 二维码 | 会重新生成 |
| `build/failed_imgs.json` | 已知死链清单 | 下次会重试这些链接 |
| `build/*.html`、`build/*.pdf` | 中间产物 | 重排时重建 |

图片缓存用「URL 的 md5」命名而不是 Python 内置 `hash()`，后者每个进程加盐，重启后缓存会全部失效。

## 辅助脚本

`tools/` 下是可以在构建之外单独跑的脚本，`tools/archive/` 里是早期一次性脚本，保留作参考。

| 脚本 | 用途 |
|---|---|
| `retry_failed.py <年份>` | 重试 `failed_imgs.json` 里的死链，单张给 300 秒 |
| `recover_resized.py <年份>` | 原图被限流时，改下页面实际引用的缩略版 |
| `fetch_via_variants.py <年份>` | 按年份批量补缺失图片（走缩略版），限流时的主力 |
| `fix_video_covers.py` | 把已缓存视频封面里的黑边裁掉 |
| `preview_sheet.py` | 把若干页拼成一张预览图，用于比对配色 |

## 排版约定

这三条是踩过坑之后定下来的，改 CSS 时不要退回去。

**1. 图片比例不能变**

限高时必须同时 `width:auto`，否则「宽度锁死 + 高度砍一刀」会把竖图压扁。并排 `.row` 里的图只按宽度缩放，不加 `max-height`。自检方式：`page.get_image_info()` 里 `bbox` 的宽高比与 `width/height` 比对，偏差超过 5% 就是被压扁了。

**2. 视频封面要裁黑边**

竖屏视频塞进 16:9 画布会留两条黑边，缩到书里每张都像同一条窄带。截帧后统一走 `assets.autocrop_black()`，按真实画面比例保存。

**3. 每个视频和嵌入页都要有二维码**

`cli.prepare_assets()` 用 `assets.make_qr()` 生成，`layout` 放在链接旁（22mm，下标「扫码打开」）。验证方式：把成品按 300dpi 渲染，用 `pyzbar.decode` 反读，能解出原链接才算通过。

另外流式排版的断页规则是「标题允许留在页尾，但至少要跟两行正文」——靠 `.ahead { break-after: avoid }` 配 `p { orphans: 2; widows: 2 }` 实现。

## 常见问题

**图片大面积失败**

源站对原图限流时，单张 75 秒也下不完。先用缩略版方案：

```bash
python tools/fetch_via_variants.py 2025   # 走页面引用的 1024px 版本，通常几分钟补齐
python tools/retry_failed.py 2025         # 剩下的再按原图重试
```

**403**

部分站点的图有防盗链。`netio.blob` 遇到 403 会带 `Referer` 重试一次；仍失败的多半是图本身没了。

**控制台中文乱码 / 报编码错误**

Windows 控制台默认 GBK。`cli.main()` 里已把 stdout 设为 `errors='replace'`，日志打印另有一层兜底；如果自己写的脚本往控制台打中文报 `UnicodeEncodeError`，多半是 URL 里有非 ASCII 字符，先 `urllib.parse.quote` 再请求。

**目录页码是空的**

标题里混进了零宽字符（`\u200b` / `\ufeff`）。`render._norm()` 已经统一清洗，手工改过 `build/body.html` 才会重现。

**PDF 太大**

调小 `max_img_side`（1800 → 1400）或 `jpeg_quality`（87 → 82）。一页带两三张图，一本书一两百 MB 属正常。

## 打印建议

- A4、**实际大小 100%**（不要选「适应页面」）
- 双面打印，长边翻转
- 封面是满版照片，普通打印机边缘会裁掉 3–5mm
- 带底色的主题（2021 起）会整页上色，喷墨机耗墨明显，建议 100–120g 纸

## 已知限制

- 解析规则针对常见的 WordPress 主题，换站点需要改 `parse.py`
- 视频封面依赖 Chrome 能解码该编码的 mp4；解不了的会退化成「只有链接 + 二维码」的卡片
- 目录页码靠两遍渲染收敛，极端情况下（内容跨页行为不稳定）可能多迭代几次
- 仓库里的 `cache/`、`output3/` 只放示例，完整语料与成品不入库

## 设计说明

实现细节与取舍见 [docs/wordpress-archive-to-pdf.md](docs/wordpress-archive-to-pdf.md)：正文解析、资源获取与限流应对、分页控制、目录页码的两遍收敛，以及各项性质的程序化验证方式。

## 版权

代码可自由使用与修改。文章与图片版权归原作者所有，本工具仅用于个人备份与离线阅读，请勿用于再分发。
