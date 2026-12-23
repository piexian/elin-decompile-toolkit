#!/usr/bin/env python3
"""从游戏源表生成 Element 专长与技能 Base.tabx（JsonConfig Tabular.JsonConfig），可选上传至 MediaWiki。

仅依赖 Python 标准库（Python 3.10+）。
默认只生成文件、不联网；加 --upload 才会向 --api 指定的站点写入 .tabx 数据页。

典型用法（配合 piexian/elin-decompile-toolkit 提取的 data 目录）：
  # 1. 提取源表（elements 表 + lang/ 语言文件）
  python3 -m scripts data extract --workspace work/stable/23.362.1 --table elements

  # 2. 离线生成 Element_Base.tabx（默认版本标签取 data 上级目录名，如 23.362.1 -> Stable 23.362.1）
  python3 build_element_base_tabx.py --data-dir work/stable/23.362.1/data --out Element_Base.tabx

  # 3. 也可上传到你有权限编辑的 MediaWiki（密码经交互隐藏输入或非交互 stdin 管道传入，不走命令行参数）
  python3 build_element_base_tabx.py --data-dir work/stable/23.362.1/data \
      --upload --api https://你的站点/api.php --user 你的用户名

说明：
- 仅收录 SourceElement 中 type == "Feat"（专长）与 type == "Skill" 且 category == "skill"（角色技能）的条目，
  各按 id 升序排列，作为其他 wiki 数据页的通用基础数据表。
- hints 列为专长各等级游戏内 OnWriteNote 的效果提示二维 JSON 数组（按游戏 Feat.Apply 提示分支与 textExtra 模板计算，与点数档位对齐）；
  手工维护的数值公式、补充说明不在本表中，请另建人工 Notes 表并在 Lua 模块中按 id 合并。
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

# 提取自游戏 Feat.Apply(value, owner, hint=true) 中 switch (id) 的纯提示语句序列：
# ["local", 变量名, 表达式] / ["base", elementId, 表达式] / ["attr", elementId] /
# ["pot", elementId, 表达式] / ["ref", featRef下标, 表达式] / ["god"]（GodHint 依赖角色实时信仰，静态列表跳过）
FEAT_HINT_RULES: dict[int, list[tuple]] = {
    1202: [['base', 403, 'a * 20']],
    1204: [['base', 64, 'a * 50'], ['base', 401, 'a']],
    1206: [['base', 78, '-a * 10']],
    1210: [['base', 955, 'a * 5'], ['base', 953, 'a * 10'], ['base', 958, 'a * 5'], ['base', 956, 'a * 10'], ['base', 950, 'a * -5'], ['base', 960, 'a * -5'], ['base', 423, 'a']],
    1212: [['base', 961, 'a * 5'], ['base', 953, 'a * 5'], ['base', 958, 'a * 5'], ['base', 956, 'a * 5'], ['base', 954, 'a * 5'], ['base', 957, 'a * 5'], ['base', 959, 'a * 5']],
    1213: [['base', 962, 'a * 20']],
    1216: [['base', 6020, 'a']],
    1217: [['base', 952, 'a * -10'], ['base', 955, 'a * 20'], ['base', 964, 'a * 20']],
    1218: [['base', 950, 'a / 40'], ['base', 952, 'a / 40'], ['base', 955, 'a / 40'], ['base', 953, 'a / 40'], ['base', 958, 'a / 40'], ['base', 956, 'a / 40'], ['base', 954, 'a / 40'], ['base', 959, 'a / 40'], ['base', 964, 'a / 40'], ['base', 961, 'a / 40']],
    1221: [['base', 964, 'a * 20']],
    1223: [['base', 963, 'a * 20']],
    1224: [['base', 951, 'a * 15']],
    1226: [['base', 955, 'a * 5'], ['base', 953, 'a * 5']],
    1230: [['base', 60, 'A * 2 * invert'], ['base', 79, 'A * 3 * invert']],
    1233: [['base', 954, 'a * 10'], ['base', 423, 'a'], ['base', 425, 'a'], ['base', 424, 'a'], ['base', 421, 'a']],
    1239: [['base', 956, 'a * 5'], ['base', 959, 'a * 5'], ['base', 423, 'a'], ['base', 424, 'a'], ['base', 421, 'a']],
    1250: [['base', 950, 'a * -10'], ['base', 951, 'a * 5'], ['base', 961, 'a * 5'], ['base', 8793, 'a'], ['base', 6607, 'a']],
    1274: [['ref', 3, 'a - 7']],
    1290: [['base', 418, 'a * 100']],
    1292: [['base', 418, 'a * 100']],
    1300: [['god']],
    1305: [['god']],
    1310: [['god']],
    1315: [['god']],
    1320: [['god']],
    1325: [['god']],
    1330: [['god']],
    1335: [['god']],
    1340: [['god']],
    1345: [['god']],
    1350: [['god']],
    1355: [['god']],
    1400: [['ref', 0, 'a * 10']],
    1401: [['base', 78, 'a * 15']],
    1404: [['ref', 0, 'a * 10']],
    1406: [['ref', 0, 'a * 20'], ['ref', 1, 'a * 5']],
    1415: [['base', 60, 'a * 15'], ['base', 79, 'a * 5'], ['base', 953, 'a * 3'], ['base', 961, 'a'], ['base', 960, 'a']],
    1419: [['pot', 101, 'a * 50'], ['pot', 111, 'a * 50'], ['pot', 103, 'a * 50'], ['pot', 106, 'a * 50'], ['pot', 122, 'a * 50'], ['pot', 120, 'a * 50'], ['pot', 123, 'a * 50']],
    1510: [['base', 65, 'a * 3']],
    1511: [['base', 65, '-a * 3']],
    1512: [['base', 73, 'a * 5']],
    1513: [['base', 73, '-a * 5']],
    1514: [['base', 72, 'a * 3']],
    1515: [['base', 72, '-a * 3']],
    1516: [['base', 300, 'a * 4']],
    1517: [['base', 300, '-a * 4']],
    1518: [['base', 79, 'a * 5']],
    1519: [['base', 79, '-a * 5']],
    1520: [['base', 70, 'a * 3']],
    1521: [['base', 70, '-a * 3']],
    1522: [['base', 77, 'a * 5']],
    1523: [['base', 77, '-a * 5']],
    1524: [['base', 307, 'a * 4']],
    1525: [['base', 307, '-a * 4']],
    1526: [['base', 951, 'a * 5'], ['base', 950, '-a * 5']],
    1527: [['base', 951, '-a * 5'], ['base', 950, 'a * 5']],
    1528: [['base', 952, 'a * 5']],
    1529: [['base', 952, '-a * 5']],
    1530: [['base', 960, 'a * 5'], ['base', 956, '-a * 5']],
    1531: [['base', 960, '-a * 5'], ['base', 956, 'a * 5']],
    1532: [['base', 73, '-a * 5']],
    1533: [['base', 73, 'a * 5']],
    1550: [['base', 404, '-a * 10']],
    1551: [['base', 77, '-a * (4 + num / 5)']],
    1552: [['base', 79, 'a * Mathf.Min(30 + num / 5, 100)']],
    1553: [['base', 73, 'a * (5 + num / 3)'], ['base', 77, '-a * (5 + num / 3)']],
    1554: [['base', 404, 'a * 10'], ['base', 401, 'a'], ['base', 79, 'a * (10 + num / 5)']],
    1555: [['base', 65, 'a * (12 + num)'], ['base', 77, '-a * (5 + num / 5)']],
    1556: [['base', 64, '-a * (10 + num)'], ['base', 67, 'a * (5 + num / 2)']],
    1557: [['base', 71, '-a * (5 + num / 3)'], ['base', 72, '-a * (4 + num / 4)'], ['base', 74, 'a * (6 + num / 2)'], ['base', 75, 'a * (2 + num / 6)']],
    1560: [['base', 60, '-a * 15'], ['base', 70, '-a * (4 + num / 3)']],
    1561: [['base', 61, '-a * 15'], ['base', 76, '-a * (4 + num / 3)']],
    1562: [['base', 65, 'a * (15 + num / 2)'], ['base', 79, '-a * (10 + num / 5)']],
    1563: [['base', 77, '-a * (3 + num / 4)']],
    1564: [['base', 961, 'a * 5']],
    1565: [['base', 955, 'a * 20']],
    1610: [['base', 60, 'a * 4']],
    1611: [['base', 61, 'a * 4']],
    1612: [['base', 62, 'a * 4']],
    1620: [['attr', 70]],
    1621: [['attr', 72]],
    1622: [['attr', 71]],
    1623: [['attr', 73]],
    1624: [['attr', 74]],
    1625: [['attr', 76]],
    1626: [['attr', 75]],
    1627: [['attr', 77]],
    1628: [['base', 78, 'a * 2']],
    1629: [['base', 79, 'a * 5']],
    1630: [['base', 65, '((A == 1) ? 2 : ((A == 2) ? 5 : 10)) * invert']],
    1631: [['base', 64, '((A == 1) ? 2 : ((A == 2) ? 5 : 10)) * invert']],
    1632: [['base', 150, 'a * 2']],
    1633: [['base', 210, 'a * 3'], ['base', 402, '((A == 3) ? 1 : 0) * invert']],
    1634: [['base', 291, 'a * 4']],
    1635: [['base', 100, 'a * 3']],
    1636: [['base', 306, 'a * 4']],
    1640: [['base', 77, 'a * 2']],
    1642: [['ref', 0, '(a == 1) ? 10 : ((a == 2) ? 20 : 30)']],
    1643: [['ref', 0, '(a == 1) ? 1 : ((a == 2) ? 3 : 5)']],
    1644: [['ref', 0, 'a'], ['base', 60, '(A > 5) ? ((A - 5) * -3 * invert) : 0'], ['base', 79, '(A > 5) ? ((A - 5) * -5 * invert) : 0'], ['base', 77, '(A > 5) ? ((A - 5) * -3 * invert) : 0']],
    1660: [['ref', 0, 'a * 25']],
    1750: [['local', 'num2', 'a'], ['ref', 0, 'num2'], ['ref', 1, 'a * 2']],
}

TOKEN_RE = re.compile(
    r'\s*(?:(\d+)|([A-Za-z_][A-Za-z0-9_]*)|(\?)|(:)|(\|\|)|(&&)|(==|!=|<=|>=|[<>+\-*/%()!,.]))'
)


class _ExprParser:
    """C# 数值表达式子集（整数运算、比较、逻辑、三元条件与 Mathf 函数）的递归下降解析器。"""

    def __init__(self, text: str):
        self.toks = []
        pos = 0
        while pos < len(text):
            m = TOKEN_RE.match(text, pos)
            if not m:
                raise ValueError(f"无法识别的专长数值表达式片段：{text[pos:pos+30]!r}")
            self.toks.append(next(g for g in m.groups() if g is not None))
            pos = m.end()
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else None

    def eat(self, expected=None):
        t = self.peek()
        if t is None or (expected is not None and t != expected):
            raise ValueError(f"表达式语法错误：期望 {expected!r}，实际 {t!r}")
        self.i += 1
        return t

    def parse(self):
        node = self.parse_ternary()
        if self.i != len(self.toks):
            raise ValueError(f"表达式存在多余 token：{self.toks[self.i:]}")
        return node

    def parse_ternary(self):
        cond = self.parse_or()
        if self.peek() == '?':
            self.eat('?')
            tval = self.parse_ternary()
            self.eat(':')
            return ('ternary', cond, tval, self.parse_ternary())
        return cond

    def parse_or(self):
        node = self.parse_and()
        while self.peek() == '||':
            self.eat('||')
            node = ('or', node, self.parse_and())
        return node

    def parse_and(self):
        node = self.parse_cmp()
        while self.peek() == '&&':
            self.eat('&&')
            node = ('and', node, self.parse_cmp())
        return node

    def parse_cmp(self):
        node = self.parse_add()
        while self.peek() in ('==', '!=', '<', '>', '<=', '>='):
            op = self.eat()
            node = ('cmp', op, node, self.parse_add())
        return node

    def parse_add(self):
        node = self.parse_mul()
        while self.peek() in ('+', '-'):
            op = self.eat()
            node = ('bin', op, node, self.parse_mul())
        return node

    def parse_mul(self):
        node = self.parse_unary()
        while self.peek() in ('*', '/', '%'):
            op = self.eat()
            node = ('bin', op, node, self.parse_unary())
        return node

    def parse_unary(self):
        if self.peek() in ('-', '+', '!'):
            op = self.eat()
            return ('unary', op, self.parse_unary())
        t = self.peek()
        if t == '(':
            self.eat('(')
            node = self.parse_ternary()
            self.eat(')')
            return node
        if t.isdigit():
            self.eat()
            return ('num', int(t))
        ident = self.eat()
        if self.peek() == '(':
            self.eat('(')
            args = []
            if self.peek() != ')':
                args.append(self.parse_ternary())
                while self.peek() == ',':
                    self.eat(',')
                    args.append(self.parse_ternary())
            self.eat(')')
            return ('call', ident, args)
        return ('var', ident)


def _cdiv(a: int, b: int) -> int:
    if b == 0:
        return 0
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q


def _eval_ast(node, env: dict) -> int:
    kind = node[0]
    if kind == 'num':
        return node[1]
    if kind == 'var':
        return int(env.get(node[1], 0))
    if kind == 'unary':
        v = _eval_ast(node[2], env)
        op = node[1]
        return -v if op == '-' else (v if op == '+' else (0 if v else 1))
    if kind == 'ternary':
        return _eval_ast(node[2], env) if _eval_ast(node[1], env) else _eval_ast(node[3], env)
    if kind == 'or':
        return int(bool(_eval_ast(node[1], env) or _eval_ast(node[2], env)))
    if kind == 'and':
        return int(bool(_eval_ast(node[1], env) and _eval_ast(node[2], env)))
    if kind == 'cmp':
        op = node[1]
        a, b = _eval_ast(node[2], env), _eval_ast(node[3], env)
        return int({'==': a == b, '!=': a != b, '<': a < b, '>': a > b, '<=': a <= b, '>=': a >= b}[op])
    if kind == 'bin':
        op = node[1]
        a, b = _eval_ast(node[2], env), _eval_ast(node[3], env)
        if op == '+':
            return a + b
        if op == '-':
            return a - b
        if op == '*':
            return a * b
        if op == '/':
            return _cdiv(a, b)
        return a - _cdiv(a, b) * b
    if kind == 'call':
        fn = node[1]
        args = [_eval_ast(x, env) for x in node[2]]
        if fn in ('Mathf.Abs', 'Abs'):
            return abs(args[0])
        if fn in ('Mathf.Min', 'Min'):
            return min(args)
        if fn in ('Mathf.Max', 'Max'):
            return max(args)
        if fn in ('Mathf.Clamp', 'Clamp'):
            return max(args[1], min(args[0], args[2]))
        raise ValueError(f"不支持的函数：{fn}")
    raise ValueError(f"未知 AST 节点：{node}")


def eval_expr(text: str, env: dict) -> int:
    return int(_eval_ast(_ExprParser(text).parse(), env))


def _json_compact(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def compute_level_hints(eid: int, level: int, rules_by_id: dict, elements_meta: dict, lang_el: dict, lang_general: dict) -> list[str]:
    """按游戏 Feat.Apply(a=level, hint=True) 的提示逻辑生成指定等级的效果提示列表。"""
    a = level
    abs_a = abs(level)
    invert = 1 if level >= 0 else -1
    env = {'a': a, 'A': abs_a, 'invert': invert, 'num': 0, 'value': level}
    feat_ref = [str(a), str(a), '0', '0', '0']
    notes: list[str] = []

    def note_element(ele: int, num4: int):
        row = elements_meta.get(ele, {})
        nm = (lang_el.get(str(ele), {}).get('name') or str(ele)).split('\n')[0].strip()
        category = row.get('category') or ''
        tags = row.get('tag') or []
        if category == 'ability':
            tpl = lang_general.get('hintLearnAbility', {}).get('text', '学会了「#1」')
            notes.append(tpl.replace('#1', nm))
        elif 'flag' in tags:
            notes.append(nm)
        else:
            if category == 'resist':
                cnt = min(5, max(1, abs(int(num4)) // 5))
                ref_s = ('+' if num4 > 0 else '-') * cnt
            else:
                ref_s = ('+' if num4 >= 0 else '') + str(num4)
            tpl = lang_general.get('modValue', {}).get('text', '#1#2')
            notes.append(tpl.replace('#1', nm).replace('#2', ref_s))

    def add_pot(ele: int, pot_v: int):
        nm = (lang_el.get(str(ele), {}).get('name') or str(ele)).split('\n')[0].strip()
        tpl = lang_general.get('modPotential', {}).get('text', '#1的基本潜力#2')
        notes.append(tpl.replace('#1', nm).replace('#2', ('+' if pot_v >= 0 else '') + str(pot_v) + '%'))

    for op in rules_by_id.get(eid, []):
        kind = op[0]
        if kind == 'local':
            env[op[1]] = eval_expr(op[2], env)
        elif kind == 'base':
            v = eval_expr(op[2], env)
            if v != 0:
                note_element(op[1], v)
        elif kind == 'attr':
            base_v = (2 if abs_a == 1 else (4 if abs_a == 2 else 5)) * invert
            note_element(op[1], base_v)
            add_pot(op[1], a * 10)
        elif kind == 'pot':
            add_pot(op[1], eval_expr(op[2], env))
        elif kind == 'ref':
            feat_ref[op[1]] = str(eval_expr(op[2], env))
        elif kind == 'god':
            continue

    tx = (lang_el.get(str(eid), {}).get('textExtra') or '').strip()
    if tx:
        tx_lines = tx.split('\n')
        idx_line = (level - 1) if 0 <= (level - 1) < len(tx_lines) else (len(tx_lines) - 1)
        tline = tx_lines[idx_line].strip() if tx_lines else ''
        for idx, seg in enumerate(tline.split(',')):
            s3 = seg.strip().replace(';', ',')
            if not s3:
                continue
            refv = feat_ref[idx] if idx < len(feat_ref) else '0'
            try:
                ref_i = int(refv)
            except ValueError:
                ref_i = 0
            if ref_i < 0:
                s3 = s3.replace('+#1', refv)
            s3 = s3.replace('#1', refv)
            notes.append(s3)
    return notes


TABX_FIELDS_SPEC = [
    ("wiki_category", "string", "wiki_category", "wiki分类"),
    ("id", "number", "id", "Element ID"),
    ("version", "string", "version", "源表版本"),
    ("kind", "string", "kind", "条目类型(feat/skill)"),
    ("names", "string", "names", "官方中文名JSON数组(按等级)"),
    ("cost", "string", "cost", "点数消耗(逗号分隔,按等级)"),
    ("geneSlot", "number", "geneSlot", "占用基因槽(-1表示不可生成)"),
    ("max", "number", "max", "最高等级"),
    ("detail", "string", "detail", "官方detail文本(单行字符串)"),
    ("textPhase", "string", "textPhase", "官方textPhase JSON数组(按等级,与names对齐)"),
    ("hints", "string", "hints", "专长各等级效果提示JSON二维数组(按等级,与names对齐)"),
    ("categorySub", "string", "categorySub", "技能子类(weapon/craft/combat等)"),
    ("aliasParent", "string", "aliasParent", "关联主属性代号(STR等)"),
    ("tag", "string", "tag", "源表标签(英文,逗号分隔)"),
    ("levelBonus", "string", "levelBonus", "等级奖励JSON数组"),
]


def validate_tabx(tabx: dict) -> None:
    for row in tabx["data"]:
        for val, (fname, ftype, _, _) in zip(row, TABX_FIELDS_SPEC):
            if not isinstance(val, int if ftype == "number" else str):
                raise TypeError(f"{fname} 列类型错误：{type(val).__name__}（值 {val!r}）")
            if ftype == "string" and (len(val) > 400 or re.search(r"^\s|[\r\n\t]|\s$", val)):
                raise ValueError(f"{fname} 不满足 JsonConfig 单行字符串约束（长度 {len(val)}）：{val[:40]!r}")


def build_tabx(data_dir: Path, version_label: str | None = None) -> dict:
    """读取 elements.jsonl 与 lang/Element.json、lang/General.json，构造专长 + 技能 Base.tabx。"""
    data_dir = Path(data_dir)
    required = [
        data_dir / "elements.jsonl",
        data_dir / "lang" / "Element.json",
        data_dir / "lang" / "General.json",
    ]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        raise FileNotFoundError("输入数据目录缺少文件：" + "、".join(missing))

    elements = [json.loads(line) for line in (data_dir / "elements.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    emeta = {e["id"]: e for e in elements}
    lang_el = json.loads((data_dir / "lang" / "Element.json").read_text(encoding="utf-8"))
    lang_general = json.loads((data_dir / "lang" / "General.json").read_text(encoding="utf-8"))

    if version_label is None:
        version_label = "Stable " + data_dir.resolve().parent.name

    feats = sorted([e for e in elements if e.get("type") == "Feat"], key=lambda e: e["id"])
    skills = sorted([e for e in elements if e.get("type") == "Skill" and e.get("category") == "skill"], key=lambda e: e["id"])


    # 扫描所有职业初始授予的专长等级（SourceJob.OnInit 合并 row.elements），确保 hints 覆盖各职业初始等级
    granted_feat_lv: dict[int, int] = {}
    meta_by_id = {int(x["id"]): x for x in elements}
    jobs_file = data_dir / "jobs.json"
    if jobs_file.is_file():
        for jrow in json.loads(jobs_file.read_text(encoding="utf-8")):
            jels = jrow.get("elements") or []
            for jpos in range(0, len(jels), 2):
                jeid, jlv = int(jels[jpos]), int(jels[jpos + 1])
                jmeta = meta_by_id.get(jeid)
                if jmeta and jmeta.get("type") == "Feat":
                    granted_feat_lv[jeid] = max(granted_feat_lv.get(jeid, 0), jlv)
    rows = []
    for is_feat, group in ((True, feats), (False, skills)):
        for e in group:
            eid = int(e["id"])
            le = lang_el.get(str(eid), {})
            names = [s.strip() for s in (le.get("name") or "").split("\n") if s.strip()]
            if not names:
                raise ValueError(f"Element {eid} 在 lang/Element.json 中缺少中文名称 name")
            cost_list = e.get("cost") or []
            cost_str = ",".join(str(int(c)) for c in cost_list) if is_feat else ""
            tp_lines = [s.strip() for s in (le.get("textPhase") or "").split("\n")]
            while tp_lines and tp_lines[-1] == "":
                tp_lines.pop()
            if is_feat and len(tp_lines) != len(names):
                raise ValueError(f"专长 {eid} 的 name 行数({len(names)})与 textPhase 行数({len(tp_lines)})不一致")
            detail_str = (le.get("detail") or "").replace("\r", " ").replace("\n", " ").strip()
            n_hint_lv = max(len(names), len(cost_list) if is_feat else 0, granted_feat_lv.get(eid, 0) if is_feat else 0, 1)
            hints_all = [
                compute_level_hints(eid, i + 1, FEAT_HINT_RULES, emeta, lang_el, lang_general)
                for i in range(n_hint_lv)
            ] if is_feat else []
            if is_feat and len(_json_compact(hints_all)) > 400:
                raise ValueError(f"专长 {eid} 的 hints JSON 长度超过 400 字符上限，需调整预计算等级范围")
            for h_group in hints_all:
                for h in h_group:
                    if "#1" in h or "[[" in h:
                        raise ValueError(f"专长 {eid} 的效果提示含未替换占位符或内链符号：{h!r}")
            by_alias = {x["alias"]: x for x in elements}
            lb_zh_raw = (le.get("levelBonus") or "").strip()
            lb_zh_lines = lb_zh_raw.split("\n") if lb_zh_raw else []
            lb_src_lines = (e.get("levelBonus") or "").strip().split("\n")
            lb_list = []
            for idx_l in range(max(len(lb_zh_lines), len(lb_src_lines))):
                zh_line = (lb_zh_lines[idx_l] if idx_l < len(lb_zh_lines) else "").strip()
                if zh_line:
                    lb_list.append(zh_line)
                    continue
                src_line = (lb_src_lines[idx_l] if idx_l < len(lb_src_lines) else "").strip()
                if not src_line:
                    continue
                if "," in src_line:
                    lv_s, tok = src_line.split(",", 1)
                    tok = tok.strip()
                    hit = by_alias.get(tok)
                    if not hit:
                        raise ValueError(f"技能 {eid} 的 levelBonus 代号 {tok!r} 在源表 alias 中未找到")
                    target_nm = (lang_el.get(str(hit["id"]), {}).get("name") or "").split("\n")[0].strip()
                    lb_list.append(f"{lv_s.strip()},{target_nm}")
                else:
                    lb_list.append(src_line)
            rec = {
                "wiki_category": "Element_Feat" if is_feat else "Element_Skill",
                "id": eid,
                "version": version_label,
                "kind": "feat" if is_feat else "skill",
                "names": _json_compact(names),
                "cost": cost_str,
                "geneSlot": int(e.get("geneSlot") or 0),
                "max": int(e.get("max") or 0),
                "detail": detail_str,
                "textPhase": _json_compact(tp_lines),
                "hints": _json_compact(hints_all) if is_feat else "[]",
                "categorySub": str(e.get("categorySub") or ""),
                "aliasParent": str(e.get("aliasParent") or ""),
                "tag": ",".join(e.get("tag") or []),
                "levelBonus": _json_compact(lb_list) if lb_list else "[]",
            }
            rows.append([rec[f[0]] for f in TABX_FIELDS_SPEC])

    tabx = {
        "license": "CC-BY-SA-4.0",
        "description": {"zh": f"专长与角色技能基础数据（{version_label}，由 build_element_base_tabx.py 生成）"},
        "schema": {
            "fields": [
                {"name": fn, "type": ft, "title": {"en": ten, "zh": tzh}}
                for (fn, ft, ten, tzh) in TABX_FIELDS_SPEC
            ]
        },
        "data": rows,
    }
    validate_tabx(tabx)
    return tabx


def serialize_tabx(tabx: dict) -> str:
    return _json_compact(tabx)


def _norm(s: str) -> str:
    return s.rstrip("\r\n")


class MediaWikiUploader:
    """最小 MediaWiki 客户端：只使用标准库 CookieJar 与 form 编码。"""

    def __init__(self, api_url: str):
        self.api_url = api_url
        self.cj = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cj))

    def call(self, params: dict, post: bool = False) -> dict:
        headers = {"User-Agent": "ElementBaseTabxBuilder/1.0"}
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
            "summary": f"数据：更新专长与技能基础表至 {version_label}（build_element_base_tabx.py 生成）",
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
    ap = argparse.ArgumentParser(description="生成 Data:Element/Base.tabx 数据文件（专长 + 技能）")
    ap.add_argument("--data-dir", required=True, type=Path, help="包含 elements.jsonl 和 lang/ 的源表数据目录")
    ap.add_argument("--version-label", default=None, help='写入 version 列与描述的标签（默认取 data 上级目录名加 "Stable " 前缀）')
    ap.add_argument("--out", default=None, type=Path, help="输出的 .tabx JSON 文件路径；不指定则输出到标准输出")
    ap.add_argument("--upload", action="store_true", help="生成后上传到 --api 指定的 MediaWiki（默认关闭）")
    ap.add_argument("--api", default=None, help="目标站点 api.php URL（仅 --upload 时需要）")
    ap.add_argument("--title", default="Data:Element/Base.tabx", help="目标数据页标题（默认 Data:Element/Base.tabx）")
    ap.add_argument("--user", default=None, help="用于上传登录的用户名（未指定且 --upload 时交互提示输入）")
    args = ap.parse_args(argv)

    tabx = build_tabx(args.data_dir, args.version_label)
    text = serialize_tabx(tabx)
    version_label = tabx["data"][0][2]

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"已生成 {args.out}（{len(tabx['data'])} 行，版本标签 {version_label}）", file=sys.stderr)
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
