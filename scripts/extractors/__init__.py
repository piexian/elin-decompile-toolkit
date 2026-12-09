"""表注册表：--table 名称 → 提取函数、输出文件与语言包校验配置。"""

from . import charas, elements, materials, mechanics, religions, things, world, zones
from .core import extract_table

TABLES = {
    "things": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceThing", things.parse_thing_row, (1000, 6000)
        )[0],
        "out": "things_full.jsonl",
        "jsonl": True,
        "lang": "Thing.json",
        "ids": "equal",
    },
    "categories": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceCategory", things.parse_category_row, (50, 600)
        )[0],
        "out": "categories.json",
        "jsonl": False,
        "lang": "Category.json",
        "ids": "equal",
        "allow": {""},
    },
    "spawnlists": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceSpawnList", things.parse_spawnlist_row, (5, 600)
        )[0],
        "out": "spawnlists.json",
        "jsonl": False,
        "lang": "SpawnList.json",
        "ids": "equal",
    },
    "materials": {
        "extract": lambda data, lang_dir: materials.extract(data),
        "out": "materials.jsonl",
        "jsonl": True,
        "lang": "Material.json",
        "ids": "equal",
        "numeric": True,
        "lang_build": materials.build_outputs,
    },
    "elements": {
        "extract": lambda data, lang_dir: elements.extract(data),
        "out": "elements.jsonl",
        "jsonl": True,
        "lang": "Element.json",
        "ids": "equal",
        "id_column": True,
        "row_build": elements.build_outputs,
    },
    "charas": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceChara", charas.parse_chara_row, (100, 5000)
        )[0],
        "out": "charas_full.jsonl",
        "jsonl": True,
        "lang": "Chara.json",
        "ids": "equal",
    },
    "races": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceRace", charas.parse_race_row, (20, 600)
        )[0],
        "out": "races.json",
        "jsonl": False,
        "lang": "Race.json",
        "ids": "equal",
    },
    "jobs": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceJob", charas.parse_job_row, (10, 300)
        )[0],
        "out": "jobs.json",
        "jsonl": False,
        "lang": "Job.json",
        "ids": "equal",
    },
    "zones": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceZone", zones.parse_zone_row, (80, 300)
        )[0],
        "out": "zones_full.json",
        "jsonl": False,
        "lang": "Zone.json",
        "ids": "equal",
    },
    "quests": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceQuest", zones.parse_quest_row, (100, 500)
        )[0],
        "out": "quests_full.json",
        "jsonl": False,
        "lang": "Quest.json",
        "ids": "equal",
    },
    "religions": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceReligion", religions.parse_religion_row, (1, 100)
        )[0],
        "out": "religions.json",
        "jsonl": False,
        "lang": "Religion.json",
        "ids": "equal",
    },
    "crafter_recipes": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceRecipe", mechanics.parse_recipe_row, (10, 500)
        )[0],
        "out": "crafter_recipes.json",
        "jsonl": False,
        "lang": "Recipe.json",
        "ids": "equal",
        "numeric": True,
    },
    "hobbies": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceHobby", mechanics.parse_hobby_row, (10, 500)
        )[0],
        "out": "hobbies.json",
        "jsonl": False,
        "lang": "Hobby.json",
        "ids": "equal",
        "numeric": True,
    },
    "stats": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceStat", mechanics.parse_stat_row, (20, 500)
        )[0],
        "out": "stats.json",
        "jsonl": False,
        "lang": "Stat.json",
        "ids": "equal",
        "numeric": True,
    },
    "calcs": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceCalc", mechanics.parse_calc_row, (10, 500)
        )[0],
        "out": "calcs.json",
        "jsonl": False,
        "lang": "Calc.json",
        "ids": "equal",
    },
    "objs": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceObj", world.parse_obj_row, (20, 1000)
        )[0],
        "out": "objs.json",
        "jsonl": False,
        "lang": "Obj.json",
        "ids": "equal",
        "numeric": True,
    },
    "blocks": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceBlock", world.parse_block_row, (20, 1000)
        )[0],
        "out": "blocks.json",
        "jsonl": False,
        "lang": "Block.json",
        "ids": "equal",
        "numeric": True,
    },
    "floors": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceFloor", world.parse_floor_row, (20, 1000)
        )[0],
        "out": "floors.json",
        "jsonl": False,
        "lang": "Floor.json",
        "ids": "equal",
        "numeric": True,
    },
    "researches": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceResearch", mechanics.parse_research_row, (1, 200)
        )[0],
        "out": "researches.json",
        "jsonl": False,
        "lang": "Research.json",
        "ids": "equal",
    },
    "home_resources": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceHomeResource", mechanics.parse_home_resource_row, (1, 200)
        )[0],
        "out": "home_resources.json",
        "jsonl": False,
        "lang": "HomeResource.json",
        "ids": "equal",
    },
    "checks": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceCheck", mechanics.parse_check_row, (1, 200)
        )[0],
        "out": "checks.json",
        "jsonl": False,
        "lang": "Check.json",
        "ids": "equal",
    },
    "tactics": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceTactics", mechanics.parse_tactics_row, (1, 200)
        )[0],
        "out": "tactics.json",
        "jsonl": False,
        "lang": "Tactics.json",
        "ids": "equal",
    },
    "collectibles": {
        "extract": lambda data, lang_dir: extract_table(
            data,
            "SourceCollectible",
            mechanics.parse_collectible_row,
            (10, 1000),
            check_index=False,
        )[0],
        "out": "collectibles.json",
        "jsonl": False,
        "lang": "Collectible.json",
        "ids": "equal",
    },
    "key_items": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceKeyItem", mechanics.parse_key_item_row, (1, 200)
        )[0],
        "out": "key_items.json",
        "jsonl": False,
        "lang": "KeyItem.json",
        "ids": "equal",
        "numeric": True,
    },
    "factions": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceFaction", world.parse_faction_row, (1, 200)
        )[0],
        "out": "factions.json",
        "jsonl": False,
        "lang": "Faction.json",
        "ids": "equal",
    },
    "areas": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceArea", world.parse_area_row, (1, 200)
        )[0],
        "out": "areas.json",
        "jsonl": False,
        "lang": "Area.json",
        "ids": "equal",
    },
    "zone_affixes": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceZoneAffix", world.parse_zone_affix_row, (1, 300)
        )[0],
        "out": "zone_affixes.json",
        "jsonl": False,
        "lang": "ZoneAffix.json",
        "ids": "equal",
        "numeric": True,
    },
    "persons": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourcePerson", world.parse_person_row, (1, 300)
        )[0],
        "out": "persons.json",
        "jsonl": False,
        "lang": "Person.json",
        "ids": "equal",
    },
    "cell_effects": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceCellEffect", world.parse_cell_effect_row, (1, 200)
        )[0],
        "out": "cell_effects.json",
        "jsonl": False,
        "lang": "CellEffect.json",
        "ids": "equal",
        "numeric": True,
    },
    "global_tiles": {
        "extract": lambda data, lang_dir: extract_table(
            data, "SourceGlobalTile", world.parse_global_tile_row, (1, 200)
        )[0],
        "out": "global_tiles.json",
        "jsonl": False,
        "lang": "GlobalTile.json",
        "ids": "equal",
        "numeric": True,
    },
}

TABLE_ORDER = [
    "things",
    "categories",
    "spawnlists",
    "materials",
    "elements",
    "charas",
    "races",
    "jobs",
    "zones",
    "quests",
    "religions",
    "crafter_recipes",
    "hobbies",
    "stats",
    "calcs",
    "objs",
    "blocks",
    "floors",
    "researches",
    "home_resources",
    "checks",
    "tactics",
    "collectibles",
    "key_items",
    "factions",
    "areas",
    "zone_affixes",
    "persons",
    "cell_effects",
    "global_tiles",
]
