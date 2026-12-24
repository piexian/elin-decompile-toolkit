#!/usr/bin/env python3
"""按游戏源码生成链精确模拟角色元素区间、潜力、专长列表与肢体（仅标准库）。

与 chara_panel.py 共用基础常量表，但按 Card.Create / Chara.OnCreate / Card.SetLv 的实际调用顺序与参数模拟：
  SetMainElement（含抗性合并） -> SetOwner（角色 elementMap 以 Fixed/lv=1 导入并触发 Feat.Apply）
  -> ApplyRace（肢体按 race.figure 与 ParseBodySlot 过滤、elementMap 以 DefaultLV 导入触发 Feat.Apply、骑乘难度专长）
  -> ApplyJob（elementMap 以 DefaultLV 导入触发 Feat.Apply） -> 条件 SetLv -> OnCreate 的 mutant/putty/baby 等 SetFeat。
"""
from __future__ import annotations
import json
import math
from pathlib import Path

import sys

try:
    from chara_panel import (
        ATTRIBUTE_PARAMS,
        FEAT_ATTRIBUTE_MODS,
        FEAT_BASE_MODS,
        FEAT_POTENTIAL_MODS,
        MAX_LEVEL,
        VALUE_CAP,
        _contribution_bounds,
        _element_map,
        _idiv,
        _job_map,
        _load_tables,
        _race_map,
        _resolve_tactics,
    )
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from chara_panel import (
        ATTRIBUTE_PARAMS,
        FEAT_ATTRIBUTE_MODS,
        FEAT_BASE_MODS,
        FEAT_POTENTIAL_MODS,
        MAX_LEVEL,
        VALUE_CAP,
        _contribution_bounds,
        _element_map,
        _idiv,
        _job_map,
        _load_tables,
        _race_map,
        _resolve_tactics,
    )

# race.figure 经 Chara.ParseBodySlot 识别的 9 种部位（未列出的字符如「脚」返回 -1 被跳过）。
PARSE_BODY_SLOT = {
    "頭": 30,
    "首": 31,
    "体": 32,
    "背": 33,
    "手": 35,
    "指": 36,
    "腕": 34,
    "腰": 37,
    "足": 39,
}

SLOT_LAYOUT = (
    (30, "head", "头", "Elin Icon Equipment Head.png"),
    (31, "neck", "颈", "Elin Icon Equipment Neck.png"),
    (32, "torso", "躯干", "Elin Icon Equipment Torso.png"),
    (33, "back", "背", "Elin Icon Equipment Back.png"),
    (35, "hand", "手", "Elin Icon Equipment Hand.png"),
    (36, "finger", "手指", "Elin Icon Equipment Finger.png"),
    (34, "arm", "手臂", "Elin Icon Equipment Arm.png"),
    (37, "waist", "腰", "Elin Icon Equipment Waist.png"),
    (39, "feet", "脚", "Elin Icon Equipment Feet.png"),
)

# 20 种抗性（含旧模板未展示的 970 腐烂、972 诅咒）；图标仅列线上已存在的文件，避免红链。
RESIST_LAYOUT = (
    (950, "fire", "Elin Icon UI S Fire Resistance.png"),
    (951, "cold", "Elin Icon UI S Cold Resistance.png"),
    (952, "lightning", "Elin Icon UI S Lightning Resistance.png"),
    (953, "darkness", "Elin Icon UI S Darkness Resistance.png"),
    (954, "mind", "Elin Icon UI S Mind Resistance.png"),
    (955, "poison", "Elin Icon UI S Poison Resistance.png"),
    (956, "nether", "Elin Icon UI S Nether Resistance.png"),
    (957, "sound", "Elin Icon UI S Sound Resistance.png"),
    (958, "nerve", "Elin Icon UI S Nerve Resistance.png"),
    (959, "chaos", "Elin Icon UI S Chaos Resistance.png"),
    (960, "holy", "Elin Icon UI S Holy Resistance.png"),
    (961, "magic", "Elin Icon UI S Magic Resistance.png"),
    (962, "ether", "Elin Icon UI S Ether Resistance.png"),
    (963, "acid", "Elin Icon UI S Acid Resistance.png"),
    (964, "cut", "Elin Icon UI S Cut Resistance.png"),
    (965, "impact", "Elin Icon UI S Impact Resistance.png"),
    (971, "damage", "Elin Icon UI S Void Resistance.png"),
    (970, "decay", ""),
    (972, "curse", ""),
    (973, "cat", "Elin Icon UI S Cat Resistance.png"),
)

# SetMainElement 中对立即元素的 -10 抗性修正（Chara.cs:2387-2411）。
MAIN_ELEMENT_OPPOSITE_RESIST = {
    910: 951,
    911: 950,
    912: 953,
    913: 952,
    916: 960,
    919: 956,
    925: 962,
    922: 965,
    921: 971,
    926: 961,
}

HOSTILITY_LABELS = {
    "Enemy": "敌对",
    "Neutral": "中立",
    "Friend": "友好",
    "Ally": "盟友",
}

# actIdle 标签：按 AI_Idle.cs:1030-1112 switch 与 Game.json idle_* 文案核对；cook 在 switch default 中无对应 idle_cook 键故不产出行为。
ACT_IDLE_LABELS = {
    "readBook": "读书",
    "buffMage": "圣光加护 / 飘浮",
    "buffThief": "猫眼",
    "buffGuildWatch": "重力场",
    "buffHealer": "体力恢复",
    "torture_snail": "鞭打附近的蜗牛",
    "baker": "揉面与烤面包",
    "banker": "数钱",
    "bartender": "调酒",
    "butcher": "切肉",
    "janitor": "清扫地板",
    "fisher": "处理鱼",
}

RESIST_POSITIVE = ("无", "有抗性", "强抗性", "极强的抗性", "免疫", "免疫+")
RESIST_NEGATIVE = ("无", "弱点", "致命的弱点")


def resist_label(value: int) -> str:
    """ButtonElement.cs:230-243 + Element.GetResistLv：C# 整数除法 v/5 截到 -2~4。"""
    lv = _idiv(int(value), 5)
    lv = max(-2, min(4, lv))
    if lv <= 0:
        return RESIST_NEGATIVE[-lv]
    return RESIST_POSITIVE[min(lv, 5)]


def fmt_range(lo: int, hi: int) -> str:
    return str(lo) if lo == hi else f"{lo} ~ {hi}"


class _ElementSlot:
    __slots__ = ("vbase_lo", "vbase_hi", "vs_lo", "vs_hi", "vsource_pot", "vpot")

    def __init__(self) -> None:
        self.vbase_lo = self.vbase_hi = 0
        self.vs_lo = self.vs_hi = 0
        self.vsource_pot = 0
        self.vpot = 0

    def vw(self) -> tuple[int, int]:
        return self.vbase_lo + self.vs_lo, self.vbase_hi + self.vs_hi


class SimContainer:
    """ElementContainer 的最小忠实模拟：vBase/vSource 区间、潜力修正与元素移除规则。"""

    def __init__(self, elements_meta: dict, chara_context: bool, body_slots: list[int]):
        self.elements_meta = elements_meta
        self.chara_context = chara_context
        self.body_slots = body_slots
        self.random_body_parts = 0
        self.entries: dict[int, _ElementSlot] = {}

    def _ensure(self, eid: int) -> _ElementSlot:
        s = self.entries.get(eid)
        if s is None:
            s = _ElementSlot()
            self.entries[eid] = s
        return s

    def _cleanup(self, eid: int, s: _ElementSlot) -> None:
        if (
            s.vbase_lo == 0
            and s.vbase_hi == 0
            and s.vs_lo == 0
            and s.vs_hi == 0
            and s.vsource_pot == 0
            and s.vpot == 0
        ):
            self.entries.pop(eid, None)

    def vw(self, eid: int) -> tuple[int, int]:
        s = self.entries.get(eid)
        return s.vw() if s is not None else (0, 0)

    def mod_base(self, eid: int, m: int) -> None:
        if not m:
            return
        s = self._ensure(eid)
        s.vbase_lo += m
        s.vbase_hi += m
        self._cleanup(eid, s)

    def set_vw(self, eid: int, lo: int, hi: int) -> None:
        s = self._ensure(eid)
        s.vbase_lo = lo - s.vs_lo
        s.vbase_hi = hi - s.vs_hi
        self._cleanup(eid, s)

    def mod_potential(self, eid: int, m: int) -> None:
        if not m:
            return
        s = self._ensure(eid)
        s.vpot = min(1000, s.vpot + m)

    def set_base(self, eid: int, v: int, potential: int = 0) -> None:
        s = self._ensure(eid)
        s.vbase_lo = s.vbase_hi = v
        s.vpot = potential

    def set_to(self, eid: int, v: int) -> None:
        s = self._ensure(eid)
        s.vbase_lo = v - s.vs_hi
        s.vbase_hi = v - s.vs_lo
        self._cleanup(eid, s)

    def _feat_apply(self, feat_id: int, a: int, chara_lv: int | None) -> None:
        """Feat.Apply(a, owner) 的非 hint 分支效果；chara_lv=None 表示临时容器（owner.Chara 为 null）。"""
        abs_a = abs(a)
        invert = 1 if a >= 0 else -1
        num = chara_lv if (chara_lv is not None and a > 0) else 0

        for ele, factor in FEAT_BASE_MODS.get(feat_id, ()):
            self.mod_base(ele, a * factor)
        for ele, factor in FEAT_POTENTIAL_MODS.get(feat_id, ()):
            self.mod_potential(ele, a * factor)
        if feat_id in FEAT_ATTRIBUTE_MODS:
            tier = 2 if abs_a == 1 else (4 if abs_a == 2 else 5)
            self.mod_base(FEAT_ATTRIBUTE_MODS[feat_id], tier * invert)
            self.mod_potential(FEAT_ATTRIBUTE_MODS[feat_id], a * 10)
        elif feat_id in (1630, 1631):
            tier = 2 if abs_a == 1 else (5 if abs_a == 2 else 10)
            self.mod_base(65 if feat_id == 1630 else 64, tier * invert)
        elif feat_id == 1633:
            self.mod_base(210, a * 3)
            self.mod_base(402, invert if abs_a == 3 else 0)
        elif feat_id == 1644:
            if self.chara_context and a > 0:
                self.random_body_parts += 1
            delta = (abs_a - 5) if abs_a > 5 else 0
            self.mod_base(60, delta * -3 * invert)
            self.mod_base(79, delta * -5 * invert)
            self.mod_base(77, delta * -3 * invert)
        elif feat_id == 1218:
            for ele in (950, 952, 955, 953, 958, 956, 954, 959, 964, 961):
                self.mod_base(ele, _idiv(a, 40))
        elif feat_id == 1551:
            self.mod_base(77, -a * (4 + _idiv(num, 5)))
        elif feat_id == 1552:
            self.mod_base(79, a * min(30 + _idiv(num, 5), 100))
        elif feat_id == 1553:
            value = 5 + _idiv(num, 3)
            self.mod_base(73, a * value)
            self.mod_base(77, -a * value)
        elif feat_id == 1554:
            self.mod_base(404, a * 10)
            self.mod_base(401, a)
            self.mod_base(79, a * (10 + _idiv(num, 5)))
        elif feat_id == 1555:
            self.mod_base(65, a * (12 + num))
            self.mod_base(77, -a * (5 + _idiv(num, 5)))
        elif feat_id == 1556:
            self.mod_base(64, -a * (10 + num))
            self.mod_base(67, a * (5 + _idiv(num, 2)))
        elif feat_id == 1557:
            self.mod_base(71, -a * (5 + _idiv(num, 3)))
            self.mod_base(72, -a * (4 + _idiv(num, 4)))
            self.mod_base(74, a * (6 + _idiv(num, 2)))
            self.mod_base(75, a * (2 + _idiv(num, 6)))
        elif feat_id == 1560:
            self.mod_base(60, -a * 15)
            self.mod_base(70, -a * (4 + _idiv(num, 3)))
        elif feat_id == 1561:
            self.mod_base(61, -a * 15)
            self.mod_base(76, -a * (4 + _idiv(num, 3)))
        elif feat_id == 1562:
            self.mod_base(65, a * (15 + _idiv(num, 2)))
            self.mod_base(79, -a * (10 + _idiv(num, 5)))
        elif feat_id == 1563:
            self.mod_base(77, -a * (3 + _idiv(num, 4)))

    def apply_map(
        self,
        mapping: dict[int, int],
        lv: int,
        source_type: str,
        apply_feat: bool,
        chara_lv_for_feat: int | None,
    ) -> None:
        """ElementContainer.ApplyElementMap：map 为 Dictionary 键唯一；num2 单次上限 99,999,999。"""
        lv_clamped = min(int(lv), MAX_LEVEL)
        for eid in sorted(mapping):
            value = mapping[eid]
            if not value:
                continue
            meta = self.elements_meta.get(eid)
            if meta is None:
                raise ValueError(f"元素 id 不存在：{eid}")
            s = self._ensure(eid)
            if meta.get("category") == "skill" and value > 1:
                s.vsource_pot += value * 10
            if source_type == "Fixed":
                lo = hi = value
            else:
                lo, hi = _contribution_bounds(value, lv_clamped, int(meta.get("lvFactor") or 0))
            if lo >= VALUE_CAP:
                lo = VALUE_CAP
            if hi >= VALUE_CAP:
                hi = VALUE_CAP
            s.vs_lo += lo
            s.vs_hi += hi
            if apply_feat and meta.get("type") == "Feat":
                # 专长 lvFactor 全为 0，num2 为精确整数 v
                self._feat_apply(eid, lo, chara_lv_for_feat)
                self._cleanup(eid, s)

    def set_feat(self, fid: int, target_v: int, chara_lv_now: int) -> None:
        """Chara.SetFeat(id, value)：移除旧正值再按 SetBase 后 ValueWithoutLink 调 Feat.Apply。"""
        cur_lo, cur_hi = self.vw(fid)
        cur = cur_lo
        if cur > 0:
            if target_v == cur:
                return
            self._feat_apply(fid, -cur, chara_lv_now)
        s = self._ensure(fid)
        # SetBase(id, value - vSource) 后 ValueWithoutLink 恰为 value
        s.vbase_lo = s.vbase_hi = target_v - s.vs_lo
        s.vpot = 0
        if target_v != 0:
            self._feat_apply(fid, target_v, chara_lv_now)
        self._cleanup(fid, s)


def _set_main_element(container: SimContainer, alias2id: dict[str, int], me_row: dict, v: int) -> None:
    me_id = int(me_row["id"])
    container.set_base(me_id, 10 if v == 0 else v)
    ref_alias = me_row.get("aliasRef") or ""
    if ref_alias and ref_alias in alias2id:
        container.mod_base(alias2id[ref_alias], 20)
    opp = MAIN_ELEMENT_OPPOSITE_RESIST.get(me_id)
    if opp is not None:
        container.mod_base(opp, -10)



def _read_json(path: Path):
    if not path.is_file():
        raise ValueError(f"缺少数据文件：{path}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        raise ValueError(f"缺少数据文件：{path}")
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def load_sim_tables(data_dir: Path) -> dict:
    """加载模拟所需表与语言包；兼容工具箱转换目录（*.jsonl + data/lang）与游戏发布目录（*.json + 同级 lang）。"""
    data_dir = Path(data_dir)
    lang_dir = data_dir / "lang"
    if not lang_dir.is_dir():
        lang_dir = data_dir.parent / "lang"

    if (data_dir / "charas_full.jsonl").is_file():
        charas_list = _read_jsonl(data_dir / "charas_full.jsonl")
        elements_list = _read_jsonl(data_dir / "elements.jsonl")
    elif (data_dir / "charas.json").is_file() and (data_dir / "elements.json").is_file():
        charas_list = _read_json(data_dir / "charas.json")
        elements_list = _read_json(data_dir / "elements.json")
    else:
        raise ValueError(f"{data_dir} 既不是工具箱 data 目录也不是游戏发布 data 目录")

    tables = {
        "charas": {r["id"]: r for r in charas_list},
        "races": {r["id"]: r for r in _read_json(data_dir / "races.json")},
        "jobs": {r["id"]: r for r in _read_json(data_dir / "jobs.json")},
        "tactics": {r["id"]: r for r in _read_json(data_dir / "tactics.json")},
        "elements": {r["id"]: r for r in elements_list},
        "lang": {name: _read_json(lang_dir / f"{name}.json") for name in ("Chara", "Race", "Job", "Element", "Tactics", "Religion")},
    }

    hobbies = _read_json(data_dir / "hobbies.json")
    religions = _read_json(data_dir / "religions.json")
    tables["religion_ids"] = {r["id"] for r in religions}
    tables["hobby_alias_to_name"] = {}
    lang_hobby = _read_json(lang_dir / "Hobby.json")
    for h in hobbies:
        hrow = lang_hobby.get(str(h["id"]), {})
        hname = hrow.get("name") or h.get("name") or h.get("alias")
        for key in (h.get("alias"), str(h["id"]), h.get("name")):
            if key:
                tables["hobby_alias_to_name"][str(key)] = hname
    tables["alias2id"] = {e["alias"]: eid for eid, e in tables["elements"].items()}
    return tables

def _chara_display_name(lang_row: dict, chara_id: str) -> str:
    """角色显示名：lang name 为 *r 或空时依次回退 aka、name_EN、aka_EN。"""
    for key in ("name", "aka", "name_EN", "aka_EN"):
        v = str(lang_row.get(key) or "").strip()
        if v and not v.startswith("*"):
            return v
    return chara_id


ID_FEMALE_CHARAS = ("shojo", "sister", "sister_cat", "younglady", "sister_undead")


def _gender_of(chara: dict) -> str:
    """性别按 Biography.Generate：bio 非空按首段 n/f/其他，否则 idFemale 与 roran 种族固定女性。"""
    bio = (chara.get("bio") or "").strip()
    if bio:
        b0 = bio.split("/")[0]
        if b0 == "n":
            return "中性"
        return "女性" if b0 == "f" else "男性"
    if chara.get("id") in ID_FEMALE_CHARAS or chara.get("race") == "roran":
        return "女性"
    return "随机"


def _hobby_work_text(chara: dict, field: str, hobby_map: dict[str, str]) -> str:
    arr = chara.get(field) or []
    names = []
    for raw in arr:
        key = str(raw).strip()
        nm = hobby_map.get(key)
        if nm and nm not in names:
            names.append(nm)
    if not names:
        return "随机"
    return "、".join(names)


def _act_idle_text(chara: dict) -> str:
    labels = []
    for raw in chara.get("actIdle") or []:
        key = str(raw).split("/")[0].strip()
        nm = ACT_IDLE_LABELS.get(key)
        if nm and nm not in labels:
            labels.append(nm)
    return "、".join(labels)


def _bio_numbers(chara: dict, race: dict) -> tuple[str, str, str]:
    """年龄、身高、体重：bio 指定时取固定值，否则按 Biography.GenerateBirthday/GenerateAppearance 区间。"""
    bio = (chara.get("bio") or "").split("/")
    age_lo, age_hi = int(race.get("age", [0, 0])[0]), int(race.get("age", [0, 0])[1]) - 1
    if len(bio) > 1 and bio[1].strip().lstrip("-").isdigit():
        age_text = bio[1].strip()
    else:
        age_text = fmt_range(age_lo, max(age_lo, age_hi))

    h_base = int(race.get("height") or 0)
    spread = h_base // 5
    h_lo, h_hi = h_base - spread, h_base + spread
    tags = chara.get("tag") or []
    if "mini" in tags:
        h_lo, h_hi = _idiv(h_lo, 10), _idiv(h_hi, 10)
    if "maxi" in tags:
        h_lo, h_hi = h_lo * 10, h_hi * 10

    if len(bio) > 2 and bio[2].strip().lstrip("-").isdigit():
        h_text = bio[2].strip()
        h_for_w_lo = h_for_w_hi = int(h_text)
    else:
        h_text = fmt_range(h_lo, h_hi)
        h_for_w_lo, h_for_w_hi = max(0, h_lo), max(0, h_hi)

    if len(bio) > 3 and bio[3].strip().lstrip("-").isdigit():
        w_text = bio[3].strip()
    else:
        w_lo = _idiv(h_for_w_lo * h_for_w_lo * 18, 10000)
        w_hi = _idiv(h_for_w_hi * h_for_w_hi * 23, 10000)
        w_text = fmt_range(w_lo, max(w_lo, w_hi))
    return age_text, h_text, w_text


def _feat_full_name(feat_row: dict, name_raw: str, value: int) -> str:
    """Feat.FullName：阶段名数组按 TryGet(Value-1) 取值，单阶段且 max>1 且 Value>1 加空格等级。"""
    arr = str(name_raw or feat_row.get("alias") or "").split("\n")
    idx = max(0, min(len(arr) - 1, value - 1))
    base = arr[idx]
    maxv = int(feat_row.get("max") or 1)
    if maxv > 1 and len(arr) == 1 and value > 1:
        return f"{base} {value}"
    return base


def simulate_chara_at_level(tables: dict, chara_id: str, level: int | None = None) -> dict:
    """生成指定等级角色的一次完整源表面板模拟结果（字典，供 TabX 构建或测试断言使用）。"""
    chara = tables["charas"].get(chara_id)
    if chara is None:
        raise ValueError(f"找不到角色 id：{chara_id}")
    race_id = chara.get("race") or ""
    job_id = chara.get("job") or ""
    race = tables["races"].get(race_id)
    job = tables["jobs"].get(job_id)
    if race is None:
        raise ValueError(f"{chara_id} 的种族不存在：{race_id}")
    if job is None or job_id == "*r":
        raise ValueError(f"{chara_id} 的职业无法确定：{job_id or '空'}")

    default_lv = int(chara.get("LV") or 1)
    target_lv = int(level if level is not None else default_lv)
    if target_lv < 1:
        raise ValueError(f"等级必须 ≥ 1：{target_lv}")

    elements_meta = tables["elements"]
    el_lang = tables["lang"]["Element"]
    alias2id = tables["alias2id"]
    chara_map = _element_map(chara.get("elements"))
    race_map = _race_map(race)
    job_map = _job_map(job)

    # 主元素候选（mainElement 形如 ["Fire", "Cold/20"]，alias 键为 eleFire 等）
    me_candidates = []
    for raw in chara.get("mainElement") or []:
        parts = str(raw).split("/")
        key = parts[0].strip()
        v = int(parts[1]) if len(parts) > 1 and parts[1].strip().lstrip("-").isdigit() else 0
        row = elements_meta.get(alias2id.get("ele" + key))
        if row is not None:
            me_candidates.append((row, v))
    me_names_all = [
        (el_lang.get(str(row["id"]), {}).get("name") or row.get("alias") or str(row["id"]))
        for row, _ in me_candidates
    ]
    me_text = ""
    if len(me_names_all) == 1:
        me_text = me_names_all[0]
    elif len(me_names_all) > 1:
        me_text = "、".join(me_names_all) + "（随机其一）"

    # 对每个主元素候选分别完整模拟，逐元素取各候选区间的包络，避免漏掉主元素对最终值的组合影响。
    runs = []
    me_list = me_candidates if me_candidates else [None]
    for me_choice in me_list:
        body_slots: list[int] = []
        cont = SimContainer(elements_meta, True, body_slots)
        cur_lv = target_lv

        if me_choice is not None:
            _set_main_element(cont, alias2id, me_choice[0], me_choice[1])

        # Card.Create -> elements.SetOwner(this, applyFeat: true)（角色自身 elementMap 以 Fixed/lv=1）
        cont.apply_map(chara_map, 1, "Fixed", True, default_lv)

        # ApplyRace：先加 race.figure 肢体，再应用种族 elementMap（DefaultLV，applyFeat=true）
        for token in str(race.get("figure") or "").split("|"):
            sid = PARSE_BODY_SLOT.get(token)
            if sid is not None:
                body_slots.append(sid)
        cont.apply_map(race_map, default_lv, "Chara", True, default_lv)

        feat_notes: list[str] = []
        player_like = chara_id in ("chara", "player")
        random_feat_ids: set[int] = set()
        if race_id == "bike" and chara_id != "bike_cub":
            random_feat_ids.add(1423)
            feat_notes.append("「极速难驭」在生成时固定为 10 级。" if player_like else "「极速难驭」等级在生成时 1～10 随机。")
        if chara_id == "moa":
            random_feat_ids.add(1423)
            feat_notes.append("「极速难驭」在生成时固定为 7 级。" if player_like else "「极速难驭」等级在生成时 1～7 随机。")
        if race_id == "horse":
            random_feat_ids.add(1423)
            feat_notes.append("「极速难驭」在生成时固定为 5 级（20% 概率获得）。" if player_like else "有 20% 概率在生成时获得「极速难驭」（等级 1～5 随机）。")

        # ApplyJob：应用职业 elementMap（DefaultLV，applyFeat=true）
        cont.apply_map(job_map, default_lv, "Chara", True, default_lv)

        # Chara.OnCreate: if (num != source.LV) SetLv(num)
        if target_lv != default_lv:
            temp = SimContainer(elements_meta, False, [])
            temp.apply_map(job_map, target_lv, "Chara", False, None)
            temp.apply_map(race_map, target_lv, "Chara", False, None)
            temp.apply_map(chara_map, 1, "Chara", True, None)
            for eid in list(cont.entries.keys()):
                meta = elements_meta.get(eid, {})
                if meta.get("category") in ("attribute", "skill"):
                    tlo, thi = temp.vw(eid)
                    if (tlo, thi) != (0, 0):
                        cont.set_vw(eid, tlo, thi)
            if target_lv > default_lv and 286 in cont.entries:
                lo, hi = cont.vw(286)
                nlo = 50 + math.isqrt(lo - 50) if lo > 50 else lo
                nhi = 50 + math.isqrt(hi - 50) if hi > 50 else hi
                cont.set_vw(286, nlo, nhi)

        # Chara.OnCreate 末尾的种族/角色 SetFeat 特例
        if cur_lv > 5 and race_id == "mutant":
            cap = min(1 + _idiv(cur_lv, 5), 20)
            for k in range(1, cap + 1):
                cont.set_feat(1644, k, cur_lv)
        if chara_id in ("putty_mech_b", "putty_mech", "robot"):
            # SetFeat(1248, 1 + rnd(5)) 等级 1~5 随机；1248 不改属性，单独记录概率说明
            random_feat_ids.add(1248)
            cont.set_feat(1248, 1, cur_lv)
            feat_notes.append("「失败品」等级在生成时 1～5 随机。")
        if chara_id in ("shojo", "younglady"):
            feat_notes.append("有 5% 概率在生成时天生拥有「大家一起！」（1 级）。")
        if chara_id in ("baby", "ika"):
            cont.set_feat(1232, 3, cur_lv)

        # 专长汇总：先取角色容器 Value != 0 的专长，再按 ListElements 规则补入 faithElements 中尚未出现的专长
        innate: list[tuple[int, int]] = []
        other: list[tuple[int, int]] = []
        seen_feats: set[int] = set()

        def _collect_feat(fid: int, val: int) -> None:
            if fid in seen_feats or val == 0:
                return
            seen_feats.add(fid)
            meta = elements_meta[fid]
            tags = meta.get("tag") or []
            if "innate" in tags:
                innate.append((fid, val))
            else:
                other.append((fid, val))

        for eid, s in cont.entries.items():
            meta = elements_meta.get(eid, {})
            if meta.get("category") == "feat" and meta.get("type") == "Feat":
                lo, hi = s.vw()
                if lo != hi:
                    # 理论上 feat 的 vSource 不受随机影响（lvFactor=0），保底报错以便发现异常
                    raise AssertionError(f"{chara_id} 专长 {eid} 出现非精确区间：{(lo, hi)}")
                _collect_feat(eid, lo)

        faith_id = (chara.get("faith") or "").strip()
        fixed_faith = faith_id if (faith_id and faith_id in tables["religion_ids"]) else ""
        if fixed_faith:
            has_1228 = cont.vw(1228)[0] != 0
            exempt = (fixed_faith == "eyth" and not has_1228)
            god_eid = alias2id.get(f"featGod_{fixed_faith}1")
            if not exempt and god_eid is not None:
                _collect_feat(god_eid, 1)
        else:
            feat_notes.append("出生时信仰随机决定（狐镇等特殊区域除外），同时获得对应神明的加护（先天专长）。")

        # 过滤掉生成时被随机等级覆盖的专长，统一在表下注明随机区间
        if random_feat_ids:
            innate = [(fid, val) for fid, val in innate if fid not in random_feat_ids]
            other = [(fid, val) for fid, val in other if fid not in random_feat_ids]

        # 专长按元素 id 升序（与人物窗 SortMode.ByID 一致）
        innate.sort(key=lambda kv: kv[0])
        other.sort(key=lambda kv: kv[0])

        runs.append({
            "cont": cont,
            "cur_lv": cur_lv,
            "innate": innate,
            "other": other,
            "feat_notes": feat_notes,
        })

    # 跨主元素候选合并数值区间与技能潜力（潜力取各候选最小～最大，若不同则统一显示标称基础潜力并记录）
    base_run = runs[0]
    all_eids = set()
    for r in runs:
        all_eids.update(r["cont"].entries.keys())

    val_bounds: dict[int, tuple[int, int]] = {}
    pot_bounds: dict[int, tuple[int, int]] = {}
    for eid in all_eids:
        los = [r["cont"].vw(eid)[0] for r in runs]
        his = [r["cont"].vw(eid)[1] for r in runs]
        val_bounds[eid] = (min(los), max(his))
        meta = elements_meta.get(eid, {})
        if meta.get("category") == "skill":
            ps = [100 + r["cont"].entries.get(eid, _ElementSlot()).vsource_pot + r["cont"].entries.get(eid, _ElementSlot()).vpot for r in runs]
            pot_bounds[eid] = (min(ps), max(ps))

    # 肢体合并：取第一个候选的确定部位计数与随机附加部位数（主元素不改变肢体结构）
    slot_counts = {sid: 0 for sid, *_ in SLOT_LAYOUT}
    for sid in base_run["cont"].body_slots:
        slot_counts[sid] = slot_counts.get(sid, 0) + 1
    random_extra_parts = base_run["cont"].random_body_parts
    total_parts = sum(slot_counts.values()) + random_extra_parts

    # 专长合并：跨候选取共有固定条目（若候选间不同则保守取基准候选并在备注说明）
    innate_pairs = base_run["innate"]
    other_pairs = base_run["other"]
    feat_notes = list(dict.fromkeys(base_run["feat_notes"]))
    if any(r["innate"] != innate_pairs or r["other"] != other_pairs for r in runs):
        feat_notes.append("专长构成随生成时主元素/特性抽选存在差异，此处列出基准形态。")

    def _vals_for_skill(eid: int) -> tuple[str, str]:
        if eid not in val_bounds:
            return "", ""
        lo, hi = val_bounds[eid]
        plo, phi = pot_bounds.get(eid, (100, 100))
        # 源表拥有的技能（值区间非全 0 或条目来自 map 且非被清理）：由 entries 存在且 (lo, hi) 非全 0 判定
        present = any(eid in r["cont"].entries for r in runs)
        if not present or (lo == 0 and hi == 0):
            return "", ""
        pot_text = str(plo) if plo == phi else f"{plo}~{phi}"
        return fmt_range(lo, hi), pot_text

    skills_out = {}
    for eid, meta in elements_meta.items():
        if meta.get("category") == "skill":
            srange, s_pot = _vals_for_skill(eid)
            skills_out[eid] = (srange, s_pot)

    # DV / PV 游戏面板公式（Chara.cs:748-790，非 PC 派系 NPC 分支）
    lv_bonus = base_run["cur_lv"]
    lv_bonus = lv_bonus if lv_bonus <= 50 else 50 + _idiv(lv_bonus - 50, 10)

    def _dv_pv(eid: int, race_stat: int) -> str:
        lo, hi = val_bounds.get(eid, (0, 0))

        def calc(v: int) -> int:
            return lv_bonus + _idiv(v * (100 + lv_bonus + race_stat * 5), 100)

        return fmt_range(calc(lo), calc(hi))

    host_raw = (chara.get("hostility") or "").strip()
    animosity = HOSTILITY_LABELS.get(host_raw, "敌对") if host_raw else "敌对"

    tags_c = chara.get("tag") or []
    race_tags = race.get("tag") or []
    if "ride" in tags_c or ("ride" not in tags_c and "noRide" not in tags_c and "ride" in race_tags):
        mount_apt = "良好"
    elif "noRide" in tags_c or "noRide" in race_tags:
        mount_apt = "差"
    else:
        mount_apt = "普通"

    tactics_row, tactics_key = _resolve_tactics(chara, job_id, tables["tactics"])
    ai_param = chara.get("aiParam") or []
    pref_dist = ai_param[0] if len(ai_param) > 0 else tactics_row.get("dist")
    move_chance = ai_param[1] if len(ai_param) > 1 else tactics_row.get("move")

    age_text, height_text, weight_text = _bio_numbers(chara, race)
    multisize_text = ""
    if chara.get("multisize"):
        w = int(chara.get("W") or 2)
        h = int(chara.get("H") or w)
        multisize_text = f"{w} x {h}"

    ai_idle_raw = (chara.get("aiIdle") or "").strip()
    ai_idle_text = ai_idle_raw if ai_idle_raw in ("stand", "root") else ""

    res_out = {}
    for eid, *_ in RESIST_LAYOUT:
        lo, hi = val_bounds.get(eid, (0, 0))
        res_out[eid] = fmt_range(lo, hi)

    return {
        "id": chara_id,
        "lv": target_lv,
        "lvFactorCapNote": target_lv > MAX_LEVEL,
        "card": int(chara["_id"]) if chara.get("_id") is not None else 0,
        "name": _chara_display_name(tables["lang"]["Chara"].get(chara_id, {}), chara_id),
        "raceId": race_id,
        "raceName": (tables["lang"]["Race"].get(race_id, {}).get("name") or race_id),
        "jobId": job_id,
        "jobName": (tables["lang"]["Job"].get(job_id, {}).get("name") or job_id),
        "gender": _gender_of(chara),
        "faithId": faith_id,
        "faithName": ((tables["lang"]["Religion"].get(faith_id) or {}).get("name") if faith_id else "") or ("随机" if not faith_id else faith_id),
        "life": fmt_range(*val_bounds.get(60, (0, 0))) if 60 in val_bounds else "",
        "mana": fmt_range(*val_bounds.get(61, (0, 0))) if 61 in val_bounds else "",
        "vigor": fmt_range(*val_bounds.get(62, (0, 0))) if 62 in val_bounds else "",
        "speed": fmt_range(*val_bounds.get(79, (0, 0))) if 79 in val_bounds else "",
        "luck": fmt_range(*val_bounds.get(78, (0, 0))) if 78 in val_bounds and val_bounds[78] != (0, 0) else "",
        "attrs": {param: fmt_range(*val_bounds[eid]) for eid, param in ATTRIBUTE_PARAMS.items() if eid in val_bounds},
        "dv": _dv_pv(64, int(race.get("DV") or 0)),
        "pv": _dv_pv(65, int(race.get("PV") or 0)),
        "pdr": (lambda v: fmt_range(*v) if v != (0, 0) else "")(val_bounds.get(55, (0, 0))),
        "edr": (lambda v: fmt_range(*v) if v != (0, 0) else "")(val_bounds.get(56, (0, 0))),
        "pev": (lambda v: fmt_range(*v) if v != (0, 0) else "")(val_bounds.get(57, (0, 0))),
        "geneCap": "" if race.get("geneCap") is None else str(race["geneCap"]),
        "slotCounts": slot_counts,
        "randomExtraParts": random_extra_parts,
        "totalParts": total_parts,
        "work": _hobby_work_text(chara, "works", tables["hobby_alias_to_name"]),
        "hobby": _hobby_work_text(chara, "hobbies", tables["hobby_alias_to_name"]),
        "mountApt": mount_apt,
        "age": age_text,
        "height": height_text,
        "weight": weight_text,
        "raceTags": "、".join(str(t) for t in race_tags),
        "hostility": animosity,
        "prefDist": "" if pref_dist is None else str(pref_dist),
        "moveChance": "" if move_chance is None else str(move_chance),
        "tacticsId": tactics_key,
        "tacticsName": (tables["lang"]["Tactics"].get(tactics_key) or {}).get("name") or tactics_key,
        "aiIdle": ai_idle_text,
        "actIdle": _act_idle_text(chara),
        "multisize": multisize_text,
        "element": me_text,
        "resists": res_out,
        "skills": skills_out,
        "featsInnatePairs": innate_pairs,
        "featsOtherPairs": other_pairs,
        "featsInnate": ",".join(f"{fid}:{val}" for fid, val in innate_pairs),
        "featsOther": ",".join(f"{fid}:{val}" for fid, val in other_pairs),
        "featNotes": " ".join(feat_notes),
    }
