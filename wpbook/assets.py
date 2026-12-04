# -*- coding: utf-8 -*-
"""图片 / 视频封面下载与压缩。"""
import hashlib
import json
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

VIDEO_TEMPLATE = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;padding:0;background:#000;overflow:hidden}}
video{{width:1280px;height:720px;object-fit:contain;display:block}}
</style></head><body>
<video id="v" src="{src}" muted playsinline preload="auto"></video>
<script>
var v=document.getElementById('v');
v.addEventListener('loadeddata',function(){{v.currentTime=Math.min(3,(v.duration||10)*0.35);}});
v.addEventListener('seeked',function(){{v.pause();document.title='READY';}});
</script></body></html>"""


def _save_jpeg(src_path: Path, dst_path: Path, max_side: int, quality: int):
    im = Image.open(src_path)
    im.load()
    if im.mode in ('RGBA', 'P', 'LA', 'CMYK'):
        im = im.convert('RGB')
    w, h = im.size
    scale = min(1.0, max_side / max(w, h))
    if scale < 1.0:
        im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)
    im.save(dst_path, 'JPEG', quality=quality, optimize=True, subsampling=1)
    return im.size


def fetch_images(cfg, fetcher, articles, log=print):
    """给每个 img 块补上 file / w / h；返回 (ok, fail)。"""
    jobs = []
    for a in articles:
        for b in a['blocks']:
            if b['t'] == 'img' and b.get('src'):
                jobs.append((a['id'], b))

    ok = fail = 0
    lock = []

    # 上次跑挂掉的图（404/超时）记下来，这次不再浪费几分钟去重试
    fail_file = cfg.build_dir / 'failed_imgs.json'
    dead = set()
    if fail_file.exists() and not cfg.force_refresh:
        try:
            dead = set(json.loads(fail_file.read_text(encoding='utf-8')))
        except Exception:  # noqa: BLE001
            dead = set()
    new_dead = set()

    def one(job):
        nonlocal ok, fail
        pid, block = job
        url = block['src']
        # 先看本地有没有（补图补回来的也算），再判断是不是已知死链
        name = hashlib.md5(url.encode('utf-8')).hexdigest()[:12]
        dst = cfg.img_dir / f'{pid}_{name}.jpg'
        if dst.exists() and not cfg.force_refresh:
            try:
                with Image.open(dst) as im:
                    block['file'], block['w'], block['h'] = dst.name, im.size[0], im.size[1]
                ok += 1
                return
            except Exception:  # noqa: BLE001
                pass
        if url in dead:
            block['file'] = None
            return
        raw = fetcher.blob(url)
        if not raw:
            fail += 1
            block['file'] = None
            new_dead.add(url)
            return
        tmp = cfg.img_dir / f'.{pid}_{name}.tmp'
        try:
            tmp.write_bytes(raw)
            size = _save_jpeg(tmp, dst, cfg.max_img_side, cfg.jpeg_quality)
            block['file'], block['w'], block['h'] = dst.name, size[0], size[1]
            ok += 1
        except Exception as e:  # noqa: BLE001
            fail += 1
            block['file'] = None
            lock.append(f'  ! 图片失败 {url} :: {e}')
        finally:
            if tmp.exists():
                tmp.unlink()

    with ThreadPoolExecutor(max_workers=cfg.download_workers) as ex:
        list(ex.map(one, jobs))
    for line in lock[:5]:
        log(line)
    try:
        fail_file.write_text(json.dumps(sorted(dead | new_dead), ensure_ascii=False),
                             encoding='utf-8')
    except Exception:  # noqa: BLE001
        pass
    log(f'  图片：成功 {ok}，失败 {fail}（失败的下次直接跳过，加 --refresh 可重试）')
    return ok, fail


def autocrop_black(im, threshold=14, pad=2):
    """裁掉纯黑边（竖屏视频截图塞进 16:9 画布后两侧/上下的黑条）。"""
    g = im.convert('L')
    w, h = g.size
    px = g.load()
    step = max(1, w // 160)

    def col_mean(x):
        return sum(px[x, y] for y in range(0, h, max(1, h // 90))) / max(1, len(range(0, h, max(1, h // 90))))

    def row_mean(y):
        return sum(px[x, y] for x in range(0, w, max(1, w // 160))) / max(1, len(range(0, w, max(1, w // 160))))

    left = 0
    while left < w // 2 and col_mean(left) <= threshold:
        left += step
    right = w - 1
    while right > w // 2 and col_mean(right) <= threshold:
        right -= step
    top = 0
    while top < h // 2 and row_mean(top) <= threshold:
        top += step
    bottom = h - 1
    while bottom > h // 2 and row_mean(bottom) <= threshold:
        bottom -= step

    left = min(max(0, left - pad), w - 2)
    top = min(max(0, top - pad), h - 2)
    right = max(min(w - 1, right + pad), left + 1)
    bottom = max(min(h - 1, bottom + pad), top + 1)
    # 裁得太狠（说明整帧都黑）就保持原样
    if right - left < w * 0.2 or bottom - top < h * 0.2:
        return im
    return im.crop((left, top, right + 1, bottom + 1))


def make_qr(url: str, out_dir: Path, scale: int = 8):
    """给链接生成二维码 PNG，缓存在 img 目录。"""
    import hashlib
    import segno
    name = 'qr_' + hashlib.md5(url.encode('utf-8')).hexdigest()[:12] + '.png'
    dst = out_dir / name
    if dst.exists():
        return name
    qr = segno.make(url, error='m')
    qr.save(dst, scale=scale, border=2, dark='#111111', light='#FFFFFF')
    return name


def video_cover(cfg, fetcher, url: str, out_name: str, log=print):
    """没有 ffmpeg 也能取封面：下载 mp4 → 无头 Chrome 截一帧。"""
    dst = cfg.img_dir / out_name
    if dst.exists() and not cfg.force_refresh:
        return dst.name
    if not cfg.chrome:
        log('  ! 没找到 Chrome/Edge，跳过视频封面')
        return None
    mp4 = cfg.img_dir / (out_name + '.mp4')
    if mp4.exists() and mp4.stat().st_size > 0 and not cfg.force_refresh:
        raw = mp4.read_bytes()                     # 之前手动下好的，直接用
        log(f'  视频用本地缓存：{mp4.name}')
    else:
        raw = fetcher.blob(url, deadline=90, tries=1)   # 视频：90 秒拿不到就放弃
        if not raw:
            return None
        mp4.write_bytes(raw)

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / 'v.mp4').write_bytes(raw)
        (td / 'v.html').write_text(VIDEO_TEMPLATE.format(src='v.mp4'), encoding='utf-8')
        png = td / 'frame.png'
        cmd = [cfg.chrome, '--headless', '--disable-gpu', '--no-sandbox',
               '--autoplay-policy=no-user-gesture-required', '--hide-scrollbars',
               '--window-size=1280,720', '--virtual-time-budget=9000',
               f'--screenshot={png}', (td / 'v.html').as_uri()]
        subprocess.run(cmd, capture_output=True, timeout=120)
        if not png.exists():
            log('  ! 视频截帧失败')
            return None
        im = Image.open(png).convert('RGB')
        im = autocrop_black(im)          # 竖屏视频原来是塞在 16:9 里，两侧大黑边
        im.save(dst, 'JPEG', quality=90, optimize=True)
    log(f'  视频封面：{dst.name}')
    return dst.name
