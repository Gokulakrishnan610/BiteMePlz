"""Shared look for the REC Food guides (HTML -> PDF with Chromium)."""
import html

E = html.escape

CSS = r"""
@page { size: A4; margin: 16mm 15mm 18mm 15mm; }
@page cover { margin: 0; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: 'DejaVu Sans', sans-serif; color: #1f2937; font-size: 10.2pt; line-height: 1.55; margin: 0; }
h1, h2, h3 { color: #1e1b4b; line-height: 1.25; margin: 0; }
p { margin: 0 0 8px; }
.cover { page: cover; height: 297mm; width: 210mm; position: relative; overflow: hidden; background: #2e1065; color: #fff; }
.cover .photo { position: absolute; inset: 0; background-size: cover; background-position: center 35%; opacity: .35; }
.cover .shade { position: absolute; inset: 0; background: linear-gradient(160deg, rgba(109,40,217,.92) 0%, rgba(46,16,101,.95) 60%, rgba(30,27,75,.98) 100%); }
.cover .inner { position: relative; padding: 26mm 20mm; height: 100%; display: flex; flex-direction: column; }
.cover .logo { background: #fff; border-radius: 18px; padding: 14px 18px; width: 92mm; }
.cover .logo img { width: 100%; display: block; }
.cover .kicker { margin-top: 30mm; font-size: 11pt; letter-spacing: .25em; text-transform: uppercase; color: #ddd6fe; }
.cover .title { font-size: 46pt; font-weight: 800; color: #fff; margin-top: 4mm; letter-spacing: -.01em; }
.cover .sub { font-size: 15pt; color: #ede9fe; margin-top: 4mm; max-width: 150mm; }
.cover .chips { margin-top: 10mm; display: flex; flex-wrap: wrap; gap: 8px; }
.cover .chips span { border: 1px solid rgba(255,255,255,.35); border-radius: 999px; padding: 5px 12px; font-size: 9.5pt; color: #f5f3ff; }
.cover .foot { margin-top: auto; display: flex; justify-content: space-between; align-items: flex-end; font-size: 9.5pt; color: #c4b5fd; }
.cover .foot b { color: #fff; font-size: 11pt; }
.cover .banner { margin-top: 12mm; border-radius: 14px; overflow: hidden; box-shadow: 0 12px 40px rgba(0,0,0,.35); }
.cover .banner img { width: 100%; display: block; }
.page { break-before: page; }
.toc h2 { font-size: 20pt; margin-bottom: 6mm; }
.toc ol { list-style: none; padding: 0; margin: 0; counter-reset: t; }
.toc li { counter-increment: t; display: flex; align-items: baseline; gap: 10px; padding: 7px 0; border-bottom: 1px dashed #e5e7eb; font-size: 11pt; }
.toc li::before { content: counter(t, decimal-leading-zero); color: #7c3aed; font-weight: 800; width: 26px; }
.toc li span { color: #6b7280; font-size: 9.5pt; margin-left: auto; }
.sec-head { display: flex; align-items: center; gap: 12px; margin: 0 0 4mm; padding-bottom: 3mm; border-bottom: 3px solid #ede9fe; }
.sec-head .num { flex: none; width: 34px; height: 34px; border-radius: 10px; background: #6d28d9; color: #fff; font-weight: 800; font-size: 14pt; display: flex; align-items: center; justify-content: center; }
.sec-head h2 { font-size: 18pt; }
.lead { font-size: 11pt; color: #374151; margin-bottom: 5mm; }
h3 { font-size: 12.5pt; margin: 5mm 0 2mm; color: #4c1d95; }
.cols { display: flex; gap: 7mm; align-items: flex-start; }
.cols > .text { flex: 1; min-width: 0; }
.phones { display: flex; gap: 6mm; justify-content: center; align-items: flex-start; margin: 3mm 0 4mm; break-inside: avoid; }
figure { margin: 0; break-inside: avoid; }
.phone .frame { width: 54mm; border: 7px solid #111827; border-radius: 26px; overflow: hidden; background: #111827; box-shadow: 0 6px 18px rgba(30,27,75,.18); }
.phone.sm .frame { width: 46mm; border-width: 6px; border-radius: 22px; }
.phone.lg .frame { width: 62mm; }
.phone .frame img { display: block; width: 100%; border-radius: 18px; }
.phone.sm .frame img { border-radius: 15px; }
figcaption { font-size: 8.6pt; color: #6b7280; text-align: center; margin-top: 2mm; max-width: 62mm; margin-left: auto; margin-right: auto; }
.desk { margin: 3mm 0 5mm; break-inside: avoid; }
.desk .bar { background: #e5e7eb; border-radius: 10px 10px 0 0; padding: 6px 10px; display: flex; gap: 5px; align-items: center; }
.desk .bar i { width: 8px; height: 8px; border-radius: 50%; background: #f87171; display: inline-block; }
.desk .bar i:nth-child(2) { background: #fbbf24; } .desk .bar i:nth-child(3) { background: #34d399; }
.desk .bar span { margin-left: 10px; background: #fff; border-radius: 6px; padding: 1px 10px; font-size: 7.5pt; color: #6b7280; }
.desk img { display: block; width: 100%; border: 1px solid #e5e7eb; border-top: 0; border-radius: 0 0 10px 10px; }
.desk figcaption { max-width: none; }
.desk.half img { height: 100mm; object-fit: cover; object-position: top left; }
.steps { counter-reset: s; list-style: none; padding: 0; margin: 2mm 0 4mm; }
.steps li { counter-increment: s; position: relative; padding: 0 0 2.6mm 10mm; }
.steps li::before { content: counter(s); position: absolute; left: 0; top: 0; width: 6.5mm; height: 6.5mm; border-radius: 50%; background: #ede9fe; color: #6d28d9; font-weight: 800; font-size: 9pt; display: flex; align-items: center; justify-content: center; }
ul.dots { padding-left: 5mm; margin: 1mm 0 4mm; } ul.dots li { margin-bottom: 1.4mm; }
.box { border-radius: 10px; padding: 3.2mm 4mm; margin: 3mm 0 4mm; font-size: 9.6pt; break-inside: avoid; }
.box b.t { display: block; margin-bottom: 1mm; font-size: 10pt; }
.tip { background: #f5f3ff; border: 1px solid #ddd6fe; color: #3b0764; }
.ok { background: #ecfdf5; border: 1px solid #a7f3d0; color: #064e3b; }
.warn { background: #fffbeb; border: 1px solid #fde68a; color: #78350f; }
.info { background: #eff6ff; border: 1px solid #bfdbfe; color: #1e3a8a; }
.grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4mm; margin: 3mm 0 5mm; }
.grid.two { grid-template-columns: repeat(2, 1fr); }
.card { border: 1px solid #ede9fe; border-radius: 12px; padding: 4mm; background: #fff; break-inside: avoid; }
.card .ic { width: 9mm; height: 9mm; border-radius: 9px; background: #ede9fe; display: flex; align-items: center; justify-content: center; margin-bottom: 2mm; }
.card .ic svg { width: 5.5mm; height: 5.5mm; stroke: #6d28d9; fill: none; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.card h4 { margin: 0 0 1mm; font-size: 10.5pt; color: #1e1b4b; }
.card p { font-size: 9pt; color: #4b5563; margin: 0; }
table { width: 100%; border-collapse: collapse; margin: 2mm 0 5mm; font-size: 9pt; break-inside: avoid; }
th { background: #4c1d95; color: #fff; text-align: left; padding: 6px 8px; font-weight: 700; }
td { padding: 6px 8px; border-bottom: 1px solid #ede9fe; vertical-align: top; }
tr:nth-child(even) td { background: #faf8ff; }
td.y { color: #047857; font-weight: 700; text-align: center; } td.n { color: #9ca3af; text-align: center; } td.p { color: #b45309; text-align: center; font-weight: 700; }
.kv { display: grid; grid-template-columns: 38mm 1fr; gap: 1.5mm 4mm; margin: 2mm 0 4mm; font-size: 9.5pt; }
.kv b { color: #4c1d95; }
.flow { display: flex; align-items: stretch; gap: 2mm; margin: 3mm 0 5mm; break-inside: avoid; }
.flow div { flex: 1; background: #f5f3ff; border: 1px solid #ddd6fe; border-radius: 10px; padding: 3mm; font-size: 8.8pt; text-align: center; }
.flow div b { display: block; color: #4c1d95; font-size: 9.5pt; margin-bottom: 1mm; }
.flow .arrow { flex: none; background: none; border: 0; padding: 0; display: flex; align-items: center; color: #a78bfa; font-size: 14pt; }
.tree { margin: 4mm 0 6mm; break-inside: avoid; }
.tree .lvl { display: flex; justify-content: center; gap: 6mm; position: relative; }
.tree .node { border-radius: 12px; padding: 3mm 4mm; text-align: center; min-width: 44mm; font-size: 8.8pt; }
.tree .node b { display: block; font-size: 10.5pt; margin-bottom: .8mm; }
.tree .a { background: #4c1d95; color: #fff; } .tree .a b { color: #fff; }
.tree .s { background: #ede9fe; color: #3b0764; border: 1px solid #c4b5fd; }
.tree .c { background: #fff; border: 1px dashed #a78bfa; color: #4b5563; }
.tree .u { background: #ecfdf5; border: 1px solid #a7f3d0; color: #064e3b; }
.tree .line { height: 7mm; position: relative; } .tree .line::after { content: ''; position: absolute; left: 50%; top: 0; bottom: 0; border-left: 2px solid #c4b5fd; }
.small { font-size: 8.6pt; color: #6b7280; }
.badge { display: inline-block; background: #ede9fe; color: #5b21b6; border-radius: 999px; padding: 0 8px; font-size: 8.4pt; font-weight: 700; }
.end { text-align: center; color: #6b7280; margin-top: 10mm; font-size: 9pt; }
"""

ICONS = {
    'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
    'store': '<path d="M3 9l1.5-5h15L21 9"/><path d="M4 9v11h16V9"/><path d="M9 20v-6h6v6"/>',
    'cart': '<circle cx="9" cy="20" r="1.5"/><circle cx="18" cy="20" r="1.5"/><path d="M3 4h2l2.5 11h11l2-8H6.5"/>',
    'wallet': '<rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 10h18"/><circle cx="16.5" cy="14.5" r="1.2"/>',
    'tag': '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1.3"/>',
    'chef': '<path d="M7 14h10v6H7z"/><path d="M6 14a4 4 0 1 1 2-7.5A4 4 0 0 1 16 6.5 4 4 0 1 1 18 14"/>',
    'bell': '<path d="M6 16V11a6 6 0 1 1 12 0v5l2 2H4z"/><path d="M10 20a2 2 0 0 0 4 0"/>',
    'receipt': '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6"/>',
    'mail': '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
    'shield': '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
    'image': '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M21 17l-5-5-8 8"/>',
    'chart': '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    'phone': '<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M11 18h2"/>',
    'users': '<circle cx="9" cy="8" r="3.5"/><path d="M2 20c0-3.5 3-5.5 7-5.5s7 2 7 5.5"/><circle cx="17.5" cy="8.5" r="2.5"/><path d="M17 14.5c3 0 5 1.6 5 4.5"/>',
    'clock': '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    'settings': '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2"/>',
    'check': '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    'key': '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3"/>',
}


def icon(name):
    return f'<svg viewBox="0 0 24 24">{ICONS[name]}</svg>'


def card(ic, title, text):
    return f'<div class="card"><div class="ic">{icon(ic)}</div><h4>{E(title)}</h4><p>{text}</p></div>'


def phone(img, caption='', size=''):
    cap = f'<figcaption>{caption}</figcaption>' if caption else ''
    return f'<figure class="phone {size}"><div class="frame"><img src="img/{img}.png"></div>{cap}</figure>'


def phones(*items):
    return '<div class="phones">' + ''.join(items) + '</div>'


def desk(img, caption='', url='demoapp.tech', cls=''):
    cap = f'<figcaption>{caption}</figcaption>' if caption else ''
    return (f'<figure class="desk {cls}"><div class="bar"><i></i><i></i><i></i><span>{E(url)}</span></div>'
            f'<img src="img/{img}.png">{cap}</figure>')


def steps(*items):
    return '<ol class="steps">' + ''.join(f'<li>{i}</li>' for i in items) + '</ol>'


def dots(*items):
    return '<ul class="dots">' + ''.join(f'<li>{i}</li>' for i in items) + '</ul>'


def box(kind, title, text):
    t = f'<b class="t">{title}</b>' if title else ''
    return f'<div class="box {kind}">{t}{text}</div>'


def section(num, title, lead=''):
    l = f'<p class="lead">{lead}</p>' if lead else ''
    return f'<div class="page"><div class="sec-head"><div class="num">{num}</div><h2>{E(title)}</h2></div>{l}'


def doc(title, cover, body):
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{E(title)}</title><style>{CSS}</style></head><body>{cover}{body}</body></html>'


def cover(kicker, title, sub, chips, foot_left, foot_right):
    ch = ''.join(f'<span>{E(c)}</span>' for c in chips)
    return f'''<section class="cover"><div class="photo" style="background-image:url(img/campus.jpg)"></div><div class="shade"></div>
<div class="inner"><div class="logo"><img src="img/rec-logo.png"></div>
<div class="kicker">{E(kicker)}</div><div class="title">{title}</div><div class="sub">{sub}</div>
<div class="chips">{ch}</div>
<div class="banner"><img src="img/cover-banner.jpg"></div>
<div class="foot"><div>{foot_left}</div><div style="text-align:right">{foot_right}</div></div></div></section>'''
