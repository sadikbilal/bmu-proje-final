"""Publish the reviewed backlog using the authenticated GitHub CLI."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "sadikbilal/bmu-proje"


def gh(*args):
    result = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=90)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "GitHub CLI failed")
    return result.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Create GitHub issues")
    args = parser.parse_args()
    backlog = json.loads((ROOT / "docs/backlog.json").read_text())
    ids = set()
    for task in backlog:
        if task["id"] in ids or not set(task["depends_on"]).issubset(ids):
            raise ValueError(f"Duplicate or out-of-order dependency: {task['id']}")
        ids.add(task["id"])
        if not task["acceptance"] or not task["title"]:
            raise ValueError("Missing title or acceptance criteria")
    if not args.publish:
        for task in backlog:
            print(f"{task['id']}: {task['title']} ({task['phase']})")
        print(f"Validated {len(backlog)} tasks. Use --publish to create issues.")
        return

    pages = json.loads(
        gh("api", "--paginate", "--slurp", f"repos/{REPO}/issues?state=all&per_page=100")
    )
    existing = [issue for page in pages for issue in page if "pull_request" not in issue]
    links = {}
    index = ROOT / "docs/ISSUES.md"
    for task in backlog:
        marker = f"<!-- bmu-task:{task['id']} -->"
        matches = [issue for issue in existing if marker in (issue.get("body") or "")]
        if len(matches) > 1:
            raise RuntimeError(f"Duplicate GitHub task marker: {task['id']}")
        if matches:
            url = matches[0]["html_url"]
        else:
            dependencies = "\n".join(f"- {links[key]}" for key in task["depends_on"]) or "Yok."
            criteria = "\n".join(f"- [ ] {item}" for item in task["acceptance"])
            body = (
                f"{marker}\n\n## Amaç\n\n{task['goal']}\n\n"
                f"## Aşama ve hedef hafta\n\n{task['phase']} · {task['week']}\n\n"
                f"## Kabul ölçütleri\n\n{criteria}\n\n"
                f"## Bağımlılıklar\n\n{dependencies}\n\n"
                f"## Haftalık demo çıktısı\n\n{task['demo']}\n"
            )
            # One mutation at a time. A rerun discovers markers in open AND closed issues.
            url = gh(
                "issue",
                "create",
                "--repo",
                REPO,
                "--title",
                task["title"],
                "--body",
                body,
                "--assignee",
                "sadikbilal",
            )
        links[task["id"]] = url
        print(f"{task['id']}: {url}", flush=True)
        rows = [
            "# GitHub issue listesi",
            "",
            "Kaynak: [backlog.json](backlog.json). Tüm işler `sadikbilal` kullanıcısına atanır.",
            "",
            "| İş | Aşama | GitHub |",
            "| --- | --- | --- |",
        ]
        for item in backlog:
            link = links.get(item["id"])
            ref = f"[Issue]({link})" if link else "Henüz aktarılmadı"
            rows.append(f"| {item['id']} — {item['title']} | {item['phase']} | {ref} |")
        rows += [
            "",
            "İlk iş: B01. Bağımlılıklar issue açıklamalarında bulunur.",
            "",
            "Listeyi doğrulama: `python scripts/publish_issues.py`.",
            "GitHub'a aktarma: `python scripts/publish_issues.py --publish` "
            "(yetkili `gh` oturumu gerekir).",
            "Tekrar çalıştırma mevcut işaretli issue'ları yeniden oluşturmaz; "
            "var olan issue içeriklerini güncellemez.",
            "",
        ]
        index.write_text("\n".join(rows))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"Issue aktarımı tamamlanamadı: {exc}", file=sys.stderr)
        sys.exit(1)
