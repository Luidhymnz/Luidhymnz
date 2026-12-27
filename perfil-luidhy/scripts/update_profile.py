"""Gera os SVGs animados do perfil a partir de dados reais do GitHub."""
import io, json, os, pathlib, sys, urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape

USER = "Luidhymnz"
ROOT = pathlib.Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
TOKEN = os.getenv("GITHUB_TOKEN")
MONO = "Consolas,'DejaVu Sans Mono',monospace"

def fetch(url, body=None):
    headers = {"User-Agent": "luidhy-lab", "Accept": "application/vnd.github+json"}
    if TOKEN and url.startswith("https://api.github.com"):
        headers["Authorization"] = "Bearer " + TOKEN
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=30) as r:
        return r.read()

def api(path, body=None):
    return json.loads(fetch("https://api.github.com" + path, body))

def graphql(query, **variables):
    res = api("/graphql", {"query": query, "variables": variables})
    if res.get("errors"):
        raise RuntimeError(res["errors"])
    return res["data"]["user"]

def contributions(created):
    """Total, dias ativos, sequência atual e recorde, ano a ano."""
    q = """query($u:String!,$a:DateTime!,$b:DateTime!){user(login:$u){contributionsCollection(from:$a,to:$b){
      contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
    today, total, days = date.today(), 0, {}
    for year in range(int(created[:4]), today.year + 1):
        cal = graphql(q, u=USER, a=f"{year}-01-01T00:00:00Z", b=f"{year}-12-31T23:59:59Z")
        cal = cal["contributionsCollection"]["contributionCalendar"]
        total += cal["totalContributions"]
        for week in cal["weeks"]:
            for d in week["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
    best = run = 0
    for key in sorted(k for k in days if k <= today.isoformat()):
        run = run + 1 if days[key] else 0
        best = max(best, run)
    cursor, streak = today, 0
    if not days.get(cursor.isoformat()):
        cursor -= timedelta(1)
    while days.get(cursor.isoformat()):
        streak, cursor = streak + 1, cursor - timedelta(1)
    return {"contribs": total, "active": sum(1 for v in days.values() if v), "streak": streak, "best": best}

def collect():
    u = api("/users/" + USER)
    repos, page = [], 1
    while True:
        chunk = api(f"/users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos += chunk
        if len(chunk) < 100: break
        page += 1
    own = [r for r in repos if not r["fork"] and not r["private"]]
    langs = {}
    for r in own:
        for name, size in api(f"/repos/{USER}/{r['name']}/languages").items():
            langs[name] = langs.get(name, 0) + size
    d = {"repos": u["public_repos"], "followers": u["followers"], "following": u["following"],
         "stars": sum(r["stargazers_count"] for r in own), "since": u["created_at"],
         "avatar": u["avatar_url"], "langs": langs, "contribs": None, "active": None,
         "streak": None, "best": None}
    if TOKEN:
        d.update(contributions(u["created_at"]))
    return d

def ascii_art(avatar, cols=58, rows=34):
    """Usa assets/foto.jpg|png se existir; senão, o avatar do GitHub."""
    try:
        from PIL import Image, ImageOps
        local = [p for p in (ASSETS / "foto.jpg", ASSETS / "foto.png") if p.exists()]
        img = Image.open(local[0] if local else io.BytesIO(fetch(avatar)))
        img = ImageOps.exif_transpose(img).convert("L")
        img = ImageOps.autocontrast(ImageOps.fit(img, (cols, rows)), cutoff=2)
        ramp = " .:-=+*#%@"
        px = list(img.getdata())
        return ["".join(ramp[p * (len(ramp) - 1) // 255] for p in px[i:i + cols]) for i in range(0, len(px), cols)]
    except Exception as e:
        print("Retrato indisponível:", e)
        return [""] * 12 + ["          < L U I D H Y . L A B />"]

def text(x, y, s, fill="#c9d8e4", size=14, extra=""):
    return f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" {extra}>{escape(str(s))}</text>'

def svg(w, h, label, body):
    css = ("<style>.l{animation:in .5s both}.g{transform-box:fill-box;transform-origin:left;animation:grow 1.4s ease-out both}"
           ".c{animation:blink 1s steps(1) infinite}@keyframes in{from{opacity:0;transform:translateX(-8px)}}"
           "@keyframes grow{from{transform:scaleX(0)}}@keyframes blink{50%{opacity:0}}"
           "@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style>")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{label}" font-family="{MONO}">{css}'
            f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="12" fill="#0d1526" stroke="#33466a"/>{body}</svg>\n')

def anim(i, inner, step=.12):
    return f'<g class="l" style="animation-delay:{i*step:.2f}s">{inner}</g>'

def show(v):
    return "—" if v is None else f"{v:,}".replace(",", ".")

def terminal(d, art):
    out = ['<circle cx="22" cy="20" r="6" fill="#ff5f57"/><circle cx="42" cy="20" r="6" fill="#febc2e"/>'
           '<circle cx="62" cy="20" r="6" fill="#28c840"/>', text(84, 25, "~/luidhy — README.md", "#8aa0bd", 13)]
    for i, line in enumerate(art):
        out.append(anim(i, text(20, 66 + i * 11.5, line, "#7fd8c4", 10, 'xml:space="preserve" textLength="348" lengthAdjust="spacingAndGlyphs"' if len(line) == 58 else 'xml:space="preserve"'), .05))
    since = d.get("since")
    up = "—"
    if since:
        months = (date.today().year - int(since[:4])) * 12 + date.today().month - int(since[5:7])
        up = f"{months//12} anos, {months%12} meses"
    top = sorted(d["langs"], key=d["langs"].get, reverse=True)[:4]
    rows = [("luidhy@github", None), ("Nome", "André Luidhy M. Barbosa"), ("Cargo", "Estudante de C. da Computação"),
            ("Trabalho", "Ministério das Cidades"), ("Local", "Brasília, DF - BR"), ("No GitHub", up),
            ("Linguagens", ", ".join(top) or "Python, Java, R, SQL"), ("Pets", "Pingo e Ayla"),
            ("Estatísticas", None), ("Repositórios", show(d["repos"])), ("Estrelas", show(d["stars"])),
            ("Seguidores", show(d["followers"])), ("Seguindo", show(d["following"])),
            ("Contribuições", show(d["contribs"])), ("Dias ativos", show(d["active"])),
            ("Sequência", show(d["streak"])), ("Melhor seq.", show(d["best"]))]
    for i, (k, v) in enumerate(rows):
        y = 62 + i * 22
        if v is None:
            inner = text(392, y, f"{k} " + "─" * (52 - len(k)), "#f2c977")
        else:
            dots = "." * max(2, 50 - len(k) - len(v))
            inner = text(392, y, k + ":", "#7fd8c4") + text(400 + (len(k) + 1) * 8, y, dots, "#43587a", 14, f'textLength="{len(dots)*8}"') + text(876, y, v, extra='text-anchor="end"')
        out.append(anim(i, inner))
    out.append(text(392, 446, "$ build. learn. iterate.", "#7fd8c4") + '<rect class="c" x="598" y="433" width="9" height="16" fill="#7fd8c4"/>')
    return svg(900, 470, "Terminal com perfil e estatísticas de Luidhy", "".join(out))

def languages(d):
    total = sum(d["langs"].values())
    top = sorted(d["langs"].items(), key=lambda x: -x[1])[:8]
    out = [text(24, 36, "Linguagens nos repositórios públicos", "#f2c977", 16)]
    colors = ["#5aa9e6", "#f2c977", "#7fd8c4", "#e88a9a", "#b79cf0", "#8fd16a", "#f29e6d", "#8aa0bd"]
    for i, (name, size) in enumerate(top):
        y, p = 68 + i * 28, size / total
        out.append(text(24, y, name) + f'<rect x="190" y="{y-11}" width="600" height="12" rx="6" fill="#1a2740"/>'
                   f'<rect class="g" style="animation-delay:{i*.15:.2f}s" x="190" y="{y-11}" width="{max(6,600*p):.0f}" height="12" rx="6" fill="{colors[i]}"/>'
                   + text(876, y, f"{p:.1%}", extra='text-anchor="end"'))
    if not top:
        out.append(text(24, 80, "Aguardando a primeira execução do GitHub Actions."))
    return svg(900, max(110, 62 + len(top) * 28), "Linguagens mais usadas", "".join(out))

def achievements(d):
    goals = [("Construtor", "repos", 10, "repositórios"), ("Poliglota", "nlangs", 5, "linguagens"),
             ("Commitador", "contribs", 100, "contribuições"), ("Constante", "best", 7, "dias seguidos"),
             ("Estrelado", "stars", 10, "estrelas"), ("Conectado", "followers", 10, "seguidores")]
    values = dict(d, nlangs=len(d["langs"]) or None)
    out = [text(24, 36, "Conquistas", "#f2c977", 16)]
    for i, (title, key, goal, unit) in enumerate(goals):
        x, y, v = 24 + (i % 3) * 288, 54 + (i // 3) * 92, values.get(key)
        done, p = (v or 0) >= goal, min(1, (v or 0) / goal)
        color = "#f2c977" if done else "#5aa9e6"
        inner = (f'<rect x="{x}" y="{y}" width="276" height="80" rx="10" fill="#152139" stroke="{color if done else "#33466a"}"/>'
                 + text(x + 14, y + 27, ("★ " if done else "☆ ") + title, color, 16)
                 + text(x + 14, y + 48, f"{show(v)} / {goal} {unit}", size=12)
                 + f'<rect x="{x+14}" y="{y+60}" width="248" height="7" rx="3" fill="#0d1526"/>')
        if p:
            inner += f'<rect class="g" x="{x+14}" y="{y+60}" width="{248*p:.0f}" height="7" rx="3" fill="{color}"/>'
        out.append(anim(i, inner, .18))
    return svg(900, 244, "Conquistas calculadas a partir do GitHub", "".join(out))

def write(d, art):
    ASSETS.mkdir(exist_ok=True)
    for name, content in (("github-status", terminal(d, art)), ("languages", languages(d)), ("achievements", achievements(d))):
        (ASSETS / f"{name}.svg").write_text(content, encoding="utf-8")

if __name__ == "__main__":
    if "--placeholder" in sys.argv:
        keys = "repos followers following stars since avatar contribs active streak best".split()
        write(dict.fromkeys(keys) | {"langs": {}}, [""] * 12 + ["          < L U I D H Y . L A B />"])
    else:
        data = collect()
        write(data, ascii_art(data["avatar"]))
