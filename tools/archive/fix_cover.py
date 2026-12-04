# -*- coding: utf-8 -*-
"""只重做封面：把拼贴里不合适的一张换掉，然后把最终 PDF 的第 1 页替换掉。"""
import io
import re
import subprocess
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent.parent
final_pdf = HERE / 'output' / '2020_前行连接_年度文章合集.pdf'

html = (HERE / 'build' / 'cover.html').read_text(encoding='utf-8')
srcs = re.findall(r'<img src="([^"]+)"', html)
print('current picks:', srcs)

# 第一张是黑底代码截图，换成毕业合影（同样是 2020 年的真实照片）
replacement = Path('../cache/img/cover_2020_fair.jpg').as_posix()
new_html = html.replace(srcs[0], replacement)
(HERE / 'build' / 'cover_fix.html').write_text(new_html, encoding='utf-8')

chrome = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
out = HERE / 'build' / 'cover_fix.pdf'
subprocess.run([chrome, '--headless', '--disable-gpu', '--no-sandbox', '--no-pdf-header-footer',
                '--run-all-compositor-stages-before-draw', '--virtual-time-budget=8000',
                f'--print-to-pdf={out}', (HERE / 'build' / 'cover_fix.html').as_uri()],
               capture_output=True)

doc = fitz.open(final_pdf)
cover = fitz.open(out)
doc.delete_page(0)
doc.insert_pdf(cover, start_at=0)
doc.set_metadata(doc.metadata)
doc.saveIncr()
doc.close()
cover.close()
print('cover replaced, pages:', fitz.open(final_pdf).page_count)
