"""地图与世界类二进制源表提取：作物/地面物体、墙体、地板、地面效果、大地图格、区域、词缀、势力与剧情人物。"""

from ..binary import BinaryCursor
from .mechanics import parse_fields

RENDER_INTS = ("colorMod", "sort", "value", "LV", "chance", "tempChance", "snowTile")
RENDER_STRS = (
    "name",
    "name_JP",
    "detail",
    "detail_JP",
    "_idRenderData",
    "_tileType",
    "defMat",
    "colorType",
    "category",
    "idSound",
    "aliasPref",
)
RENDER_STR_ARRAYS = ("components", "factory", "recipeKey", "tag")

OBJ_FIELDS = [
    ("_growth", "sa"),
    ("costSoil", "i"),
    ("objType", "s"),
    ("vals", "sa"),
    ("reqHarvest", "sa"),
    ("valType", "s"),
    ("anime", "ia"),
    ("matCategory", "s"),
    ("idRoof", "i"),
    ("objValType", "i"),
]

BLOCK_FIELDS = [
    ("reqHarvest", "sa"),
    ("idThing", "s"),
    ("anime", "ia"),
    ("roof", "i"),
    ("autoFloor", "s"),
    ("concrete", "b"),
    ("transparent", "b"),
    ("transition", "ia"),
]

FLOOR_FIELDS = [
    ("idBiome", "s"),
    ("reqHarvest", "sa"),
    ("anime", "ia"),
    ("defBlock", "s"),
    ("bridgeBlock", "s"),
    ("edge", "i"),
    ("autotile", "i"),
    ("autotilePriority", "i"),
    ("autotileBrightness", "f"),
    ("nonGradient", "b"),
    ("isBeach", "b"),
    ("snowtile", "b"),
    ("ignoreTransition", "b"),
]

FACTION_FIELDS = [
    ("id", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("type", "s"),
    ("faith", "s"),
    ("domain", "s"),
    ("relation", "i"),
    ("textType_JP", "s"),
    ("textType", "s"),
    ("textAvatar", "s"),
    ("detail_JP", "s"),
    ("detail", "s"),
]

AREA_FIELDS = [
    ("id", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("textAssign_JP", "s"),
    ("textAssign", "s"),
    ("detail_JP", "s"),
    ("tag", "s"),
    ("detail", "s"),
]

ZONE_AFFIX_FIELDS = [
    ("id", "i"),
    ("zone", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("textAssign_JP", "s"),
    ("textAssign", "s"),
    ("detail_JP", "s"),
    ("detail", "s"),
]

PERSON_FIELDS = [
    ("id", "s"),
    ("idActor", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("aka_JP", "s"),
    ("aka", "s"),
    ("portrait", "s"),
    ("faction", "s"),
    ("LV", "i"),
    ("job", "s"),
    ("race", "s"),
    ("material", "s"),
    ("bio", "s"),
    ("detail_JP", "s"),
    ("detail", "s"),
]

GLOBAL_TILE_FIELDS = [
    ("id", "i"),
    ("alias", "s"),
    ("name_JP", "s"),
    ("name", "s"),
    ("tiles", "ia"),
    ("floor", "i"),
    ("zoneProfile", "s"),
    ("tag", "sa"),
    ("dangerLv", "i"),
    ("trait", "sa"),
    ("idBiome", "s"),
    ("attribs", "ia"),
    ("detail_JP", "s"),
    ("detail", "s"),
]


def parse_render_prefix(c: BinaryCursor) -> dict:
    """RenderRow 公共前缀字段解析。"""
    row = {"_index": c.int()}
    row["tiles"] = c.int_array(256)
    row["_tiles"] = c.int_array(256)
    row["skins"] = c.int_array(256)
    for k in RENDER_INTS:
        row[k] = c.int()
    for k in RENDER_STRS:
        row[k] = c.string()
    for k in RENDER_STR_ARRAYS:
        row[k] = c.str_array(64)
    row["W"] = c.int()
    row["H"] = c.int()
    row["multisize"] = c.boolean()
    row["fixedMaterial"] = c.boolean()
    row["pref_ints"] = c.int_array(256)
    return row


def parse_tile_prefix(c: BinaryCursor) -> dict:
    """TileRow 公共前缀（RenderRow + id/hp/alias/soundFoot）。"""
    row = parse_render_prefix(c)
    row["id"] = c.int()
    row["hp"] = c.int()
    row["alias"] = c.string()
    row["soundFoot"] = c.string()
    return row


def parse_obj_row(c: BinaryCursor) -> dict:
    """SourceObj.Row 声明序解析（作物、花卉、树木与地面物体）。"""
    return parse_fields(c, OBJ_FIELDS, parse_tile_prefix(c))


def parse_block_row(c: BinaryCursor) -> dict:
    """SourceBlock.Row 声明序解析（墙体与方块）。"""
    return parse_fields(c, BLOCK_FIELDS, parse_tile_prefix(c))


def parse_floor_row(c: BinaryCursor) -> dict:
    """SourceFloor.Row 声明序解析（地板与地形）。"""
    return parse_fields(c, FLOOR_FIELDS, parse_tile_prefix(c))


def parse_cell_effect_row(c: BinaryCursor) -> dict:
    """SourceCellEffect.Row 声明序解析（地面效果）。"""
    row = parse_tile_prefix(c)
    row["anime"] = c.int_array(256)
    return row


def parse_faction_row(c: BinaryCursor) -> dict:
    """SourceFaction.Row 声明序解析（势力）。"""
    return parse_fields(c, FACTION_FIELDS)


def parse_area_row(c: BinaryCursor) -> dict:
    """SourceArea.Row 声明序解析（房间与区域类型）。"""
    return parse_fields(c, AREA_FIELDS)


def parse_zone_affix_row(c: BinaryCursor) -> dict:
    """SourceZoneAffix.Row 声明序解析（迷宫与区域词缀）。"""
    return parse_fields(c, ZONE_AFFIX_FIELDS)


def parse_person_row(c: BinaryCursor) -> dict:
    """SourcePerson.Row 声明序解析（剧情人物）。"""
    return parse_fields(c, PERSON_FIELDS)


def parse_global_tile_row(c: BinaryCursor) -> dict:
    """SourceGlobalTile.Row 声明序解析（大地图地形格）。"""
    return parse_fields(c, GLOBAL_TILE_FIELDS)
