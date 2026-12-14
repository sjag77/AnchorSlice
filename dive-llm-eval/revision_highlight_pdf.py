#!/usr/bin/env python3
"""Turn the latexdiff PDF into the 'Highlighted PDF' IEEE Access asks for.

Added text (typeset by latexdiff in colour 0x000099) gets a yellow highlight annotation;
deleted text stays red and struck through. Every table was revised, and latexdiff cannot
mark inside tabular environments, so the body of each table is highlighted as a whole.

    python3 revision_highlight_pdf.py ../manuscript/AnchorSlice_highlighted.pdf ../manuscript/AnchorSlice_highlighted_yellow.pdf
"""
import sys, pymupdf
src, dst = sys.argv[1], sys.argv[2]
d = pymupdf.open(src)
ADD = 0x000099

def hl(p, r):
    a = p.add_highlight_annot(r); a.set_colors(stroke=(1, 1, 0)); a.update()

for p in d:
    spans = [s for b in p.get_text('dict')['blocks'] for l in b.get('lines', []) for s in l['spans'] if s['text'].strip()]
    regions = []
    lines = [it for dr in p.get_drawings() for it in dr['items']
             if it[0] == 'l' and abs(it[1].y - it[2].y) < 0.5 and it[2].x - it[1].x > 100]
    for b in p.get_text('blocks'):
        if not b[4].startswith('TABLE '):
            continue
        cx = (b[0] + b[2]) / 2
        mine = [l for l in lines if l[1].x <= cx <= l[2].x and l[1].y > b[1]]
        if mine:
            regions.append(pymupdf.Rect(min(l[1].x for l in mine), b[3], max(l[2].x for l in mine), max(l[1].y for l in mine) + 1))
    for s in spans:
        r = pymupdf.Rect(s['bbox'])
        if s['color'] == ADD or any(g.contains(r.tl + (1, 1)) for g in regions):
            hl(p, r)
d.save(dst, garbage=3, deflate=True)
print('wrote', dst)
