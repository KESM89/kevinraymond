#!/usr/bin/env python3
"""Site tool for kevinraymond.me. Needs only Python 3.

  python build.py                       rebuild every list from posts.json
  python build.py post draft.md         add or update a post, then rebuild
  python build.py page draft.md         add or update a page, then rebuild
  python build.py page draft.md --nav   same, and add it to the top menu
  python build.py remove SLUG           delete a post, then rebuild

Draft format:
  ---
  title: My Post Title
  date: 2026-12-30          (posts; today if left out)
  slug: my-post-title       (made from the title if left out)
  excerpt: One or two lines (posts; first paragraph if left out)
  ---
  Paragraphs split by blank lines. **bold**, *italic*, [text](url),
  ## heading, - list item, > quote.
"""
import datetime, html, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent
POSTS = ROOT / "posts"
RECENT = 5


def read(p): return p.read_text(encoding="utf-8")


def write(p, s):
    # Pages declare ISO-8859-1, so anything beyond ASCII is written as an entity.
    keep = p.exists() and not read(p).isascii()
    if not keep:
        s = s.encode("ascii", "xmlcharrefreplace").decode()
    p.write_text(s, encoding="utf-8", newline="\n")


def esc(s): return html.escape(s, quote=False)


def inline(s):
    s = esc(" ".join(s.split()))
    links = []

    def link(m):
        links.append('<a href="%s">%s</a>' % (m[2].replace('"', "%22"), m[1]))
        return "\0%d\0" % (len(links) - 1)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
    return re.sub("\0(\\d+)\0", lambda m: links[int(m[1])], s)


def blocks(text):
    out = []
    for b in re.split(r"\n\s*\n", text.strip()):
        lines = [x.strip() for x in b.strip().splitlines()]
        if re.match(r"#{2,3} ", b.strip()) and len(lines) == 1:
            out.append("<h3>%s</h3>" % inline(lines[0].lstrip("# ")))
        elif all(x.startswith("- ") for x in lines):
            out.append("<ul>\n%s\n        </ul>" % "\n".join("          <li>%s</li>" % inline(x[2:]) for x in lines))
        elif all(x.startswith(">") for x in lines):
            out.append("<blockquote>%s</blockquote>" % inline(" ".join(x.lstrip("> ") for x in lines)))
        else:
            out.append("<p>\n          %s\n        </p>" % inline(b))
    return "\n".join("        " + x for x in out)


def long_date(iso):
    d = datetime.date.fromisoformat(iso)
    return "%s %d, %d" % (d.strftime("%B"), d.day, d.year)


def month(iso): return datetime.date.fromisoformat(iso).strftime("%B %Y")


def load():
    posts = json.loads(read(ROOT / "posts.json"))
    seen = set()
    for p in posts:
        datetime.date.fromisoformat(p["date"])
        if p["slug"] in seen:
            sys.exit("posts.json lists %s twice" % p["slug"])
        seen.add(p["slug"])
        if not (POSTS / (p["slug"] + ".html")).exists():
            sys.exit("posts.json lists %s, but posts/%s.html is missing" % (p["slug"], p["slug"]))
    for f in POSTS.glob("*.html"):
        if f.stem not in seen:
            sys.exit("posts/%s is not in posts.json. Add it there, or remove the file." % f.name)
    return sorted(posts, key=lambda p: p["date"], reverse=True)


def save(posts):
    posts = sorted(posts, key=lambda p: p["date"], reverse=True)
    (ROOT / "posts.json").write_text(json.dumps(posts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def draft(path):
    t = pathlib.Path(path).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    meta = {}
    m = re.match(r"---\n(.*?)\n---\n?", t, re.S)
    if m:
        for line in m[1].splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip()
        t = t[m.end():]
    h = re.match(r"\s*# (.+)\n", t)
    if h:
        meta.setdefault("title", h[1].strip())
        t = t[h.end():]
    if not meta.get("title") or not t.strip():
        sys.exit("The draft needs a title and some text.")
    slug = meta.get("slug") or re.sub(r"[^a-z0-9]+", "-", re.sub(r"['\u2019]", "", meta["title"].lower())).strip("-")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        sys.exit("Bad slug: use small letters, numbers and dashes.")
    return meta, slug, t


def shell(title, main, sidebar, up):
    """A whole page, copied from about.html so header and footer always match."""
    s = read(ROOT / "about.html")
    s = re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m[1] + html.escape(title) + " &mdash; Kevin Raymond", s)
    s = re.sub(r"<title>.*?</title>", lambda m: "<title>%s &mdash; Kevin Raymond</title>" % esc(title), s)
    s = s.replace(' class="current"', "")
    if up:
        s = re.sub(r'href="(?!https?:|mailto:|#)', 'href="../', s)
    a, b = s.index('<div id="main">'), s.index('</div><!-- /#main -->')
    s = s[:a] + '<div id="main">\n\n' + main + "\n\n    " + s[b:]
    a, b = s.index('<div id="sidebar">'), s.index("</div><!-- /#sidebar -->")
    return s[:a] + '<div id="sidebar">\n\n' + sidebar + "\n\n    " + s[b:]


def widget(name, items):
    return '      <div class="widget">\n        <h3>%s</h3>\n        <ul>\n%s\n        </ul>\n      </div>' % (name, items)


def months(posts, href):
    count = {}
    for p in posts:
        count[month(p["date"])] = count.get(month(p["date"]), 0) + 1
    return "\n".join('          <li><a href="%s">%s (%d)</a></li>' % (href, k, n) for k, n in count.items())


def card(p):
    u = "posts/%s.html" % p["slug"]
    return ('      <div class="post">\n        <div class="post-date">%s</div>\n'
            '        <div class="post-title"><a href="%s">%s</a></div>\n'
            '        <div class="post-body">\n          %s\n        </div>\n'
            '        <div class="post-more"><a href="%s">Continue reading &raquo;</a></div>\n      </div>\n'
            % (long_date(p["date"]), u, esc(p["title"]), inline(p["excerpt"]), u))


def between(s, name, body):
    pat = r"(<!-- BUILD:%s:START[^\n]*-->\n).*?([ ]*<!-- BUILD:%s:END -->)" % (name, name)
    s, n = re.subn(pat, lambda m: m[1] + body + m[2], s, flags=re.S)
    if n != 1:
        sys.exit("Marker BUILD:%s is missing or doubled" % name)
    return s


def check():
    bad = []
    for f in list(ROOT.glob("*.html")) + list(POSTS.glob("*.html")):
        for u in re.findall(r'href="([^"#]+)"', read(f)):
            if not re.match(r"[a-z]+:", u) and not (f.parent / u).exists():
                bad.append("%s -> %s" % (f.name, u))
    if bad:
        sys.exit("Broken links:\n  " + "\n  ".join(bad))


def build():
    posts = load()
    f = ROOT / "index.html"
    s = between(read(f), "POSTS", '      <hr class="post-hr">\n'.join(card(p) for p in posts))
    s = between(s, "ARCHIVES", months(posts, "blog.html") + "\n")
    s = re.sub(r"(<!-- BUILD:LASTUPDATED -->)[^<]*", lambda m: m[1] + long_date(posts[0]["date"]), s)
    write(f, s)

    f, body, last = ROOT / "blog.html", "", None
    for p in posts:
        if month(p["date"]) != last:
            last = month(p["date"])
            body += "      <h3>%s</h3>\n\n" % last
        body += card(p) + "\n"
    s = between(read(f), "POSTS", body)
    write(f, between(s, "ARCHIVES", months(posts, "blog.html") + "\n"))

    recent = "\n".join('          <li><a href="%s.html">%s</a></li>' % (p["slug"], esc(p["title"])) for p in posts[:RECENT])
    for p in posts:
        f = POSTS / (p["slug"] + ".html")
        s = read(f)
        for name, items in (("Recent Posts", recent), ("Archives", months(posts, "../blog.html"))):
            s = re.sub(r"(<h3>%s</h3>\s*<ul>\n).*?(\n\s*</ul>)" % name, lambda m: m[1] + items + m[2], s, flags=re.S)
        # A link to an earlier post that no longer exists
        s = re.sub(r'<a href="([a-z0-9-]+\.html)">Previous:.*?</a>\s*(?:&nbsp;)+\s*(?:&laquo; )?',
                   lambda m: m[0] if (POSTS / m[1]).exists() else "", s, flags=re.S)
        write(f, s)
    check()
    print("Built %d posts. Latest: %s" % (len(posts), posts[0]["title"]))


def add_post(path):
    meta, slug, text = draft(path)
    iso = meta.get("date") or datetime.date.today().isoformat()
    datetime.date.fromisoformat(iso)
    excerpt = meta.get("excerpt") or " ".join(re.split(r"\n\s*\n", text.strip())[0].split())
    main = ('      <div class="post-full-title">%s</div>\n      <div class="post-full-date">%s</div>\n\n'
            '      <div class="post-full-body">\n%s\n      </div>\n\n'
            '      <div class="post-nav">\n        &laquo; <a href="../blog.html">Back to Blog</a>\n      </div>'
            % (esc(meta["title"]), long_date(iso), blocks(text)))
    write(POSTS / (slug + ".html"), shell(meta["title"], main, widget("Recent Posts", "") + "\n\n" + widget("Archives", ""), True))
    posts = [p for p in json.loads(read(ROOT / "posts.json")) if p["slug"] != slug]
    save([{"title": meta["title"], "date": iso, "slug": slug, "excerpt": excerpt}] + posts)
    build()
    print("posts/%s.html" % slug)


def add_page(path, nav):
    meta, slug, text = draft(path)
    if slug in ("index", "blog"):
        sys.exit("%s.html is built from posts.json" % slug)
    f = ROOT / (slug + ".html")
    main = "      <h2>%s</h2>\n\n%s" % (esc(meta["title"]), blocks(text))
    a = read(ROOT / "about.html")
    side = a[a.index('<div id="sidebar">') + len('<div id="sidebar">'):a.index("</div><!-- /#sidebar -->")].strip("\n ")
    write(f, shell(meta["title"], main, "      " + side, False))
    if nav:
        for g in list(ROOT.glob("*.html")) + list(POSTS.glob("*.html")):
            s, up = read(g), "../" if g.parent == POSTS else ""
            a = s.index('<div id="navbar">')
            b = s.index("</div>", a)
            if '"%s%s.html"' % (up, slug) not in s[a:b]:
                s = s[:b].rstrip() + ' |\n    <a href="%s%s.html">%s</a>\n  ' % (up, slug, esc(meta["title"])) + s[b:]
                write(g, s)
    s = read(f)
    a = s.index('<div id="navbar">')
    write(f, s[:a] + s[a:].replace('<a href="%s.html">' % slug, '<a href="%s.html" class="current">' % slug, 1))
    build()
    print(f.name)


def remove(slug):
    posts = json.loads(read(ROOT / "posts.json"))
    if slug not in [p["slug"] for p in posts]:
        sys.exit("No post called " + slug)
    save([p for p in posts if p["slug"] != slug])
    (POSTS / (slug + ".html")).unlink(missing_ok=True)
    build()


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: build()
    elif a[0] == "post" and len(a) == 2: add_post(a[1])
    elif a[0] == "page" and len(a) in (2, 3): add_page(a[1], "--nav" in a)
    elif a[0] == "remove" and len(a) == 2: remove(a[1])
    else: sys.exit(__doc__)
