"""build.py - makes the Migworx website from the files in this folder, and checks it.

    python3 build.py

It reads the words, projects and contact details in content/, the photos in photos/ and the look in design/, writes the
finished website into dist/, then checks every page. Cloudflare runs this same command each time a change is saved on GitHub
and publishes dist/. If a check fails, it says what is wrong in plain words, nothing is published and the live site stays as it was.

It needs Python 3.9 or later and nothing else. Run it twice and the files come out the same. Never edit dist/ by hand.
"""
import base64
import hashlib
import json
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTENT, PHOTOS, DESIGN, DIST = HERE / "content", HERE / "photos", HERE / "design", HERE / "dist"
problems = []  # things that stop the site being published
notes = []     # things worth knowing that do not


def problem(text):
    if text not in problems:
        problems.append(text)


def finish():
    """Say how it went. A problem ends with exit code 1, which is what stops Cloudflare publishing."""
    for n in notes:
        print("Note: " + n)
    if problems:
        print(f"\nNOT READY - {len(problems)} to fix:")
        for i, p in enumerate(problems, 1):
            print(f"  {i}. {p}")
        print("\nNothing is published while this shows. The live website stays as it was.")
        sys.exit(1)


# ------------------------------------------------------------------------------------------------ reading content/
class Part(dict):
    """A part of a content file. Asking for something that is not there says so in plain words."""
    file = ""

    def __missing__(self, key):
        problem(f"content/{self.file}: '{key}' is missing. It belongs beside {', '.join(repr(k) for k in self)}.")
        finish()

    def lines(self, key):
        if not isinstance(self[key], list):
            problem(f"content/{self.file}: '{key}' must be a list, in square brackets.")
            finish()
        return self[key]


def read(name):
    kind = type("Part", (Part,), {"file": name})
    try:
        return json.loads((CONTENT / name).read_text(encoding="utf-8"), object_hook=kind)
    except json.JSONDecodeError as e:
        problem(f"content/{name}, line {e.lineno}: {e.msg}. Usually a comma or a quote mark is missing, or there is one comma too many, on this line or the one above.")
        finish()


DETAILS, WORDS, PROJECTS = read("details.json"), read("words.json"), read("projects.json")
PHONE, EMAIL, AREA = DETAILS["phone"], DETAILS["email"], DETAILS["area"]
TEL = re.sub(r"[^\d+]", "", PHONE)
TEL = "+44" + TEL[1:] if TEL.startswith("0") else TEL  # the number a phone dials
INSTAGRAM = f"https://www.instagram.com/{DETAILS['instagram'].lstrip('@')}/"
SITE = DETAILS["website"].rstrip("/")
if not re.fullmatch(r"\+\d{10,14}", TEL):
    problem(f"content/details.json: the phone number '{PHONE}' does not look complete.")
if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", EMAIL):
    problem(f"content/details.json: the email address '{EMAIL}' does not look right.")


def check_words(part=None, where="content/words.json"):
    """No empty words anywhere."""
    part = WORDS if part is None else part
    for key, value in (part.items() if isinstance(part, dict) else enumerate(part, 1)):
        if isinstance(value, (dict, list)):
            check_words(value, f"{where}, {key}")
        elif not str(value).strip():
            problem(f"{where}: '{key}' is empty.")


def check_projects():
    """Every project has what its page needs, spelt the way this file expects."""
    shape = {"name": str, "address": str, "line": str, "cover_room": str, "rooms": list, "work": list}
    seen = set()
    for i, p in enumerate(PROJECTS, 1):
        who = f"content/projects.json: '{p.get('name', f'project number {i}')}'"
        for key in p:
            if key not in shape:
                problem(f"{who} has '{key}', which the site does not know. It knows: {', '.join(shape)}.")
        for key, kind in shape.items():
            if key in ("cover_room", "work") and key not in p:
                continue  # these two can be left out
            if not isinstance(p.get(key), kind) or (key not in ("work",) and not p[key]):
                problem(f"{who} needs '{key}'.")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(p.get("address", ""))):
            problem(f"{who}: the address '{p.get('address')}' must be small letters, numbers and hyphens, like brighton-road.")
        if p.get("address") in seen:
            problem(f"{who}: two projects have the address '{p.get('address')}'. Each needs its own.")
        seen.add(p.get("address"))
        rooms = [r for r in p.get("rooms") or [] if isinstance(r, dict)]
        for r in rooms:
            if not r.get("room") or not isinstance(r.get("photos"), list):
                problem(f"{who}: each room needs a name ('room') and a list of 'photos'.")
        names = [slug(str(r.get("room"))) for r in rooms]
        if len(set(names)) != len(names):
            problem(f"{who}: two rooms have the same name. Call them, for example, Bedroom 1 and Bedroom 2.")
        if p.get("cover_room") and p["cover_room"] not in [r.get("room") for r in rooms]:
            problem(f"{who}: 'cover_room' is '{p['cover_room']}', which is not one of its rooms.")
        for w in p.get("work") or []:
            if not (isinstance(w, dict) and w.get("photo") and w.get("label") and w.get("room")):
                problem(f"{who}: each 'work' photo needs 'photo', 'label' (Before or In progress) and 'room'.")
    if problems:
        finish()  # the pages cannot be made without these


def project(address):
    for p in PROJECTS:
        if p["address"] == address:
            return p
    problem(f"content/words.json points to the project '{address}', which is not in content/projects.json.")
    finish()


# ------------------------------------------------------------------------------------------------ photos
def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def webp(path):
    """(width, height, does it carry hidden information) read from a photo's first bytes; None if it is not a WebP photo."""
    b = path.read_bytes()[:64]
    if b[:4] != b"RIFF" or b[8:12] != b"WEBP":
        return None
    kind = b[12:16]
    if kind == b"VP8 ":
        return int.from_bytes(b[26:28], "little") & 0x3FFF, int.from_bytes(b[28:30], "little") & 0x3FFF, False
    if kind == b"VP8L":
        n = int.from_bytes(b[21:25], "little")
        return (n & 0x3FFF) + 1, ((n >> 14) & 0x3FFF) + 1, False
    return int.from_bytes(b[24:27], "little") + 1, int.from_bytes(b[27:30], "little") + 1, bool(b[20] & 0x0C)


SIZES = {}  # photo name -> {width: (width, height)}
for f in sorted(PHOTOS.iterdir()):
    if f.name.startswith("."):
        continue
    m = re.fullmatch(r"([a-z0-9]+(?:-[a-z0-9]+)*)-(\d{3,4})\.webp", f.name)
    info = webp(f) if m else None
    if not info:
        problem(f"photos/{f.name} is not a finished web photo. Put it through tools/photos.py, which makes the web sizes and removes the location, then delete this file.")
        continue
    if info[2]:
        problem(f"photos/{f.name} still carries hidden information, which can include where it was taken. Put it through tools/photos.py again.")
    if f.stat().st_size > 1_500_000:
        problem(f"photos/{f.name} is too big for a web page ({f.stat().st_size / 1e6:.1f} MB). Put it through tools/photos.py.")
    SIZES.setdefault(m[1], {})[int(m[2])] = info[:2]
used = set()


def sizes_of(name):
    """The widths a photo comes in, smallest first, and the biggest one's width and height."""
    if name not in SIZES:
        problem(f"There is no photo called '{name}' in photos/. Add it with tools/photos.py, or take it out of content/.")
        return [800], (800, 1000)
    used.add(name)
    widths = sorted(SIZES[name])
    return widths, SIZES[name][widths[-1]]


def landscape(name):
    w, h = sizes_of(name)[1]
    return w > h


def attr(s):
    return s.replace('"', "&quot;")


LAZY = ' loading="lazy" decoding="async"'


def picture(name, shows, sizes, extra=LAZY, measured=False):
    widths, (w, h) = sizes_of(name)
    srcset = ", ".join(f"{{rel}}assets/img/{name}-{x}.webp {x}w" for x in widths)
    box = f' width="{w}" height="{h}"' if measured else ""
    return f'<img src="{{rel}}assets/img/{name}-{widths[-1]}.webp" srcset="{srcset}" sizes="{sizes}"{box} alt="{attr(shows)}"{extra}>'


# ------------------------------------------------------------------------------------------------ the parts every page shares
DRAWINGS = {n: (DESIGN / "drawings" / f"{f}-inline.svg").read_text(encoding="utf-8").strip() for n, f in (
    ("house", "house-elevation"), ("plan", "plan"), ("section", "section"), ("detail", "detail"), ("tools", "tools"), ("titleblock", "titleblock"))}
ENVELOPE = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3.5 5.5h13v9h-13z"/><path d="M3.8 5.8 10 11l6.2-5.2"/></svg>'
HANDSET = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M6.6 3.5 8.4 7 6.9 8.4a9.6 9.6 0 0 0 4.7 4.7l1.4-1.5 3.5 1.8-.6 2.6a1.5 1.5 0 0 1-1.6 1.1A13 13 0 0 1 2.9 5.7a1.5 1.5 0 0 1 1.1-1.6z"/></svg>'
# what Google reads: the business's name, phone, email, area and Instagram
BUSINESS = json.dumps({"@context": "https://schema.org", "@type": "HomeAndConstructionBusiness", "name": DETAILS["name"], "slogan": DETAILS["slogan"],
                       "telephone": TEL, "email": EMAIL, "areaServed": re.split(r", | and ", AREA), "sameAs": [INSTAGRAM]}, ensure_ascii=False, separators=(",", ":"))
# the menu, at the top and the foot of every page (Contact is added where it belongs)
MENU = [("", "Home"), ("projects/", "Projects"), ("services/", "Services"), ("about/", "About")]
pages = []  # every page's file, in the order it was written


def page(path, rel, words, menu_item, hero, drawing, body, hero_class=""):
    """One page: the header, the black top with its drawing, the body, the footer.
    rel is the way back to the site's root; menu_item is the one marked as where you are."""
    home, start = menu_item == "Home", rel or "./"
    foot = WORDS["foot_of_every_page"]
    here = ' aria-current="page"'
    nav = [f'<a href="{rel + href or start}"{here if label == menu_item else ""}>{label}</a>' for href, label in MENU]
    links = [f'<a href="{rel + href or start}">{label}</a>' for href, label in MENU + [("contact/", "Contact")]]
    nav, menu = ("\n        ".join(nav), "\n      ".join(links)) if home else ("".join(nav), "".join(links))
    enquiry = "" if menu_item == "Contact" else f'''      <div class="footer-contact">
        <p class="eyebrow">Contact</p>
        <h2 class="contact-h">{foot["heading"]}</h2>
        <p>{foot["text"]}</p>
        <a class="button" href="{rel}contact/">{foot["button"]}</a>
      </div>
'''
    motto = "" if menu_item == "About" else f'\n        <p class="motto">{foot["motto"]}</p>'  # About says it in its photo band
    logo = f'''      <div class="hero-logo">
        <img src="{rel}assets/brand/migworx-logo-white.svg" width="789" height="682" alt="MIG WORX">
      </div>
''' if home else ""
    html = f'''<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{words["browser_title"]}</title>
<meta name="description" content="{attr(words["google_description"])}">
<link rel="icon" href="{rel}assets/brand/migworx-monogram-black.svg" type="image/svg+xml">
<link rel="preload" href="{rel}assets/fonts/Montserrat-Variable.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{rel}assets/fonts/Inter-Variable.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{rel}base.css">
<script>document.documentElement.className+=" js";setTimeout(function(){{if(!window.siteReady)document.documentElement.className+=" js-safe"}},3000)</script>
<script type="application/ld+json">{BUSINESS}</script>
</head>
<body{"" if home else ' class="inner"'}>
<a class="skip" href="#main">Skip to content</a>
<div class="board" aria-hidden="true"></div>

<div class="page">
<div class="sheet">
  <div class="dark">
    <header class="site-header">
      <a class="brand" href="{start}" aria-label="Migworx home"><img src="{rel}assets/brand/migworx-monogram-white.svg" width="40" height="40" alt=""></a>
      <button class="menu-btn" type="button" aria-expanded="false" aria-controls="menu"><span></span>Menu</button>
      <nav class="nav" aria-label="Main">
        {nav}
      </nav>
      <a class="pill" href="{rel}contact/"{here if menu_item == "Contact" else ""}>
        {ENVELOPE}
        Contact
      </a>
    </header>

    <div class="menu" id="menu">
      {menu}
    </div>

    <section class="{"hero" if home else "hero hero--inner" + hero_class}" id="top">
      <div class="hero-copy">
{hero if home else "        " + hero}
      </div>
{logo}      <div class="hero-drawing{"" if home else " hero-drawing--" + drawing}">
<!-- svg:{drawing} -->
{DRAWINGS[drawing]}
<!-- /svg:{drawing} -->
      </div>
    </section>
  </div>

  <main id="main">
{body}
  </main>

  <footer class="site-footer{" site-footer--slim" if menu_item == "Contact" else ""}" id="contact">
    <div class="footer-top">
      <div class="footer-brand">
        <img src="{rel}assets/brand/migworx-monogram-white.svg" width="56" height="56" alt="">{motto}
      </div>
{enquiry}      <ul class="footer-details">
        <li><a class="phone link-line" href="tel:{TEL}">{PHONE}</a></li>
        <li><a class="link-line" href="mailto:{EMAIL}">{EMAIL}</a></li>
        <li><a class="link-line" href="{INSTAGRAM}" rel="noopener">{DETAILS["instagram"]}</a></li>
        <li class="area">{AREA}</li>
      </ul>
    </div>
    <div class="footer-base">
      <nav aria-label="Footer">{"".join(links)}</nav>
      <p>{foot["small_print"]}</p>
    </div>
  </footer>
</div>
</div>

<div class="callbar">
  <a href="tel:{TEL}">{HANDSET}Call</a>
  <a href="{rel}contact/">{ENVELOPE}Enquire</a>
</div>
<script src="{rel}assets/js/site.js" defer onerror="document.documentElement.className+=' js-safe'"></script>
</body>
</html>
'''
    out = DIST / path
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(tidy(html.replace("{rel}", rel)), encoding="utf-8")
    pages.append(out)


def tidy(html):
    """In the visible words only: a dash or a middle dot never starts a line, and 'built-in' never splits."""
    head, sep, body = html.partition("<body")
    parts = re.split(r"(<[^>]+>)", body)
    for i, part in enumerate(parts):
        if not part.startswith("<"):
            parts[i] = part.replace(" — ", " — ").replace(" · ", " · ").replace("built-in", '<span class="nowrap">built-in</span>')
    return head + sep + "".join(parts)


def hero(label, headline, intro):
    top = f'        <p class="eyebrow">{label}</p>\n' if label else ""
    return f'''{top}        <h1>{headline}</h1>
        <span class="rule" aria-hidden="true"></span>
        <p class="lede">{intro}</p>'''


def rooms_line(p):
    return " · ".join(r["room"] for r in p["rooms"])


def cover_shows(p):
    return f'{p["name"]}: {(p.get("cover_room") or p["rooms"][0]["room"]).lower()}'


# ------------------------------------------------------------------------------------------------ Home
ICONS = {
    "construction": '<path d="M3 14.5 15 4.5l12 10"/><path d="M6.5 12v12.5h17V12"/><path d="M12 24.5V17.5h6v7"/><path d="M2 24.5h26"/>',
    "refurbishment": '<path d="M4.5 4.5h21v21h-21z"/><path d="M15 4.5v21M4.5 15h21"/><path d="M8 8l3.5 3.5"/>',
    "electrical": '<path d="M15 3.5a7 7 0 0 0-3.9 12.8c.6.4.9 1 .9 1.7v1.5h6V18c0-.7.3-1.3.9-1.7A7 7 0 0 0 15 3.5z"/><path d="M12 22.5h6"/><path d="M13 25.5h4"/><path d="M15 9.5l-1.5 3h3l-1.5 3"/>',
    "garden-rooms": '<path d="M2 9.5h20"/><path d="M4.5 9.5v15.5h15.5V9.5"/><path d="M9.5 25V14.5h5.5V25"/><path d="M1 25h28"/><path d="M25.5 25v-6.5"/><circle cx="25.5" cy="15.5" r="3"/>',
    "kitchens-bathrooms": '<path d="M4 15.5h22v1.5a6.5 6.5 0 0 1-6.5 6.5h-9A6.5 6.5 0 0 1 4 17z"/><path d="M16 15.5V8.5a2.5 2.5 0 0 1 2.5-2.5H21v2"/><path d="M10.5 26.5h9"/><path d="M15 23.5v3"/>',
    "design": '<path d="M5 25 19.5 10.5l3 3L8 28H5z"/><path d="M17.5 12.5l3 3"/><path d="M3.5 4.5h12v4h-12z"/><path d="M6.5 4.5v2M9.5 4.5v2M12.5 4.5v2"/><path d="M22 4.5a3.5 3.5 0 1 1 0 7 3.5 3.5 0 0 1 0-7z"/>',
}


def boxes(link):
    """The six service boxes, on Home and at the top of Services."""
    return "".join(f'''        <li class="box reveal">
          <a href="{link}#{s["address"]}">
            <svg class="icon" viewBox="0 0 30 30" aria-hidden="true">{ICONS.get(s["address"], ICONS["construction"])}</svg>
            <h3>{s["name"].replace("&", "&amp;")}</h3>
            <span class="rule" aria-hidden="true"></span>
            <p>{s["line"]}</p>
          </a>
        </li>
''' for s in WORDS["services"]["services"])


def home_page():
    w = WORDS["home"]
    if len(w["slideshow"]) != 5:
        problem("content/words.json: the slideshow on Home is timed for five photos. Swap one for another and keep five.")
    if len(w["projects"]) != 3:
        problem("content/words.json: Home shows three projects. Swap one for another and keep three.")
    frames = "\n".join(f'''          <figure class="frame">
            {picture(s["photo"], f'{s["name"]}: {s["shows"]}', "(min-width: 1000px) 605px, 100vw", "" if i == 0 else LAZY, measured=True)}
            <figcaption>{s["name"]}</figcaption>
          </figure>''' for i, s in enumerate(w["slideshow"]))
    cards = []
    for i, c in enumerate(w["projects"]):
        p = project(c["project"])
        cards.append(f'''        <article class="project{" project--low" if i == 2 else ""} reveal">
          {picture(p["address"] + "-cover", f'{p["name"]}: {c["shows"]}', "(min-width: 1000px) 360px, 100vw", ' loading="lazy"', measured=True)}
          <h3><a class="project-link" href="projects/{p["address"]}/">{p["name"]}</a></h3>
          <p>{p["line"]}</p>
        </article>''')
    cards = "\n".join(cards)
    about = "\n".join(f"        <p>{t}</p>" for t in w.lines("about"))
    body = f'''    <section class="services" id="services" aria-labelledby="services-h">
      <div class="service-stack reveal">
        <div class="service-card">
          <div class="service-intro">
            <p class="eyebrow">{w["card_label"]}</p>
            <h2 id="services-h">{w["card_headline"]}</h2>
            <p class="intro-body">{w["card_text"]}</p>
            <span class="rule" aria-hidden="true"></span>
          </div>
          <div class="slideshow" role="group" aria-label="Recent projects">
{frames}
          </div>
        </div>
      </div>
      <ul class="boxes">
{boxes("services/")}      </ul>
    </section>


    <section class="projects" id="projects" aria-labelledby="projects-h">
      <div class="section-head">
        <h2 id="projects-h">{w["projects_heading"]}</h2>
        <a class="more" href="projects/">All projects <span aria-hidden="true">→</span></a>
      </div>
      <div class="row">
{cards}
      </div>
    </section>

    <section class="about" id="about" aria-labelledby="about-h">
      <div class="about-head reveal">
        <h2 id="about-h">{w["about_heading"]}</h2>
        <span class="rule" aria-hidden="true"></span>
      </div>
      <div class="about-copy reveal">
{about}
      </div>
    </section>'''
    page("index.html", "", w, "Home", hero("", w["headline"], w["intro"]), "house", body)


# ------------------------------------------------------------------------------------------------ Projects, and a page for each
def projects_page():
    w = WORDS["projects"]
    big = project(w["big_project"]["project"])
    cards = "\n".join(f'''        <li class="project-card{" project-card--low" if i % 3 == 1 else ""} reveal">
          <a href="{{rel}}projects/{p["address"]}/">
            {picture(p["address"] + "-cover", cover_shows(p), "(min-width: 1000px) 360px, (min-width: 681px) 50vw, 100vw")}
            <h3>{p["name"]}</h3>
            <p class="rooms">{rooms_line(p)}</p>
          </a>
        </li>''' for i, p in enumerate(q for q in PROJECTS if q is not big))
    body = f'''    <section class="lead" aria-labelledby="featured-h">
      <div class="lead-stack reveal">
        <div class="lead-card">
          <div class="lead-intro">
            <p class="eyebrow">{big["name"]}</p>
            <h2 id="featured-h">{big["line"]}</h2>
            <p class="rooms">{rooms_line(big)}</p>
            <span class="rule" aria-hidden="true"></span>
            <a class="more" href="{{rel}}projects/{big["address"]}/">See the project <span aria-hidden="true">→</span></a>
          </div>
          <figure class="lead-photo">
            {picture(big["address"] + "-hero", f'{big["name"]}: {w["big_project"]["shows"]}', "(min-width: 1000px) 640px, 100vw", "")}
          </figure>
        </div>
      </div>
    </section>

    <section class="projects-index" aria-label="All projects">
      <ul class="project-grid">
{cards}
      </ul>
    </section>'''
    page("projects/index.html", "../", w, "Projects", hero("Projects", w["headline"], w["intro"]), "plan", body)


def project_page(p, prev, nxt):
    sections, shown, singles = [], [], 0
    for r in p["rooms"]:
        if not r["photos"]:
            continue  # its photo is the cover, which already stands at the top of the page
        i, n = len(sections) + 1, len(r["photos"])
        wide = [landscape(x) for x in r["photos"]]
        if n == 1:
            kind, sizes = "single", "(min-width: 1000px) 713px, 100vw"
            singles += 1
        elif n == 2 or all(wide):
            kind, sizes = "two", "(min-width: 1000px) 530px, (min-width: 681px) 50vw, 100vw"
        else:
            kind, sizes = "three", "(min-width: 1000px) 347px, (min-width: 681px) 50vw, 100vw"
        shots = "".join(f'''          <figure class="shot shot--{"landscape" if is_wide else "portrait"}">
            {picture(x, f'{p["name"]}: {r["room"].lower()}', sizes)}
          </figure>
''' for x, is_wide in zip(r["photos"], wide))
        side = " room--single-left" if kind == "single" and singles % 2 == 0 else ""
        shown.append(r["room"])
        sections.append(f'''    <section class="room room--{kind}{side} reveal" id="{slug(r["room"])}" aria-labelledby="room-{i}">
      <div class="room-head">
        <span class="room-n" aria-hidden="true">{i:02d}</span>
        <h2 id="room-{i}">{r["room"]}</h2>
      </div>
      <div class="gallery gallery--{kind}">
{shots}      </div>
    </section>''')
    work = ""
    if p.get("work"):
        items = "".join(f'''        <li class="work-item">
          {picture(x["photo"], f'{p["name"]}: {x["room"].lower()}', "(min-width: 1000px) 260px, (min-width: 681px) 33vw, 50vw")}
          <p><span class="work-label">{x["label"]}</span> {x["room"]}</p>
        </li>
''' for x in p["work"])
        work = f'''    <section class="work reveal" aria-labelledby="work-h">
      <div class="room-head">
        <span class="room-n" aria-hidden="true">{len(sections) + 1:02d}</span>
        <h2 id="work-h">The work</h2>
      </div>
      <ul class="work-strip">
{items}      </ul>
    </section>'''
    links = "".join(f'<li><a href="#{slug(r)}"><span class="room-n" aria-hidden="true">{i:02d}</span>{r}</a></li>' for i, r in enumerate(shown, 1))
    index = f'''<p class="eyebrow">Rooms</p>
            <ol class="room-index">{links}</ol>''' if shown else f'<p class="eyebrow">{p["rooms"][0]["room"]}</p>'
    body = f'''    <section class="lead" aria-label="{attr(p["name"])}">
      <div class="lead-stack reveal">
        <div class="lead-card lead-card--project{" lead-card--short" if len(p["rooms"]) <= 2 else ""}">
          <div class="lead-intro">
            {index}
            <a class="more" href="{{rel}}projects/">Back to projects</a>
          </div>
          <figure class="lead-photo lead-photo--{"landscape" if landscape(p["address"] + "-hero") else "portrait"}">
            {picture(p["address"] + "-hero", cover_shows(p), "(min-width: 1000px) 640px, 100vw", "")}
          </figure>
        </div>
      </div>
    </section>

{chr(10).join(sections)}
{work}
    <nav class="pager" aria-label="Other projects">
      <a class="pager-prev" href="{{rel}}projects/{prev["address"]}/"><span class="eyebrow">Previous project</span><span class="pager-name">{prev["name"]}</span></a>
      <a class="pager-all" href="{{rel}}projects/">All projects</a>
      <a class="pager-next" href="{{rel}}projects/{nxt["address"]}/"><span class="eyebrow">Next project</span><span class="pager-name">{nxt["name"]}</span></a>
    </nav>'''
    own = {"browser_title": f'{p["name"]} — Migworx Projects', "google_description": f'{p["name"]}: {p["line"].rstrip(".").lower()}, by Migworx.'}
    page(f'projects/{p["address"]}/index.html', "../../", own, "Projects", hero("Project", p["name"], p["line"]), "detail", body, " hero--project")


# ------------------------------------------------------------------------------------------------ Services, About, Contact, Page not found
def services_page():
    w = WORDS["services"]
    sections = []
    for i, s in enumerate(w["services"], 1):
        name = s["name"].replace("&", "&amp;")
        items = "".join(f"<li>{x}</li>" for x in s.lines("list"))
        sections.append(f'''    <section class="svc{" svc--flip" if i % 2 == 0 else ""} reveal" id="{s["address"]}" aria-labelledby="svc-{s["address"]}">
      <figure class="svc-photo{" svc-photo--landscape" if landscape(s["photo"]) else ""}">
        {picture(s["photo"], s["shows"], "(min-width: 1000px) 520px, 100vw")}
      </figure>
      <div class="svc-text">
        <div class="room-head">
          <span class="room-n" aria-hidden="true">{i:02d}</span>
          <h2 id="svc-{s["address"]}">{name}</h2>
        </div>
        <p class="svc-line">{s["line"]}</p>
        <p>{s["text"]}</p>
        <ul class="svc-list">{items}</ul>
      </div>
    </section>''')
    steps = "".join(f'''        <li class="step reveal">
          <span class="step-n" aria-hidden="true">{i:02d}</span>
          <h3>{s["name"]}</h3>
          <span class="rule" aria-hidden="true"></span>
          <p>{s["text"]}</p>
        </li>
''' for i, s in enumerate(w["steps"], 1))
    body = f'''    <section class="lead lead--boxes" aria-label="The six services">
      <ul class="boxes boxes--lead reveal">
{boxes("")}      </ul>
    </section>

{chr(10).join(sections)}

    <section class="steps-band reveal" aria-labelledby="steps-h">
      <div class="section-head">
        <h2 id="steps-h">{w["steps_heading"]}</h2>
        <a class="more" href="{{rel}}projects/">See the projects <span aria-hidden="true">→</span></a>
      </div>
      <ol class="steps">
{steps}      </ol>
    </section>'''
    page("services/index.html", "../", w, "Services", hero("Services", w["headline"], w["intro"]), "section", body)


def about_page():
    w = WORDS["about"]
    values = "".join(f'''        <li class="value reveal">
          <span class="step-n" aria-hidden="true">{i:02d}</span>
          <h3>{v["name"]}</h3>
          <span class="rule" aria-hidden="true"></span>
          <p>{v["text"]}</p>
        </li>
''' for i, v in enumerate(w["values"], 1))
    paragraphs = "\n".join(f"        <p>{t}</p>" for t in w.lines("paragraphs"))
    body = f'''    <section class="lead lead--values" aria-label="What we stand for">
      <ul class="values reveal">
{values}      </ul>
    </section>

    <section class="about about--page" aria-labelledby="about-h">
      <div class="about-head reveal">
        <h2 id="about-h">{w["heading"]}</h2>
        <span class="rule" aria-hidden="true"></span>
      </div>
      <div class="about-copy reveal">
{paragraphs}
      </div>
    </section>

    <section class="band reveal" aria-label="{attr(w["shows"].split(":")[0])}">
      <figure class="band-photo">
        {picture(w["photo"], w["shows"], "(min-width: 1000px) 1100px, 100vw")}
      </figure>
      <p class="signoff">{WORDS["foot_of_every_page"]["motto"]}</p>
    </section>'''
    page("about/index.html", "../", w, "About", hero("About", w["headline"], w["intro"]), "tools", body)


def contact_page():
    w = WORDS["contact"]
    types = "".join(f"<option>{t}</option>" for t in w.lines("project_types"))
    body = f'''    <section class="lead lead--contact" aria-label="Enquiry">
      <div class="lead-stack reveal">
        <div class="lead-card lead-card--contact">
          <form class="enquiry" action="mailto:{EMAIL}" method="post" enctype="text/plain" data-enquiry>
            <p class="form-line">{w["form_text"]}</p>
            <div class="field"><label for="f-name">Name</label><input id="f-name" name="name" type="text" autocomplete="name" required></div>
            <div class="field-row">
              <div class="field"><label for="f-email">Email</label><input id="f-email" name="email" type="email" autocomplete="email" required></div>
              <div class="field"><label for="f-phone">Phone</label><input id="f-phone" name="phone" type="tel" autocomplete="tel"></div>
            </div>
            <div class="field"><label for="f-type">Type of project</label><select id="f-type" name="type">{types}</select></div>
            <div class="field"><label for="f-message">Tell us about your project</label><textarea id="f-message" name="message" rows="5" required></textarea></div>
            <div class="form-foot">
              <button class="button" type="submit">Send enquiry</button>
              <p class="form-note">Opens in your email app</p>
            </div>
          </form>
          <aside class="card-details">
            <p class="eyebrow">{DETAILS["slogan"]}</p>
            <dl>
              <div><dt>Telephone</dt><dd><a class="phone link-line" href="tel:{TEL}">{PHONE}</a></dd></div>
              <div><dt>Email</dt><dd><a class="link-line" href="mailto:{EMAIL}">{EMAIL}</a></dd></div>
              <div><dt>Instagram</dt><dd><a class="link-line" href="{INSTAGRAM}" rel="noopener">{DETAILS["instagram"]}</a></dd></div>
              <div><dt>Area</dt><dd class="area">{AREA}</dd></div>
            </dl>
            <img class="card-mark" src="{{rel}}assets/brand/migworx-monogram-black.svg" width="44" height="44" alt="">
          </aside>
        </div>
      </div>
    </section>'''
    page("contact/index.html", "../", w, "Contact", hero("Contact", w["headline"], w["intro"]), "titleblock", body)


def not_found_page():
    """Cloudflare shows this at any address that has no page, so its links start at the site's root."""
    w, b = WORDS["page_not_found"], WORDS["projects"]["big_project"]
    body = f'''    <section class="lead" aria-labelledby="nf-h">
      <div class="lead-stack reveal">
        <div class="lead-card">
          <div class="lead-intro">
            <p class="eyebrow">{DETAILS["name"]}</p>
            <h2 id="nf-h">{DETAILS["slogan"]}</h2>
            <span class="rule" aria-hidden="true"></span>
            <a class="more" href="{{rel}}">Back to the home page <span aria-hidden="true">→</span></a>
          </div>
          <figure class="lead-photo">
            {picture(b["project"] + "-hero", f'{project(b["project"])["name"]}: {b["shows"]}', "(min-width: 1000px) 640px, 100vw", "")}
          </figure>
        </div>
      </div>
    </section>'''
    page("404.html", "/", w, "", hero("", w["headline"], w["intro"]), "plan", body)


# ------------------------------------------------------------------------------------------------ the files around the pages
def copy_files():
    for src, dst in ((DESIGN / "brand", "brand"), (DESIGN / "fonts", "fonts"), (DESIGN / "drawings", "svg"), (PHOTOS, "img")):
        shutil.copytree(src, DIST / "assets" / dst, ignore=shutil.ignore_patterns(".*"))
    shutil.copy(DESIGN / "base.css", DIST / "base.css")
    (DIST / "assets" / "js").mkdir()
    (DIST / "assets" / "js" / "site.js").write_text((DESIGN / "site.js").read_text(encoding="utf-8").replace("{{email}}", EMAIL), encoding="utf-8")


def hosting_files():
    """What Cloudflare reads: the security header, the old addresses, and the list of pages for Google."""
    def fingerprint(s):
        return "sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()

    text = pages[0].read_text(encoding="utf-8")
    first = fingerprint(re.search(r"<script>(.*?)</script>", text, re.S)[1])
    fallback = fingerprint(re.search(r'<script src="[^"]*site\.js"[^>]*\bonerror="([^"]*)"', text)[1])
    (DIST / "_headers").write_text(  # only the site's own scripts may run; Cloudflare's own addresses stay out of Google
        "/*\n"
        f"  Content-Security-Policy: script-src '{first}' 'self' 'unsafe-hashes' '{fallback}'\n"
        "https://:project.pages.dev/*\n"
        "  X-Robots-Tag: noindex\n"
        "https://:version.:project.pages.dev/*\n"
        "  X-Robots-Tag: noindex\n", encoding="utf-8")
    rules = []
    for line in (CONTENT / "old-addresses.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 2 or not all(x.startswith("/") for x in parts):
            problem(f"content/old-addresses.txt: '{line}' should be an old address, a space, and the new address, each starting with /.")
            continue
        old, new = parts[0].rstrip("/"), parts[1]
        if not (DIST / new.strip("/") / "index.html").exists():
            notes.append(f"the old address {old} pointed to {new}, which has gone, so it now goes to /projects/.")
            new = "/projects/"
        rules += [f"{old}  {new}  301", f"{old}/  {new}  301"]
    (DIST / "_redirects").write_text("\n".join(rules) + "\n", encoding="utf-8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    folders = sorted(p.parent.relative_to(DIST).as_posix() for p in pages if p.name == "index.html")
    urls = "".join(f"  <url><loc>{SITE}/{'' if d == '.' else d + '/'}</loc></url>\n" for d in folders)
    (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      f"{urls}</urlset>\n", encoding="utf-8")


# ------------------------------------------------------------------------------------------------ the checks
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Reader(HTMLParser):
    """Reads a finished page the way a browser does, and keeps what the checks need."""

    def __init__(self):
        super().__init__()
        self.open, self.broken, self.ids, self.links, self.loads, self.images, self.h1, self.title, self.description = [], [], [], [], [], [], 0, "", ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in VOID:
            self.open.append(tag)
        if a.get("id"):
            self.ids.append(a["id"])
        self.h1 += tag == "h1"
        if tag == "meta" and a.get("name") == "description":
            self.description = a.get("content") or ""
        if tag == "img":
            self.images.append(a)
        if tag == "a" and a.get("href") is not None:
            self.links.append(a["href"])
        if tag != "a":
            self.loads += [u.strip().split(" ")[0] for k in ("src", "href", "srcset") for u in (a.get(k) or "").split(",") if u.strip()]

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.open.pop()

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if self.open and self.open[-1] == tag:
            self.open.pop()
        else:
            self.broken.append(tag)

    def handle_data(self, data):
        if self.open and self.open[-1] == "title":
            self.title += data


def check_pages():
    read_pages = {}
    for p in pages:
        r = Reader()
        r.feed(p.read_text(encoding="utf-8"))
        read_pages[p] = r
    for p, r in read_pages.items():
        where = "/" + p.relative_to(DIST).as_posix().replace("index.html", "")
        if r.broken or r.open:
            problem(f"{where}: some code in the words is not closed properly (near <{(r.broken or r.open)[0]}>). Look for a stray < in content/.")
        if r.h1 != 1:
            problem(f"{where} has {r.h1} main headlines; it needs exactly one.")
        if not r.title.strip() or not r.description.strip():
            problem(f"{where} needs a browser title and a Google description.")
        if len(r.title) > 60:
            notes.append(f"{where}: the browser title is {len(r.title)} characters; Google cuts it at about 60.")
        if len(r.description) > 160:
            notes.append(f"{where}: the Google description is {len(r.description)} characters; Google cuts it at about 160.")
        for twice in {i for i in r.ids if r.ids.count(i) > 1}:
            problem(f"{where}: two things are called '{twice}'. Rename one.")
        for img in r.images:
            if not (img.get("alt") or "").strip() and "monogram" not in (img.get("src") or ""):
                problem(f"{where}: the photo {img.get('src')} has no description ('shows').")
        for u in r.loads:
            if re.match(r"(https?:)?//", u):
                problem(f"{where} loads something from another website ({u}). The site keeps everything in its own files, for speed and privacy.")
        for u in [x for x in r.links + r.loads if not re.match(r"(https?:|//|mailto:|tel:|data:)", x)]:
            address, _, spot = u.partition("#")
            target = p if not address else (DIST / address.lstrip("/") if address.startswith("/") else p.parent / address).resolve()
            if address.endswith("/") or target.is_dir():
                target = target / "index.html"
            if not target.exists():
                if "/assets/img/" not in u and not u.startswith("assets/img/"):  # a missing photo has been named already
                    problem(f"{where} links to {u}, which does not exist.")
            elif spot and target in read_pages and spot not in read_pages[target].ids:
                problem(f"{where} links to {u}, but that page has no part called '{spot}'.")
    for u in re.findall(r"url\(([^)]+)\)", (DIST / "base.css").read_text(encoding="utf-8")):
        u = u.strip("\"'")
        if not u.startswith(("#", "data:")) and not (DIST / u).exists():
            problem(f"design/base.css uses {u}, which does not exist.")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    check_words()
    check_projects()
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    copy_files()
    home_page()
    projects_page()
    for i, p in enumerate(PROJECTS):
        project_page(p, PROJECTS[i - 1], PROJECTS[(i + 1) % len(PROJECTS)])
    services_page()
    about_page()
    contact_page()
    not_found_page()
    hosting_files()
    check_pages()
    spare = sorted(set(SIZES) - used)
    if spare:
        notes.append(f"{len(spare)} photos are ready but on no page: {', '.join(spare)}.")
    finish()
    print(f"READY - {len(pages)} pages, {sum(1 for f in DIST.rglob('*') if f.is_file())} files in dist/. Every check passed.")


if __name__ == "__main__":
    main()
