# -*- coding: utf-8 -*-
"""极简 DOM：只用标准库 html.parser，避免依赖 lxml。

只提供抓正文需要的那几个能力：
  parse(html) -> Node
  node.find_all(tag, cls) / find() / iter() / text() / elements() / has_class()
"""
from html.parser import HTMLParser

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
        'link', 'meta', 'param', 'source', 'track', 'wbr'}


class Node:
    __slots__ = ('tag', 'attrs', 'children', 'parent')

    def __init__(self, tag, attrs=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.children = []          # Node 或 str
        self.parent = None

    # ---------- 属性 ----------
    def get(self, key, default=''):
        return self.attrs.get(key, default)

    @property
    def cls(self):
        return self.attrs.get('class', '')

    def has_class(self, name):
        return name in self.cls.split()

    # ---------- 结构 ----------
    def append(self, child):
        if isinstance(child, Node):
            child.parent = self
        self.children.append(child)

    def elements(self):
        return [c for c in self.children if isinstance(c, Node)]

    def iter(self):
        yield self
        for c in self.children:
            if isinstance(c, Node):
                yield from c.iter()

    def find_all(self, tag=None, cls=None):
        out = []
        for n in self.iter():
            if n is self:
                continue
            if tag and n.tag != tag:
                continue
            if cls and not n.has_class(cls):
                continue
            out.append(n)
        return out

    def find(self, tag=None, cls=None):
        r = self.find_all(tag, cls)
        return r[0] if r else None

    def text(self):
        parts = []

        def walk(n):
            for c in n.children:
                if isinstance(c, str):
                    parts.append(c)
                else:
                    walk(c)
        walk(self)
        return ''.join(parts)

    def __repr__(self):
        return '<%s class=%r>' % (self.tag, self.cls[:20])


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('#document')
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].append(Node(tag, attrs))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.stack[-1].append(data)


def parse(html: str) -> Node:
    b = _Builder()
    b.feed(html)
    b.close()
    return b.root
