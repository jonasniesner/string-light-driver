"""Tiny s-expression helpers for reading KiCad symbol libraries (used by gen_sch.py)."""
import re

TOK = re.compile(r'\s*(?:(\()|(\))|("(?:[^"\\]|\\.)*")|([^\s()"]+))')


def parse(text):
    stack, cur = [], []
    for m in TOK.finditer(text):
        o, c, s, a = m.groups()
        if o:
            stack.append(cur); cur = []
        elif c:
            done = cur; cur = stack.pop(); cur.append(done)
        elif s is not None:
            cur.append(('str', s[1:-1].replace('\\"', '"')))
        elif a is not None:
            cur.append(a)
    return cur


def val(x):
    return x[1] if isinstance(x, tuple) else x


def block(text, name):
    """Return the raw text of the top-level (symbol "name" ...) block in a .kicad_sym file."""
    key = '(symbol "%s"' % name
    i = text.find('\n\t' + key)
    if i < 0:
        raise KeyError(name)
    i += 2
    depth, j, ins = 0, i, False
    while True:
        ch = text[j]
        if ins:
            if ch == '\\':
                j += 1
            elif ch == '"':
                ins = False
        elif ch == '"':
            ins = True
        elif ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
            if depth == 0:
                return text[i:j + 1]
        j += 1


def pins(blk):
    """[(number, name, type, x, y, angle)] for every pin in a symbol block."""
    out = []

    def walk(n):
        if isinstance(n, list) and n:
            if n[0] == 'pin':
                at = next(c for c in n if isinstance(c, list) and c and c[0] == 'at')
                nm = next(c for c in n if isinstance(c, list) and c and c[0] == 'name')
                nu = next(c for c in n if isinstance(c, list) and c and c[0] == 'number')
                out.append((val(nu[1]), val(nm[1]), n[1], float(at[1]), float(at[2]), int(float(at[3]))))
            for c in n:
                walk(c)
    walk(parse(blk))
    return out
