# -*- coding: utf-8 -*-
"""의약품 허가정보 페이지 생성 → wooayak/permit/ (Jekyll 이 정적 파일로 복사), 사이트맵.

e약은요에 이미 있는 품목(_rawdata/drugs.json)은 페이지를 만들지 않고 기존 /drug/ 페이지로 연결한다.
입력: _rawdata/permit.json.xz(fetch_permit.py), _rawdata/drugs.json, _rawdata/prices_active.json
사용: python scripts/build_permit_site.py   (배포 워크플로가 Jekyll 빌드 전에 실행)"""
import sys, json, shutil, hashlib, collections, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_price_site import (ROOT, RAW, BASE, AD, esc, q, ymd, slugify, norm_name, table, layout,
                              load, load_permit, permit_slug)

OUT = ROOT / "permit"
WRITTEN = []
PER_LIST = 200


def write(path, text, prio="0.5", sitemap=True):
    f = ROOT / path.strip("/") / "index.html"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    if sitemap:
        WRITTEN.append((path, prio))


def paras(lines):
    out = []
    for x in lines:
        if x.startswith("# "):
            out.append("<h3>%s</h3>" % esc(x[2:]))
        else:
            out.append("<p>%s</p>" % esc(x))
    return "".join(out)


def ingr_text(r, n=3):
    if not r["ingr"]:
        return ""
    s = ", ".join(r["ingr"][:n])
    return s + (" 등 %d종" % len(r["ingr"]) if len(r["ingr"]) > n else "")


def brand(name):
    b = name.split("(")[0].strip()
    return b or name


def chips(items):
    return '<div class="chips">%s</div>' % "".join('<a class="chip" href="%s">%s</a>' % (u, esc(n)) for n, u in items)


def pager(base, n, total):
    if total <= 1:
        return ""
    lo, hi = max(1, n - 4), min(total, n + 4)
    items = [(("[%d]" % i) if i == n else str(i), base if i == 1 else "%s%d/" % (base, i))
             for i in sorted({1, total, *range(lo, hi + 1)})]
    return chips(items)


def main():
    t0 = time.time()
    if OUT.exists():
        shutil.rmtree(OUT)
    for f in ROOT.glob("sitemap-permit-*.xml"):
        f.unlink()
    OUT.mkdir()
    rows = load_permit()
    drugs = json.load(open(RAW / "drugs.json", encoding="utf-8"))
    easy = {str(d["itemSeq"]): d["slug"] for d in drugs}

    # 약 가격 페이지 연결용
    prods, _ = load()
    price_of = {}
    for p in sorted(prods, key=lambda p: p["price"]):
        p["slug"] = slugify(p["brand"]) + "-" + p["id"].lower()      # build_price_site 와 같은 주소
        price_of.setdefault(norm_name(p["brand"]), p)

    for r in rows:
        r["url"] = "/drug/%s/" % easy[r["seq"]] if r["seq"] in easy else "/permit/%s/" % permit_slug(r)
        r["own"] = r["seq"] not in easy

    # 주성분 묶음 / 제조사 묶음
    groups = collections.defaultdict(list)
    for r in rows:
        if r["ingr"]:
            groups[tuple(sorted(set(r["ingr"])))].append(r)
    gslug = {}
    for k, lst in groups.items():
        lst.sort(key=lambda r: (r["name"], r["seq"]))
        if len(lst) >= 2:
            gslug[k] = slugify("-".join(k), 40) + "-" + hashlib.md5("|".join(k).encode("utf-8")).hexdigest()[:6]
    makers = collections.defaultdict(list)
    for r in rows:
        if r["maker"]:
            makers[r["maker"]].append(r)
    mslug = {m: slugify(m, 40) for m, lst in makers.items() if len(lst) >= 5}

    own = [r for r in rows if r["own"]]
    own.sort(key=lambda r: (r["name"], r["seq"]))
    titles = collections.Counter((brand(r["name"]), r["maker"]) for r in own)
    for r in own:
        key = tuple(sorted(set(r["ingr"])))
        peers = groups.get(key, [])
        name, b = r["name"], brand(r["name"])
        otc = r["otc"] or "의약품"
        itxt = ingr_text(r)
        amount = ""
        if len(r["mat"]) == 1 and r["mat"][0][1]:
            amount = " %s%s" % (r["mat"][0][1], r["mat"][0][2])
        lead = "<b>%s</b>은(는) %s의 %s" % (esc(name), esc(r["maker"]), esc(otc))
        lead += ("으로 %s 식약처 허가를 받았습니다." % ymd(r["date"])) if ymd(r["date"]) else "입니다."
        if itxt:
            lead += " 주성분은 <b>%s</b>%s입니다." % (esc(itxt), esc(amount))
        if r["chart"]:
            lead += " 성상: %s." % esc(r["chart"].rstrip(".")[:120])
        if len(peers) > 1:
            lead += " 주성분 구성이 같은 허가 제품은 %d개입니다." % len(peers)

        sec = []
        if r["ee"]:
            sec.append('<h2 class="group-title">✅ 효능·효과</h2>' + paras(r["ee"]))
        if r["ud"]:
            sec.append('<h2 class="group-title">📋 용법·용량</h2>' + paras(r["ud"]))
        if r["nb"]:
            sec.append('<h2 class="group-title">⚠️ 사용상 주의사항%s</h2>' % (" (앞부분)" if r["nb_cut"] else "") + paras(r["nb"]))
        official = "https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=%s" % r["seq"]
        sec.append('<p class="lead"><a href="%s" target="_blank" rel="noopener">식약처 의약품안전나라에서 허가사항 전문 보기 →</a></p>' % official)

        if r["mat"]:
            sec.append('<h2 class="group-title">🧪 성분과 분량</h2>' + table(
                ["성분", "분량", "기준"], [[esc(m[0]), esc((m[1] + " " + m[2]).strip() or "-"), esc(m[3] or "-")] for m in r["mat"]], (1,)))
        info = [["제품명", esc(name)], ["업체", esc(r["maker"])], ["구분", esc(otc)], ["허가일", ymd(r["date"]) or "-"]]
        for label, v in (("영문명", r["eng"]), ("위탁제조", r["consign"]), ("저장방법", r["store"]), ("유효기간", r["valid"]),
                         ("포장단위", r["pack"]), ("ATC 코드", r["atc"]), ("신약 구분", r["newdrug"])):
            if v:
                info.append([label, esc(v)])
        if r["rare"] == "Y":
            info.append(["희귀의약품", "예"])
        sec.append('<h2 class="group-title">ℹ️ 제품 정보</h2>' + table(["항목", "내용"], info))
        if r["add"]:
            sec.append('<p class="note">첨가제: %s</p>' % esc(", ".join(r["add"])))

        p = price_of.get(norm_name(name))
        if p:
            sec.append('<p class="lead"><a href="/price/drug/%s/">💰 %s 건강보험 약가와 같은 성분 약 가격 비교 →</a></p>' % (p["slug"], esc(p["brand"])))
        if len(peers) > 1:
            i = next(n for n, x in enumerate(peers) if x is r)
            near = [peers[(i + d) % len(peers)] for d in range(1, min(len(peers), 9))]
            sec.append('<h2 class="group-title">🔁 주성분이 같은 다른 제품</h2>' + table(
                ["제품", "업체", "구분"], [['<a href="%s">%s</a>' % (x["url"], esc(x["name"])), esc(x["maker"]), esc(x["otc"])] for x in near]))
        links = []
        if key in gslug:
            links.append(("같은 주성분 %d개 전체" % len(peers), "/permit/ingredient/%s/" % gslug[key]))
        if r["maker"] in mslug:
            links.append(("%s 제품 목록" % r["maker"], "/permit/maker/%s/" % mslug[r["maker"]]))
        links.append(("허가 의약품 검색", "/permit/"))
        sec.append(chips(links))
        sec.append('<div class="note-box">이 내용은 식품의약품안전처 의약품 허가정보를 옮긴 것입니다. 허가사항은 바뀔 수 있으며, 복용·투여 여부와 용량은 반드시 의사·약사와 상담해 결정하세요.</div>')

        body = '<div class="page-head"><h1>%s 효능·용법·주의사항</h1><p>%s · %s</p></div><p class="lead">%s</p>%s%s' % (
            esc(b), esc(r["maker"]), esc(otc), lead, AD, "".join(sec))
        how = {"전문의약품": "네. 전문의약품이라 의사의 처방이 필요합니다.", "일반의약품": "아니요. 일반의약품이라 처방 없이 약국에서 살 수 있습니다."}.get(r["otc"])
        faq = []
        if how:
            faq.append(("%s은(는) 처방전이 필요한가요?" % b, how))
        if r["store"]:
            faq.append(("%s 보관 방법은?" % b, "%s입니다.%s" % (r["store"], (" 유효기간은 %s입니다." % r["valid"]) if r["valid"] else "")))
        desc = "%s(%s) 효능·효과, 용법·용량, 주의사항. 주성분 %s. %s" % (b, r["maker"], itxt or "-", " ".join(x for x in r["ee"] if not x.startswith("# "))[:70])
        path = r["url"]
        write(path, layout(path, "%s 효능·용법·주의사항 (%s)" % (b if titles[(b, r["maker"])] == 1 else name, r["maker"]), desc[:155], body, faq,
                           [("홈", "/"), ("허가 의약품", "/permit/"), (b, path)]))

    # ── 주성분 페이지 ──
    for key, slug in gslug.items():
        lst = groups[key]
        title = ", ".join(key[:3]) + (" 등" if len(key) > 3 else "")
        n_rx = sum(1 for r in lst if r["otc"] == "전문의약품")
        n_mk = len({r["maker"] for r in lst})
        total = (len(lst) + PER_LIST - 1) // PER_LIST
        base = "/permit/ingredient/%s/" % slug
        ee = next((r["ee"] for r in lst if r["ee"]), [])
        for n in range(1, total + 1):
            part = lst[(n - 1) * PER_LIST: n * PER_LIST]
            path = base if n == 1 else "%s%d/" % (base, n)
            body = '<div class="page-head"><h1>%s 성분 의약품 %d개%s</h1><p>업체 %d곳 · 전문 %d개 · 일반 %d개</p></div>' % (
                esc(title), len(lst), "" if n == 1 else " (%d쪽)" % n, n_mk, n_rx, len(lst) - n_rx)
            body += '<p class="lead">주성분 구성이 <b>%s</b>인 국내 허가 의약품은 %d개이며 %d개 업체가 허가를 갖고 있습니다.</p>' % (esc(title), len(lst), n_mk)
            body += AD + table(["제품", "업체", "구분", "허가일"], [['<a href="%s">%s</a>' % (r["url"], esc(r["name"])), esc(r["maker"]), esc(r["otc"]), ymd(r["date"]) or "-"] for r in part])
            if n == 1 and ee:
                body += '<h2 class="group-title">✅ 효능·효과 (%s 기준)</h2>' % esc(brand(next(r for r in lst if r["ee"])["name"])) + paras(ee)
            body += pager(base, n, total)
            write(path, layout(path, "%s 성분 약 %d개 — 제품명·업체 목록%s" % (title, len(lst), "" if n == 1 else " %d쪽" % n),
                               "%s 성분 국내 허가 의약품 %d개의 제품명, 업체, 전문·일반 구분, 허가일." % (title, len(lst)), body, None,
                               [("홈", "/"), ("허가 의약품", "/permit/"), (title, base)]))

    # ── 제조사 페이지 ──
    for m, slug in mslug.items():
        lst = sorted(makers[m], key=lambda r: (r["name"], r["seq"]))
        total = (len(lst) + PER_LIST - 1) // PER_LIST
        base = "/permit/maker/%s/" % slug
        n_rx = sum(1 for r in lst if r["otc"] == "전문의약품")
        for n in range(1, total + 1):
            part = lst[(n - 1) * PER_LIST: n * PER_LIST]
            path = base if n == 1 else "%s%d/" % (base, n)
            body = '<div class="page-head"><h1>%s 허가 의약품 %d개%s</h1><p>전문 %d개 · 일반 %d개</p></div>' % (
                esc(m), len(lst), "" if n == 1 else " (%d쪽)" % n, n_rx, len(lst) - n_rx)
            body += AD + table(["제품", "주성분", "구분", "허가일"], [['<a href="%s">%s</a>' % (r["url"], esc(r["name"])), esc(ingr_text(r, 2)), esc(r["otc"]), ymd(r["date"]) or "-"] for r in part])
            body += pager(base, n, total)
            write(path, layout(path, "%s 의약품 목록 %d개%s" % (m, len(lst), "" if n == 1 else " %d쪽" % n),
                               "%s의 식약처 허가 의약품 %d개 목록. 제품명, 주성분, 전문·일반 구분, 허가일." % (m, len(lst)), body, None,
                               [("홈", "/"), ("허가 의약품", "/permit/"), (m, base)]))

    # ── 전체 목록 ──
    total = (len(own) + PER_LIST - 1) // PER_LIST
    for n in range(1, total + 1):
        part = own[(n - 1) * PER_LIST: n * PER_LIST]
        path = "/permit/list/" if n == 1 else "/permit/list/%d/" % n
        body = '<div class="page-head"><h1>허가 의약품 전체 목록 (%d/%d쪽)</h1><p>제품명 가나다순</p></div>' % (n, total)
        body += table(["제품", "업체", "구분"], [['<a href="%s">%s</a>' % (r["url"], esc(r["name"])), esc(r["maker"]), esc(r["otc"])] for r in part])
        body += pager("/permit/list/", n, total)
        write(path, layout(path, "허가 의약품 목록 %d쪽 — %s ~ %s" % (n, brand(part[0]["name"])[:20], brand(part[-1]["name"])[:20]),
                           "식약처 허가 의약품 목록 %d쪽. 제품명 가나다순." % n, body, None,
                           [("홈", "/"), ("허가 의약품", "/permit/"), ("전체 목록", "/permit/list/")]), "0.4")

    # ── 허브·검색 ──
    pop = sorted(gslug, key=lambda k: -len(groups[k]))[:60]
    topm = sorted(mslug, key=lambda m: -len(makers[m]))[:40]
    body = """<div class="page-head"><h1>허가 의약품 검색 — 전문·일반의약품 %s개</h1><p>식품의약품안전처 의약품 허가정보</p></div>
<div class="hero-search"><input id="rq" type="search" placeholder="약 이름을 2글자 이상 입력하세요" autocomplete="off"><div class="sr-list" id="rsr"></div></div>
<p class="lead">처방받은 <b>전문의약품</b>까지 제품명으로 찾아 효능·용법·주의사항과 성분을 확인하세요. 허가가 유지되고 있는 완제의약품 %s개를 담았고, 같은 주성분 제품과 건강보험 약가를 함께 연결합니다.</p>
%s<h2 class="group-title">🔥 제품이 많은 주성분</h2>%s<h2 class="group-title">🏭 업체별</h2>%s
<p class="lead"><a href="/permit/list/">전체 목록 가나다순 보기 →</a></p>
<div class="note-box">허가사항은 바뀔 수 있습니다. 복약은 의사·약사와 상담하세요.</div>
<script>
(function(){var i=document.getElementById('rq'),o=document.getElementById('rsr'),d=null,l=null;
function n(s){return s.toLowerCase().replace(/\\s+/g,'')}
function r(){var v=n(i.value);o.innerHTML='';if(v.length<2||!d)return;var c=0;for(var k=0;k<d.length&&c<30;k++){if(n(d[k][0]).indexOf(v)>=0){var a=document.createElement('a');a.href=d[k][2];a.textContent=d[k][0]+' · '+d[k][1];a.style.display='block';a.style.padding='8px 4px';o.appendChild(a);c++}}if(!c)o.textContent='검색 결과가 없습니다.'}
i.addEventListener('input',function(){if(!l)l=fetch('/permit/search.json').then(function(x){return x.json()}).then(function(x){d=x;r()});r()})})();
</script>""" % (format(len(rows), ","), format(len(rows), ","), AD, chips([("%s (%d)" % (", ".join(k[:2]), len(groups[k])), "/permit/ingredient/%s/" % gslug[k]) for k in pop]),
                chips([("%s (%d)" % (m, len(makers[m])), "/permit/maker/%s/" % mslug[m]) for m in topm]))
    faq = [("전문의약품 정보도 볼 수 있나요?", "네. 처방이 필요한 전문의약품의 허가사항도 제품명으로 검색해 볼 수 있습니다."),
           ("처방받은 약의 주의사항은 어디서 확인하나요?", "약 이름을 검색하면 효능·용법·주의사항 요약과 식약처 허가사항 전문 링크가 나옵니다.")]
    write("/permit/", layout("/permit/", "허가 의약품 검색 — 전문의약품 효능·용법·주의사항", "전문·일반의약품 %s개의 효능, 용법, 주의사항, 성분을 제품명으로 검색하세요." % format(len(rows), ","),
                             body, faq, [("홈", "/"), ("허가 의약품", "/permit/")], coupang=True), "0.9")
    (OUT / "search.json").write_text(json.dumps([[r["name"], r["maker"], r["url"]] for r in rows], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    today = time.strftime("%Y-%m-%d")
    for n in range(0, len(WRITTEN), 40000):
        urls = "".join("<url><loc>%s%s</loc><lastmod>%s</lastmod><priority>%s</priority></url>" % (BASE, q(p), today, pr) for p, pr in WRITTEN[n:n + 40000])
        (ROOT / ("sitemap-permit-%d.xml" % (n // 40000 + 1))).write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</urlset>\n' % urls, encoding="utf-8")
    print("허가품목", len(rows), "새 약 페이지", len(own), "주성분", len(gslug), "업체", len(mslug), "총 페이지", len(WRITTEN), "elapsed", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
