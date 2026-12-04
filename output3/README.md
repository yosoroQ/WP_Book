# output3（示例）

仓库里只放一本样本，用于展示成品形态：

- `2018_WP_Book_sample.pdf` — 22 篇 / 36 页 / 35.5 MB / 朱红主题，站点地址已替换为占位域名

完整成品共八本（2018–2025），合计约 1336 页、1 GB，不随仓库分发。需要时用对应参数重新构建：

```bash
python run.py --base https://你的站点/ --cat 34 --theme crimson --flow --outdir output3   # 2018
python run.py --base https://你的站点/ --cat 33 --theme pine    --flow --outdir output3   # 2019
python run.py --base https://你的站点/ --cat 32 --theme prussian --flow --outdir output3  # 2020
python run.py --base https://你的站点/ --cat 2  --theme fog     --flow --outdir output3   # 2021
python run.py --base https://你的站点/ --cat 3  --theme graphite --flow --outdir output3  # 2022
python run.py --base https://你的站点/ --cat 27 --theme slate   --flow --outdir output3   # 2023
python run.py --base https://你的站点/ --cat 29 --theme moss    --flow --outdir output3   # 2024
python run.py --base https://你的站点/ --cat 35 --theme ivory   --flow --outdir output3   # 2025
```

重新构建需要联网抓取文章与图片；图片被限流时用 `tools/fetch_via_variants.py <年份>` 补齐。
