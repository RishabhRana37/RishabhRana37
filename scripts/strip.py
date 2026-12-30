"""Draws assets/year.svg: one block per week, as tall as that week's contributions.

Uses the GitHub API when GITHUB_TOKEN is set (the daily workflow), otherwise contributions.json.
"""
import datetime, json, os, pathlib, urllib.request
HERE = pathlib.Path(__file__).parent

def calendar():
    token = os.environ.get("GITHUB_TOKEN")
    if not token: return json.loads((HERE/"contributions.json").read_text())
    q = "query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"
    body = json.dumps({"query": q, "variables": {"l": os.environ["GITHUB_REPOSITORY_OWNER"]}}).encode()
    with urllib.request.urlopen(urllib.request.Request("https://api.github.com/graphql", body, {"Authorization": f"bearer {token}"}), timeout=30) as r: c = json.load(r)["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return {"total": c["totalContributions"], "weeks": [[[d["date"], d["contributionCount"]] for d in w["contributionDays"]] for w in c["weeks"]]}

def draw(c):
    weeks = [(w[0][0], sum(n for _, n in w)) for w in c["weeks"]]; top = max(1, max(n for _, n in weeks)); W, H, base = 1200, 190, 150
    step = (W-24)/len(weeks); w, d = step*.62, step*.3; out = []; month = None
    for i, (day, n) in enumerate(weeks):
        x, h = 8+i*step, 3+92*(n/top)**.6; y = base-h; a, b, e = ("#F5A300", "#FFC34D", "#A86C00") if n else ("#8B949E55", "#8B949E77", "#8B949E33")
        out.append(f'<g class="b" style="animation-delay:{i*18}ms"><path fill="{a}" d="M{x:.1f} {y:.1f}h{w:.1f}V{base}h-{w:.1f}z"/><path fill="{b}" d="M{x:.1f} {y:.1f}l{d:.1f}-{d:.1f}h{w:.1f}l-{d:.1f} {d:.1f}z"/><path fill="{e}" d="M{x+w:.1f} {y:.1f}l{d:.1f}-{d:.1f}V{base-d:.1f}l-{d:.1f} {d:.1f}z"/></g>')
        m = datetime.date.fromisoformat(day)
        if m.month != month and i < len(weeks)-2:
            if month or m.day < 8: out.append(f'<text x="{x:.1f}" y="176">{m:%b}</text>')
            month = m.month
    label = f'{c["total"]} contributions in the last year'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{label}"><style>text{{font:500 15px -apple-system,"Segoe UI",Helvetica,Arial,sans-serif;fill:#7D8590}}.t{{font-size:21px;font-weight:600}}'
            f'.b{{transform-origin:0 {base}px;animation:up .7s cubic-bezier(.2,.8,.2,1) backwards}}@keyframes up{{from{{transform:scaleY(0)}}}}@media(prefers-reduced-motion:reduce){{.b{{animation:none}}}}</style>'
            f'<text class="t" x="8" y="26">{label}</text>{"".join(out)}</svg>\n')

if __name__ == "__main__": (HERE.parent/"assets"/"year.svg").write_text(draw(calendar()))
