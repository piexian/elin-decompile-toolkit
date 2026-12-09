"""机制类二进制源表提取：加工配方、工作爱好、状态、骰子公式、研究、检定、战术、收藏品与关键道具。"""

from ..binary import BinaryCursor


def parse_fields(c: BinaryCursor, fields: list[tuple[str, str]], row: dict | None = None) -> dict:
    """按声明序解析 (字段名, 类型) 列表；类型 i/f/b/s/ia/sa。"""
    if row is None:
        row = {"_index": c.int()}
    for name, typ in fields:
        if typ == "i":
            row[name] = c.int()
        elif typ == "f":
            row[name] = c.float()
        elif typ == "b":
            row[name] = c.boolean()
        elif typ == "s":
            row[name] = c.string()
        elif typ == "ia":
            row[name] = c.int_array(256)
        else:
            row[name] = c.str_array(64)
    return row


RECIPE_FIELDS = [
    ("id", "i"),
    ("factory", "s"),
    ("type", "s"),
    ("thing", "s"),
    ("num", "s"),
    ("sp", "i"),
    ("time", "i"),
    ("ing1", "sa"),
    ("ing2", "sa"),
    ("ing3", "sa"),
    ("tag", "sa"),
]

HOBBY_FIELDS = [
    ("id", "i"),
    ("alias", "s"),
    ("type", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("ai", "s"),
    ("talk", "s"),
    ("area", "s"),
    ("destTrait", "s"),
    ("workTag", "s"),
    ("expedition", "s"),
    ("resources", "ia"),
    ("randomRange", "i"),
    ("modifiers", "sa"),
    ("tax", "i"),
    ("things", "sa"),
    ("elements", "ia"),
    ("skill", "s"),
    ("detail_JP", "s"),
    ("detail", "s"),
]

STAT_FIELDS = [
    ("id", "i"),
    ("alias", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("type", "s"),
    ("group", "s"),
    ("curse", "s"),
    ("duration", "s"),
    ("durationMax", "i"),
    ("hexPower", "i"),
    ("negate", "sa"),
    ("defenseAttb", "sa"),
    ("resistance", "sa"),
    ("gainRes", "i"),
    ("elements", "sa"),
    ("nullify", "sa"),
    ("tag", "sa"),
    ("phase", "ia"),
    ("colors", "s"),
    ("element", "s"),
    ("effect", "sa"),
    ("strPhase_JP", "sa"),
    ("strPhase", "sa"),
    ("textPhase_JP", "s"),
    ("textPhase", "s"),
    ("textEnd_JP", "s"),
    ("textEnd", "s"),
    ("textPhase2_JP", "s"),
    ("textPhase2", "s"),
    ("gradient", "s"),
    ("invert", "b"),
    ("detail_JP", "s"),
    ("detail", "s"),
]

CALC_FIELDS = [
    ("id", "s"),
    ("num", "s"),
    ("sides", "s"),
    ("bonus", "s"),
]

RESEARCH_FIELDS = [
    ("id", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("resource", "sa"),
    ("money", "i"),
    ("tech", "i"),
    ("req", "s"),
    ("type", "s"),
    ("expMod", "i"),
    ("maxLv", "i"),
    ("reward", "s"),
    ("detail_JP", "s"),
    ("detail", "s"),
]

HOME_RESOURCE_FIELDS = [
    ("id", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("expMod", "i"),
    ("maxLv", "i"),
    ("reward", "sa"),
    ("detail_JP", "s"),
    ("detail", "s"),
]

CHECK_FIELDS = [
    ("id", "s"),
    ("element", "i"),
    ("targetElement", "i"),
    ("subFactor", "f"),
    ("targetSubFactor", "f"),
    ("baseDC", "i"),
    ("critRange", "i"),
    ("fumbleRange", "i"),
    ("dice", "i"),
    ("lvMod", "f"),
]

TACTICS_FIELDS = [
    ("id", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("dist", "i"),
    ("move", "i"),
    ("movePC", "i"),
    ("party", "i"),
    ("taunt", "i"),
    ("melee", "i"),
    ("range", "i"),
    ("spell", "i"),
    ("heal", "i"),
    ("summon", "i"),
    ("buff", "i"),
    ("debuff", "i"),
    ("tag", "sa"),
    ("detail_JP", "s"),
    ("detail", "s"),
]

COLLECTIBLE_FIELDS = [
    ("id", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("rarity", "i"),
    ("prefab", "s"),
    ("num", "i"),
    ("filter", "s"),
    ("tag", "sa"),
    ("sound", "s"),
    ("detail_JP", "s"),
    ("detail", "s"),
]

KEY_ITEM_FIELDS = [
    ("id", "i"),
    ("alias", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("detail_JP", "s"),
    ("detail", "s"),
]


def parse_recipe_row(c: BinaryCursor) -> dict:
    """SourceRecipe.Row 声明序解析（加工设施配方）。"""
    return parse_fields(c, RECIPE_FIELDS)


def parse_hobby_row(c: BinaryCursor) -> dict:
    """SourceHobby.Row 声明序解析（居民工作与爱好）。"""
    return parse_fields(c, HOBBY_FIELDS)


def parse_stat_row(c: BinaryCursor) -> dict:
    """SourceStat.Row 声明序解析（状态与加护）。"""
    return parse_fields(c, STAT_FIELDS)


def parse_calc_row(c: BinaryCursor) -> dict:
    """SourceCalc.Row 声明序解析（法术与能力骰子公式）。"""
    return parse_fields(c, CALC_FIELDS)


def parse_research_row(c: BinaryCursor) -> dict:
    """SourceResearch.Row 声明序解析（据点研究计划书）。"""
    return parse_fields(c, RESEARCH_FIELDS)


def parse_home_resource_row(c: BinaryCursor) -> dict:
    """SourceHomeResource.Row 声明序解析（据点资源升级）。"""
    return parse_fields(c, HOME_RESOURCE_FIELDS)


def parse_check_row(c: BinaryCursor) -> dict:
    """SourceCheck.Row 声明序解析（核心技能检定参数）。"""
    return parse_fields(c, CHECK_FIELDS)


def parse_tactics_row(c: BinaryCursor) -> dict:
    """SourceTactics.Row 声明序解析（AI 战斗战术权重）。"""
    return parse_fields(c, TACTICS_FIELDS)


def parse_collectible_row(c: BinaryCursor) -> dict:
    """SourceCollectible.Row 声明序解析（收藏品表）。"""
    return parse_fields(c, COLLECTIBLE_FIELDS)


def parse_key_item_row(c: BinaryCursor) -> dict:
    """SourceKeyItem.Row 声明序解析（关键道具表）。"""
    return parse_fields(c, KEY_ITEM_FIELDS)
