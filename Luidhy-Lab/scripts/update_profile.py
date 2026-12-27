"""Generate a GitHub-compatible SVG from public profile and commit data."""
from datetime import datetime, timezone
from html import escape
import json, os, pathlib, urllib.request, sys

USER = "Luidhymnz"
ROOT = pathlib.Path(__file__).resolve().parents[1]
PROJECTS = ("Painel_Financeiro", "DevAtlas-", "biblioteca_academica", "Projeto-LH-Pets")
TOKEN = os.getenv("GITHUB_TOKEN")
def api(path):
    headers = {"Accept":"application/vnd.github+json", "User-Agent":"luidhy-lab-profile", "X-GitHub-Api-Version":"2022-11-28"}
    if TOKEN: headers["Authorization"] = "Bearer " + TOKEN
    with urllib.request.urlopen(urllib.request.Request("https://api.github.com"+path,headers=headers), timeout=30) as response:
        return json.load(response)

def collect():
    profile = api("/users/"+USER)
    repos=[]
    for page in range(1,101):
        chunk=api(f"/users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos.extend(chunk)
        if len(chunk)<100: break
    else: raise RuntimeError("Repository pagination limit reached")
    commits=[]
    for repo in PROJECTS:
        if not any(item["name"]==repo and not item["private"] for item in repos):
            continue
        rows=api(f"/repos/{USER}/{repo}/commits?author={USER}&per_page=1")
        if rows:
            c=rows[0]
            commits.append((repo,c["commit"]["message"].splitlines()[0],c["commit"]["committer"]["date"],c["sha"][:7]))
    commits.sort(key=lambda item:item[2],reverse=True)
    return {"repos":profile["public_repos"],"followers":profile["followers"],"stars":sum(r["stargazers_count"] for r in repos if not r["fork"] and not r["private"]),"commits": commits[:3],"updated":datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")}

def short(s,maxlen):
    s=" ".join(str(s).split())
    return s if len(s)<=maxlen else s[:maxlen-1]+"…"

def render(data):
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="365" viewBox="0 0 960 365" role="img" aria-labelledby="title desc">','<title id="title">Luidhy Lab — terminal GitHub</title>','<desc id="desc">Estatísticas públicas e últimos commits de projetos selecionados.</desc>','<rect x="1" y="1" width="958" height="363" rx="12" fill="#0c1729" stroke="#34465d" stroke-width="2"/>']
    def rect(x,y,w,h,fill,rx=0):out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"/>')
    def t(x,y,s,c="#c5d6dc",size=18,weight="normal",anchor="start"):
        out.append(f'<text x="{x}" y="{y}" fill="{c}" font-family="monospace" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')
    rect(2,2,956,42,"#17273e",10)
    for i,col in enumerate(["#d46e72","#e9ba76","#7ac79a"]):rect(18+i*18,17,9,9,col,1)
    t(85,29,"luidhy@github:~/status","#a9eed0",16,"bold");t(936,29,short(data["updated"],35),"#8caec2",13,anchor="end")
    for x,label,key in [(20,"REPOSITÓRIOS PÚBLICOS","repos"),(333,"ESTRELAS • REPOS PRÓPRIOS","stars"),(646,"SEGUIDORES","followers")]:
        rect(x,62,294,78,"#17283f",7);t(x+14,84,label,"#95b6c6",13);t(x+14,121,data[key],"#a9eed0",30,"bold")
    t(22,174,"$ git log --recent","#a9eed0",19,"bold")
    rect(20,185,920,1,"#34465d")
    if data["commits"]:
        for i,(repo,msg,date,sha) in enumerate(data["commits"]):
            y=214+i*43
            t(25,y,short(repo,25),"#8ebbe5",16,"bold");t(300,y,short(msg,55),"#d5e0e1",15);t(930,y,sha,"#bfa779",13,anchor="end")
            t(25,y+18,date[:10],"#7e9bad",12)
    else:
        t(25,219,"Aguardando a primeira execução do GitHub Actions.","#95b6c6",16)
        t(25,246,"As informações serão preenchidas automaticamente.","#95b6c6",16)
    rect(20,332,920,1,"#34465d")
    t(25,350,"PUBLIC DATA / SELECTED PROJECTS","#7894aa",12);t(935,350,"●  LUIDHY.LAB","#a9eed0",12,anchor="end")
    return "\n".join(out+["</svg>"])+"\n"

if __name__=="__main__":
    if "--placeholder" in sys.argv: data={"repos":"—","stars":"—","followers":"—","commits":[],"updated":"Primeira configuração"}
    elif "--test" in sys.argv: data={"repos":11,"stars":4,"followers":5,"updated":"TESTE / FICTÍCIO","commits":[("Painel_Financeiro","Implementa routers de receitas e despesas","2026-12-22T00:00:00Z","abc1234"),("DevAtlas-","Atualiza documentação e painel","2026-12-17T00:00:00Z","def1234"),("biblioteca_academica","Add files via upload","2026-12-26T00:00:00Z","aaa1234")]}
    else: data=collect()
    target=ROOT/"assets"/"github-status.svg"
    target.write_text(render(data),encoding="utf-8")
