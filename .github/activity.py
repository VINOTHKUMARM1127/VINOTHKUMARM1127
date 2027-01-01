"""Render public profile activity using the repository's GitHub Actions token."""
import collections
import html
import json
import os
import pathlib
import urllib.request

QUERY = """query($login:String!) {
 user(login:$login) {
  contributionsCollection { contributionCalendar {
   totalContributions weeks { contributionDays { weekday contributionCount } }
  }}
  repositories(first:100,privacy:PUBLIC,ownerAffiliations:OWNER,isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}) {
   totalCount nodes { primaryLanguage { name } }
  }
 }
}"""


def render(user):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    repos = user["repositories"]
    languages = collections.Counter(repo["primaryLanguage"]["name"] for repo in repos["nodes"]
                                    if repo["primaryLanguage"])
    colors = ["#292950", "#514196", "#8051ed", "#418efa", "#4ce5da"]
    cells, points = [], []
    streak = longest = 0
    for week, data in enumerate(calendar["weeks"]):
        for day in data["contributionDays"]:
            count = day["contributionCount"]
            streak = streak + 1 if count else 0
            longest = max(streak, longest)
            x, y = 28 + week * 16, 105 + day["weekday"] * 16
            fill = colors[min(4, count.bit_length())]
            cells.append(f'<rect x="{x}" y="{y}" width="13" height="13" rx="3" fill="{fill}"/>')
            if count:
                points.append(f"{x+6} {y+6}")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 916 284" font-family="Arial,sans-serif">',
           '<title>GitHub activity over the past year</title>',
           '<rect width="916" height="284" rx="20" fill="#14132e"/>']
    stats = [(calendar["totalContributions"], "Contributions"), (longest, "Longest streak (days)"),
             (repos["totalCount"], "Public repos (excl. forks)")]
    for x, (value, label) in zip([28, 300, 604], stats):
        svg.append(f'<text x="{x}" y="48" fill="#75f3ee" font-size="34" font-weight="bold">{value}</text>')
        svg.append(f'<text x="{x}" y="79" fill="#dedaff" font-size="21">{label}</text>')
    svg.extend(cells)
    if len(points) > 1:
        route = "M" + " L".join(points)
        svg.append('<style>@media(prefers-reduced-motion:reduce){.snake{display:none}}</style>')
        for i in range(9):
            svg.append(f'<circle class="snake" r="{6-i*.38}" fill="#ffffff" opacity="{1-i*.1}">'
                       f'<animateMotion path="{route}" begin="-{1-i*.06}s" dur="32s" repeatCount="indefinite"/></circle>')
    names = "   ·   ".join(html.escape(name) for name, _ in languages.most_common(3))
    svg.append(f'<text x="28" y="256" fill="#cdbdff" font-size="21">Top languages by repository   ·   {names}</text></svg>')
    return "\n".join(svg)


if __name__ == "__main__":
    body = {"query": QUERY, "variables": {"login": os.environ["GITHUB_REPOSITORY_OWNER"]}}
    request = urllib.request.Request("https://api.github.com/graphql", json.dumps(body).encode(),
                                     {"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                                      "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError(result["errors"])
    pathlib.Path("assets/activity.svg").write_text(render(result["data"]["user"]), encoding="utf8")
