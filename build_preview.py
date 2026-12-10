#!/usr/bin/env python3
"""Builds a self-contained single-file HTML from christmas-game/ with deduplicated embedded media."""
import base64
import json
import mimetypes
import os
import re
import sys

def build(out_path: str, artifact_mode: bool = False) -> None:
    src = os.path.expanduser('~/my-game/christmas-game')
    html = open(os.path.join(src, 'index.html'), encoding='utf-8').read()
    js = open(os.path.join(src, 'content.js'), encoding='utf-8').read()

    # Strip single-line comments in content.js so file paths in comments are never expanded.
    js_clean = '\n'.join(
        line for line in js.splitlines() if not line.lstrip().startswith('//')
    )

    if artifact_mode:
        # Strip external Google Fonts link (blocked by artifact iframe CSP) and ensure non-zero min-height.
        html = re.sub(r'<link[^>]+fonts\.googleapis\.com[^>]*>\s*', '', html)
        html = html.replace('</style>', 'html,body{min-height:600px}\n</style>', 1)

    media_cache: dict[str, str] = {}

    def data_uri(rel_path: str) -> str | None:
        if rel_path in media_cache:
            return media_cache[rel_path]
        full = os.path.join(src, rel_path)
        if not os.path.isfile(full):
            return None
        mt = mimetypes.guess_type(full)[0] or 'application/octet-stream'
        b64 = base64.b64encode(open(full, 'rb').read()).decode('ascii')
        uri = f'data:{mt};base64,{b64}'
        media_cache[rel_path] = uri
        return uri

    # Preload known shared assets so MAZE_SANTA and FACE_SRC can share the single map entry.
    for p in ('assets/santa.png', 'assets/snowman.png', 'assets/face.png'):
        data_uri(p)

    # Inline HTML <img src="assets/..."> attributes directly (e.g., sleigh.png).
    def repl_html_src(m: re.Match) -> str:
        quote, rel = m.group(1), m.group(2)
        uri = data_uri(rel)
        # Remove sleigh from JS __M map if only used in HTML markup; we'll collect JS refs separately.
        return f'src={quote}{uri}{quote}' if uri else m.group(0)

    # Split HTML around <script src="content.js"></script><script> so HTML markup and JS are handled cleanly.
    marker = '<script src="content.js"></script>'
    assert marker in html, 'content.js script tag not found'
    head_part, script_part = html.split(marker, 1)

    # Inline HTML src="..." in head_part without polluting JS map with sleigh.png.
    def repl_head_src(m: re.Match) -> str:
        quote, rel = m.group(1), m.group(2)
        full = os.path.join(src, rel)
        if not os.path.isfile(full):
            return m.group(0)
        mt = mimetypes.guess_type(full)[0] or 'application/octet-stream'
        b64 = base64.b64encode(open(full, 'rb').read()).decode('ascii')
        return f'src={quote}data:{mt};base64,{b64}{quote}'

    head_part = re.sub(
        r'src=(["\'])((?:assets|media)/[\w\-/.]+\.(?:png|jpg|jpeg|gif|webp))\1',
        repl_head_src,
        head_part,
    )

    # Replace quoted asset/media string literals in JS (js_clean and script_part) with __M["path"] when file exists.
    pat_js_str = re.compile(
        r'(?<!__M\[)(["\'])((?:assets|media)/[\w\-/.]+\.(?:png|jpg|jpeg|gif|webp|mp3|m4a|mp4|wav|ogg|aac|webm))\1'
    )

    def repl_js_str(m: re.Match) -> str:
        rel = m.group(2)
        if data_uri(rel) is not None:
            return f'__M[{json.dumps(rel)}]'
        return m.group(0)

    js_clean = pat_js_str.sub(repl_js_str, js_clean)
    script_part = pat_js_str.sub(repl_js_str, script_part)

    # Deduplicate MAZE_SANTA and FACE_SRC in script_part through __M (AFTER pat_js_str so keys are not double-wrapped).
    if 'assets/santa.png' in media_cache:
        script_part = re.sub(
            r"const MAZE_SANTA='data:[^']+';",
            'const MAZE_SANTA=__M["assets/santa.png"];',
            script_part,
            count=1,
        )
    if 'assets/face.png' in media_cache:
        script_part = re.sub(
            r"const FACE_SRC='data:[^']+';",
            'const FACE_SRC=__M["assets/face.png"];',
            script_part,
            count=1,
        )

    media_script = f'<script>\nconst __M={json.dumps(media_cache, ensure_ascii=False)};\n{js_clean}\n</script>'
    out_html = head_part + media_script + script_part

    assert '__M[__M[' not in out_html, 'Double __M wrapping detected!'
    assert 'const MAZE_SANTA=__M["assets/santa.png"];' in out_html, 'MAZE_SANTA not wired'
    assert 'const FACE_SRC=__M["assets/face.png"];' in out_html, 'FACE_SRC not wired'

    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(out_html)
    print(f'built {out_path} ({os.path.getsize(out_path)} bytes, {len(media_cache)} deduplicated JS assets)')

if __name__ == '__main__':
    args = sys.argv[1:]
    artifact = False
    if '--artifact' in args:
        artifact = True
        args.remove('--artifact')
    build(args[0], artifact_mode=artifact)
