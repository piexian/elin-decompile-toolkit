#!/usr/bin/env python3
"""角色生成面板模拟：按游戏生成公式计算元素区间、潜力、DV/PV 与 AI 参数。

仅依赖 Python 标准库，默认只写本地 .wikitext 草稿、不联网。
用法（配合 piexian/elin-decompile-toolkit 提取的 data 目录）：
  python3 scripts/chara_panel.py --data-dir work/stable/23.362.1/data defender moyer
  python3 scripts/chara_panel.py --data-dir work/stable/23.362.1/data --out-dir panels defender
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

MAX_LEVEL = 10_000_000
VALUE_CAP = 99_999_999

# SourceRace.OnInit 注入的属性与默认 1 级技能；随后被 Row.elements 覆盖。
RACE_ATTRIBUTES = {
    70: "STR",
    71: "END",
    72: "DEX",
    73: "PER",
    74: "LER",
    75: "WIL",
    76: "MAG",
    77: "CHA",
    79: "SPD",
    80: "INT",
    100: "martial",
    60: "life",
    61: "mana",
    62: "vigor",
    65: "PV",
    64: "DV",
    55: "PDR",
    56: "EDR",
    57: "EP",
}
RACE_DEFAULT_SKILLS = (
    261,
    225,
    255,
    220,
    250,
    101,
    102,
    103,
    107,
    106,
    110,
    111,
    104,
    109,
    108,
    123,
    122,
    120,
    150,
    301,
    306,
)
JOB_ATTRIBUTES = {
    70: "STR",
    71: "END",
    72: "DEX",
    73: "PER",
    74: "LER",
    75: "WIL",
    76: "MAG",
    77: "CHA",
    79: "SPD",
}

ATTRIBUTE_PARAMS = {
    70: "str",
    71: "end",
    72: "dex",
    73: "per",
    74: "ler",
    75: "wil",
    76: "mag",
    77: "cha",
}
SCALAR_PARAMS = {
    60: "life",
    61: "mana",
    62: "vigor",
    79: "speed",
    78: "luck",
}
RESIST_PARAMS = {
    950: "fire res",
    951: "cold res",
    952: "lightning res",
    953: "darkness res",
    954: "mind res",
    955: "poison res",
    956: "nether res",
    957: "sound res",
    958: "nerve res",
    959: "chaos res",
    960: "holy res",
    961: "magic res",
    962: "ether res",
    963: "acid res",
    964: "cut res",
    965: "impact res",
    971: "damage res",
    973: "cat res",
}
SKILL_PARAM_OVERRIDES = {
    134: "Eye of Mind",
    306: "Faith Skill",
}
# Feat.Apply 中直接按 a * 系数调整的 ModBase 规则。
FEAT_BASE_MODS = {
    1204: ((64, 50), (401, 1)),
    1206: ((78, -10),),
    1610: ((60, 4),),
    1611: ((61, 4),),
    1612: ((62, 4),),
    1628: ((78, 2),),
    1629: ((79, 5),),
    1632: ((150, 2),),
    1634: ((291, 4),),
    1635: ((100, 3),),
    1636: ((306, 4),),
    1640: ((77, 2),),
    1401: ((78, 15),),
    1230: ((60, 2), (79, 3)),
    1202: ((403, 20),),
    1210: ((955, 5), (953, 10), (958, 5), (956, 10), (950, -5), (960, -5), (423, 1)),
    1290: ((418, 100),),
    1292: ((418, 100),),
    1239: ((956, 5), (959, 5), (423, 1), (424, 1), (421, 1)),
    1233: ((954, 10), (423, 1), (425, 1), (424, 1), (421, 1)),
    1226: ((955, 5), (953, 5)),
    1212: ((961, 5), (953, 5), (958, 5), (956, 5), (954, 5), (957, 5), (959, 5)),
    1213: ((962, 20),),
    1224: ((951, 15),),
    1217: ((952, -10), (955, 20), (964, 20)),
    1221: ((964, 20),),
    1223: ((963, 20),),
    1216: ((6020, 1),),
    1250: ((950, -10), (951, 5), (961, 5), (8793, 1), (6607, 1)),
    1415: ((60, 15), (79, 5), (953, 3), (961, 1), (960, 1)),
    1532: ((73, -5),),
    1533: ((73, 5),),
    1510: ((65, 3),),
    1511: ((65, -3),),
    1512: ((73, 5),),
    1513: ((73, -5),),
    1514: ((72, 3),),
    1515: ((72, -3),),
    1516: ((300, 4),),
    1517: ((300, -4),),
    1518: ((79, 5),),
    1519: ((79, -5),),
    1520: ((70, 3),),
    1521: ((70, -3),),
    1522: ((77, 5),),
    1523: ((77, -5),),
    1524: ((307, 4),),
    1525: ((307, -4),),
    1526: ((951, 5), (950, -5)),
    1527: ((951, -5), (950, 5)),
    1528: ((952, 5),),
    1529: ((952, -5),),
    1530: ((960, 5), (956, -5)),
    1531: ((960, -5), (956, 5)),
    1550: ((404, -10),),
    1564: ((961, 5),),
    1565: ((955, 20),),
}
FEAT_ATTRIBUTE_MODS = {
    1620: 70,
    1621: 72,
    1622: 71,
    1623: 73,
    1624: 74,
    1625: 76,
    1626: 75,
    1627: 77,
}
FEAT_POTENTIAL_MODS = {
    1419: ((101, 50), (111, 50), (103, 50), (106, 50), (122, 50), (120, 50), (123, 50)),
}


class CharaPanelError(Exception):
    """角色面板模拟失败。"""


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as e:
        raise CharaPanelError(f"读取失败 {path}：{e}") from e
    except json.JSONDecodeError as e:
        raise CharaPanelError(f"JSON 损坏 {path}：{e}") from e


def _read_jsonl(path: Path) -> list:
    try:
        return [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    except OSError as e:
        raise CharaPanelError(f"读取失败 {path}：{e}") from e
    except json.JSONDecodeError as e:
        raise CharaPanelError(f"JSONL 损坏 {path}：{e}") from e


def _require(data_dir: Path, rel: str) -> Path:
    path = data_dir / rel
    if not path.is_file():
        raise CharaPanelError(f"缺 {rel}（先执行 data extract --all）：{data_dir}")
    return path


def _idiv(a: int, b: int) -> int:
    """按 C# 整数除法向零截断。"""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def _element_map(values: list) -> dict[int, int]:
    out = {}
    if values:
        for i in range(0, len(values) - 1, 2):
            out[values[i]] = values[i + 1]
    return out


def _race_map(row: dict) -> dict[int, int]:
    out = {eid: row.get(field, 0) for eid, field in RACE_ATTRIBUTES.items()}
    for eid in RACE_DEFAULT_SKILLS:
        out[eid] = 1
    out.update(_element_map(row.get("elements")))
    return out


def _job_map(row: dict) -> dict[int, int]:
    out = _element_map(row.get("elements"))
    for eid, field in JOB_ATTRIBUTES.items():
        out[eid] = row.get(field, 0)
    return out


def _contribution(value: int, level: int, lv_factor: int, r1: int, r2: int) -> int:
    lv = min(level, MAX_LEVEL)
    first = value * (100 + _idiv((lv - 1 + r1) * lv_factor, 10))
    result = _idiv(first, 100) + _idiv(r2 * lv_factor, 100)
    return min(result, VALUE_CAP) if result >= VALUE_CAP else result


def _contribution_bounds(value: int, level: int, lv_factor: int) -> tuple[int, int]:
    lv = min(level, MAX_LEVEL)
    r1_max = lv // 2
    n2 = lv // 3
    r2_max = n2 - 1 if n2 > 0 else 0
    return (
        _contribution(value, level, lv_factor, 0, 0),
        _contribution(value, level, lv_factor, r1_max, r2_max),
    )


def _apply_feat(
    feat_id: int,
    a: int,
    level: int,
    base_mods: dict[int, int],
    potential_mods: dict[int, int],
) -> None:
    """按 Feat.Apply 对元素基础值与潜力累加修正。"""
    abs_a = abs(a)
    invert = 1 if a >= 0 else -1
    num = level if a > 0 else 0

    def mod_base(ele: int, value: int) -> None:
        if value:
            base_mods[ele] = base_mods.get(ele, 0) + value

    def mod_potential(ele: int, value: int) -> None:
        if value:
            potential_mods[ele] = min(1000, potential_mods.get(ele, 0) + value)

    for ele, factor in FEAT_BASE_MODS.get(feat_id, ()):
        mod_base(ele, a * factor)
    for ele, factor in FEAT_POTENTIAL_MODS.get(feat_id, ()):
        mod_potential(ele, a * factor)
    if feat_id in FEAT_ATTRIBUTE_MODS:
        tier = 2 if abs_a == 1 else (4 if abs_a == 2 else 5)
        mod_base(FEAT_ATTRIBUTE_MODS[feat_id], tier * invert)
        mod_potential(FEAT_ATTRIBUTE_MODS[feat_id], a * 10)
    elif feat_id in (1630, 1631):
        tier = 2 if abs_a == 1 else (5 if abs_a == 2 else 10)
        mod_base(65 if feat_id == 1630 else 64, tier * invert)
    elif feat_id == 1633:
        mod_base(210, a * 3)
        mod_base(402, invert if abs_a == 3 else 0)
    elif feat_id == 1644 and abs_a > 5:
        delta = abs_a - 5
        mod_base(60, delta * -3 * invert)
        mod_base(79, delta * -5 * invert)
        mod_base(77, delta * -3 * invert)
    elif feat_id == 1218:
        for ele in (950, 952, 955, 953, 958, 956, 954, 959, 964, 961):
            mod_base(ele, _idiv(a, 40))
    elif feat_id == 1551:
        mod_base(77, -a * (4 + _idiv(num, 5)))
    elif feat_id == 1552:
        mod_base(79, a * min(30 + _idiv(num, 5), 100))
    elif feat_id == 1553:
        value = 5 + _idiv(num, 3)
        mod_base(73, a * value)
        mod_base(77, -a * value)
    elif feat_id == 1554:
        mod_base(404, a * 10)
        mod_base(401, a)
        mod_base(79, a * (10 + _idiv(num, 5)))
    elif feat_id == 1555:
        mod_base(65, a * (12 + num))
        mod_base(77, -a * (5 + _idiv(num, 5)))
    elif feat_id == 1556:
        mod_base(64, -a * (10 + num))
        mod_base(67, a * (5 + _idiv(num, 2)))
    elif feat_id == 1557:
        mod_base(71, -a * (5 + _idiv(num, 3)))
        mod_base(72, -a * (4 + _idiv(num, 4)))
        mod_base(74, a * (6 + _idiv(num, 2)))
        mod_base(75, a * (2 + _idiv(num, 6)))
    elif feat_id == 1560:
        mod_base(60, -a * 15)
        mod_base(70, -a * (4 + _idiv(num, 3)))
    elif feat_id == 1561:
        mod_base(61, -a * 15)
        mod_base(76, -a * (4 + _idiv(num, 3)))
    elif feat_id == 1562:
        mod_base(65, a * (15 + _idiv(num, 2)))
        mod_base(79, -a * (10 + _idiv(num, 5)))
    elif feat_id == 1563:
        mod_base(77, -a * (3 + _idiv(num, 4)))


def _load_tables(data_dir: Path) -> dict:
    data_dir = Path(data_dir)
    charas = {r["id"]: r for r in _read_jsonl(_require(data_dir, "charas_full.jsonl"))}
    races = {r["id"]: r for r in _read_json(_require(data_dir, "races.json"))}
    jobs = {r["id"]: r for r in _read_json(_require(data_dir, "jobs.json"))}
    tactics = {r["id"]: r for r in _read_json(_require(data_dir, "tactics.json"))}
    elements = {r["id"]: r for r in _read_jsonl(_require(data_dir, "elements.jsonl"))}
    lang = {}
    for name in ("Chara", "Race", "Job", "Element", "Tactics", "Religion"):
        lang[name] = _read_json(_require(data_dir, f"lang/{name}.json"))
    version = ""
    version_path = data_dir.parent / "version.json"
    if version_path.is_file():
        try:
            version = str(_read_json(version_path).get("version", ""))
        except CharaPanelError:
            version = ""
    return {
        "charas": charas,
        "races": races,
        "jobs": jobs,
        "tactics": tactics,
        "elements": elements,
        "lang": lang,
        "version": version,
    }


def _resolve_tactics(chara: dict, job_id: str, tactics: dict) -> tuple[dict, str]:
    candidates = []
    if (chara.get("tactics") or "").strip():
        candidates.append(chara["tactics"])
    candidates.extend([chara["id"], job_id, "predator"])
    for key in candidates:
        if key in tactics:
            return tactics[key], key
    raise CharaPanelError(f"找不到战术表：{candidates}")


def _skill_param_name(element_id: int, element: dict, lang_element: dict) -> str:
    if element_id in SKILL_PARAM_OVERRIDES:
        return SKILL_PARAM_OVERRIDES[element_id]
    return (
        lang_element.get("name_EN")
        or element.get("name_en")
        or element.get("alias")
        or str(element_id)
    )


def _fmt_range(bounds: tuple[int, int]) -> str:
    low, high = bounds
    return str(low) if low == high else f"{low} ~ {high}"


def _name_of(chara_id: str, chara_lang: dict) -> str:
    name = (chara_lang.get("name") or "").strip()
    if name and name != "*r":
        return name
    aka = (chara_lang.get("aka") or "").strip()
    return aka or chara_id


def _gender_of(chara: dict) -> str:
    bio = (chara.get("bio") or "").split("|")[0]
    code = bio.split("/")[0]
    return {"m": "男性", "f": "女性"}.get(code, "Random")


def _faith_of(chara: dict, lang_religion: dict) -> str:
    faith = (chara.get("faith") or "").strip()
    if not faith:
        return "随机"
    return (lang_religion.get(faith) or {}).get("name") or faith


def simulate_chara(
    data_dir: Path,
    chara_id: str,
    level: int | None = None,
    template: str = "Template:Monster SMW En",
) -> str:
    """生成指定角色的 Monster SMW 模板草稿。"""
    return _simulate(_load_tables(Path(data_dir)), chara_id, level, template)


def _simulate(
    tables: dict,
    chara_id: str,
    level: int | None = None,
    template: str = "Template:Monster SMW En",
) -> str:
    chara = tables["charas"].get(chara_id)
    if chara is None:
        raise CharaPanelError(f"找不到角色 id：{chara_id}")
    race = tables["races"].get(chara.get("race"))
    if race is None:
        raise CharaPanelError(f"{chara_id} 的种族不存在：{chara.get('race')}")
    job = tables["jobs"].get(chara.get("job"))
    if job is None:
        if (chara.get("job") or "") == "*r":
            raise CharaPanelError(f"{chara_id} 的职业为随机（*r），无法模拟")
        raise CharaPanelError(f"{chara_id} 的职业不存在：{chara.get('job')}")
    effective_level = int(level) if level is not None else int(chara.get("LV", 1))
    if effective_level < 1:
        raise CharaPanelError(f"等级必须 ≥ 1：{effective_level}")
    elements = tables["elements"]
    maps = (
        (_element_map(chara.get("elements")), 1),
        (_race_map(race), effective_level),
        (_job_map(job), effective_level),
    )
    map_min: dict[int, int] = {}
    map_max: dict[int, int] = {}
    source_potential: dict[int, int] = {}
    feat_base: dict[int, int] = {}
    feat_potential: dict[int, int] = {}
    for mapping, map_level in maps:
        for eid in sorted(mapping):
            value = mapping[eid]
            if not value:
                continue
            element = elements.get(eid)
            if element is None:
                raise CharaPanelError(f"元素 id 不存在：{eid}")
            if element.get("category") == "skill" and value > 1:
                source_potential[eid] = source_potential.get(eid, 0) + value * 10
            low, high = _contribution_bounds(value, map_level, element.get("lvFactor", 0))
            map_min[eid] = map_min.get(eid, 0) + low
            map_max[eid] = map_max.get(eid, 0) + high
            if element.get("category") == "feat" or element.get("type") == "Feat":
                _apply_feat(eid, low, effective_level, feat_base, feat_potential)
    result: dict[int, tuple[int, int]] = {}
    for eid in set(map_min) | set(map_max) | set(feat_base):
        low = map_min.get(eid, 0) + feat_base.get(eid, 0)
        high = map_max.get(eid, 0) + feat_base.get(eid, 0)
        result[eid] = (low, high)
    if 286 in result:
        low, high = result[286]
        result[286] = (
            50 + math.isqrt(low - 50) if low > 50 else low,
            50 + math.isqrt(high - 50) if high > 50 else high,
        )
    lv_bonus = effective_level
    if lv_bonus > 50:
        lv_bonus = 50 + _idiv(lv_bonus - 50, 10)

    def dv_pv(eid: int, race_stat: int) -> tuple[int, int]:
        low, high = result.get(eid, (0, 0))

        def calc(value: int) -> int:
            return lv_bonus + _idiv(value * (100 + lv_bonus + race_stat * 5), 100)

        return calc(low), calc(high)

    lang = tables["lang"]
    chara_lang = lang["Chara"].get(chara_id, {})
    race_lang = lang["Race"].get(race["id"], {})
    job_lang = lang["Job"].get(job["id"], {})

    def display_name(row: dict, fallback_id: str) -> str:
        value = (row.get("name") or "").strip()
        if value and value != "*r":
            return value
        return (row.get("aka") or fallback_id or "").strip()

    lines = [
        f"<!-- 角色生成模拟：chara id={chara_id}，workspace {tables['version'] or '未知版本'}。",
        "     按 Element.GetSourceValue / ElementContainer.ApplyElementMap / Feat.Apply / Chara.DV / Tactics 计算；",
        "     无 uid 种子，数值为最小～最大范围；未计入装备、信仰、状态及 OnCreate 特例专长。 -->",
        f"{{{{{template}",
        f"|name = {_name_of(chara_id, chara_lang)}",
        f"|race = {display_name(race_lang, race['id'])}",
        f"|class = {display_name(job_lang, job['id'])}",
        f"|gender = {_gender_of(chara)}",
        f"|faith = {_faith_of(chara, lang['Religion'])}",
        f"|level = {effective_level}",
    ]
    for eid, param in SCALAR_PARAMS.items():
        bounds = result.get(eid)
        if bounds is not None:
            lines.append(f"|{param} = {_fmt_range(bounds)}")
    for eid, param in ATTRIBUTE_PARAMS.items():
        bounds = result.get(eid)
        if bounds is not None:
            lines.append(f"|{param} = {_fmt_range(bounds)}")
    skills = []
    for eid, bounds in result.items():
        element = elements.get(eid, {})
        if element.get("category") != "skill":
            continue
        if bounds == (0, 0) and source_potential.get(eid, 0) == 0:
            continue
        param = _skill_param_name(eid, element, lang["Element"].get(str(eid), {}))
        skills.append((param, bounds, 100 + source_potential.get(eid, 0) + feat_potential.get(eid, 0)))
    skills.sort(key=lambda item: item[0])
    for param, bounds, _ in skills:
        lines.append(f"|{param} = {_fmt_range(bounds)}")
    for param, _, potential in skills:
        if potential != 100:
            lines.append(f"|{param} Potential = {potential}")
    dv = dv_pv(64, race.get("DV", 0))
    pv = dv_pv(65, race.get("PV", 0))
    lines.append(f"|dv = {_fmt_range(dv)}")
    lines.append(f"|pv = {_fmt_range(pv)}")
    for eid, param in ((55, "pdr"), (56, "edr"), (57, "perfect evasion")):
        bounds = result.get(eid)
        if bounds is not None and bounds != (0, 0):
            lines.append(f"|{param} = {_fmt_range(bounds)}")
    for eid, param in RESIST_PARAMS.items():
        bounds = result.get(eid)
        if bounds is not None and bounds != (0, 0):
            lines.append(f"|{param} = {_fmt_range(bounds)}")
    tactics_row, tactics_key = _resolve_tactics(chara, job["id"], tables["tactics"])
    ai_param = chara.get("aiParam") or []
    pref_distance = ai_param[0] if len(ai_param) > 0 else tactics_row.get("dist")
    move_chance = ai_param[1] if len(ai_param) > 1 else tactics_row.get("move")
    tactics_name = (lang["Tactics"].get(tactics_key) or {}).get("name") or tactics_key
    lines.append(f"|pref distance = {pref_distance}")
    lines.append(f"|move chance = {move_chance}")
    lines.append(f"|ai profile = {tactics_name}")
    if race.get("geneCap") is not None:
        lines.append(f"|gene slot = {race['geneCap']}")
    if chara.get("_id") is not None:
        lines.append(f"|card number = {chara['_id']}")
    lines.append("}}")
    return "\n".join(lines) + "\n"


def chara_panels(
    data_dir: Path,
    ids: list[str],
    level: int | None,
    output: Path | None,
    template: str,
) -> list[Path]:
    """批量生成并写入角色面板草稿，返回输出文件列表。"""
    data_dir = Path(data_dir)
    tables = _load_tables(data_dir)
    outdir = output or Path.cwd()
    outdir.mkdir(parents=True, exist_ok=True)
    written = []
    for chara_id in ids:
        if not chara_id or "/" in chara_id or "\\" in chara_id or chara_id in (".", ".."):
            raise CharaPanelError(f"非法角色 id：{chara_id!r}")
        text = _simulate(tables, chara_id, level, template)
        target = outdir / f"{chara_id}.wikitext"
        target.write_text(text, encoding="utf-8")
        written.append(target)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="模拟角色生成面板并输出 Monster SMW 模板草稿")
    parser.add_argument("--data-dir", required=True, type=Path, help="包含 charas_full.jsonl、races.json、jobs.json、elements.jsonl、tactics.json 与 lang/ 的源表数据目录")
    parser.add_argument("--level", type=int, default=None, help="覆盖模拟等级（默认取角色默认等级）")
    parser.add_argument("--out-dir", type=Path, default=None, help="输出目录；不指定则打印到标准输出")
    parser.add_argument("--template", default="Template:Monster SMW En", help="SMW 模板名")
    parser.add_argument("ids", nargs="+", help="官方 Chara ID，如 defender")
    args = parser.parse_args(argv)
    try:
        tables = _load_tables(args.data_dir)
        if args.out_dir is None:
            for chara_id in args.ids:
                if not chara_id or "/" in chara_id or "\\" in chara_id or chara_id in (".", ".."):
                    raise CharaPanelError(f"非法角色 id：{chara_id!r}")
                print(_simulate(tables, chara_id, args.level, args.template), end="")
            return 0
        paths = chara_panels(args.data_dir, args.ids, args.level, args.out_dir, args.template)
    except CharaPanelError as e:
        print(f"chara_panel 失败：{e}", file=sys.stderr)
        return 1
    for path in paths:
        print(path, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
