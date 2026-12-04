# -*- coding: utf-8 -*-
"""双击即用：python run.py --cat 34

常用：
  python run.py --cat 34                # 2018 年全部分类文章
  python run.py --cat 38                # 2026 年
  python run.py --posts 83,84,88        # 只做指定几篇
  python run.py --cat 34 --no-toc       # 不要目录
  python run.py --cat 34 --refresh      # 重新抓取（忽略缓存）
"""
import sys
from mxzbook.cli import main

if __name__ == '__main__':
    sys.exit(main())
