#!/usr/bin/env python3
"""刷新主页 README 的仓库榜单：自有仓库 / Fork 仓库各一块，均按最近更新倒序。

数据来自 GitHub API（token 取 PROFILE_TOKEN，缺省回退 GITHUB_TOKEN）。
只在内容有变化时改写 README，避免 Actions 空转提交。
"""
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

BEIJING = timezone(timedelta(hours=8))

OWNER = "chudengchutx"
README = os.path.join(os.path.dirname(__file__), "..", "README.md")
TOKEN = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
FORK_LIMIT = 8
# 主页不展示电影资源项目。只认仓库名 movie / movie_tool，或说明里的「电影资源」，
# 以免误伤名字或用途无关的仓库（例如视频播放器 iina）。
HIDDEN_REPO_NAMES = frozenset({"movie", "movie_tool"})
HIDDEN_DESCRIPTION = "电影资源"
# 说明整段为空，或只是占位破折号。句子中间的破折号（如 “Lumax — personal …”）不算。
BLANK_DESCRIPTIONS = frozenset({"", "-", "—", "–", "−", "―", "－"})


def fetch_repos():
    """分页拉取本人名下全部仓库（含私有），接口已按 pushed_at 倒序。"""
    out, url = [], "https://api.github.com/user/repos?type=owner&sort=pushed&per_page=100"
    while url:
        req = urllib.request.Request(url, headers={
            "Authorization": f"Bearer {TOKEN}",
            "User-Agent": "profile-readme-bot",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        with urllib.request.urlopen(req, timeout=30) as r:
            out += json.loads(r.read())
            link = r.headers.get("Link") or ""
            url = link.split("<")[1].split(">")[0] if 'rel="next"' in link else None
    return out


def fmt_time(iso):
    """北京时间精确到分钟；用不间断字符，避免表格里被拆行。"""
    if not iso:
        return "—"
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(BEIJING)
    text = dt.strftime("%Y-%m-%d %H:%M")
    glued = text.replace("-", "\u2011").replace(" ", "\u00a0")
    return f"`{glued}`"


def cell(repo):
    name = repo["name"]
    title = f"[{name}]({repo['html_url']})" if not repo["private"] else f"🔒 **{name}**"
    desc = (repo.get("description") or "—").replace("|", "\\|").strip()
    if len(desc) > 60:
        desc = desc[:57] + "…"
    return f"| {title} | {fmt_time(repo.get('pushed_at'))} | {desc} |"


def table(rows):
    if not rows:
        return "*（暂无）*"
    head = "| 仓库 | 最近更新 | 说明 |\n|:---|:---:|---|"
    return head + "\n" + "\n".join(rows)


def is_blank_description(repo):
    """说明列会渲染成空或单独的 — / -。"""
    text = (repo.get("description") or "").replace("|", "\\|").strip()
    return text in BLANK_DESCRIPTIONS


def is_hidden(repo):
    """不进榜：没有说明，或是电影资源项目。"""
    if is_blank_description(repo):
        return True
    name = (repo.get("name") or "").casefold()
    if name in HIDDEN_REPO_NAMES:
        return True
    return HIDDEN_DESCRIPTION in (repo.get("description") or "")


def listed_repos(repos):
    """自有仓库全列、Fork 取最近若干；两者都先去掉无说明和电影资源项目。"""
    visible = [r for r in repos if not is_hidden(r)]
    own = [r for r in visible if not r["fork"] and r["name"] != OWNER]
    forks = [r for r in visible if r["fork"]][:FORK_LIMIT]
    return own, forks


def splice(text, marker, content):
    """替换 START/END 标记间内容；标记不存在则整段追加到文末。"""
    pat = re.compile(rf"(<!-- {marker}:START -->\n).*?(<!-- {marker}:END -->)", re.S)
    if pat.search(text):
        return pat.sub(lambda m: m.group(1) + content + "\n" + m.group(2), text)
    return text + f"\n<!-- {marker}:START -->\n{content}\n<!-- {marker}:END -->\n"


def render(readme, repos):
    own, forks = listed_repos(repos)
    new = splice(splice(readme, "OWN_REPOS", table([cell(r) for r in own])),
                 "FORKS", table([cell(r) for r in forks]))
    return new, own, forks


def main():
    path = os.path.abspath(README)
    with open(path, encoding="utf-8") as f:
        readme = f.read()
    new, own, forks = render(readme, fetch_repos())
    if new == readme:
        print("榜单无变化，跳过")
    else:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new)
        print(f"榜单已更新：自有 {len(own)} 个，fork {len(forks)} 个")


if __name__ == "__main__":
    main()
