#!/usr/bin/env python3
"""生成 Data:Chara/Panel.tabx（角色生成面板预计算表）与 PanelNotes.tabx（人工补充表）。

平铺列设计：Lua 模块通过 mw.ext.data.get('Chara/Panel.tabx') 读取整张表并在模块顶层缓存一次。
角色默认行键为 <chara_id>；额外的固定等级行键为 <chara_id>@<level>（供调用方传 |level= 时精确命中）。
人工补充数据写 PanelNotes.tabx，离线脚本在目标目录已存在 PanelNotes.tabx 时不覆盖它。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from chara_sim import RESIST_LAYOUT, SLOT_LAYOUT, load_sim_tables, resist_label, simulate_chara_at_level

# (列名, TabX类型(string/number), 中文标题)；英文标题默认与列名一致
PANEL_COLUMNS = [
    ("id", "string", "行键(chara_id 或 chara_id@等级)"),
    ("version", "string", "源表版本"),
    ("lv", "number", "角色等级"),
    ("card", "number", "卡片编号"),
    ("name", "string", "角色中文名"),
    ("raceId", "string", "种族 id"),
    ("race", "string", "种族中文名"),
    ("jobId", "string", "职业 id"),
    ("job", "string", "职业中文名"),
    ("gender", "string", "性别"),
    ("faith", "string", "信仰"),
    ("life", "string", "生命力区间"),
    ("mana", "string", "玛那区间"),
    ("vigor", "string", "活力区间"),
    ("speed", "string", "速度区间"),
    ("luck", "string", "幸运区间"),
    ("str", "string", "力量区间"),
    ("end", "string", "体质区间"),
    ("dex", "string", "灵巧区间"),
    ("per", "string", "感知区间"),
    ("ler", "string", "学习区间"),
    ("wil", "string", "意志区间"),
    ("mag", "string", "魔力区间"),
    ("cha", "string", "魅力区间"),
    ("dv", "string", "DV面板值区间"),
    ("pv", "string", "PV面板值区间"),
    ("pdr", "string", "物理减伤PDR区间"),
    ("edr", "string", "属性减伤EDR区间"),
    ("pev", "string", "完美闪避区间"),
    ("geneCap", "string", "基因槽上限"),
    ("head", "number", "头部位数"),
    ("neck", "number", "颈部位数"),
    ("torso", "number", "躯干部位数"),
    ("back", "number", "背部位数"),
    ("hand", "number", "手部位数"),
    ("finger", "number", "手指部位数"),
    ("arm", "number", "手臂部位数"),
    ("waist", "number", "腰部位数"),
    ("feet", "number", "脚部位数"),
    ("extraParts", "number", "随机类型附加部位数"),
    ("totalParts", "number", "肢体总数(含随机附加部位)"),
    ("work", "string", "工作"),
    ("hobby", "string", "爱好"),
    ("mount", "string", "骑乘适性"),
    ("age", "string", "年龄"),
    ("height", "string", "身高(cm)"),
    ("weight", "string", "体重(kg)"),
    ("category", "string", "类别(种族分类标签)"),
    ("animosity", "string", "初始态度"),
    ("prefDist", "string", "偏好距离"),
    ("moveChance", "string", "移动概率"),
    ("tactics", "string", "战术(AI类型)"),
    ("moveRestriction", "string", "空闲时移动方式(aiIdle)"),
    ("actIdle", "string", "非战斗时行为(actIdle)"),
    ("multisize", "string", "多格尺寸"),
    ("element", "string", "主元素"),
]

for _eid, _key, _icon in RESIST_LAYOUT:
    PANEL_COLUMNS.append(("res_" + _key, "string", f"抗性区间与标签({_key})"))

PANEL_COLUMNS.extend([
    ("featsInnate", "string", "先天专长列表(id:等级,逗号分隔)"),
    ("featsOther", "string", "专长列表(id:等级,逗号分隔)"),
    ("featNotes", "string", "专长随机性说明(换行分隔)"),
])

SKILL_TABX_IDS = [
    108, 120, 122, 123, 130, 131, 132, 133, 134, 135, 150, 151,
    255, 256, 257, 258, 259, 260, 261, 287, 288,
    152, 200, 207, 226, 227, 240, 241, 242, 285, 289, 290, 300,
    220, 225, 230, 235, 237, 245, 250, 286,
    291, 292, 301, 302, 303, 304, 306, 307,
    210, 280, 281, 293, 305,
    100, 101, 102, 103, 104, 105, 106, 107, 109, 110, 111,
]
for _sid in SKILL_TABX_IDS:
    PANEL_COLUMNS.append((f"s_{_sid}", "string", f"技能{_sid}等级区间"))
    PANEL_COLUMNS.append((f"p_{_sid}", "string", f"技能{_sid}潜力值"))

NOTES_COLUMNS = [
    ("id", "string", "角色 id"),
    ("level", "string", "适用等级(空表示不限/默认等级)"),
    ("work", "string", "工作覆盖"),
    ("hobby", "string", "爱好覆盖"),
    ("animosity", "string", "初始态度覆盖"),
    ("gender", "string", "性别覆盖"),
    ("faith", "string", "信仰覆盖"),
    ("category", "string", "类别覆盖"),
    ("name", "string", "名称覆盖"),
    ("age", "string", "年龄覆盖"),
    ("workSuffix", "string", "工作值后缀标记(HTML)"),
    ("hobbySuffix", "string", "爱好值后缀标记(HTML)"),
    ("note", "string", "面板补充说明"),
    ("featNote", "string", "专长表补充说明"),
    ("race", "string", "种族名覆盖"),
    ("job", "string", "职业名覆盖"),
    ("mount", "string", "骑乘适性覆盖"),
    ("element", "string", "主元素抗性覆盖"),
    ("height", "string", "身高覆盖"),
    ("weight", "string", "体重覆盖"),
]

RACE_CATEGORY_MAP = [
    ("human", "类人生物"),
    ("machine", "机械"),
    ("god", "神"),
    ("fairy", "妖精"),
    ("undead", "不死"),
    ("dragon", "龙"),
    ("animal", "动物"),
    ("horror", "恐怖"),
    ("fish", "鱼"),
]

DEFAULT_EXTRA_LEVEL_ROWS = {
    "keeper_garden": (99999, 999999, 9999999, 99999999),
}


def _format_resist_range(lo: int, hi: int) -> str:
    l_lo, l_hi = resist_label(lo), resist_label(hi)
    vtext = str(lo) if lo == hi else f"{lo} ~ {hi}"
    if l_lo == l_hi:
        return f"{l_lo} ({vtext})"
    return f"{l_lo} ~ {l_hi} ({vtext})"


def _category_from_race(race: dict) -> str:
    tags = set(race.get("tag") or [])
    return "、".join(label for key, label in RACE_CATEGORY_MAP if key in tags)


def _sim_to_row(key: str, version: str, sim: dict, tables: dict) -> dict:
    row = {
        "id": key,
        "version": version,
        "lv": sim["lv"],
        "card": sim["card"],
        "name": sim["name"],
        "raceId": sim["raceId"],
        "race": sim["raceName"],
        "jobId": sim["jobId"],
        "job": sim["jobName"],
        "gender": sim["gender"],
        "faith": sim["faithName"],
        "life": sim["life"],
        "mana": sim["mana"],
        "vigor": sim["vigor"],
        "speed": sim["speed"],
        "luck": sim["luck"],
        "geneCap": sim["geneCap"],
        "dv": sim["dv"],
        "pv": sim["pv"],
        "pdr": sim["pdr"],
        "edr": sim["edr"],
        "pev": sim["pev"],
        "extraParts": sim["randomExtraParts"],
        "totalParts": sim["totalParts"],
        "work": sim["work"],
        "hobby": sim["hobby"],
        "mount": sim["mountApt"],
        "age": sim["age"],
        "height": sim["height"],
        "weight": sim["weight"],
        "category": _category_from_race(tables["races"][sim["raceId"]]),
        "animosity": sim["hostility"],
        "prefDist": sim["prefDist"],
        "moveChance": sim["moveChance"],
        "tactics": sim["tacticsName"],
        "moveRestriction": sim["aiIdle"],
        "actIdle": sim["actIdle"],
        "multisize": sim["multisize"],
        "element": sim["element"],
        "featsInnate": sim["featsInnate"],
        "featsOther": sim["featsOther"],
        "featNotes": sim["featNotes"],
    }
    for param, val in sim["attrs"].items():
        row[param] = val
    for sid, _col, *_ in SLOT_LAYOUT:
        row[_col] = sim["slotCounts"].get(sid, 0)
    for eid, col_key, _icon in RESIST_LAYOUT:
        raw = sim["resists"][eid]
        if "~" in raw:
            lo_s, hi_s = raw.split("~")
            lo, hi = int(lo_s.strip()), int(hi_s.strip())
        else:
            lo = hi = int(raw)
        row["res_" + col_key] = _format_resist_range(lo, hi)
    for eid in SKILL_TABX_IDS:
        sr, sp = sim["skills"].get(eid, ("", ""))
        row[f"s_{eid}"] = sr
        row[f"p_{eid}"] = sp
    return row


def build_tabx(fields: list[tuple[str, str, str]], rows: list[dict], description: str) -> dict:
    schema_fields = [{"name": name, "type": typ, "title": {"en": name, "zh": title}} for name, typ, title in fields]
    data = []
    for r in rows:
        out = []
        for name, typ, _title in fields:
            if typ == "number":
                v = r.get(name, 0)
                v = 0 if v == "" or v is None else int(v)
            else:
                v = r.get(name, "")
                v = "" if v is None else str(v)
            out.append(v)
        data.append(out)
    return {
        "license": "CC-BY-SA-4.0",
        "description": {"zh": description},
        "schema": {"fields": schema_fields},
        "data": data,
    }


def parse_extra_spec(spec: str) -> tuple[str, Path]:
    cid, sep, path = spec.partition("=")
    if not sep or not cid.strip() or not path.strip():
        raise argparse.ArgumentTypeError(f"--extra-chara 格式应为 id=数据目录：{spec}")
    return cid.strip(), Path(path).resolve()


def main() -> int:
    parser = argparse.ArgumentParser(description="生成 Data:Chara/Panel.tabx 与 PanelNotes.tabx")
    parser.add_argument("--stable-dir", required=True, type=Path, help="Stable 版本 data 目录")
    parser.add_argument("--stable-version", default="Stable 23.362.1", help="写入 Stable 行的版本标签")
    parser.add_argument(
        "--extra-chara",
        action="append",
        default=[],
        type=parse_extra_spec,
        help="额外角色及版本目录，格式 id=/path/to/data（可重复）",
    )
    parser.add_argument("--extra-version", default="Nightly 23.365", help="写入 --extra-chara 行的版本标签")
    parser.add_argument(
        "--notes-json",
        type=Path,
        help="可选：初始人工补充行 JSON 数组（仅在输出目录不存在 PanelNotes.tabx 时写入）",
    )
    parser.add_argument("--out-dir", required=True, type=Path, help="输出目录")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)

    stable_tables = load_sim_tables(args.stable_dir)
    rows: list[dict] = []
    skipped: list[tuple[str, str]] = []

    for cid in sorted(stable_tables["charas"]):
        chara = stable_tables["charas"][cid]
        job_id = chara.get("job") or ""
        if job_id == "*r" or job_id not in stable_tables["jobs"]:
            skipped.append((cid, f"职业未定：{job_id}"))
            continue
        sim = simulate_chara_at_level(stable_tables, cid, None)
        rows.append(_sim_to_row(cid, args.stable_version, sim, stable_tables))

        for lv in DEFAULT_EXTRA_LEVEL_ROWS.get(cid, ()):
            if lv == sim["lv"]:
                continue
            sim_lv = simulate_chara_at_level(stable_tables, cid, lv)
            rows.append(_sim_to_row(f"{cid}@{lv}", args.stable_version, sim_lv, stable_tables))

    if args.extra_chara:
        by_dir: dict[Path, list[str]] = {}
        for cid, ddir in args.extra_chara:
            by_dir.setdefault(ddir, []).append(cid)
        for ddir, cids in by_dir.items():
            ext_tables = load_sim_tables(ddir)
            for cid in cids:
                sim = simulate_chara_at_level(ext_tables, cid, None)
                rows.append(_sim_to_row(cid, args.extra_version, sim, ext_tables))

    row_keys = [r["id"] for r in rows]
    if len(row_keys) != len(set(row_keys)):
        raise RuntimeError("生成的 Panel 行键存在重复")

    panel_obj = build_tabx(
        PANEL_COLUMNS,
        rows,
        f"角色生成面板预计算数据（Stable 23.362.1 源表公式模拟，含单独补录的 Nightly 23.365 行；由 build_chara_panel_tabx.py 生成）",
    )
    validate_tabx_cells(panel_obj, "Panel")
    panel_path = args.out_dir / "Panel.tabx"
    panel_path.write_text(json.dumps(panel_obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    notes_path = args.out_dir / "PanelNotes.tabx"
    notes_written = False
    seed_notes: list[dict] = []
    if not notes_path.exists():
        if args.notes_json and args.notes_json.exists():
            seed_notes = json.loads(args.notes_json.read_text(encoding="utf-8"))
        notes_obj = build_tabx(NOTES_COLUMNS, seed_notes, "角色生成面板与专长表的人工补充说明（与 Panel.tabx 分开维护，按 id 与可选 level 匹配）")
        note_keys = [(r[0], r[1]) for r in notes_obj["data"]]
        if len(note_keys) != len(set(note_keys)):
            raise RuntimeError("PanelNotes 存在重复 (id, level) 行，请先合并同一角色的补充字段")
        validate_tabx_cells(notes_obj, "PanelNotes")
        notes_path.write_text(json.dumps(notes_obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        notes_written = True

    print(json.dumps({
        "panelRows": len(rows),
        "panelColumns": len(PANEL_COLUMNS),
        "panelBytes": panel_path.stat().st_size,
        "notesBytes": notes_path.stat().st_size,
        "notesRows": len(seed_notes) if notes_written else "保留已有 PanelNotes.tabx 未覆盖",
        "skippedCount": len(skipped),
        "skipped": skipped,
    }, ensure_ascii=False, indent=2))
    return 0

def validate_tabx_cells(tabx: dict, label: str) -> None:
    """硬断言所有单元格符合 TabularData 约束（字符串无换行/制表等控制字符且 <=400 字符）。"""
    fields = [f["name"] for f in tabx["schema"]["fields"]]
    for row in tabx["data"]:
        assert len(row) == len(fields), f"{label} 行列数不一致：{row[0]}"
        for fname, val in zip(fields, row):
            if isinstance(val, str):
                assert len(val) <= 400, f"{label} 单元格超 400 字符：{row[0]}.{fname} len={len(val)}"
                for ch in val:
                    assert ord(ch) >= 32, f"{label} 单元格含控制字符：{row[0]}.{fname} {ch!r}"



if __name__ == "__main__":
    raise SystemExit(main())
