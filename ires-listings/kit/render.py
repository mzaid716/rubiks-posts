#!/usr/bin/env python3
"""IRES featured-property renderer (approved designs, Dec 9 2026).

Usage:
  python3 render.py spec.json OUT_DIR

spec.json (one listing):
{
  "kind": "just_listed" | "price_drop" | "open_house" | "featured",
  "hero": "/path/front.jpg",            # local file, the best front exterior
  "slides": ["/path/a.jpg", ...],       # up to 9 local files, in order
  "addr": "1121 Copper Grass Street", "city": "Henderson, NV 89011",
  "price": "$488,888", "old_price": null,         # old_price only if the listing shows it
  "tiles": [["4","BEDS"],["2.5","BATHS"],["2,593","SQ FT"],["2-Car","GARAGE"]],
  "line": "Oversized primary suite <i>&amp; a walk-in shower.</i>",
  "lead": "Room to spread out.", "det": "Granite kitchen with ...",
  "tags": ["Walk-in shower","Upstairs loft","Covered patio"],
  "short_sale": false, "days_on_site": 3,
  "open_house": {"k":"THIS SATURDAY","d":"DEC 12","t":"11 AM – 3 PM","when":"this Saturday"},   # k "TOMORROW" (reminder) = big white TOMORROW band on the ticket + big TOMORROW on the story
  "frame": {"pos":"center","side":"right","tt":350,"tr":26,"seal_top":470},
  "story": true,
  "layer": true                          # layered heading (roof in front of letters); the kit decides per photo
}
Outputs: cover.jpg (1080x1350), 02.jpg..10.jpg (1080x1350), story.jpg (1080x1920 if story), layout.json.
layout.json "layered_heading" says whether the roof was put in front of the heading letters and why not when it wasn't
(it is only used when at least 75% of the letters sit on clear sky and a roofline/tree actually crosses them).
If the layered cover looks wrong (patchy edges, a letter hard to read), set "layer": false and render again.
Look at every output before sending it to Zaid. If the house is covered, change frame.pos / frame.side / frame.tt and render again.
"""
import base64, json, os, sys, mimetypes
from playwright.sync_api import sync_playwright

KIT = os.path.dirname(os.path.abspath(__file__))
RED, DEEP = "#C8102E", "#A61F24"

def data_uri(path):
    mt = mimetypes.guess_type(path)[0] or "image/jpeg"
    return f"data:{mt};base64," + base64.b64encode(open(path, "rb").read()).decode()

def fonts_css():
    f = lambda n: data_uri(os.path.join(KIT, "fonts", n)).replace("application/octet-stream", "font/woff2")
    faces = [("Playfair Display", "normal", 400, "playfair-display-latin-400-normal.woff2"),
             ("Playfair Display", "normal", 700, "playfair-display-latin-700-normal.woff2"),
             ("Playfair Display", "normal", 900, "playfair-display-latin-900-normal.woff2"),
             ("Playfair Display", "italic", 400, "playfair-display-latin-400-italic.woff2"),
             ("Playfair Display", "italic", 700, "playfair-display-latin-700-italic.woff2"),
             ("Alex Brush", "normal", 400, "alex-brush-latin-400-normal.woff2")] + \
            [("Poppins", "normal", w, f"poppins-latin-{w}-normal.woff2") for w in (400, 500, 600, 700)]
    return "".join(f"@font-face{{font-family:'{a}';font-style:{s};font-weight:{w};src:url({f(n)}) format('woff2')}}" for a, s, w, n in faces)

BASE = """*{margin:0;padding:0;box-sizing:border-box}body{width:%dpx;height:%dpx;overflow:hidden;font-family:Poppins,sans-serif}
.pf{font-family:'Playfair Display',serif;font-variant-numeric:lining-nums}.scr{font-family:'Alex Brush',cursive}"""

# ---------- feed cover (1080x1350) ----------
COVER_CSS = """
.cv{position:absolute;inset:0;background:#fff}
.ph{position:absolute;left:0;top:0;width:1080px;height:830px;background-repeat:no-repeat;background-size:cover}
.shade{position:absolute;left:0;top:0;width:1080px;height:830px;background:linear-gradient(180deg,rgba(0,0,0,.18) 0%,rgba(0,0,0,0) 28%,rgba(0,0,0,0) 62%,rgba(0,0,0,.5) 100%)}
.band{position:absolute;left:0;top:830px;width:1080px;height:369px;background:#A61F24}
.foot{position:absolute;left:0;top:1199px;width:1080px;height:151px;background:#fff}
.foot img{position:absolute;left:59px;top:31px;height:89px}
.foot .ct{position:absolute;right:61px;top:28px;text-align:right}
.foot .a{font-weight:600;font-size:19px;letter-spacing:.06em;color:#111;line-height:30px}
.foot .b{font-size:16px;color:#666;line-height:30px;letter-spacing:.02em}
.mast{position:absolute;left:0;width:1080px;top:40px;text-align:center;color:#fff;font-size:236px;line-height:1;font-weight:700;letter-spacing:4px;text-shadow:0 6px 30px rgba(0,0,0,.25);z-index:3;white-space:nowrap}
.just{position:absolute;left:85px;top:7px;color:#fff;font-size:104px;line-height:1.1;text-shadow:0 3px 16px rgba(0,0,0,.3);z-index:4}
.line{position:absolute;left:60px;top:700px;color:#fff;font-size:46px;font-weight:700;white-space:nowrap;text-shadow:0 2px 14px rgba(0,0,0,.45);z-index:3}
.line i{font-weight:400}
.ftile{position:absolute;left:44px;top:790px;width:992px;display:grid;grid-template-columns:repeat(4,1fr);gap:17px;z-index:3}
.ftile>div{background:#fff;border-radius:20px;height:118px;display:flex;flex-direction:column;align-items:center;justify-content:center;box-shadow:0 14px 30px rgba(0,0,0,.22)}
.ftile b{font-size:52px;line-height:1;font-weight:700;color:#1d1d1d}
.ftile em{font-style:normal;font-size:13px;letter-spacing:.2em;color:#B3262A;font-weight:600;margin-top:12px}
.fstrip{position:absolute;left:44px;top:952px;width:992px;height:206px;background:#fff;border-radius:18px;padding:30px 36px;box-shadow:0 14px 30px rgba(0,0,0,.22);z-index:3}
.fstrip .top{display:flex;justify-content:space-between;align-items:baseline;border-bottom:2px solid #eee;padding-bottom:16px}
.fstrip h4{font-size:34px;font-weight:700;color:#1d1d1d}
.fstrip .ci{font-size:19px;color:#666}
.fstrip .dx{margin-top:14px;font-size:25px;line-height:37px;color:#333}
.fstrip .dx i{font-family:'Playfair Display',serif;font-weight:700;font-size:28px;color:#1d1d1d;margin-right:8px}
.seal{position:absolute;width:300px;height:300px;border-radius:50%;background:#C8102E;border:8px solid #fff;color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;box-shadow:0 18px 40px rgba(0,0,0,.35);z-index:6}
.seal small{font-size:17px;letter-spacing:.28em;font-weight:600}
.seal b{font-family:'Playfair Display',serif;font-variant-numeric:lining-nums;font-size:58px;line-height:1.05;font-weight:700;margin-top:6px}
.seal s{font-size:24px;opacity:.85;margin-top:6px;font-family:'Playfair Display',serif}
.seal .tag{position:absolute;top:-22px;background:#fff;color:#C8102E;font-size:16px;font-weight:700;letter-spacing:.18em;padding:8px 16px;border-radius:30px;box-shadow:0 6px 14px rgba(0,0,0,.25)}
.oht{position:absolute;width:300px;background:#C8102E;color:#fff;border-radius:22px;text-align:center;padding:26px 18px 0;box-shadow:0 18px 40px rgba(0,0,0,.35);overflow:hidden;z-index:6}
.oht .k{font-size:17px;letter-spacing:.32em;font-weight:600}
.oht .kb{background:#fff;color:#C8102E;margin:-26px -18px 14px;padding:16px 0 12px;font-size:40px;line-height:1;letter-spacing:.05em;font-weight:700}
.oht .d{font-family:'Playfair Display',serif;font-variant-numeric:lining-nums;font-size:76px;line-height:1;font-weight:700;margin:8px 0 4px}
.oht hr{border:0;border-top:2px dashed rgba(255,255,255,.55);margin:16px 6px 14px}
.oht .t{font-size:24px;font-weight:600;letter-spacing:.04em}
.oht .pr{background:#fff;color:#1d1d1d;margin:18px -18px 0;padding:12px 0 16px;font-size:13px;letter-spacing:.24em;font-weight:600}
.oht .pr div{font-family:'Playfair Display',serif;font-size:51px;letter-spacing:0;color:#C8102E;font-variant-numeric:lining-nums;line-height:1.05;font-weight:700}
.ss{position:absolute;left:44px;top:610px;background:#C8102E;color:#fff;font-weight:700;font-size:20px;letter-spacing:.2em;padding:10px 22px;border-radius:8px;z-index:6;box-shadow:0 8px 18px rgba(0,0,0,.3)}
"""

HEAD = {"just_listed": ("just", "LISTED"), "price_drop": ("new", "PRICE"),
        "open_house": ("open", "HOUSE"), "featured": ("now", "FEATURED")}

def cover_html(s):
    fr = s.get("frame", {})
    side = fr.get("side", "right")
    tr = fr.get("tr", 40)
    rot = "rotate(3deg)" if side == "right" else "rotate(-3deg)"
    pos = f"{side}:{tr}px;left:auto;" if side == "right" else f"left:{tr}px;"
    script, mast = HEAD[s["kind"]]
    mast_size = 236 if len(mast) <= 6 else 168
    badge = ""
    if s["kind"] == "open_house":
        oh = s["open_house"]
        badge = (f'<div class="oht" style="top:{fr.get("tt",350)}px;{pos}transform:{rot}"><div class="{'kb' if oh['k'].upper()=='TOMORROW' else 'k'}">{oh["k"]}</div>'
                 f'<div class="d">{oh["d"]}</div><hr><div class="t">{oh["t"]}</div>'
                 f'<div class="pr">LISTED AT<div>{s["price"]}</div></div></div>')
    else:
        tag = '<div class="tag">PRICE CHANGE</div>' if s["kind"] == "price_drop" else ""
        old = f'<s>{s["old_price"]}</s>' if s.get("old_price") else ""
        lab = "NOW" if s["kind"] == "price_drop" else "LISTED AT"
        badge = (f'<div class="seal" style="top:{fr.get("seal_top",370)}px;{pos}transform:{rot}">{tag}'
                 f'<small>{lab}</small><b>{s["price"]}</b>{old}</div>')
    ss = '<div class="ss">SHORT SALE</div>' if s.get("short_sale") else ""
    tiles = "".join(f'<div><b class="pf">{a}</b><em>{b}</em></div>' for a, b in s["tiles"])
    return f"""<div class="cv">
<div class="ph" style="background-image:url('{data_uri(s['hero'])}');background-size:{fr.get('size','cover')};background-position:{fr.get('pos','center')}"></div>
<div class="shade"></div><div class="band"></div>
<div class="just scr">{script}</div><div class="mast pf" style="font-size:{mast_size}px;top:{40 + (236-mast_size)//2}px">{mast}</div>
<div class="line pf" style="top:{fr.get('line_top',700)}px">{s['line']}</div>{badge}{ss}
<div class="ftile">{tiles}</div>
<div class="fstrip"><div class="top"><h4 class="pf">{s['addr']}</h4><div class="ci">{s['city']}</div></div><div class="dx"><i>{s['lead']}</i>{s['det']}</div></div>
<div class="foot"><img src="{data_uri(os.path.join(KIT,'logo_red.png'))}"><div class="ct"><div class="a">CALL OR TEXT 702.858.4211</div><div class="a">IRESVEGAS.COM</div><div class="b">Brandy White Elk, Broker/Owner · Lic. B.9698</div></div></div>
</div>"""

# ---------- photo slide (1080x1350) ----------
def slide_html(p):
    u = data_uri(p)
    return f"""<div style="position:absolute;inset:0;overflow:hidden;background:#222">
<div style="position:absolute;inset:-60px;background:url('{u}') center/cover;filter:blur(30px) brightness(.7)"></div>
<img src="{u}" style="position:absolute;left:0;top:50%;width:1080px;transform:translateY(-50%);box-shadow:0 20px 60px rgba(0,0,0,.45)"></div>"""

# ---------- stories (1080x1920) ----------
def stats(a, col, lab, bd):
    return "".join(f'<div style="flex:1;text-align:center;{"border-right:2px solid "+bd if i < len(a)-1 else ""}">'
                   f'<b class="pf" style="display:block;font-size:60px;line-height:1;color:{col}">{x[0]}</b>'
                   f'<span style="display:block;margin-top:8px;font-size:20px;letter-spacing:.12em;color:{lab};font-weight:700">{x[1]}</span></div>'
                   for i, x in enumerate(a))

def tags_html(tags, style):
    return "".join(f'<span style="{style}">{t}</span>' for t in tags)

def foot_story(logo, col, top):
    return (f'<img src="{data_uri(os.path.join(KIT, logo))}" style="position:absolute;left:201px;top:{top}px;height:62px">'
            f'<div style="position:absolute;left:419px;top:{top}px;line-height:62px;font-size:26px;font-weight:600;letter-spacing:.08em;color:{col}">CALL OR TEXT 702.858.4211</div>')

def when_block(oh):
    # Reminder ("tomorrow"): big bold TOMORROW so it is the first thing people read (Zaid, Dec 11 2026).
    if oh.get('when','').lower()=='tomorrow':
        return ('<div style="position:absolute;left:0;width:1080px;top:214px;text-align:center;font-size:24px;letter-spacing:.5em;font-weight:600">OPEN HOUSE</div>'
                '<div style="position:absolute;left:0;width:1080px;top:250px;text-align:center;font-size:86px;line-height:1;letter-spacing:.12em;font-weight:700;text-shadow:0 6px 20px rgba(0,0,0,.3)">TOMORROW</div>')
    return ('<div style="position:absolute;left:0;width:1080px;top:238px;text-align:center;font-size:24px;letter-spacing:.5em;font-weight:600">OPEN HOUSE</div>'
            f'<div class="scr" style="position:absolute;left:0;width:1080px;top:262px;text-align:center;font-size:88px">{oh["when"]}</div>')

def story_html(s, ratio):
    u = data_uri(s["hero"])
    W = 920
    H = round(W * ratio)
    if s["kind"] == "open_house":
        oh = s["open_house"]
        top = 680
        card_top = top + H - 48
        return f"""<div style="position:absolute;inset:0;background:radial-gradient(ellipse at 50% 22%,#C0282E 0%,#A61F24 55%,#8E1B1F 100%);color:#fff">
{when_block(oh)}
<div class="pf" style="position:absolute;left:0;width:1080px;top:345px;text-align:center;font-size:222px;line-height:1;font-weight:900;letter-spacing:-2px;white-space:nowrap;background:url('{u}') 50% 0%/1500px auto;-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-stroke:3px #fff;filter:drop-shadow(0 0 18px rgba(255,255,255,.45)) drop-shadow(0 10px 24px rgba(0,0,0,.35))">{oh['d']}</div>
<div style="position:absolute;left:0;width:1080px;top:585px;text-align:center"><span style="display:inline-block;background:#fff;color:#C8102E;font-size:44px;font-weight:700;padding:12px 40px;border-radius:60px;box-shadow:0 12px 30px rgba(0,0,0,.3)">{oh['t']}</span></div>
<div id="photo" style="position:absolute;left:80px;top:{top}px;width:{W}px;height:{H}px;border-radius:28px;background:url('{u}') center/100% 100%;border:8px solid #fff;box-shadow:0 26px 60px rgba(0,0,0,.45);transform:rotate(-2deg)"></div>
<div id="card" style="position:absolute;left:50px;top:{card_top}px;width:980px;background:#fff;color:#1d1d1d;border-radius:26px;padding:26px 38px 24px;box-shadow:0 20px 44px rgba(0,0,0,.35);z-index:5">
 <div style="display:flex;justify-content:space-between;align-items:flex-end"><div><div class="pf" style="font-size:46px;font-weight:700;line-height:1.1">{s['addr_short']}</div><div style="font-size:27px;color:#555;margin-top:6px">{s['city']}</div></div>
 <div style="text-align:right"><div style="font-size:17px;letter-spacing:.24em;font-weight:600">LISTED AT</div><div class="pf" style="font-size:72px;font-weight:700;color:#C8102E;line-height:1">{s['price']}</div></div></div>
 <div style="display:flex;margin-top:22px;border-top:2px solid #eee;padding-top:22px">{stats(s['tiles'],'#1d1d1d','#B3262A','#eee')}</div>
 <div style="display:flex;gap:14px;justify-content:center;margin-top:22px">{tags_html(s['tags'],'background:#C8102E;color:#fff;font-size:24px;font-weight:700;padding:11px 26px;border-radius:40px')}</div></div>
{foot_story('logo_white.png','#fff',1638)}</div>"""
    if s["kind"] == "just_listed":
        W = 960
        H = round(W * ratio)
        top = 540
        days = s.get("days_on_site")
        dtxt = "TODAY" if days in (0, None) else ("1 DAY AGO" if days == 1 else f"{days} DAYS AGO")
        return f"""<div style="position:absolute;inset:0;background:linear-gradient(180deg,#FFFFFF 0%,#F7F1EF 100%);color:#1d1d1d">
<div style="position:absolute;left:120px;width:900px;text-align:right;top:238px;font-size:24px;letter-spacing:.5em;font-weight:600;color:#A61F24">NEW ON THE MARKET</div>
<div class="scr" style="position:absolute;left:92px;top:212px;font-size:112px;color:#C8102E;z-index:2">just</div>
<div class="pf" style="position:absolute;left:0;width:1080px;top:320px;text-align:center;font-size:206px;line-height:1;font-weight:900;color:#C8102E;letter-spacing:2px">LISTED</div>
<div id="photo" style="position:absolute;left:60px;top:{top}px;width:{W}px;height:{H}px;border-radius:28px;background:url('{u}') center/100% 100%;box-shadow:0 26px 60px rgba(0,0,0,.28)"></div>
<div style="position:absolute;left:{60+W-170}px;top:{top-60}px;width:200px;height:200px;border-radius:50%;background:#C8102E;color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;transform:rotate(12deg);box-shadow:0 14px 30px rgba(0,0,0,.3);border:6px solid #fff;z-index:6"><span class="pf" style="font-size:66px;font-weight:900;line-height:1">NEW</span><span style="font-size:15px;letter-spacing:.25em;font-weight:600;margin-top:4px">{dtxt}</span></div>
<div id="card" style="position:absolute;left:50px;top:{top+H-44}px;width:980px;background:#A61F24;color:#fff;border-radius:26px;padding:28px 38px 26px;box-shadow:0 20px 44px rgba(0,0,0,.3);z-index:5">
 <div style="display:flex;justify-content:space-between;align-items:flex-end"><div><div class="pf" style="font-size:46px;font-weight:700;line-height:1.1">{s['addr_short']}</div><div style="font-size:27px;margin-top:6px">{s['city']}</div></div>
 <div style="text-align:right"><div style="font-size:17px;letter-spacing:.24em;font-weight:600">LISTED AT</div><div class="pf" style="font-size:74px;font-weight:700;line-height:1">{s['price']}</div></div></div>
 <div style="display:flex;margin-top:22px;border-top:2px solid rgba(255,255,255,.3);padding-top:22px">{stats(s['tiles'],'#fff','#fff','rgba(255,255,255,.3)')}</div>
 <div style="display:flex;gap:14px;justify-content:center;margin-top:22px">{tags_html(s['tags'],'background:#fff;color:#A61F24;font-size:24px;font-weight:700;padding:11px 26px;border-radius:40px')}</div></div>
{foot_story('logo_red.png','#1d1d1d',1572)}</div>"""
    if s["kind"] == "price_drop":
        top = 655
        old = (f'<div class="pf" style="position:absolute;left:0;width:1080px;top:420px;text-align:center;font-size:44px;color:#888;text-decoration:line-through">{s["old_price"]}</div>'
               if s.get("old_price") else f'<div class="scr" style="position:absolute;left:0;width:1080px;top:425px;text-align:center;font-size:92px;color:#C8102E">now listed at</div>')
        return f"""<div style="position:absolute;inset:0;background:#fff;color:#1d1d1d">
<div style="position:absolute;left:-80px;top:200px;width:1240px;height:250px;background:#C8102E;transform:rotate(-5deg);box-shadow:0 18px 40px rgba(200,16,46,.35)"></div>
<div class="pf" style="position:absolute;left:0;width:1080px;top:236px;text-align:center;font-size:148px;line-height:1;font-weight:900;color:#fff;transform:rotate(-5deg);letter-spacing:2px;white-space:nowrap">PRICE DROP</div>
{old}
<div class="pf" style="position:absolute;left:0;width:1080px;top:515px;text-align:center;font-size:126px;line-height:1;font-weight:700">{s['price']}</div>
<div id="photo" style="position:absolute;left:80px;top:{top}px;width:{W}px;height:{H}px;border-radius:28px;background:url('{u}') center/100% 100%;border:8px solid #fff;box-shadow:0 26px 60px rgba(0,0,0,.3);transform:rotate(2deg)"></div>
<div id="card" style="position:absolute;left:50px;top:{top+H-40}px;width:980px;background:#fff;border-radius:26px;padding:26px 38px 24px;box-shadow:0 20px 44px rgba(0,0,0,.22);border-top:10px solid #C8102E;z-index:5">
 <div class="pf" style="font-size:46px;font-weight:700;line-height:1.1">{s['addr_short']}</div><div style="font-size:27px;color:#444;margin-top:6px">{s['city']}</div>
 <div style="display:flex;margin-top:20px;border-top:2px solid #eee;padding-top:22px">{stats(s['tiles'],'#1d1d1d','#B3262A','#eee')}</div>
 <div style="display:flex;gap:14px;justify-content:center;margin-top:22px">{tags_html(s['tags'],'background:#C8102E;color:#fff;font-size:24px;font-weight:700;padding:11px 26px;border-radius:40px')}</div></div>
{foot_story('logo_red.png','#1d1d1d',1628)}</div>"""
    return None

def page_doc(body, w, h):
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{fonts_css()}{BASE % (w, h)}{COVER_CSS}</style></head><body>{body}</body></html>"

def main(spec_path, out):
    s = json.load(open(spec_path))
    s.setdefault("addr_short", s["addr"].replace(" Street", " St").replace(" Drive", " Dr").replace(" Avenue", " Ave").replace(" Lane", " Ln").replace(" Court", " Ct"))
    os.makedirs(out, exist_ok=True)
    layout = {}
    with sync_playwright() as p:
        exe = "/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None
        b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        def shot(html, w, h, path):
            pg.set_viewport_size({"width": w, "height": h})
            pg.set_content(page_doc(html, w, h), wait_until="load")
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(300)
            pg.screenshot(path=path, type="jpeg", quality=93)
        cov = cover_html(s)
        if s.get("layer", True):
            shot(cov, 1080, 1350, os.path.join(out, "_with.png"))
            shot(cov.replace('<div class="mast pf" style="', '<div class="mast pf" style="visibility:hidden;'), 1080, 1350, os.path.join(out, "_without.png"))
        shot(cov, 1080, 1350, os.path.join(out, "cover.jpg"))
        layout["cover"] = pg.evaluate("""()=>{const q=s=>{const e=document.querySelector(s);return e?e.getBoundingClientRect().toJSON():null};
            const r=document.createRange();r.selectNodeContents(document.querySelector('.line'));const l=r.getBoundingClientRect();
            const dx=q('.fstrip .dx');const b=q('.seal')||q('.oht');const hit=b&&l.top<b.bottom&&l.bottom>b.top&&l.right>b.left&&l.left<b.right;return {badge_overlaps_line:!!hit,line_right:Math.round(l.right),seal:q('.seal')||q('.oht'),details_lines:Math.round(dx.height/37),mast_width:Math.round(q('.mast').width)}}""")
        for i, ph in enumerate(s.get("slides", [])[:9]):
            shot(slide_html(ph), 1080, 1350, os.path.join(out, f"{i+2:02d}.jpg"))
        if s.get("story") and s["kind"] != "featured":
            from PIL import Image
            im = Image.open(s["hero"])
            html = story_html(s, im.height / im.width)
            shot(html, 1080, 1920, os.path.join(out, "story.jpg"))
            layout["story"] = pg.evaluate("()=>({photo:document.getElementById('photo').getBoundingClientRect().toJSON(),card:document.getElementById('card').getBoundingClientRect().toJSON()})")
        b.close()
    if s.get("layer", True):
        from layer import layer
        layout["layered_heading"] = layer(os.path.join(out, "_with.png"), os.path.join(out, "_without.png"), os.path.join(out, "cover.jpg"))
        for f in (() if os.environ.get("KEEP") else ("_with.png", "_without.png", "_tmp.png")):
            try: os.remove(os.path.join(out, f))
            except OSError: pass
    json.dump(layout, open(os.path.join(out, "layout.json"), "w"), indent=1)
    print(json.dumps(layout))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
