#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""의약품 제품 허가정보(15095677) 상세 → _rawdata/permit.json.xz

허가가 살아 있는 완제의약품만 담고, 긴 문서(효능·용법·주의사항)는 앞부분만 남긴다.
사업자등록번호 등 화면에 쓰지 않는 값은 저장하지 않는다.
사용: python scripts/fetch_permit.py   (환경변수 DATA_GO_KR_API_KEY)
"""
import os, re, sys, json, lzma, time, html, pathlib, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

sys.stdout.reconfigure(encoding="utf-8")
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "_rawdata" / "permit.json.xz"
URL = "https://apis.data.go.kr/1471000/DrugPrdtPrmsnInfoService08/getDrugPrdtPrmsnDtlInq08"
CAP = {"ee": 900, "ud": 1200, "nb": 1800}
KEY = os.environ.get("DATA_GO_KR_API_KEY") or sys.exit("환경변수 DATA_GO_KR_API_KEY 가 필요합니다.")


def page(p):
    q = urllib.parse.urlencode(dict(serviceKey=KEY, type="json", pageNo=p, numOfRows=100))
    last = ""
    for i in range(8):
        try:
            raw = urllib.request.urlopen(URL + "?" + q, timeout=120).read().decode("utf-8", "replace")
            body = json.loads(raw)["body"]
            return int(body["totalCount"]), body["items"]
        except Exception as e:                      # 시간 초과·초당 한도·깨진 응답은 다시
            last = type(e).__name__
            time.sleep(3 * (i + 1))
    raise RuntimeError("page %d 실패 (%s)" % (p, last))


def clean(s):
    s = html.unescape(html.unescape(s or ""))
    s = re.sub(r"</(tr|p|div)>|<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</t[dh]>", " ", s, flags=re.I)
    s = re.sub(r"</?[A-Za-z][^<>]*>", "", s)
    s = re.sub(r"[ \t\xa0]+", " ", s)
    return "\n".join(x.strip() for x in s.split("\n") if x.strip())


def doc_lines(xml):
    """DOC XML → 문단 목록. 절·항 제목은 '# ' 를 붙인다."""
    if not xml:
        return []
    try:
        root = ET.fromstring(xml.encode("utf-8"))
    except ET.ParseError:
        return clean(xml).split("\n")
    out = []
    for el in root.iter():
        if el.tag in ("SECTION", "ARTICLE"):
            t = clean(el.get("title"))
            if t:
                out.append("# " + t)
        elif el.tag == "PARAGRAPH":
            out += [x for x in clean("".join(el.itertext())).split("\n") if x]
    return out


def cut(lines, cap):
    out, n = [], 0
    for x in lines:
        if n + len(x) > cap:
            if cap - n > 80:
                out.append(x[: cap - n].rstrip() + "…")
            return out, True
        out.append(x)
        n += len(x)
    return out, False


def names(s):
    return [re.sub(r"^\[[A-Z]?\d+\]", "", x).strip() for x in (s or "").split("|") if x.strip()]


def materials(s):
    """'총량 : …|성분명 : …|분량 : …|단위 : …' 반복 → [[성분, 분량, 단위, 총량]]"""
    out = []
    for block in (s or "").split(";"):
        d = {}
        for part in block.split("|"):
            k, _, v = part.partition(":")
            d[k.strip()] = v.strip()
        if d.get("성분명"):
            row = [d["성분명"], d.get("분량", ""), d.get("단위", ""), d.get("총량", "")]
            if row not in out:
                out.append(row)
    return out[:25]


def slim(x):
    if x.get("CANCEL_NAME") != "정상" or x.get("MAKE_MATERIAL_FLAG") != "완제의약품":
        return None
    name = (x.get("ITEM_NAME") or "").strip()
    if not name or "수출" in name:
        return None
    r = dict(seq=x["ITEM_SEQ"], name=name, maker=(x.get("ENTP_NAME") or "").strip(), date=x.get("ITEM_PERMIT_DATE") or "",
             otc=x.get("ETC_OTC_CODE") or "", eng=x.get("ITEM_ENG_NAME") or "", chart=clean(x.get("CHART")),
             mat=materials(x.get("MATERIAL_NAME")), ingr=names(x.get("MAIN_ITEM_INGR")), add=names(x.get("INGR_NAME"))[:30],
             store=(x.get("STORAGE_METHOD") or "").strip(), valid=(x.get("VALID_TERM") or "").strip(),
             pack=(x.get("PACK_UNIT") or "").strip()[:200], atc=x.get("ATC_CODE") or "", newdrug=x.get("NEWDRUG_CLASS_NAME") or "",
             rare=x.get("RARE_DRUG_YN") or "", consign=(x.get("CNSGN_MANUF") or "").strip(), changed=x.get("CHANGE_DATE") or "",
             induty=x.get("INDUTY_TYPE") or "")
    for k, f in (("ee", "EE_DOC_DATA"), ("ud", "UD_DOC_DATA"), ("nb", "NB_DOC_DATA")):
        r[k], r[k + "_cut"] = cut(doc_lines(x.get(f)), CAP[k])
    return r


def main():
    t0 = time.time()
    total, items = page(1)
    last = (total + 99) // 100
    rows = [r for r in map(slim, items) if r]
    seen = len(items)
    with ThreadPoolExecutor(4) as ex:
        for i, (_, its) in enumerate(ex.map(page, range(2, last + 1)), 2):
            seen += len(its)
            rows += [r for r in map(slim, its) if r]
            if i % 25 == 0:
                print("page %d/%d, 담은 것 %d, %ds" % (i, last, len(rows), time.time() - t0), flush=True)
    if seen < total * 0.98:
        raise SystemExit("부족 %d/%d" % (seen, total))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_bytes(lzma.compress(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), preset=6))
    print("저장 %d건 / 전체 %d건, %.1fMB, %ds" % (len(rows), total, OUT.stat().st_size / 1e6, time.time() - t0))


if __name__ == "__main__":
    main()
