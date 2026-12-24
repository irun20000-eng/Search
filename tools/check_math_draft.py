#!/usr/bin/env python3
"""수학사 노트를 검수에 넘기기 전에 훑는 도구 (math/CHECKLIST.md 의 A · B · D · G).

    python tools/check_math_draft.py person-x person-y          # 후보만 찍는다
    python tools/check_math_draft.py person-x --urls            # 출처 주소도 열어 본다

게이트가 아니다. 뜻을 읽지 못하므로 후보를 찍을 뿐이고, 맞고 틀림은 사람이 정한다.
연보에서 출처가 붙은 줄은 건너뛴다(그 줄은 출처와 맞대는 C · D 의 일이다).
다만 두 가지는 사실이라 종료코드 1 을 낸다: 본문이 한 번도 부르지 않은 출처, 404 · 410 인 주소.
403 처럼 서버가 막은 주소는 「손으로 열어 볼 것」으로만 찍는다. 막힌 것은 틀린 것이 아니다.
"""
import argparse
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mathlib as M  # noqa: E402

YEAR = re.compile(r"(?<![\d.,])(1\d{3}|20\d{2}|[3-9]\d{2})(?=년|\)|\s*(?:\||무렵|~|–))")
FIRST = re.compile(r"처음(?:으로| 나[온타]| 적| 쓴| 만든| 찍|이다|인 )|최초|유일|세계에서|기원이|뿌리(?:다|이다|가)")
BACKED = re.compile(r"\[\d+\]|\(이 노트의 ")
NUM = re.compile(r"\d+(?:\.\d+)?")


def section(body, name):
    m = re.search(r"^## %s\s*$(.*?)(?=^## |^---\s*$|\Z)" % re.escape(name), body, re.M | re.S)
    return m.group(1) if m else ""


def drafts(fm, body):
    """(유형, 내용) 후보 목록."""
    out = []
    plain = M.strip_alt(body)
    tldr, chron = section(plain, "TL;DR"), section(plain, "연보")
    main = plain.replace(tldr, "").replace(chron, "")
    for where, text in (("요약", str(fm.get("요약", ""))), ("TL;DR", tldr), ("연보", chron)):
        rows = [ln for ln in text.splitlines() if where != "연보" or not BACKED.search(ln)]
        years = {y for y in YEAR.findall("\n".join(rows)) if y not in NUM.findall(main)}
        for y in sorted(years):
            out.append(("A", "%s 의 %s년이 본문에 없다" % (where, y)))
    for ln in main.splitlines():
        if FIRST.search(ln) and not BACKED.search(ln):
            out.append(("B", "출처도 꼬리표도 없는 「처음」: " + ln.strip()[:80]))
    alltext = plain + " " + " ".join(str(i.get("설명", "")) for i in fm.get("이미지") or [])
    for im in fm.get("이미지") or []:
        f = M.MATH / str(im.get("파일", ""))
        if f.suffix != ".svg" or not f.exists():
            continue
        words = " ".join(re.sub(r"<[^>]+>", "", t) for t in re.findall(r"<text[^>]*>(.*?)</text>", f.read_text(encoding="utf-8"), re.S))
        lone = sorted({n for n in NUM.findall(words) if n not in NUM.findall(alltext)})
        if lone:
            out.append(("G", "%s 에만 있는 수 %d개: %s%s" % (f.name, len(lone), ", ".join(lone[:8]), " …" if len(lone) > 8 else "")))
    return out


def unused_sources(fm, body):
    used = {int(n) for n in re.findall(r"\[(\d+)\]", body)}
    return [s for s in fm.get("출처") or [] if int(s["번호"]) not in used]


def probe(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception as e:  # 시간 초과 · 인증서 등은 주소가 틀렸다는 뜻이 아니다
        return type(e).__name__


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="+")
    ap.add_argument("--urls", action="store_true")
    a = ap.parse_args()
    bad = 0
    for slug in a.slugs:
        fm, body = M.read_note(M.NOTES / slug / "note.md")[:2]
        rows = drafts(fm, body)
        print("\n%s — 볼 것 %d" % (slug, len(rows)))
        for kind, msg in rows:
            print("  %s  %s" % (kind, msg))
        for s in unused_sources(fm, body):
            bad += 1
            print("  D  ❌ 본문이 부르지 않는 출처 [%s] %s" % (s["번호"], str(s["제목"])[:50]))
        if a.urls:
            for s in fm.get("출처") or []:
                st = probe(s["URL"])
                if st in (404, 410):
                    bad += 1
                    print("  D  ❌ [%s] %s  %s" % (s["번호"], st, s["URL"]))
                elif st != 200:
                    print("  D  손으로 열어 볼 것 [%s] %s  %s" % (s["번호"], st, s["URL"]))
    print("\nC(옮김) · E(반대 견해) · F(셈)는 이 도구가 보지 못한다.")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
