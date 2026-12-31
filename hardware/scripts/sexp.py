"""Tiny S-expression helpers for KiCad files."""
import re

TOK = re.compile(r'\s*(\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+)')

def parse(text):
    stack = [[]]
    for m in TOK.finditer(text):
        t = m.group(1)
        if t == '(':
            stack.append([])
        elif t == ')':
            x = stack.pop(); stack[-1].append(x)
        else:
            stack[-1].append(t)
    return stack[0]

def dump(x, ind=0):
    if not isinstance(x, list):
        return x
    if all(not isinstance(e, list) for e in x) and len(x) < 12:
        return '(' + ' '.join(x) + ')'
    s = '(' + ' '.join(e for e in x if not isinstance(e, list) and x.index(e) == 0)
    parts = [x[0]] if x and not isinstance(x[0], list) else []
    out = '(' + (x[0] if parts else '')
    for e in x[1:] if parts else x:
        if isinstance(e, list):
            out += '\n' + '\t' * (ind + 1) + dump(e, ind + 1)
        else:
            out += ' ' + e
    return out + ')'

def unq(s):
    return s[1:-1] if s.startswith('"') else s

def find(x, key):
    return [e for e in x if isinstance(e, list) and e and e[0] == key]

def first(x, key):
    r = find(x, key)
    return r[0] if r else None

_libcache = {}
def lib(name):
    if name not in _libcache:
        p = f"C:/Program Files/KiCad/10.0/share/kicad/symbols/{name}.kicad_sym"
        root = parse(open(p, encoding='utf-8').read())[0]
        _libcache[name] = {unq(s[1]): s for s in find(root, 'symbol')}
    return _libcache[name]

def flat_symbol(libname, symname):
    """Return symbol s-expr with 'extends' resolved (KiCad schematic embeds flattened)."""
    import copy
    syms = lib(libname)
    s = copy.deepcopy(syms[symname])
    ext = first(s, 'extends')
    if ext is None:
        return s
    parent = flat_symbol(libname, unq(ext[1]))
    pname = unq(parent[1])
    # child props override parent props
    cprops = {unq(p[1]): p for p in find(s, 'property')}
    out = ['symbol', '"' + symname + '"']
    for e in parent[2:]:
        if isinstance(e, list) and e[0] == 'property' and unq(e[1]) in cprops:
            out.append(cprops.pop(unq(e[1])))
        elif isinstance(e, list) and e[0] == 'symbol':
            sub = copy.deepcopy(e)
            sub[1] = '"' + unq(sub[1]).replace(pname, symname, 1) + '"'
            out.append(sub)
        else:
            out.append(e)
    for p in cprops.values():
        out.insert(2, p)
    return out

def pins(sym):
    """[(unit, style, number, name, type, x, y, angle)] from a flattened symbol."""
    res = []
    name = unq(sym[1])
    for sub in find(sym, 'symbol'):
        m = re.match(re.escape(name) + r'_(\d+)_(\d+)$', unq(sub[1]))
        u, st = int(m.group(1)), int(m.group(2))
        for p in find(sub, 'pin'):
            at = first(p, 'at')
            res.append((u, st, unq(first(p, 'number')[1]), unq(first(p, 'name')[1]), p[1],
                        float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0))
    return res

if __name__ == '__main__':
    import sys
    for spec in sys.argv[1:]:
        l, s = spec.split(':')
        sy = flat_symbol(l, s)
        print('==', spec, 'units', sorted({p[0] for p in pins(sy)}))
        for p in pins(sy):
            print('  ', p)
