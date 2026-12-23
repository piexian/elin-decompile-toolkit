#!/usr/bin/env python3
"""从游戏源表提取数据生成种族 Base.tabx（JsonConfig Tabular.JsonConfig），可选上传至 MediaWiki。

仅依赖 Python 标准库（Python 3.10+）。
默认只生成文件、不联网；加 --upload 才会向 --api 指定的站点写入 .tabx 数据页。

典型用法（配合 piexian/elin-decompile-toolkit 提取的 data 目录）：
  # 1. 离线生成 Race_Base.tabx（默认版本标签取 data 上级目录名，如 work/stable/23.362.1/data -> Stable 23.362.1）
  python3 build_race_base_tabx.py --data-dir work/stable/23.362.1/data --out Race_Base.tabx

  # 2. 也可选择自动上传到自己有权限编辑的 MediaWiki（交互隐藏输入密码，不把密码写进命令行）
  python3 build_race_base_tabx.py --data-dir work/stable/23.362.1/data \
      --upload --api https://你的站点/api.php --user 你的用户名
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

STAT_NUM_FIELDS = [
    "life", "mana", "vigor", "DV", "PV", "PDR", "EDR", "EP",
    "STR", "END", "DEX", "PER", "LER", "WIL", "MAG", "CHA", "SPD", "INT",
]

# (字段名, JsonConfig 类型, title.en, title.zh)，顺序即 data 行内各列顺序
TABX_FIELDS_SPEC = [
    ("wiki_category", "string", "wiki_category", "wiki分类"),
    ("id", "string", "id", "种族内部ID"),
    ("version", "string", "version", "源表版本"),
    ("playable", "number", "playable", "源表可选参数"),
    ("tag", "string", "tag", "源表标签(英文)"),
    *[(f, "number", f, f) for f in STAT_NUM_FIELDS],
    ("martial", "number", "martial", "格斗基础等级"),
    ("figure", "string", "figure", "源表肢体序列"),
    ("geneCap", "number", "geneCap", "基因槽上限"),
    ("age", "string", "age", "年龄范围"),
    ("height", "number", "height", "身高基准"),
    ("detail", "string", "detail", "官方简中简介"),
    ("skills", "string", "skills", "种族技能编码"),
    ("feats", "string", "feats", "种族专长编码"),
    ("innate", "string", "innate", "大表先天能力编码"),
    ("traits", "string", "traits", "先天体质特性编码"),
    ("abilities", "string", "abilities", "主动能力编码"),
    ("extraElements", "string", "extraElements", "其他源表附加项编码"),
    ("featDetail", "string", "featDetail", "专长官方简中描述数据"),
]


def build_tabx(data_dir: Path, version_label: str | None = None) -> dict:
    """读取 data_dir 下的 races.json、elements.jsonl 与 lang 语言表，构造合法 .tabx 字典。"""
    data_dir = Path(data_dir)
    required = [
        data_dir / "races.json",
        data_dir / "elements.jsonl",
        data_dir / "lang" / "Race.json",
        data_dir / "lang" / "Element.json",
    ]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        raise FileNotFoundError("输入数据目录缺少文件：" + "、".join(missing))

    races = json.loads((data_dir / "races.json").read_text(encoding="utf-8"))
    lang_race = json.loads((data_dir / "lang/Race.json").read_text(encoding="utf-8"))
    lang_el = json.loads((data_dir / "lang/Element.json").read_text(encoding="utf-8"))
    elements = [json.loads(l) for l in (data_dir / "elements.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    by_eid = {e["id"]: e for e in elements}

    sorted_races = sorted(races, key=lambda r: r["_index"])
    if len({r["id"] for r in sorted_races}) != len(sorted_races):
        raise ValueError("races.json 中存在重复的种族 id")

    if version_label is None:
        version_label = "Stable " + data_dir.resolve().parent.name
    martial_eid = next(eid for eid, e in by_eid.items() if e["alias"] == "martial")

    rows = []
    for g in sorted_races:
        rid = g["id"]
        detail_zh = (lang_race.get(rid, {}).get("detail") or "").strip()
        els = g["elements"]
        els_dict = {els[i]: els[i + 1] for i in range(0, len(els), 2)}

        # SourceRace.OnInit 预置格斗(martial)为基础值 row.martial，elements 中的格斗项会覆盖该基础值
        martial_lv = els_dict.get(martial_eid, g["martial"])
        skills_pairs = [f'{by_eid[martial_eid]["alias"]}/{martial_lv}']
        skills_eids = {martial_eid}

        feats = []
        traits = []
        abilities = []
        innate = []
        feat_detail_items = []
        other_eids = []

        for i in range(0, len(els), 2):
            eid, lv = els[i], els[i + 1]
            e = by_eid[eid]
            alias = e["alias"]
            el_l = lang_el.get(str(eid), {})
            nm = (el_l.get("name") or "").strip()

            is_skill = e["type"] == "Skill" and e["category"] == "skill"
            is_trait = e["type"] == "Element" and e["category"] != "food"
            is_feat = e["type"] == "Feat"
            is_ability = e["type"] == "Ability"

            if is_skill:
                skills_eids.add(eid)
                if eid != martial_eid:
                    skills_pairs.append(f"{alias}/{lv}")
            if is_feat:
                feats.append(f"{alias}/{lv}")
                tp = re.sub(r"[\r\n\t]+", " ", (el_l.get("textPhase") or "").strip()).replace("#1", str(lv)).strip()
                te_raw = re.sub(r"[\r\n\t]+", " ", (el_l.get("textExtra") or "").strip()).replace("#1", str(lv)).strip()
                if "#" in tp or "#" in te_raw:
                    raise ValueError(f"专长 {eid} 含未处理的描述占位符：{tp} | {te_raw}")
                te = te_raw.replace(",", "；").strip()
                feat_detail_items.append([nm, int(lv), tp, te])

            # 大表「先天能力」汇总：专长 + 初始技能 + 非食物体质特性 + 主动能力
            if is_feat or is_ability or is_skill or is_trait:
                innate.append(f"{alias}/{lv}")
            if is_trait:
                traits.append(f"{alias}/{lv}")
            if is_ability:
                abilities.append(f"{alias}/{lv}")
            if not (is_skill or is_feat or is_ability or is_trait):
                other_eids.append(eid)

        extra = []
        seen_extra = set()
        for eid in other_eids:
            if eid in skills_eids or eid in seen_extra:
                continue
            seen_extra.add(eid)
            extra.append(f'{by_eid[eid]["alias"]}/{els_dict[eid]}')

        rec = {
            "wiki_category": "Race_Base",
            "id": rid,
            "version": version_label,
            "playable": int(g["playable"]),
            "tag": ",".join(g["tag"]),
            **{f: int(g[f]) for f in STAT_NUM_FIELDS},
            "martial": int(g["martial"]),
            "figure": g["figure"],
            "geneCap": int(g["geneCap"]),
            "age": f"{g['age'][0]}~{g['age'][1]}" if g.get("age") and len(g["age"]) == 2 else "",
            "height": int(g["height"]),
            "detail": detail_zh,
            "skills": ",".join(skills_pairs),
            "feats": ",".join(feats),
            "innate": ",".join(innate),
            "traits": ",".join(traits),
            "abilities": ",".join(abilities),
            "extraElements": ",".join(extra),
            "featDetail": json.dumps(feat_detail_items, ensure_ascii=False, separators=(",", ":")) if feat_detail_items else "[]",
        }
        row_vals = [rec[f[0]] for f in TABX_FIELDS_SPEC]
        for val, (fname, ftype, _, _) in zip(row_vals, TABX_FIELDS_SPEC):
            if not isinstance(val, int if ftype == "number" else str):
                raise TypeError(f"{rid}.{fname} 类型错误：{type(val).__name__}")
            # JsonConfig isStringLine 限制：不超过 400 字符、无换行与 tab、首尾无空白
            if ftype == "string" and (len(val) > 400 or re.search(r"^\s|[\r\n\t]|\s$", val)):
                raise ValueError(f"{rid}.{fname} 不满足 JsonConfig 单行字符串约束（长度 {len(val)}）")
        rows.append(row_vals)

    return {
        "license": "CC-BY-SA-4.0",
        "description": {"zh": f"种族源表基础数据（{version_label}，由 build_race_base_tabx.py 生成）"},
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
        headers = {"User-Agent": "RaceBaseTabxBuilder/1.0"}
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
            "summary": f"数据：更新种族基础表至 {version_label}（build_race_base_tabx.py 生成）",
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
    ap = argparse.ArgumentParser(description="生成 Data:Race/Base.tabx 数据文件（JsonConfig Tabular.JsonConfig）")
    ap.add_argument("--data-dir", required=True, type=Path, help="包含 races.json、elements.jsonl 和 lang/ 的源表数据目录")
    ap.add_argument("--version-label", default=None, help='写入 version 列与描述的标签（默认取 data 上级目录名加 "Stable " 前缀）')
    ap.add_argument("--out", default=None, type=Path, help="输出的 .tabx JSON 文件路径；不指定则输出到标准输出")
    ap.add_argument("--upload", action="store_true", help="生成后上传到 --api 指定的 MediaWiki（默认关闭）")
    ap.add_argument("--api", default=None, help="目标站点 api.php URL（仅 --upload 时需要）")
    ap.add_argument("--title", default="Data:Race/Base.tabx", help="目标数据页标题（默认 Data:Race/Base.tabx）")
    ap.add_argument("--user", default=None, help="用于上传登录的用户名（未指定且 --upload 时交互提示输入）")
    args = ap.parse_args(argv)

    tabx = build_tabx(args.data_dir, args.version_label)
    text = serialize_tabx(tabx)
    version_label = tabx["data"][0][2]

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"已生成 {args.out}（{len(tabx['data'])} 个种族，版本标签 {version_label}）", file=sys.stderr)
    elif not args.upload:
        print(text)

    if args.upload:
        if not args.api:
            ap.error("--upload 需要同时指定 --api <站点 api.php URL>")
        username = args.user
        if not username:
            username = input("MediaWiki 用户名: ").strip()
        # 非交互 stdin 时从 stdin 读取密码，交互终端则用 getpass 隐藏输入（不回显）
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
