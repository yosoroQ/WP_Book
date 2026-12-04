# -*- coding: utf-8 -*-
"""网络层：带重试、编码探测、URL 转义（中文文件名常见）。"""
import gzip
import io
import time
import urllib.parse
import urllib.error
import urllib.request
import zlib


class Fetch:
    def __init__(self, cfg, log=print):
        self.cfg = cfg
        self.log = log

    def _open(self, url, headers=None):
        h = {'User-Agent': self.cfg.user_agent,
             'Accept-Language': 'zh-CN,zh;q=0.9',
             'Referer': self.cfg.base_url}
        if headers:
            h.update(headers)
        req = urllib.request.Request(url, headers=h)
        return urllib.request.urlopen(req, timeout=self.cfg.timeout)

    @staticmethod
    def _encode(url: str) -> str:
        """把中文/空格等百分号编码，已有的 %xx 保持不变。"""
        p = urllib.parse.urlsplit(url)
        return urllib.parse.urlunsplit((
            p.scheme, p.netloc,
            urllib.parse.quote(urllib.parse.unquote(p.path), safe='/%'),
            p.query, p.fragment))

    def get(self, url, binary=False):
        url = self._encode(url)
        last = None
        for attempt in range(self.cfg.retries):
            try:
                with self._open(url) as r:
                    raw = r.read()
                    enc = (r.headers.get('Content-Encoding') or '').lower()
                if 'gzip' in enc:
                    raw = gzip.decompress(raw)
                elif 'deflate' in enc:
                    try:
                        raw = zlib.decompress(raw)
                    except zlib.error:
                        raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                if binary:
                    return raw
                return self._decode(raw)
            except Exception as e:  # noqa: BLE001
                last = e
                if attempt < self.cfg.retries - 1:
                    time.sleep(1.2 * (attempt + 1))
        self.log(f'  ! 抓取失败 {url} :: {last}')
        return None

    @staticmethod
    def _decode(raw: bytes) -> str:
        for enc in ('utf-8', 'gb18030', 'big5'):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
        return raw.decode('utf-8', 'ignore')

    def text(self, url) -> str:
        return self.get(url, binary=False) or ''


    def blob(self, url, deadline=None, tries=None) -> bytes:
        """下载二进制。服务器很慢时会一点点挤，这里加一个总时长上限，超时就放弃。"""
        deadline = deadline or self.cfg.binary_deadline
        url = self._encode(url)
        for attempt in range(tries or self.cfg.retries):
            started = time.time()
            try:
                buf = bytearray()
                with self._open(url) as r:
                    while True:
                        chunk = r.read(65536)
                        if not chunk:
                            break
                        buf.extend(chunk)
                        if time.time() - started > deadline:
                            raise TimeoutError(f'超过 {deadline}s 仍未下完')
                return bytes(buf)
            except urllib.error.HTTPError as e:
                if e.code == 403:
                    # 有些站（如 gooood.cn）按 Referer 防盗链：换成它自己的 https 源再试一次
                    host = urllib.parse.urlsplit(url).netloc
                    try:
                        with self._open(url, headers={'Referer': f'https://{host}/'}) as r:
                            return r.read()
                    except Exception:  # noqa: BLE001
                        pass
                self.log(f'  ! {e.code} {url.rsplit("/", 1)[-1][:40]}')
                return b''
            except Exception as e:  # noqa: BLE001
                if attempt < self.cfg.retries - 1:
                    time.sleep(1.0)
                else:
                    self.log(f'  ! 下载失败 {url} :: {e}')
        return b''
