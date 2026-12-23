#!/usr/bin/env python3
"""从游戏源表生成职业 Base.tabx（JsonConfig Tabular.JsonConfig），可选上传至 MediaWiki。

仅依赖 Python 标准库（Python 3.10+）。
默认只生成文件、不联网；加 --upload 才会向 --api 指定的站点写入 .tabx 数据页。

典型用法（配合 piexian/elin-decompile-toolkit 提取的 data 目录）：
  # 1. 提取源表（jobs、elements 表与 lang/ 语言文件）
  python3 -m scripts data extract --workspace work/stable/23.362.1 --table jobs --table elements

  # 2. 离线生成 Job_Base.tabx（默认版本标签取 data 上级目录名，如 23.362.1 -> Stable 23.362.1）
  python3 build_job_base_tabx.py --data-dir work/stable/23.362.1/data --out Job_Base.tabx

  # 3. 也可上传到你有权限编辑的 MediaWiki（密码经交互隐藏输入或非交互 stdin 管道传入，不走命令行参数）
  python3 build_job_base_tabx.py --data-dir work/stable/23.362.1/data \
      --upload --api https://你的站点/api.php --user 你的用户名

规则说明（均核对游戏 C# 源码）：
- SourceJob.OnInit：elementMap 由 row.elements 合并 STR..SPD 主属性字段（id 70..77、79）构成，后写覆盖同 id 前值。
- UICharaMaker.BuildRaces 的职业可选规则：playable==1 默认可选；2..6 开启追加种族和职业后可选；
  7..8 需 config.txt 开启 test:extraRace；其余（含 9）不可选。
- Player.SelectDomain 的专业领域锁定槽位：普通职业前 3 个固定，swordsage（阴阳师）前 5 个固定，其后为可改选槽位。
"""
import argparse
import getpass
import http.cookiejar
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

STAT_COLS = [
    ("STR", 70), ("END", 71), ("DEX", 72), ("PER", 73), ("LER", 74),
    ("WIL", 75), ("MAG", 76), ("CHA", 77), ("SPD", 79),
]

TABX_FIELDS_SPEC = [
    ("wiki_category", "string", "wiki_category", "wiki分类"),
    ("id", "string", "id", "职业内部ID"),
    ("version", "string", "version", "源表版本"),
    ("name", "string", "name", "官方简中职业名"),
    ("playable", "number", "playable", "源表可选参数playable"),
    *[(col, "number", col, f"基础{col}加成") for col, _ in STAT_COLS],
    ("detail", "string", "detail", "官方简中职业简介(可为空)"),
    ("equip", "string", "equip", "装备风格代号"),
    ("weapon", "string", "weapon", "源表武器类别键(逗号分隔)"),
    ("weaponText", "string", "weaponText", "携带武器中文名(、分隔)"),
    ("domain", "string", "domain", "源表领域编码(id:lv逗号分隔)"),
    ("domainText", "string", "domainText", "专业领域中文名+等级(、分隔)"),
    ("weaponSkillsText", "string", "weaponSkillsText", "武器专精技能汇总(名称+等级,、分隔)"),
    ("skillsText", "string", "skillsText", "其他角色技能汇总(名称+等级,、分隔)"),
    ("feats", "string", "feats", "职业专长编码(id:lv逗号分隔)"),
    ("innateText", "string", "innateText", "先天能力汇总(技能与专长按elementMap顺序,名称+等级)"),
    ("subpage", "string", "subpage", "推荐Wiki子页面标题(none为空)"),
]


def _fmt_item(name: str, lv: int) -> str:
    return f"{name}{lv}"


def build_tabx(data_dir: Path, version_label: str | None = None) -> dict:
    data_dir = Path(data_dir)
    required = [
        data_dir / "jobs.json",
        data_dir / "elements.jsonl",
        data_dir / "lang" / "Job.json",
        data_dir / "lang" / "Element.json",
    ]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        raise FileNotFoundError("输入数据目录缺少文件：" + "、".join(missing))

    jobs = json.loads((data_dir / "jobs.json").read_text(encoding="utf-8"))
    lang_job = json.loads((data_dir / "lang" / "Job.json").read_text(encoding="utf-8"))
    lang_el = json.loads((data_dir / "lang" / "Element.json").read_text(encoding="utf-8"))
    elements = [json.loads(l) for l in (data_dir / "elements.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    by_eid = {e["id"]: e for e in elements}

    weapon_alias_map = {}
    for e in elements:
        if e.get("categorySub") == "weapon":
            weapon_alias_map[e["alias"].lower()] = (e["id"], (lang_el.get(str(e["id"]), {}).get("name") or "").split("\n")[0].strip())

    if version_label is None:
        version_label = "Stable " + data_dir.resolve().parent.name

    sorted_jobs = sorted(jobs, key=lambda r: r["_index"])
    if len({j["id"] for j in sorted_jobs}) != len(sorted_jobs):
        raise ValueError("jobs.json 中存在重复的职业 id")

    rows = []
    for j in sorted_jobs:
        jid = j["id"]
        lj = lang_job.get(jid, {})
        name_zh = (lj.get("name") or j.get("name_JP") or jid).strip()
        detail_zh = (lj.get("detail") or "").replace("\r", " ").replace("\n", " ").strip()

        # SourceJob.OnInit 等价构建 elementMap（Python dict 保持插入顺序，与 C# Dictionary 插入顺序一致）
        emap = {}
        els = j.get("elements") or []
        for i in range(0, len(els), 2):
            emap[int(els[i])] = int(els[i + 1])
        for col, eid in STAT_COLS:
            emap[eid] = int(j[col])

        innate_items, wskill_items, skill_items = [], [], []
        feat_pairs = []
        for eid, lv in emap.items():
            e = by_eid.get(eid)
            if not e:
                continue
            is_skill = e.get("type") == "Skill" and e.get("category") == "skill"
            is_feat = e.get("type") == "Feat"
            if is_skill:
                nm = (lang_el.get(str(eid), {}).get("name") or str(eid)).split("\n")[0].strip()
                formatted = _fmt_item(nm, lv)
                innate_items.append(formatted)
                if e.get("categorySub") == "weapon":
                    wskill_items.append(formatted)
                else:
                    skill_items.append(formatted)
            elif is_feat:
                nm = (lang_el.get(str(eid), {}).get("name") or str(eid)).split("\n")[0].strip()
                innate_items.append(_fmt_item(nm, lv))
                feat_pairs.append(f"{eid}:{lv}")

        domain_pairs, domain_text_items = [], []
        darr = j.get("domain") or []
        for i in range(0, len(darr), 2):
            did, dlv = int(darr[i]), int(darr[i + 1])
            domain_pairs.append(f"{did}:{dlv}")
            dnm = (lang_el.get(str(did), {}).get("name") or str(did)).split("\n")[0].strip()
            domain_text_items.append(f"{dnm}{dlv}")

        weapon_keys = list(j.get("weapon") or [])
        weapon_names = []
        for wk in weapon_keys:
            hit = weapon_alias_map.get(("weapon" + str(wk)).lower())
            weapon_names.append(hit[1] if hit and hit[1] else str(wk))

        rec = {
            "wiki_category": "Job_Base",
            "id": str(jid),
            "version": version_label,
            "name": name_zh,
            "playable": int(j["playable"]),
            **{col: int(j[col]) for col, _ in STAT_COLS},
            "detail": detail_zh,
            "equip": str(j.get("equip") or ""),
            "weapon": ",".join(str(x) for x in weapon_keys),
            "weaponText": "、".join(weapon_names),
            "domain": ",".join(domain_pairs),
            "domainText": "、".join(domain_text_items),
            "weaponSkillsText": "、".join(wskill_items),
            "skillsText": "、".join(skill_items),
            "feats": ",".join(feat_pairs),
            "innateText": "、".join(innate_items),
            "subpage": "" if jid == "none" else f"职业/{name_zh}",
        }
        row_vals = [rec[f[0]] for f in TABX_FIELDS_SPEC]
        for val, (fname, ftype, _, _) in zip(row_vals, TABX_FIELDS_SPEC):
            if not isinstance(val, int if ftype == "number" else str):
                raise TypeError(f"{jid}.{fname} 类型错误：{type(val).__name__}")
            if ftype == "string" and (len(val) > 400 or re.search(r"^\s|[\r\n\t]|\s$", val)):
                raise ValueError(f"{jid}.{fname} 不满足 JsonConfig 单行字符串约束（长度 {len(val)}）")
        rows.append(row_vals)

    return {
        "license": "CC-BY-SA-4.0",
        "description": {"zh": f"职业源表基础数据（{version_label}，由 build_job_base_tabx.py 生成）"},
        "schema": {
            "fields": [
                {"name": fn, "type": ft, "title": {"en": ten, "zh": tzh}}
                for (fn, ft, ten, tzh) in TABX_FIELDS_SPEC
            ]
        },
        "data": rows,
    }


def serialize_tabx(tabx: dict) -> str:
    return json.dumps(tabx, ensure_ascii=False, separators=(",", ":"))


def _norm(s: str) -> str:
    return s.rstrip("\r\n")


class MediaWikiUploader:
    """最小 MediaWiki 客户端：只使用标准库 CookieJar 与 form 编码。"""

    def __init__(self, api_url: str):
        self.api_url = api_url
        self.cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cj))

    def call(self, params: dict, post: bool = False) -> dict:
        headers = {"User-Agent": "JobBaseTabxBuilder/1.0"}
        url = self.api_url
        data = None
        if post:
            data = urllib.parse.urlencode(params).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        with self.opener.open(urllib.request.Request(url, data=data, headers=headers), timeout=90) as resp:
            obj = json.loads(resp.read().decode("utf-8"))
        if "error" in obj:
            raise RuntimeError("MediaWiki API 返回错误：" + json.dumps(obj["error"], ensure_ascii=False))
        return obj

    def fetch_current(self, title: str) -> tuple[bool, int | None, str]:
        j = self.call({
            "action": "query", "titles": title, "prop": "revisions",
            "rvprop": "ids|content", "rvslots": "main", "format": "json", "formatversion": "2",
        })
        page = j["query"]["pages"][0]
        if "missing" in page:
            return True, None, ""
        rev = page["revisions"][0]
        return False, rev["revid"], rev["slots"]["main"]["content"]

    def login(self, username: str, password: str) -> None:
        tok = self.call({"action": "query", "meta": "tokens", "type": "login", "format": "json"})["query"]["tokens"]["logintoken"]
        r = self.call({"action": "login", "lgname": username, "lgpassword": password, "lgtoken": tok, "format": "json"}, post=True)
        if r.get("login", {}).get("result") != "Success":
            raise RuntimeError("登录失败：" + str(r.get("login", {}).get("result")))

    def upload(self, title: str, text: str, version_label: str) -> dict:
        csrf = self.call({"action": "query", "meta": "tokens", "type": "csrf", "format": "json"})["query"]["tokens"]["csrftoken"]
        missing, revid, cur_text = self.fetch_current(title)
        if not missing and _norm(cur_text) == _norm(text):
            print(f"跳过写入：{title} 线上内容与生成内容一致（幂等，不产生新修订）", file=sys.stderr)
            return {"result": "NoChange"}

        params = {
            "action": "edit", "title": title, "text": text,
            "contentmodel": "Tabular.JsonConfig", "token": csrf,
            "summary": f"数据：更新职业基础表至 {version_label}（build_job_base_tabx.py 生成）",
            "format": "json", "formatversion": "2",
        }
        if missing:
            params["createonly"] = "1"
        elif revid is not None:
            params["baserevid"] = str(revid)
        r = self.call(params, post=True)["edit"]
        if r.get("result") != "Success":
            raise RuntimeError("写入返回异常：" + json.dumps(r, ensure_ascii=False))
        print(f"已写入 {title}：rev {r.get('oldrevid')} -> {r.get('newrevid')}", file=sys.stderr)
        return r


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="生成 Data:Job/Base.tabx 数据文件（JsonConfig Tabular.JsonConfig）")
    ap.add_argument("--data-dir", required=True, type=Path, help="包含 jobs.json、elements.jsonl 和 lang/ 的源表数据目录")
    ap.add_argument("--version-label", default=None, help='写入 version 列与描述的标签（默认取 data 上级目录名加 "Stable " 前缀）')
    ap.add_argument("--out", default=None, type=Path, help="输出的 .tabx JSON 文件路径；不指定则输出到标准输出")
    ap.add_argument("--upload", action="store_true", help="生成后上传到 --api 指定的 MediaWiki（默认关闭）")
    ap.add_argument("--api", default=None, help="目标站点 api.php URL（仅 --upload 时需要）")
    ap.add_argument("--title", default="Data:Job/Base.tabx", help="目标数据页标题（默认 Data:Job/Base.tabx）")
    ap.add_argument("--user", default=None, help="用于上传登录的用户名（未指定且 --upload 时交互提示输入）")
    args = ap.parse_args(argv)

    tabx = build_tabx(args.data_dir, args.version_label)
    text = serialize_tabx(tabx)
    version_label = tabx["data"][0][2]

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"已生成 {args.out}（{len(tabx['data'])} 个职业，版本标签 {version_label}）", file=sys.stderr)
    elif not args.upload:
        print(text)

    if args.upload:
        if not args.api:
            ap.error("--upload 需要同时指定 --api <站点 api.php URL>")
        username = args.user or input("MediaWiki 用户名: ").strip()
        if not sys.stdin.isatty():
            password = sys.stdin.read().rstrip("\r\n")
        else:
            password = getpass.getpass("MediaWiki 密码（输入不回显）: ")
        uploader = MediaWikiUploader(args.api)
        uploader.login(username, password)
        uploader.upload(args.title, text, version_label)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
