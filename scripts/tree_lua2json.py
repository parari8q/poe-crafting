# minimalny parser tabel Lua (format TreeData PoB) -> JSON
import sys, json, re
src = open(sys.argv[1], encoding='utf-8').read()
TOK = re.compile(r'\s+|--[^\n]*|"((?:[^"\\]|\\.)*)"|\[|\]|\{|\}|=|,|;|-?\d+\.?\d*(?:[eE][-+]?\d+)?|[A-Za-z_][A-Za-z0-9_]*', re.S)
toks = []; pos = 0
for m in TOK.finditer(src):
    if m.start() != pos: raise SystemExit('lex error at %d: %r' % (pos, src[pos:pos+40]))
    pos = m.end(); t = m.group(0)
    if t.isspace() or t.startswith('--'): continue
    if t.startswith('"'): toks.append(('s', bytes(m.group(1), 'utf-8').decode('unicode_escape').encode('latin-1').decode('utf-8') if '\\' in m.group(1) else m.group(1)))
    elif re.match(r'-?\d', t): toks.append(('n', float(t) if ('.' in t or 'e' in t.lower()) else int(t)))
    else: toks.append(('p' if t in '[]{}=,;' else 'id', t))
i = 0
def val():
    global i
    k, v = toks[i]
    if k in ('s', 'n'): i += 1; return v
    if k == 'id':
        i += 1; return {'true': True, 'false': False, 'nil': None}.get(v, v)
    if v == '{':
        i += 1; arr = []; obj = {}; n = 1
        while toks[i][1] != '}':
            if toks[i][1] == '[':
                i += 1; key = val(); i += 1; i += 1; obj[key] = val()
            elif toks[i][0] == 'id' and toks[i + 1][1] == '=':
                key = toks[i][1]; i += 2; obj[key] = val()
            else:
                obj[n] = val(); n += 1
            if toks[i][1] in (',', ';'): i += 1
        i += 1
        if obj and all(isinstance(k, int) for k in obj) and sorted(obj) == list(range(1, len(obj) + 1)):
            return [obj[k] for k in range(1, len(obj) + 1)]
        return {str(k): v for k, v in obj.items()} if obj else []
    raise SystemExit('parse error %r' % (toks[i],))
assert toks[0] == ('id', 'return'); i = 1
json.dump(val(), open(sys.argv[2], 'w'))
