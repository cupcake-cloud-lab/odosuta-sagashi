#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""おどスタさがし公開用：BUZZ・ノアスタジオ・studio worcleの空き状況を取得して availability.json を作る。

- 対象は今後14日分（JSTの今日から13日後まで）
- BUZZ: 店舗×日付ページ（1ページに7日分が入っている）を店舗単位で取得し、30分枠の空きを抽出
- ノア: 公式チャートAPI（Chart/schedule、1回で月〜日の1週間分）をスタジオ単位で取得
- worcle: 店舗ページに埋め込まれた予約JSON（id="mydata"、1ページで1か月分）を店舗×月単位で取得
- 取得は直列・間隔を空けて低負荷に。429/403が出たブランドはその回の取得を止め、前回データを残す（迂回しない）
- 取得できなかった部屋・日はデータに入れない＝サイト側で「未確認」扱い（空きありと断定しない）
- 値は48文字（0:00〜23:30の30分枠）: '0'=空き / '1'=予約済み / '-'=確認できない枠。"N"は予約受付前。
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (compatible; odosuta-availability/1.0)"}
DELAY = 0.7
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "availability.json")
DAYS = 14

BUZZ_MAP = {
    "BUZZ新宿西口 1st": ["shinjuku7", "1st"],
    "BUZZ新宿4丁目 1スタジオ": ["shinjuku3", "1スタジオ"],
    "BUZZ新宿4丁目 2スタジオ": ["shinjuku3", "2スタジオ"],
    "BUZZ新宿 Aスタジオ": ["shinjuku", "Aスタジオ"],
    "BUZZ高田馬場2丁目 201st": ["takadanobaba2", "201 st"],
    "BUZZ高田馬場2丁目 101st": ["takadanobaba2", "101 st"],
    "BUZZ池袋西口PARK Sst": ["ikebukuro6", "Sst"],
    "BUZZ池袋本店 1st": ["ikebukuro4", "1 st"],
    "BUZZ池袋本店 3st": ["ikebukuro4", "3 st"],
    "BUZZ渋谷宮下PARK Ast": ["shibuya5", "Ast"],
    "BUZZ渋谷宮下PARK Bst": ["shibuya5", "Bst"],
    "BUZZ渋谷東口SQUARE Ast": ["shibuya3", "A st"],
    "BUZZ渋谷東口SQUARE Est": ["shibuya3", "E st"],
    "BUZZ渋谷東口SQUARE Cst（ラココ）": ["shibuya3", "C st (ラココ)"],
    "BUZZ新宿 Bスタジオ": ["shinjuku", "Bスタジオ"],
    "BUZZ新宿4丁目 3スタジオ": ["shinjuku3", "3スタジオ"],
    "BUZZ新宿4丁目 4スタジオ": ["shinjuku3", "4スタジオ"],
    "BUZZ新宿西口 2st": ["shinjuku7", "2st"],
    "BUZZ新宿西口 3st": ["shinjuku7", "3st"],
    "BUZZ新宿西口 4st": ["shinjuku7", "4st"],
    "BUZZ新宿西口 5st": ["shinjuku7", "5st"],
    "BUZZ新宿西口 6st": ["shinjuku7", "6st"],
    "BUZZ高田馬場2丁目 102st": ["takadanobaba2", "102 st"],
    "BUZZ高田馬場2丁目 301st": ["takadanobaba2", "301 st"],
    "BUZZ高田馬場2丁目 302st": ["takadanobaba2", "302 st"],
    "BUZZ池袋本店 2st": ["ikebukuro4", "2 st"],
    "BUZZ池袋本店 4st": ["ikebukuro4", "4 st"],
    "BUZZ池袋本店 5st": ["ikebukuro4", "5 st"],
    "BUZZ池袋本店 6st": ["ikebukuro4", "6 st"],
    "BUZZ渋谷宮下PARK Cst": ["shibuya5", "Cst"],
    "BUZZ渋谷東口SQUARE Bst": ["shibuya3", "B st"],
    "BUZZ渋谷東口SQUARE Dst": ["shibuya3", "D st"],
    "BUZZ渋谷東口SQUARE Fst": ["shibuya3", "F st"],
    "BUZZ渋谷東口SQUARE Gst": ["shibuya3", "G st"],
    "BUZZ渋谷東口SQUARE Hst": ["shibuya3", "H st"],
    "BUZZ池袋西口PARK Dst": ["ikebukuro6", "D st"],
    "BUZZ池袋西口PARK Est": ["ikebukuro6", "E st"],
    "BUZZ池袋西口PARK Fst": ["ikebukuro6", "F st"],
    "BUZZ池袋西口PARK Gst": ["ikebukuro6", "G st"],
    "BUZZ新宿駅前 Ast": ["shinjuku6", "Ast"],
    "BUZZ新宿駅前 Bst": ["shinjuku6", "Bst"],
    "BUZZ新宿駅前 Cst": ["shinjuku6", "Cst"],
    "BUZZ新宿駅前 Dst": ["shinjuku6", "Dst"],
    "BUZZ新宿コンシェルジュ 1スタジオ": ["shinjuku4", "1スタジオ"],
    "BUZZ新宿ハウス 1Fスタジオ": ["shinjuku2", "1Fスタジオ"],
    "BUZZ新宿ハウス 2Fスタジオ": ["shinjuku2", "2Fスタジオ"],
    "BUZZ大久保 1st": ["okubo", "1st"],
    "BUZZ東新宿 1st": ["shinjuku5", "1st"],
    "BUZZ東新宿 2st": ["shinjuku5", "2st"],
    "BUZZ高田馬場 1スタジオ": ["takadanobaba", "1スタジオ"],
    "BUZZ高田馬場 2スタジオ": ["takadanobaba", "2スタジオ"],
    "BUZZ高田馬場 3スタジオ": ["takadanobaba", "3スタジオ"],
    "BUZZ池袋サンシャイン B1st": ["ikebukuro7", "B1 st"],
    "BUZZ池袋サンシャイン 1Ast": ["ikebukuro7", "1A st"],
    "BUZZ池袋サンシャイン 1Bst": ["ikebukuro7", "1B st"],
    "BUZZ池袋サンシャイン 2Ast": ["ikebukuro7", "2A st"],
    "BUZZ池袋サンシャイン 3Ast": ["ikebukuro7", "3A st"],
    "BUZZ池袋サンシャイン 4Ast": ["ikebukuro7", "4A st"],
    "BUZZ池袋サンシャイン 2Bst": ["ikebukuro7", "2B st"],
    "BUZZ池袋サンシャイン 3Bst": ["ikebukuro7", "3B st"],
    "BUZZ池袋サンシャイン 4Bst": ["ikebukuro7", "4B st"],
    "BUZZ池袋サンシャイン 2Cst": ["ikebukuro7", "2C st"],
    "BUZZ池袋サンシャイン 4Cst": ["ikebukuro7", "4C st"],
    "BUZZ池袋サンシャイン 3Cst": ["ikebukuro7", "3C st"],
    "BUZZ池袋サンシャイン 5Ast": ["ikebukuro7", "5A st"],
    "BUZZ池袋サンシャイン 5Bst": ["ikebukuro7", "5B st"],
    "BUZZ池袋サンシャイン 6Ast": ["ikebukuro7", "6A st"],
    "BUZZ池袋サンシャイン 6Bst": ["ikebukuro7", "6B st"],
    "BUZZ南池袋 1st": ["ikebukuro8", "1st"],
    "BUZZ南池袋 2st": ["ikebukuro8", "2st"],
    "BUZZ南池袋 3st": ["ikebukuro8", "3st"],
    "BUZZ南池袋 4st": ["ikebukuro8", "4st"],
    "BUZZ南池袋 5st": ["ikebukuro8", "5st"],
    "BUZZ南池袋 6st": ["ikebukuro8", "6st"],
    "BUZZ南池袋 7st": ["ikebukuro8", "7st"],
    "BUZZ南池袋 8st": ["ikebukuro8", "8st"],
    "BUZZ南池袋 9st": ["ikebukuro8", "9st"],
    "BUZZ南池袋 10st": ["ikebukuro8", "10st"],
    "BUZZ南池袋 11st": ["ikebukuro8", "11st"],
    "BUZZ池袋西口タワー 101st": ["ikebukuro3", "101st"],
    "BUZZ池袋西口タワー 102st": ["ikebukuro3", "102st"],
    "BUZZ池袋西口タワー 201st": ["ikebukuro3", "201st"],
    "BUZZ池袋西口タワー 202st": ["ikebukuro3", "202st"],
    "BUZZ池袋西口タワー 203st": ["ikebukuro3", "203st"],
    "BUZZ池袋西口タワー 301st": ["ikebukuro3", "301st"],
    "BUZZ池袋西口タワー 302st": ["ikebukuro3", "302st"],
    "BUZZ池袋西口タワー 303st": ["ikebukuro3", "303st"],
    "BUZZ池袋西口タワー 401st": ["ikebukuro3", "401st"],
    "BUZZ池袋西口タワー 402st": ["ikebukuro3", "402st"],
    "BUZZ池袋西口タワー 403st": ["ikebukuro3", "403st"],
    "BUZZ池袋西口タワー 501st": ["ikebukuro3", "501st"],
    "BUZZ池袋西口タワー 502st": ["ikebukuro3", "502st"],
    "BUZZ池袋東口BASE 1スタジオ": ["ikebukuro5", "1スタジオ"],
    "BUZZ池袋東口BASE 2スタジオ": ["ikebukuro5", "2スタジオ"],
    "BUZZ池袋東口BASE 3スタジオ": ["ikebukuro5", "3スタジオ"],
    "BUZZ渋谷 B101スタジオ": ["shibuya", "B101スタジオ"],
    "BUZZ渋谷 B102スタジオ": ["shibuya", "B102スタジオ"],
    "BUZZ渋谷 101スタジオ": ["shibuya", "101スタジオ"],
    "BUZZ渋谷 102スタジオ": ["shibuya", "102スタジオ"],
    "BUZZ渋谷 103スタジオ": ["shibuya", "103スタジオ"],
    "BUZZ渋谷 201スタジオ": ["shibuya", "201スタジオ"],
    "BUZZ渋谷 202スタジオ": ["shibuya", "202スタジオ"],
    "BUZZ渋谷 203スタジオ": ["shibuya", "203スタジオ"],
    "BUZZ渋谷 301スタジオ": ["shibuya", "301スタジオ"],
    "BUZZ渋谷 302スタジオ": ["shibuya", "302スタジオ"],
    "BUZZ渋谷 303スタジオ": ["shibuya", "303スタジオ"],
    "BUZZ渋谷MARKCITY 1Ast": ["shibuya4", "1A st"],
    "BUZZ渋谷MARKCITY 1Bst": ["shibuya4", "1B st"],
    "BUZZ渋谷MARKCITY 2Ast": ["shibuya4", "2A st"],
    "BUZZ渋谷MARKCITY 2Bst": ["shibuya4", "2B st"],
    "BUZZ渋谷MARKCITY 2Cst": ["shibuya4", "2C st"],
    "BUZZ渋谷MARKCITY 3Ast": ["shibuya4", "3A st"],
    "BUZZ渋谷MARKCITY 3Bst": ["shibuya4", "3B st"],
    "BUZZ渋谷TOWER 2-1st": ["shibuya6", "2-1st"],
    "BUZZ渋谷TOWER 2-2st": ["shibuya6", "2-2st"],
    "BUZZ渋谷TOWER 2-3st": ["shibuya6", "2-3st"],
    "BUZZ渋谷TOWER 2-4st": ["shibuya6", "2-4st"],
    "BUZZ渋谷TOWER 3-1st": ["shibuya6", "3-1st"],
    "BUZZ渋谷TOWER 3-2st": ["shibuya6", "3-2st"],
    "BUZZ渋谷TOWER 4-1st": ["shibuya6", "4-1st"],
    "BUZZ渋谷TOWER 5-1st": ["shibuya6", "5-1st"],
    "BUZZ渋谷TOWER 4-2st": ["shibuya6", "4-2st"],
    "BUZZ渋谷TOWER 5-2st": ["shibuya6", "5-2st"],
    "BUZZ渋谷TOWER 3-3st": ["shibuya6", "3-3st"],
    "BUZZ渋谷TOWER 4-3st": ["shibuya6", "4-3st"],
    "BUZZ渋谷TOWER 5-3st": ["shibuya6", "5-3st"],
    "BUZZ渋谷TOWER 3-4st": ["shibuya6", "3-4st"],
    "BUZZ渋谷TOWER 4-4st": ["shibuya6", "4-4st"],
    "BUZZ渋谷TOWER 5-4st": ["shibuya6", "5-4st"],
    "BUZZ渋谷TOWER 6-2st": ["shibuya6", "6-2st"],
    "BUZZ渋谷TOWER 7-2st": ["shibuya6", "7-2st"],
    "BUZZ渋谷TOWER 6-1st": ["shibuya6", "6-1st"],
    "BUZZ渋谷TOWER 7-1st": ["shibuya6", "7-1st"],
}
NOAH_MAP = {
    "318": "ノアスタジオ新宿1号 Est",
    "319": "ノアスタジオ新宿1号 Dst",
    "2982": "ノアスタジオ新宿1号 7Ast",
    "2984": "ノアスタジオ新宿1号 7Bst",
    "3042": "ノアスタジオ新宿1号 5Ast",
    "3043": "ノアスタジオ新宿1号 5Bst",
    "322": "ノアスタジオ新宿1号 M2st",
    "325": "ノアスタジオ新宿1号 S6st",
    "327": "ノアスタジオ新宿1号 S3st",
    "328": "ノアスタジオ新宿1号 S2st",
    "320": "ノアスタジオ新宿1号 L2st",
    "321": "ノアスタジオ新宿1号 L1st",
    "323": "ノアスタジオ新宿1号 M1st",
    "324": "ノアスタジオ新宿1号 S7st",
    "326": "ノアスタジオ新宿1号 S5st",
    "329": "ノアスタジオ新宿1号 S1st",
    "330": "ノアスタジオ新宿1号 2Cst",
    "331": "ノアスタジオ新宿1号 2Bst",
    "332": "ノアスタジオ新宿1号 2Ast",
    "317": "ノアスタジオ新宿1号 L4st",
    "316": "ノアスタジオ新宿1号 L3st",
    "315": "ノアスタジオ新宿1号 S8st",
    "3100": "ノアスタジオ新宿2号 2st",
    "3102": "ノアスタジオ新宿2号 4Bst",
    "3104": "ノアスタジオ新宿2号 4Ast",
    "3105": "ノアスタジオ新宿2号 3st",
    "3183": "ノアスタジオ池袋 S4st",
    "3194": "ノアスタジオ池袋 S3st",
    "3187": "ノアスタジオ池袋 M1st",
    "3189": "ノアスタジオ池袋 L2st",
    "3190": "ノアスタジオ池袋 L4st",
    "3206": "ノアスタジオ池袋 S5st",
    "3207": "ノアスタジオ池袋 M4st",
    "3186": "ノアスタジオ池袋 M3st",
    "3188": "ノアスタジオ池袋 L5st",
    "3191": "ノアスタジオ池袋 L6st",
    "3196": "ノアスタジオ池袋 S1st",
    "3197": "ノアスタジオ池袋 S2st",
    "3199": "ノアスタジオ池袋 M2st",
    "3200": "ノアスタジオ池袋 L3st",
    "3201": "ノアスタジオ池袋 L1st",
    "3210": "ノアスタジオ池袋 S6st",
    "3209": "ノアスタジオ池袋 S8st",
    "3208": "ノアスタジオ池袋 S7st",
    "3198": "ノアスタジオ池袋 M5st",
}


class BrandAbort(Exception):
    """429/403など、そのブランドの取得をその回は止めるべき事態。"""


def http_get(url):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            if res.status in (429, 403):
                raise BrandAbort(f"{res.status} {url}")
            return res.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (429, 403):
            raise BrandAbort(f"{e.code} {url}")
        raise


def dstr(d):
    return d.strftime("%Y-%m-%d")


# ---------------- BUZZ ----------------

def fetch_buzz_shop(shop, date_s):
    """1店舗1ページを取得し、部屋名 -> {日付: {時刻: 0/1}} と予約受付max日を返す。失敗時は None。"""
    try:
        html = http_get(f"https://buzz-st.com/{shop}/{date_s}")
    except BrandAbort:
        raise
    except Exception:
        return None
    m = re.search(r'id="SelectionDate"[^>]*max="(\d{4}-\d{2}-\d{2})"', html)
    max_date = m.group(1) if m else None
    am = re.search(r"var StudioArray = (\[.*?\]);", html, re.S)
    if not am:
        return None
    try:
        studio_array = json.loads(am.group(1))
    except Exception:
        return None
    rooms = {}
    for st in studio_array:
        im = re.search(r"\b" + str(st["id"]) + r": \{\s*info: (\{.*?\}),\s*price:", html, re.S)
        if not im:
            continue
        try:
            info = json.loads(im.group(1))
        except Exception:
            continue
        rooms[st["name"]] = info
    return {"rooms": rooms, "maxDate": max_date}


def buzz_grid(day):
    chars = []
    for t in range(48):
        key = f"{t // 2:02d}:{'00' if t % 2 == 0 else '30'}"
        v = day.get(key)
        chars.append("1" if v == 1 else "0" if v == 0 else "-")
    return "".join(chars)


def fetch_buzz(dates):
    """戻り値: (rooms_data, status) status は ok / partial"""
    shops = sorted({v[0] for v in BUZZ_MAP.values()})
    shop_data = {}
    failed_shops = set()
    for shop in shops:
        merged_rooms = {}
        max_date = None
        ok = True
        for start in (dates[0], dates[7]):
            res = fetch_buzz_shop(shop, dstr(start))
            time.sleep(DELAY)
            if res is None:
                ok = False
                break
            if res["maxDate"]:
                max_date = res["maxDate"]
            for room_name, info in res["rooms"].items():
                merged_rooms.setdefault(room_name, {}).update(info)
        if not ok:
            failed_shops.add(shop)
            continue
        shop_data[shop] = {"rooms": merged_rooms, "maxDate": max_date}
    out = {}
    for name, (shop, room) in BUZZ_MAP.items():
        if shop in failed_shops or shop not in shop_data:
            continue
        info = shop_data[shop]["rooms"].get(room)
        max_date = shop_data[shop]["maxDate"]
        per_date = {}
        for d in dates:
            ds = dstr(d)
            if max_date and ds > max_date:
                per_date[ds] = "N"
            elif info and ds in info:
                per_date[ds] = buzz_grid(info[ds])
        if per_date:
            out[name] = per_date
    status = "partial" if failed_shops else "ok"
    return out, status, failed_shops


# ---------------- ノア ----------------

def fetch_noah_schedule(studio_id, searchdate):
    url = (
        "https://www.noahstudio.jp/noahweb/Chart/schedule?studio_id="
        + str(studio_id)
        + "&searchdate="
        + searchdate.strftime("%Y/%m/%d")
    )
    try:
        text = http_get(url)
    except BrandAbort:
        raise
    except Exception:
        return None
    try:
        return json.loads(text)
    except Exception:
        return None


def noah_slot_char(slot):
    if slot.get("is_not_in_service"):
        return "-"
    if slot.get("is_booked"):
        return "1"
    if slot.get("is_bookable"):
        return "0"
    return "-"


def fetch_noah(dates):
    """戻り値: (rooms_data, status)"""
    date_set = {dstr(d) for d in dates}
    out = {}
    failed = 0
    for studio_id, name in NOAH_MAP.items():
        # 日付 -> [(開始分, 文字)] を集める（週単位で返るので3回分を合成）
        raw_days = {}
        limit_date = None
        ok_any = False
        for offset in (0, 7, 13):
            data = fetch_noah_schedule(studio_id, dates[0] + timedelta(days=offset))
            time.sleep(DELAY)
            if data is None:
                continue
            ok_any = True
            st = data.get("studio") or {}
            if st.get("search_hit_limit_date"):
                limit_date = st["search_hit_limit_date"][:10].replace("/", "-")
            for day in data.get("date") or []:
                ds = (day.get("date") or "").replace("/", "-")
                if ds:
                    raw_days[ds] = day.get("time") or []
        if not ok_any:
            failed += 1
            continue
        per_date = {}
        for d in dates:
            ds = dstr(d)
            if limit_date and ds > limit_date:
                per_date[ds] = "N"
                continue
            chars = ["-"] * 48
            # 前日の深夜枠（24:00以降）は当日0時台にずらして反映
            prev = raw_days.get(dstr(d - timedelta(days=1))) or []
            for slot in prev:
                s = slot.get("start_time") or ""
                mm = re.match(r"(\d+):(\d+)", s)
                if not mm:
                    continue
                start = int(mm.group(1)) * 60 + int(mm.group(2)) - 1440
                if start < 0:
                    continue
                ch = noah_slot_char(slot)
                for idx in (start // 30, start // 30 + 1):
                    if 0 <= idx < 48:
                        chars[idx] = ch
            for slot in raw_days.get(ds) or []:
                s = slot.get("start_time") or ""
                mm = re.match(r"(\d+):(\d+)", s)
                if not mm:
                    continue
                start = int(mm.group(1)) * 60 + int(mm.group(2))
                if start >= 1440:
                    continue
                ch = noah_slot_char(slot)
                for idx in (start // 30, start // 30 + 1):
                    if 0 <= idx < 48:
                        chars[idx] = ch
            if ds in raw_days:
                per_date[ds] = "".join(chars)
        if per_date:
            out[name] = per_date
    status = "partial" if failed else "ok"
    return out, status, failed


# ---------------- studio worcle ----------------
# 店舗ページ（https://www.studioworcle.com/<slug>/）に埋め込まれた予約JSON（id="mydata"）を読む。
# ?q=YYMM01 でその月（1日始まり）のデータが返る。ReserveData は部屋ごとに
# 「日ごとの文字列（カンマ区切り）」で、1文字が30分枠。先頭が StartHour（9時）始まりで
# '1'=予約済み / '0'=空き。営業時間外（BizTimeJSON の s/e の範囲外と休業日 h）は
# 公式の表示と同じく対象外として '-'（確認できない枠）にする。
# 最後の文字（24:00始まり）は深夜パック（24〜30時）枠なので、翌日の0〜6時に反映する。
# 部屋の対応は公式の部屋番号とカタログの部屋番号が一致するものだけを使う。
WORCLE_MAP = {
    "studio worcle新宿御苑": ("gyoen", ["101", "102", "201"]),
    "studio worcle高田馬場": ("baba", ["201", "202", "203", "204", "401", "402", "501", "502", "601", "602", "701", "702", "801"]),
    "studio worcle渋谷": ("shibuya", ["101", "102", "103", "104", "105", "106", "107", "108", "109", "110", "111"]),
}


def fetch_worcle_month(slug, year, month):
    """1店舗1か月分の mydata を返す。失敗時は None、429/403は BrandAbort。"""
    q = f"{year % 100:02d}{month:02d}01"
    try:
        html = http_get(f"https://www.studioworcle.com/{slug}/?q={q}")
    except BrandAbort:
        raise
    except Exception:
        return None
    m = re.search(r'<script type="application/json" id="mydata">\s*(\{.*?\})\s*</script>', html, re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(1))
    except Exception:
        return None
    if data.get("Year") != year or data.get("Month") != month:
        return None
    return data


def worcle_biz(data):
    biz = data.get("BizTimeJSON") or data.get("biz_time_json") or {}
    if isinstance(biz, str):
        try:
            biz = json.loads(biz)
        except Exception:
            biz = {}
    return biz


def worcle_day_cells(daystr, bizinfo, start_hour):
    """1日分の文字列を {float_time: '0'/'1'/'-'} に変換する（公式JSと同じ判定）。"""
    s = bizinfo.get("s", 9)
    e = bizinfo.get("e", 30)
    h = bizinfo.get("h", False)
    cells = {}
    for i, ch in enumerate(daystr):
        ft = start_hour + 0.5 * i
        if h or ft < s or ft >= e:
            cells[ft] = "-"
        else:
            cells[ft] = "1" if ch == "1" else "0"
    return cells


def fetch_worcle(dates):
    """戻り値: (rooms_data, status, failed_stores)"""
    # 前日（深夜パックの持ち越し用）から最終日までにまたがる月を集める
    first = dates[0] - timedelta(days=1)
    months = []
    y, mo = first.year, first.month
    while (y, mo) <= (dates[-1].year, dates[-1].month):
        months.append((y, mo))
        y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    out = {}
    failed_stores = set()
    for prefix, (slug, room_names) in WORCLE_MAP.items():
        month_data = {}
        ok = True
        for (yy, mm) in months:
            data = fetch_worcle_month(slug, yy, mm)
            time.sleep(DELAY)
            if data is None:
                ok = False
                break
            month_data[(yy, mm)] = data
        if not ok:
            failed_stores.add(prefix)
            continue
        # 部屋ごとに {日付文字列: cells} を組み立てる
        per_room = {rn: {} for rn in room_names}
        for (yy, mm), data in month_data.items():
            start_hour = data.get("StartHour") or 9
            biz = worcle_biz(data)
            rd = data.get("ReserveData") or {}
            id_by_name = {}
            for info in data.get("room_infos") or []:
                id_by_name[info.get("room_name")] = info.get("room_id")
            month_top = datetime(yy, mm, 1)
            for rn in room_names:
                rid = id_by_name.get(rn)
                if rid is None:
                    continue
                raw = None
                for key in (f"D_{rid}", f"D_{str(rid).zfill(2)}"):
                    if key in rd:
                        raw = rd[key]
                        break
                if not raw:
                    continue
                for day_i, daystr in enumerate(raw.split(",")):
                    ds = dstr(month_top + timedelta(days=day_i))
                    bizinfo = biz.get(str(day_i + 1)) or {}
                    per_room[rn][ds] = worcle_day_cells(daystr, bizinfo, start_hour)
        for rn in room_names:
            days_cells = per_room[rn]
            per_date = {}
            for d in dates:
                ds = dstr(d)
                cells = days_cells.get(ds)
                if cells is None:
                    continue
                chars = ["-"] * 48
                # 前日の深夜パック（24:00始まりの枠）を当日0〜6時に反映
                night = (days_cells.get(dstr(d - timedelta(days=1))) or {}).get(24.0)
                if night == "1":
                    for idx in range(12):
                        chars[idx] = "1"
                elif night == "0":
                    for idx in range(12):
                        chars[idx] = "0"
                for ft, c in cells.items():
                    if ft < 24:
                        chars[int(ft * 2)] = c
                per_date[ds] = "".join(chars)
            if per_date:
                out[f"{prefix} {rn}"] = per_date
    status = "partial" if failed_stores else "ok"
    return out, status, failed_stores


# ---------------- main ----------------

def main():
    today = datetime.now(JST).date()
    dates = [today + timedelta(days=i) for i in range(DAYS)]
    prev_payload = {}
    if os.path.exists(OUT):
        try:
            with open(OUT, encoding="utf-8") as f:
                prev_payload = json.load(f) or {}
        except Exception:
            prev_payload = {}
    prev_rooms = prev_payload.get("rooms") or {}
    prev_brands = prev_payload.get("brands") or {}
    now_iso = datetime.now(JST).isoformat(timespec="seconds")

    def last_success(brand, status):
        # ok / partial の回は今回が最終成功。failed の回は前回の最終成功を引き継ぐ
        # （ブランド単位の鮮度を監視側で判定できるようにするための記録）
        if status in ("ok", "partial"):
            return now_iso
        return (prev_brands.get(brand) or {}).get("lastSuccessAt") or prev_payload.get("updatedAt") or now_iso

    rooms = {}
    brands = {}

    def keep_prev(prefix):
        kept = {k: v for k, v in prev_rooms.items() if k.startswith(prefix)}
        rooms.update(kept)
        return len(kept)

    try:
        buzz_data, buzz_status, buzz_failed = fetch_buzz(dates)
        rooms.update(buzz_data)
        if buzz_failed:
            # 失敗した店舗の部屋は前回データを残す
            for name, (shop, _room) in BUZZ_MAP.items():
                if shop in buzz_failed and name in prev_rooms:
                    rooms[name] = prev_rooms[name]
        brands["buzz"] = {"status": buzz_status, "rooms": len([k for k in rooms if k.startswith('BUZZ')]), "lastSuccessAt": last_success("buzz", buzz_status)}
    except BrandAbort as e:
        print(f"BUZZ aborted: {e}", file=sys.stderr)
        n = keep_prev("BUZZ")
        brands["buzz"] = {"status": "failed", "rooms": n, "lastSuccessAt": last_success("buzz", "failed")}

    try:
        noah_data, noah_status, noah_failed = fetch_noah(dates)
        rooms.update(noah_data)
        if noah_failed:
            got = {v for v in NOAH_MAP.values() if v in noah_data}
            for name in NOAH_MAP.values():
                if name not in got and name in prev_rooms:
                    rooms[name] = prev_rooms[name]
        brands["noah"] = {"status": noah_status, "rooms": len([k for k in rooms if k.startswith('ノア')]), "lastSuccessAt": last_success("noah", noah_status)}
    except BrandAbort as e:
        print(f"NOAH aborted: {e}", file=sys.stderr)
        n = keep_prev("ノアスタジオ")
        brands["noah"] = {"status": "failed", "rooms": n, "lastSuccessAt": last_success("noah", "failed")}

    try:
        worcle_data, worcle_status, worcle_failed = fetch_worcle(dates)
        rooms.update(worcle_data)
        if worcle_failed:
            # 失敗した店舗の部屋は前回データを残す
            for prefix in worcle_failed:
                for rn in WORCLE_MAP[prefix][1]:
                    full = f"{prefix} {rn}"
                    if full not in worcle_data and full in prev_rooms:
                        rooms[full] = prev_rooms[full]
        brands["worcle"] = {"status": worcle_status, "rooms": len([k for k in rooms if k.startswith("studio worcle")]), "lastSuccessAt": last_success("worcle", worcle_status)}
    except BrandAbort as e:
        print(f"WORCLE aborted: {e}", file=sys.stderr)
        n = keep_prev("studio worcle")
        brands["worcle"] = {"status": "failed", "rooms": n, "lastSuccessAt": last_success("worcle", "failed")}

    payload = {
        "updatedAt": now_iso,
        "rangeStart": dstr(dates[0]),
        "rangeEnd": dstr(dates[-1]),
        "brands": brands,
        "rooms": rooms,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(json.dumps({"brands": brands, "rooms": len(rooms)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
