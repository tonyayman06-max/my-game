#!/usr/bin/env python3
# Builds a single self-contained HTML preview from christmas-game/ (inlines content.js and media as data URIs).
import base64, mimetypes, os, re, sys
src = os.path.expanduser('~/my-game/christmas-game')
out = sys.argv[1]
html = open(os.path.join(src, 'index.html'), encoding='utf-8').read()
js = open(os.path.join(src, 'content.js'), encoding='utf-8').read()
html = html.replace('<script src="content.js"></script>', '<script>\n' + js + '\n</script>')
def repl(m):
    p = m.group(0)
    f = os.path.join(src, p)
    if not os.path.isfile(f):
        return p
    mt = mimetypes.guess_type(f)[0] or 'application/octet-stream'
    return 'data:%s;base64,%s' % (mt, base64.b64encode(open(f, 'rb').read()).decode())
html = re.sub(r'(?:assets|media)/[\w\-/]+\.(?:png|jpg|jpeg|gif|webp|mp3|wav|ogg)', repl, html)
open(out, 'w', encoding='utf-8').write(html)
print('built', out, os.path.getsize(out))
