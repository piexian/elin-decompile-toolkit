"""SourceElement 行解析与整表提取（_L 扩展列与 [NonSerialized] 标志不在流里）。"""

from ..binary import BinaryCursor
from .core import extract_table

# (字段名, 类型)；类型 i=int, f=float32, s=string, ia=int[], sa=string[]
FIELDS = [
    ("_index", "i"),
    ("id", "i"),
    ("alias", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("altname_JP", "s"),
    ("altname", "s"),
    ("aliasParent", "s"),
    ("aliasRef", "s"),
    ("aliasMtp", "s"),
    ("parentFactor", "f"),
    ("lvFactor", "i"),
    ("encFactor", "i"),
    ("encSlot", "s"),
    ("mtp", "i"),
    ("LV", "i"),
    ("chance", "i"),
    ("value", "i"),
    ("cost", "ia"),
    ("geneSlot", "i"),
    ("sort", "i"),
    ("target", "s"),
    ("proc", "sa"),
    ("type", "s"),
    ("group", "s"),
    ("category", "s"),
    ("categorySub", "s"),
    ("abilityType", "sa"),
    ("tag", "sa"),
    ("thing", "s"),
    ("eleP", "i"),
    ("cooldown", "i"),
    ("charge", "i"),
    ("radius", "f"),
    ("max", "i"),
    ("req", "sa"),
    ("idTrainer", "s"),
    ("partySkill", "i"),
    ("tagTrainer", "s"),
    ("levelBonus_JP", "s"),
    ("levelBonus", "s"),
    ("foodEffect", "sa"),
    ("langAct", "sa"),
    ("detail_JP", "s"),
    ("detail", "s"),
    ("textPhase_JP", "s"),
    ("textPhase", "s"),
    ("textExtra_JP", "s"),
    ("textExtra", "s"),
    ("textInc_JP", "s"),
    ("textInc", "s"),
    ("textDec_JP", "s"),
    ("textDec", "s"),
    ("textAlt_JP", "sa"),
    ("textAlt", "sa"),
    ("adjective_JP", "sa"),
    ("adjective", "sa"),
    ("idMold", "i"),
]


def parse_row(c: BinaryCursor) -> dict:
    """按 FIELDS 声明序解析一行（含末尾 idMold 字段，兼容全部元素法术行）。"""
    row = {}
    for name, typ in FIELDS:
        if typ == "i":
            row[name] = c.int()
        elif typ == "f":
            row[name] = c.float()
        elif typ == "s":
            row[name] = c.string()
        elif typ == "ia":
            row[name] = c.int_array(64)
        else:
            row[name] = c.str_array(64)
    return row


def extract(data: bytes) -> list[dict]:
    """按 SourceElement 对象头严格提取全部行（含 50100+ 元素法术）。"""
    return extract_table(data, "SourceElement", parse_row, (500, 5000))[0]


def build_outputs(rows: list) -> list[dict]:
    """生成 elements.jsonl 行，保留旧字段并补齐冷却、充能、半径与关联属性。"""
    out = []
    for r in rows:
        out.append(
            {
                "id": r["id"],
                "alias": r["alias"],
                "group": r["group"],
                "name_en": r["name"],
                "name_jp": r["name_JP"],
                "aliasParent": r["aliasParent"],
                "aliasRef": r["aliasRef"],
                "aliasMtp": r["aliasMtp"],
                "parentFactor": r["parentFactor"],
                "encSlot": r["encSlot"],
                "encFactor": r["encFactor"],
                "lvFactor": r["lvFactor"],
                "mtp": r["mtp"],
                "LV": r["LV"],
                "chance": r["chance"],
                "value": r["value"],
                "cost": r["cost"],
                "geneSlot": r["geneSlot"],
                "sort": r["sort"],
                "target": r["target"],
                "proc": r["proc"],
                "type": r["type"],
                "category": r["category"],
                "categorySub": r["categorySub"],
                "abilityType": r["abilityType"],
                "tag": r["tag"],
                "thing": r["thing"],
                "eleP": r["eleP"],
                "cooldown": r["cooldown"],
                "charge": r["charge"],
                "radius": r["radius"],
                "max": r["max"],
                "req": r["req"],
                "idTrainer": r["idTrainer"],
                "partySkill": r["partySkill"],
                "tagTrainer": r["tagTrainer"],
                "levelBonus": r["levelBonus"],
                "levelBonus_JP": r["levelBonus_JP"],
                "foodEffect": r["foodEffect"],
                "idMold": r["idMold"],
                "detail_jp": r["detail_JP"],
                "detail_en": r["detail"],
            }
        )
    return out
