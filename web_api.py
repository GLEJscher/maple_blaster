"""
웹사이트용 래퍼. Skills.py / Attribute.py는 수정하지 않고 그대로 읽어서 쓴다.

- describe_inputs(): Skills.py 윗부분(입력 변수 영역)을 읽어서 입력창으로 만들 목록을 JSON으로 돌려준다
- run_sim(overrides_json): 입력값을 덮어쓴 뒤 Skills.py를 실행하고 분석 결과를 JSON으로 돌려준다

새 분석을 추가하려면 analyze() 안에 계산을 넣고 결과 dict에 키를 추가하면 된다.
"""
import ast
import io
import json
import math
import sys
import tokenize
import types

# ---------------------------------------------------------------------------------------------
# 0. 소스 읽기
# ---------------------------------------------------------------------------------------------
_SRC = {"skills": "", "attribute": ""}
_BANNER_STOP = "아래 코드 수정X"
_BANNER_TAIL = "아래부터 코드 수정 및 추가 가능"



# ---------------------------------------------------------------------------------------------
# 웹 화면 설정: Skills.py는 건드리지 않고, 화면에 무엇을 어떻게 보여 줄지만 여기서 정한다
# ---------------------------------------------------------------------------------------------
# 화면에 보여 주지 않는 변수 (게임에서 정해진 값이라 사용자가 바꿀 이유가 없다). 값은 Skills.py의 값을 그대로 쓴다
HIDDEN = {
    "NOBLE_PASSIVE",          # 노블 패시브 여부는 Skills.py의 값 하나로만 정한다 (화면에서 바꾸지 않는다)
    "BREAKER_GAP", "BREAKER_INTERVAL", "BREAKER_HITS", "VULKAN_GAP", "VULKAN_HOLD", "VULKAN_HITS",
    "INFANTRY_PRE", "INFANTRY_INTERVAL", "INFANTRY_HITS", "AURA_COOLDOWN", "AURA_EXCLUDE", "COMBAT_START",
    "BULLET_RELOAD", "BULLET_EMPTY_SKILLS", "PILE", "CDR_EXEMPT", "KAIN_HITS_PER_PREP", "KAIN_PREP_NEED",
    "UNION_TABLE", "ASCENT_DELAY", "ASCENT_TICKS", "ASCENT_PROFICIENCY",
    "ORIGIN_P1_LEN", "ORIGIN_P1_HITS", "ORIGIN_GAP", "ORIGIN_P2_F", "ORIGIN_P2_S", "ORIGIN_ACCEL_DURATION", "ORIGIN_ACCEL_CD_RANGE",
    "HECATE_INTERVAL", "HECATE_PARTICLES", "HECATE_FIRST", "HECATE_AURA", "STYX_DELAY", "STYX_HIT_AT",
    "PHLEG_DELAY", "PHLEG_T1", "PHLEG_T2", "PHLEG_T2_N", "PHLEG_T3", "PHLEG_T3_N",
}

# 어센트에 적용되지 않는 장비 입력칸 (Skills.py의 gear_stat() 인자와 같은 이름). (제목, [(변수, 화면 이름), ...])
GEAR_ITEMS = ("Hat", "Ring_1", "Ring_2", "Ring_3")
GEAR_BASE = [("main", "STR"), ("sub", "DEX"), ("all_pct", "올스탯 %"), ("attack", "공격력"), ("ignore", "방어율 무시 %")]
GEAR_INTRO = ("어센트에 적용되지 않는 장비(모자, 반지1~3)의 스탯을 입력하는 칸입니다. 스탯창 스펙에는 들어 있지만 어센트 데미지에는 빠지는 스탯이라, 어센트 계산에서 이만큼 뺍니다. "
              "장비 툴팁의 값을 그대로 옮겨 적고, 비워 두면 0입니다. 어센트를 쓰지 않으면(0회) 입력하지 않아도 됩니다. "
              "잠재옵션과 에디셔널 잠재옵션은 줄마다 옵션을 고르고 값을 적으며, 같은 옵션을 여러 줄에 고르면 더합니다. "
              "올스탯 %는 STR %와 DEX %에 같은 값이 더해지고, 9레벨 당 +n은 스탯창 레벨을 9로 나눈 몫에 n을 곱합니다.")
# 잠재옵션 / 에디셔널 잠재옵션은 3줄이고, 줄마다 옵션 종류를 고르고 값을 적는다 (같은 옵션을 여러 줄에 고르면 더한다)
GEAR_POT = [("pot_main_pct", "STR %"), ("pot_sub_pct", "DEX %"), ("pot_all_pct", "올스탯 %")]
GEAR_ADD = [("add_main", "STR"), ("add_main_pct", "STR %"), ("add_sub", "DEX"), ("add_sub_pct", "DEX %"),
            ("add_all", "올스탯"), ("add_all_pct", "올스탯 %"), ("add_attack", "공격력"), ("add_crit", "크리티컬 데미지 %"), ("add_main_per9", "9레벨 당 STR +"), ("add_sub_per9", "9레벨 당 DEX +")]
GEAR_LINES = 3
GEAR_KEYS = [k for k, _ in GEAR_BASE + GEAR_POT + GEAR_ADD]
GEAR_BASE_KEYS = [k for k, _ in GEAR_BASE]


def gear_default():
    d = {k: 0.0 for k in GEAR_BASE_KEYS}
    d["pot"] = [["", None] for _ in range(GEAR_LINES)]
    d["add"] = [["", None] for _ in range(GEAR_LINES)]
    return d

# 웹 사이트의 기본값 (Skills.py의 개인 값과 별개로 항상 이 값으로 시작한다)
WEB_DEFAULTS = {
    "SIM_TIME": 345, "t_0": 0, "t_n": 40,
    "ASCENT_USES": 0,
    **{g: gear_default() for g in GEAR_ITEMS},
    "LINK_LVL": {"데슬": 2, "데벤져": 2, "카데나": 2, "레테": 2, "키네시스": 2, "제논": 2,
                "아크": 2, "엔버": 2, "모도": 6, "모법": 6, "일리움": 2, "카인": 2},
}

OPTIONAL_INT = {"BIG_COUNT", "MINI_COUNT"}

# 화면에 보여 줄 이름 (나중에 바꾸려면 여기만 고치면 된다)
LABELS = {
    "base_spec": "스탯창 스펙", "abnormal_status_damage": "상태이상 추가 데미지", "UNION_LVL": "와헌 유니온 레벨",
    "SIM_TIME": "시뮬레이션 시간(초)", "t_0": "분석 구간 시작(초)", "t_n": "분석 구간 끝(초)",
    "ORIGIN_ON": "오리진 스킬 사용", "ORDER_ORIGIN_LAST": "후오리진 순서", "ORDER_ORIGIN_FIRST": "선오리진 순서", "ORIGIN_BIG_ORDER": "오리진을 사용할 극딜", "PILE_START_STACK": "릴파벙 시작 스택",
    "ORIGIN_MAX_WAIT": "오리진 최대 대기(초)", "ORIGIN_LATE_MODE": "오리진이 늦을 때", "ORDER_BIG": "극딜 순서", "ORDER_MINI": "준극딜 순서", "BUFF_ORDER": "극딜 버프 순서",
    "MF_LVL": "매그팡 레벨", "RPB_LVL": "릴리즈 파일 벙커 레벨", "HAMM_LVL": "해머 스매시 레벨", "CANNON_LVL": "리볼빙 캐논 레벨",
    "BUNK_BUST_LVL": "벙커 버스터 레벨", "BURN_BRK_LVL": "버닝 브레이커 레벨", "VULCAN_LVL": "발칸 펀치 레벨",
    "AFT_SHCK_LVL": "애프터이미지 쇼크 레벨", "INFANTRY_LVL": "인팬트리 레벨",
    "ORIGIN_LVL": "오리진 레벨", "OH_LVL": "오버히트 펀치 레벨", "HECATE_LVL": "솔 헤카테 레벨",
    "CONTI_LVL": "컨티뉴어스 링 레벨", "RESTRAINT_LVL": "리스트레인트 링 레벨",
    "SEED_CONTI": "컨티뉴어스 링 사용", "SEED_RESTRAINT": "리스트레인트 링 사용",
    "HYPER_PUNCH_REINFORCE": "펀치-리인포스", "HYPER_PUNCH_IGNORE": "펀치-이그노어 가드", "HYPER_PUNCH_ATTACK": "펀치-보너스 어택",
    "HYPER_RPB_REINFORCE": "릴리즈 파일 벙커-리인포스", "HYPER_RPB_SHOCK": "릴리즈 파일 벙커-쇼크 웨이브 리인포스",
    "ORIGIN_P2_END": "오리진 후딜(초)", "ATTUNE_STYX": "스틱스를 감응시킬 스킬", "ATTUNE_PHLEG": "플레게톤을 감응시킬 스킬",
    "BUFF_DELAY": "버프 시퀀스 딜레이", "ASCENT_USES": "어센트 사용 횟수", "DESTINY_WEAPON_2": "데스티니 무기 2차 초월", "PILE_FIRST": "릴파벙 먼저 쓰기", "BURST_ON_READY": "극딜 쿨이 차면 바로 시작", "DOPING_ON": "어센트 미적용 도핑 / 액티브 버프 사용", "ASCENT_DOPING_ON": "어센트 적용 도핑 (지속시간 30분 이상)", "NOBLE_CRIT": "크게 한방 (크리티컬 데미지 %)", "NOBLE_DAMAGE": "길드의 이름으로 (데미지 %)", "NOBLE_BOSS": "보스 킬링 머신 (보스 데미지 %)", "NOBLE_IGNORE": "방어력은 숫자일 뿐 (방어율 무시 %)", "ASCENT_AFTER_DELAY": "어센트 후딜(초)", "BIG_COUNT": "극딜 사용 횟수", "MINI_COUNT": "준극딜 사용 횟수", "Hat": "모자 (어센트 미적용)", "Ring_1": "반지1 (어센트 미적용)", "Ring_2": "반지2 (어센트 미적용)", "Ring_3": "반지3 (어센트 미적용)",
    "SEED_RING_STAT": "반지4 (시드링 1개의 스탯, 고정)",
    "VANGUARD_LVL": "뱅가드 임팩트(어센트) 레벨", "LINK_ON": "링크 사용", "LINK_LVL": "링크 레벨",
}
# 화면에 보여 줄 설명. 여기에 없는 변수는 Skills.py의 주석을 그대로 보여 주고, ""로 적으면 설명을 보여 주지 않는다
NOBLE_VARS = ("NOBLE_CRIT", "NOBLE_DAMAGE", "NOBLE_BOSS", "NOBLE_IGNORE")
NOBLE_NOTE = "노블 스킬 1개의 효과 %입니다. 0~30이고 2씩 오릅니다 (레벨당 2%). 지속 시간도 이 숫자와 같은 분입니다 (2%면 2분, 30%면 30분, 0이면 효과 없음)"

NOTES = {
    "HAMM_LVL": "리볼빙 캐논 마스터리 레벨도 이 값을 따릅니다",
    "SEED_CONTI": "상시 적용되는 패시브 링입니다. 쓰지 않으면 스탯창 스펙에서 주스탯 4, 부스탯 4, 공격력 4를 뺍니다",
    "SEED_RESTRAINT": "버프 시퀀스에서 사용합니다 (재사용 대기시간 120초). 쓰지 않으면 스탯창 스펙에서 주스탯 4, 부스탯 4, 공격력 4를 뺍니다",
    "CONTI_LVL": "", "RESTRAINT_LVL": "",
    "PILE_START_STACK": "시작할 때 릴파벙 스택입니다. 5스택이면 첫 파일 벙커가 버스트 파일 벙커로 나갑니다",
    "ORIGIN_ON": "끄면 오리진을 한 번도 쓰지 않고, 극딜은 오리진 없이 진행합니다",
    "ORIGIN_BIG_ORDER": "몇 번째 극딜에서 오리진을 쓸지, 그리고 그때 오리진을 쓰는 방식(후오리진/선오리진)을 고릅니다",
    "BUFF_ORDER": "극딜 순서의 '버프' 단계에서 버프를 쓰는 순서입니다. 화살표로 순서를 바꾸세요. 꺼 둔 버프(링크 OFF, 시드링 OFF, 데스티니 무기 2차 초월 OFF)는 건너뜁니다. 맨 아래 칸의 데티 2차 해방 버프는 '데스티니 무기 2차 초월'을 켜야 쓸 수 있습니다",
    "LINK_ON": "데슬, 데벤져, 레테, 키네시스, 제논은 효과가 스탯창 값에 이미 들어 있습니다. 끄면 그 레벨의 효과를 스탯창 값에서 빼고 계산합니다. 레벨을 올렸다면 스탯창 값도 같이 바꿔 주세요. 나머지 링크는 스탯창에 없어서 켜면 효과를 더합니다.",
    "LINK_LVL": "",
    "ASCENT_DOPING_ON": "지속시간이 30분 이상이라 어센트에도 적용되는 도핑입니다. 체크하면 그 효과가 스탯창 스펙에 더해져서 어센트를 포함한 모든 구간에 적용됩니다. 위 스탯창 스펙 칸의 숫자는 바뀌지 않고 계산에만 반영되니, 스탯창 스펙에는 도핑을 하지 않은 값을 입력해 주세요 (도핑이 켜진 값을 입력하고 여기서도 체크하면 같은 효과가 두 번 더해집니다). 방어율 무시는 스탯창 값과 곱연산으로 합칩니다. 붕어빵 뿌리기는 15분(위)과 30분 중 하나만 쓸 수 있습니다 (하나를 체크하면 나머지는 자동으로 해제됩니다). 도핑마다 지속시간과 효과는 칸에 마우스를 올리면 보입니다.",
    "DOPING_ON": "스탯창 스펙에 더해지는 효과이며 어센트에는 적용되지 않습니다. 켜면 시뮬레이션 시작과 함께 쓰고, 지속시간이 끝나면 다시 쓰지 않습니다. 스탯창 스펙에는 도핑을 하지 않은 값을 입력해 주세요 (이미 들어 있으면 같은 효과가 두 번 더해집니다). 지속시간이 30분 이상인 도핑은 어센트에도 적용되므로 아래 '어센트 적용 도핑'에서 고릅니다. 노블 스킬 4개는 각각 켜고 끌 수 있고, 레벨(효과 %와 지속 분)은 스킬마다 칸에서 정합니다. 무기 제련(장비 장인)과 고급 무기 제련(장비 명장), 챔피언의 가호도 액티브 스킬이라 어센트에 적용되지 않아 여기에 있습니다. 제련은 둘 중 하나, 챔피언의 가호는 1~5단계 중 하나만 쓸 수 있고, 하나를 체크하면 나머지는 자동으로 해제됩니다. 도핑마다 지속시간과 효과는 칸에 마우스를 올리면 보입니다.",
    "NOBLE_CRIT": NOBLE_NOTE, "NOBLE_DAMAGE": NOBLE_NOTE, "NOBLE_BOSS": NOBLE_NOTE, "NOBLE_IGNORE": NOBLE_NOTE,
    "BIG_COUNT": "시뮬레이션 시간 동안 쓸 극딜 횟수입니다 (t=0 첫 극딜 포함). 극딜과 준극딜은 번갈아 쓰고, 횟수를 다 쓴 쪽은 건너뜁니다. 모두 쓰고 나면 릴파벙, 오버히트, 매그팡 평딜만 합니다",
    "MINI_COUNT": "시뮬레이션 시간 동안 쓸 준극딜 횟수입니다. 0이면 준극딜을 쓰지 않습니다 (어센트는 준극딜 뒤에만 쓰므로 쓰지 않게 됩니다)",
    "ASCENT_AFTER_DELAY": "어센트 컷신(2.82초)이 끝난 뒤 다음 행동까지의 딜레이입니다",
    "ASCENT_USES": "준극딜 후 엔버링크가 끝난 뒤 ~ 다음 극딜 전에, 릴파벙 -> 오버히트를 쓰고 릴파벙이 쿨타임인 동안 매그팡 대신 씁니다. 릴파벙 쿨타임 1번에 1회씩, 시뮬레이션 시간과 상관없이 최대 이 횟수까지만 씁니다",
    "Hat": "", "Ring_1": "", "Ring_2": "", "Ring_3": "",
    "PILE_FIRST": "켜면 극딜/준극딜 쿨이 찼을 때 릴파벙(+오버히트)이 먼저 나가고, 그 뒤에 극딜이 시작됩니다. 끄면 극딜/준극딜을 먼저 시작하고 릴파벙은 그 뒤에 씁니다",
    "BURST_ON_READY": "켜면 극딜/준극딜 쿨이 차는 순간에 바로 시작합니다. 쿨이 평딜 한 동작 안에 차면 그 동작을 하지 않고 기다립니다. 끄면 평딜 동작이 끝난 뒤에 쿨을 확인해서, 쿨이 찬 뒤 최대 약 0.5초 늦게 시작할 수 있습니다",
    "DESTINY_WEAPON_2": "켜면 극딜 버프에 데티 2차 해방 버프(초월: 최초의 유산)를 씁니다. 60초 동안 공격력 +10%, 재사용 대기시간 120초이며, 재사용 대기시간 감소(%, n초)는 다른 스킬처럼 받고 쿨타임 초기화/버프 지속 시간 증가의 영향은 받지 않습니다. 순서는 '극딜 버프 순서'에서 바꿉니다",
    "SEED_RING_STAT": "컨티뉴어스 링, 리스트레인트 링 모두 주스탯 +4, 부스탯 +4, 공격력 +4입니다. 어센트 계산에서는 사용 중인 시드링의 스탯만큼 자동으로 뺍니다. 시드링을 사용하지 않으면 스탯창 스펙에서도 그만큼 뺍니다 (둘 다 쓰지 않으면 주스탯 8, 부스탯 8, 공격력 8)",
    "ATTUNE_STYX": "스틱스가 같이 발동하는 스킬입니다. 재사용 대기시간이 있는 스킬만 고를 수 있습니다",
    "ATTUNE_PHLEG": "플레게톤이 같이 발동하는 스킬입니다. 솔 헤카테 레벨이 30 미만이면 사용할 수 없습니다",
}

# 스킬 레벨 화면의 소구역
SUBGROUPS = {
    "MF_LVL": "1~4차 스킬", "RPB_LVL": "1~4차 스킬", "HAMM_LVL": "1~4차 스킬", "CANNON_LVL": "1~4차 스킬",
    "BUNK_BUST_LVL": "5차 스킬", "BURN_BRK_LVL": "5차 스킬", "VULCAN_LVL": "5차 스킬", "AFT_SHCK_LVL": "5차 스킬", "INFANTRY_LVL": "5차 스킬",
    "ORIGIN_LVL": "6차 스킬", "OH_LVL": "6차 스킬", "HECATE_LVL": "6차 스킬", "VANGUARD_LVL": "6차 스킬",
}
HYPER_SUBGROUP = "하이퍼 패시브 스킬 (1레벨, 찍었으면 체크)"
SUBGROUPS.update({n: HYPER_SUBGROUP for n in ("HYPER_PUNCH_REINFORCE", "HYPER_PUNCH_IGNORE", "HYPER_PUNCH_ATTACK", "HYPER_RPB_REINFORCE", "HYPER_RPB_SHOCK")})
SKILL_LEVELS = {n for n in SUBGROUPS if n.endswith("_LVL")}          # 1~30 범위의 정수만 받는다
WEB_DEFAULTS.update({n: 30 for n in SKILL_LEVELS})      # 웹은 모든 스킬 레벨을 30(만렙)에서 시작한다
ATTUNE_LABELS = {"버닝 브레이커": "버닝 브레이커 (버브)", "소울 컨트랙트": "엔버 링크 (소울 컨트랙트)", "애프터이미지 쇼크": "애프터이미지 쇼크 (앺숔)", "벙커 버스터": "벙커 버스터 (벙버)"}

def set_sources(skills_src, attribute_src):
    _SRC["skills"] = skills_src
    _SRC["attribute"] = attribute_src
    _split.cache = None


def _split():
    """Skills.py를 (입력 영역, 엔진 영역)으로 나눈다. 마지막 '실행' 영역은 쓰지 않는다."""
    if getattr(_split, "cache", None):
        return _split.cache
    lines = _SRC["skills"].split("\n")
    stop = next(i for i, l in enumerate(lines) if _BANNER_STOP in l)
    tail = next(i for i, l in enumerate(lines) if _BANNER_TAIL in l)
    header = "\n".join(lines[: stop - 2])
    engine = "\n".join(lines[stop + 3: tail - 2])
    _split.cache = (header, engine)
    return _split.cache


# ---------------------------------------------------------------------------------------------
# 1. 입력 변수 읽기
# ---------------------------------------------------------------------------------------------
def _comments_by_line(src):
    out = {}
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            out[tok.start[0]] = tok.string.lstrip("#").strip()
    return out


def _is_spec_call(node):
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "CharaInfo"
            and not node.args and all(k.arg for k in node.keywords))


def _literal(node):
    try:
        return True, ast.literal_eval(node)
    except Exception:
        return False, None


def _kind_of(v):
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "float"
    if isinstance(v, str):
        return "str"
    if isinstance(v, tuple):
        return "tuple"
    if isinstance(v, list):
        return "list"
    if isinstance(v, dict):
        return "dict"
    return "other"


def parse_inputs():
    header, _ = _split()
    tree = ast.parse(header)
    comments = _comments_by_line(header)
    lines = header.split("\n")
    items = []
    order_vars = [n.targets[0].id for n in tree.body
                  if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                  and n.targets[0].id.startswith("ORDER_") and isinstance(n.value, ast.List)]
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)):
            continue
        name = node.targets[0].id
        if any(i["name"] == name for i in items):      # 같은 이름을 다시 대입하는 줄(base_spec = base_spec_no_link)은 입력이 아니다. 처음 대입만 쓴다
            continue
        # 설명: 같은 줄 끝 주석 + 바로 위의 주석 줄들
        note = []
        j = node.lineno - 1
        above = []
        while j >= 1 and lines[j - 1].strip().startswith("#") and "###" not in lines[j - 1]:
            above.append(lines[j - 1].strip().lstrip("#").strip())
            j -= 1
        note.extend(reversed(above))
        inline = [comments[l] for l in range(node.lineno, node.end_lineno + 1) if l in comments]
        note.extend(inline)
        item = {"name": name, "line": node.lineno, "comment": " / ".join(c for c in note if c)}
        if isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == "gear_stat" \
                and not node.value.args and all(k.arg in GEAR_KEYS and _literal(k.value)[0] for k in node.value.keywords):
            item["kind"] = "gear"                       # 장비 입력칸: 모든 항목을 보여 주고 안 적은 것은 0
            item["value"] = gear_default()
        elif _is_spec_call(node.value) and all(_literal(k.value)[0] for k in node.value.keywords):
            item["kind"] = "spec"
            item["value"] = {k.arg: ast.literal_eval(k.value) for k in node.value.keywords}
        else:
            ok, val = _literal(node.value)
            if ok and val is None and name in OPTIONAL_INT:
                item["kind"] = "optint"          # 숫자 또는 None(제한 없음)
                item["value"] = None
            elif ok and val is None and name.startswith("ATTUNE_"):
                item["kind"] = "str"
                item["value"] = None
            elif ok and _kind_of(val) != "other":
                item["kind"] = _kind_of(val)
                item["value"] = [list(x) if isinstance(x, tuple) else x for x in val] if isinstance(val, (list, tuple)) \
                    else ({str(k): v for k, v in val.items()} if isinstance(val, dict) else val)
                if isinstance(val, dict):
                    item["keytype"] = _kind_of(next(iter(val))) if val else "str"
                if isinstance(val, (list, tuple)) and val and isinstance(val[0], (list, tuple)):
                    item["kind"] = "other"
            elif isinstance(node.value, ast.Dict) and all(isinstance(v, ast.Name) for v in node.value.values) \
                    and all(_literal(k)[0] for k in node.value.keys):
                item["kind"] = "refmap"
                item["value"] = {str(ast.literal_eval(k)): v.id for k, v in zip(node.value.keys, node.value.values)}
                item["options"] = order_vars
            else:
                item["kind"] = "calc"
                item["value"] = ast.get_source_segment(header, node.value)
        if name == "SEED_RING_STAT":
            item["readonly"] = True                     # 고정값: 화면에서 바꿀 수 없다
        items.append(item)
    return items


# 화면에 묶어서 보여 줄 그룹. (제목, 이름 목록/접두사)
GROUPS = [
    ("스탯", ["base_spec", "abnormal_status_damage", "UNION_LVL", "PILE_START_STACK", "ASCENT_USES", "DESTINY_WEAPON_2", "Hat", "Ring_1", "Ring_2", "Ring_3", "SEED_RING_STAT"]),
    ("헥사 스탯", ["HEXA_STAT"]),
    ("시뮬레이션 시간", ["SIM_TIME", "t_0", "t_n"]),
    ("극딜 순서", ["ORIGIN_ON", "ORDER_ORIGIN_LAST", "ORDER_ORIGIN_FIRST", "ORIGIN_BIG_ORDER", "ORIGIN_MAX_WAIT",
                 "ORIGIN_LATE_MODE", "ORDER_BIG", "ORDER_MINI", "BIG_COUNT", "MINI_COUNT", "BUFF_ORDER"]),
    ("스킬 레벨", ["MF_LVL", "RPB_LVL", "HAMM_LVL", "CANNON_LVL",
               "HYPER_PUNCH_REINFORCE", "HYPER_PUNCH_IGNORE", "HYPER_PUNCH_ATTACK", "HYPER_RPB_REINFORCE", "HYPER_RPB_SHOCK", "BUNK_BUST_LVL", "BURN_BRK_LVL", "VULCAN_LVL",
               "AFT_SHCK_LVL", "INFANTRY_LVL", "ORIGIN_LVL", "OH_LVL", "HECATE_LVL", "VANGUARD_LVL"]),
    ("도핑", ["DOPING_ON", "NOBLE_CRIT", "NOBLE_DAMAGE", "NOBLE_BOSS", "NOBLE_IGNORE", "ASCENT_DOPING_ON"]),
    ("시드링", ["SEED_CONTI", "CONTI_LVL", "SEED_RESTRAINT", "RESTRAINT_LVL"]),
    ("링크 스킬", ["LINK_ON", "LINK_LVL"]),
    ("스킬 딜레이", ["BUFF_DELAY", "MAG_FANG_DELAY", "HAMM_MAG_FANG_DELAY", "RELEASE_DELAY", "BURST_DELAY",
                 "OVERHEAT_DELAY", "ASCENT_AFTER_DELAY", "BREAKER_", "VULKAN_", "MINI_BUFF_DELAY", "BURST_START_DELAY"]),
    ("오리진", ["ORIGIN_P2_END"]),
    ("솔 헤카테", ["ATTUNE_STYX", "ATTUNE_PHLEG"]),
    ("규칙", ["PILE_FIRST", "BURST_ON_READY"]),
]


# 구역 맨 위에 보여 줄 설명 (제목, 문단 목록, 번호 목록, 마지막 문단과 글머리 목록)
GROUP_INTROS = {
    "헥사 스탯": {
        "head": "헥사 스탯 입력",
        "paras": ["지금 쓰는 헥사 스탯을 그대로 적어 주세요. 넥슨 API로 한꺼번에 불러오면 자동으로 채워집니다. 입력한 값은 분석 탭의 \"헥사 스탯\"에서 최적 배치를 찾는 데 쓰이고, DPM 계산에는 쓰이지 않습니다(스탯창 스펙에 이미 들어 있기 때문입니다).",
                  "분석 탭의 \"헥사 스탯\"에도 같은 입력 칸이 있어서, 어느 쪽에서 고쳐도 다른 쪽이 같이 바뀝니다.",
                  "레벨의 합이 20인 코어만 최적화로 스탯 종류를 바꿀 수 있습니다."],
    },
    "규칙": {
        "head": "극딜/준극딜은 언제 시작하나요?",
        "paras": ["극딜과 준극딜은 극딜 순서의 첫 행동(인팬트리가 먼저면 인팬트리)부터 시작합니다. 인팬트리와 버프, 버브는 각각 실제로 쓰는 시각에 쿨이 돌아 있으면 되고, 쿨을 본 뒤 첫 행동을 누르기까지의 반응 시간은 스킬 딜레이의 'BURST_START_DELAY'로 정합니다."],
        "steps_head": "행동을 고르는 순서 (위에 있는 것이 먼저)",
        "steps": ["진행 중인 극딜/준극딜 순서",
                  "릴파벙과 오버히트 ('릴파벙 먼저 쓰기'를 켰을 때만 이 자리이고, 끄면 4번 바로 아래로 내려갑니다)",
                  "극딜, 그다음 준극딜 (쿨이 찼고 차례일 때)",
                  "쿨 대기 ('극딜 쿨이 차면 바로 시작'을 켰을 때만 작동)",
                  "해매팡, 매그팡 (평딜)"],
        "both_head": "두 규칙을 모두 켰을 때",
        "both": ["극딜 쿨이 찬 순간 릴파벙도 쓸 수 있으면 릴파벙이 먼저 나가고, 그 뒤에 극딜이 시작됩니다.",
                 "쿨 대기는 릴파벙을 쓸 수 없고 극딜이 평딜 한 동작(약 0.5초) 안에 시작될 때만 작동합니다."],
    },
}


def _group_of(name):
    for title, keys in GROUPS:
        for k in keys:
            if name == k or (k.endswith("_") and name.startswith(k)):
                return title
    return "기타"


_ns_cache = {}


def _default_ns():
    if "ns" not in _ns_cache:
        _ns_cache["ns"] = build_namespace({})
    return _ns_cache["ns"]


ATTUNE_BUFF_EXCLUDE = ("리레", "데티 2차 해방 버프")      # 감응 목록에서 뺀 버프
ATTUNE_COMBO_EXCLUDE = ("스틱스", "플레게톤", "릴리즈 파일 벙커", "버스트 파일 벙커")      # 릴파벙/버파벙은 감응 목록에서 뺀다

def _choices():
    """Skills.py의 표에서 고를 수 있는 값의 목록을 읽어 온다 (코드가 바뀌면 목록도 같이 바뀐다)."""
    ns = _default_ns()
    out = {"ORIGIN_LATE_MODE": [{"value": v, "label": v} for v in ("단독", "미루기")]}
    attune = [{"value": None, "label": "감응시키지 않음"}]
    for v in ns.values():
        if isinstance(v, ns["Combo"]) and v.cooldown > 0 and v.name not in ATTUNE_COMBO_EXCLUDE:
            if v.name not in [a["value"] for a in attune]:
                attune.append({"value": v.name, "label": ATTUNE_LABELS.get(v.name, v.name)})
    for v in ns.values():                                  # 재사용 대기시간이 1분 이상인 버프(엔버 링크, 2분 쿨 버프 등)도 감응시킬 수 있다
        if isinstance(v, ns["BuffSkill"]) and v.cooldown_applies and v.cooldown >= 60 and v.name not in ATTUNE_BUFF_EXCLUDE:
            if v.name not in [a["value"] for a in attune]:
                attune.append({"value": v.name, "label": ATTUNE_LABELS.get(v.name, v.name)})
    out["ATTUNE_STYX"] = attune
    out["ATTUNE_PHLEG"] = attune
    out["UNION_LVL"] = [{"value": k, "label": f"{k}레벨 ({ns['UNION_TABLE'][k]}%)"} for k in sorted(ns["UNION_TABLE"])]
    out["PILE_START_STACK"] = [{"value": k, "label": f"{k}스택" + (" (버파벙으로 시작)" if k == 5 else "")} for k in range(6)]
    out["ASCENT_USES"] = [{"value": k, "label": f"{k}회" + (" (사용 안 함)" if k == 0 else "")} for k in range(4)]
    out["BIG_COUNT"] = [{"value": None, "label": "쿨마다 계속 사용"}] + [{"value": k, "label": f"{k}번"} for k in range(1, 13)]
    out["MINI_COUNT"] = [{"value": None, "label": "쿨마다 계속 사용"}] + [{"value": k, "label": f"{k}번"} for k in range(0, 13)]
    out["CONTI_LVL"] = [{"value": k, "label": str(k)} for k in sorted(ns["CONTI_TABLE"])]
    out["RESTRAINT_LVL"] = [{"value": k, "label": str(k)} for k in sorted(ns["RESTRAINT_TABLE"])]
    out["LINK_LVL"] = {n: [{"value": k, "label": str(k)} for k in sorted(t)] for n, t in ns["LINK_TABLES"].items()}
    return out


def _order(name):
    for _, keys in GROUPS:
        for i, k in enumerate(keys):
            if name == k:
                return i
            if k.endswith("_") and name.startswith(k):
                return i + 0.5
    return 999


def describe_inputs():
    items = parse_inputs()
    choices = _choices()
    for it in items:
        n = it["name"]
        it["group"] = _group_of(n)
        it["order"] = _order(n)
        it["hidden"] = n in HIDDEN or it["kind"] in ("calc", "other") or it["group"] == "기타"
        it["label"] = LABELS.get(n, "")
        if n in NOTES:
            it["note"] = NOTES[n]
        elif n in SKILL_LEVELS:
            it["note"] = ""
        if n in SUBGROUPS:
            it["sub"] = SUBGROUPS[n]
        if n in SKILL_LEVELS:
            it["min"], it["max"] = 1, 30
        if n == "SIM_TIME":
            it["min"], it["max"] = 1, 1200
        if _is_delay(n) and it["kind"] in ("int", "float"):
            it["kind"], it["min"] = "float", DELAY_MIN.get(n, 0)          # 소수 입력 가능 (BREAKER_PRE 등), 음수 불가
        if n in NOBLE_VARS:
            it["min"], it["max"], it["step"] = 0, 30, 2
        if n in choices:
            it["choices"] = choices[n]
        if n in WEB_DEFAULTS:
            it["value"] = WEB_DEFAULTS[n]
    items.append({"name": "HEXA_STAT", "kind": "hexastat", "value": [[["", 0], ["", 0], ["", 0]] for _ in range(HEXA_STAT_CORES)],
                  "group": "헥사 스탯", "order": 0, "hidden": False, "label": "헥사 스탯", "note": NOTES.get("HEXA_STAT", "")})
    return json.dumps({"items": items, "hexa_stat": hexa_stat_tables(), "groups": [g[0] for g in GROUPS],
                       "gear_intro": GEAR_INTRO, "group_intro": GROUP_INTROS, "gear": {"base": GEAR_BASE, "pot": GEAR_POT, "add": GEAR_ADD}}, ensure_ascii=False)


# ---------------------------------------------------------------------------------------------
# 2. 입력값을 코드에 덮어쓰기
# ---------------------------------------------------------------------------------------------
def _num(v, default):
    if isinstance(default, bool):
        return bool(v)
    if isinstance(default, int):
        return int(round(float(v)))
    if isinstance(default, float):
        return float(v)
    return v


def _to_source(item, value):
    k = item["kind"]
    d = item["value"]
    if k == "spec":
        parts = []
        for key, default in d.items():
            v = value.get(key, default)
            if v is None or v == "":                      # 비어 있는 칸(스탯 공백 모드)은 기본값으로 계산한다
                v = default
            parts.append("%s=%r" % (key, _num(v, default)))
        return "CharaInfo(%s)" % ", ".join(parts)
    if k == "optint":
        return "None" if value in (None, "") else repr(int(round(float(value))))
    if k == "gear":
        acc = {key: 0.0 for key in GEAR_BASE_KEYS}
        for key in GEAR_BASE_KEYS:
            v = value.get(key)
            acc[key] = 0.0 if v is None or v == "" else float(v)
        for key, v in list(value.get("pot") or []) + list(value.get("add") or []):
            if key in GEAR_KEYS and v not in (None, ""):
                acc[key] = acc.get(key, 0.0) + float(v)
        return "gear_stat(%s)" % ", ".join("%s=%r" % kv for kv in acc.items())
    if k in ("bool", "int", "float"):
        return repr(_num(value, d))
    if k == "str":
        return "None" if value is None else repr(str(value))
    if k in ("list", "tuple"):
        vals = list(value)
        if d and not isinstance(d[0], str):
            vals = [_num(v, d[0]) for v in vals]
        return repr(tuple(vals)) if k == "tuple" else repr(vals)
    if k == "dict":
        out = {}
        for key, default in d.items():
            kk = int(key) if item.get("keytype") == "int" else key
            out[kk] = _num(value.get(key, default), default)
        return repr(out)
    if k == "refmap":
        return "{%s}" % ", ".join("%s: %s" % (int(a) if str(a).lstrip("-").isdigit() else repr(a), b)
                                    for a, b in value.items())
    raise ValueError(item["name"])


# 딜레이(초)는 음수가 될 수 없다
DELAY_NAMES = ("BUFF_DELAY", "MAG_FANG_DELAY", "HAMM_MAG_FANG_DELAY", "RELEASE_DELAY", "BURST_DELAY",
               "OVERHEAT_DELAY", "ASCENT_AFTER_DELAY", "BREAKER_", "VULKAN_", "MINI_BUFF_DELAY", "BURST_START_DELAY", "ORIGIN_P2_END")


DELAY_MIN = {"MAG_FANG_DELAY": 0.01}        # 매그팡은 반복 행동이라 0초면 시간이 진행되지 않아 계산이 끝나지 않는다


def _is_delay(n):
    return n in DELAY_NAMES or (n.startswith(("BREAKER_", "VULKAN_")) and n not in ("BREAKER_GAP", "VULKAN_HITS", "BREAKER_HITS", "VULKAN_GAP", "VULKAN_HOLD", "BREAKER_INTERVAL"))


def patched_header(overrides):
    header, _ = _split()
    overrides = {k: (DELAY_MIN.get(k, 0) if _is_delay(k) and isinstance(v, (int, float)) and not isinstance(v, bool) and v < DELAY_MIN.get(k, 0) else v) for k, v in overrides.items()}
    items = {it["name"]: it for it in parse_inputs()}
    tree = ast.parse(header)
    lines = header.split("\n")
    edits = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            n = node.targets[0].id
            if n in overrides and n in items and items[n]["kind"] not in ("calc", "other"):
                edits.append((node.lineno, node.end_lineno, "%s = %s" % (n, _to_source(items[n], overrides[n]))))
    for a, b, text in sorted(edits, reverse=True):
        lines[a - 1:b] = [text]
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------
# 3. 실행
# ---------------------------------------------------------------------------------------------
def _stub(name, **attrs):
    m = types.ModuleType(name)
    m.__dict__.update(attrs)

    def _missing(attr):
        raise AttributeError("%s.%s는 웹 버전에서 아직 지원하지 않습니다" % (name, attr))
    m.__getattr__ = _missing
    sys.modules[name] = m
    return m


def _prepare_modules():
    # 엔진은 numpy/pandas/matplotlib을 쓰지 않는다(분석 보조 함수만 pandas 사용). 웹에서는 불러오지 않는다
    for mod in ("numpy", "pandas", "matplotlib", "matplotlib.pyplot"):
        if mod not in sys.modules:
            _stub(mod)
    if "Attribute" in sys.modules and getattr(sys.modules["Attribute"], "_src", None) == _SRC["attribute"]:
        return
    m = types.ModuleType("Attribute")
    m._src = _SRC["attribute"]
    sys.modules["Attribute"] = m
    exec(compile(_SRC["attribute"], "Attribute.py", "exec"), m.__dict__)


def build_namespace(overrides):
    _prepare_modules()
    header, engine = _split()
    code = patched_header({**WEB_DEFAULTS, **overrides}) + "\n" + engine
    mod = types.ModuleType("skills_run")
    sys.modules["skills_run"] = mod       # dataclass가 모듈을 찾을 수 있게 등록
    exec(compile(code, "Skills.py", "exec"), mod.__dict__)
    return mod.__dict__


EXTRA_FIELDS = ("mainStat", "mainStatp", "fixedMainStat", "subStat", "subStatp", "fixedSubStat", "attack", "attackp", "damage",
                "bossDamage", "armorIgnore", "finalDamage", "critDamage", "attribResist", "buffDuration", "cooldown")


def extra_spec(ns, extra):
    """분석 탭의 '추가 스펙'을 CharaInfo로 만든다. 모두 0이면 None(입력 탭의 스탯은 바꾸지 않고 base_spec에 더하기만 한다)."""
    vals = {}
    for k, v in (extra or {}).items():
        if k in EXTRA_FIELDS and v not in (None, "", 0, 0.0):
            vals[k] = float(v)
    return ns["CharaInfo"](**vals) if vals else None


def simulate(overrides, extra=None):
    ns = build_namespace(overrides)
    spec = ns["base_spec"]
    ex = extra_spec(ns, extra)
    if ex is not None:
        spec = spec + ex                          # 예: 최종 데미지 10% 추가 -> base_spec + CharaInfo(finalDamage=10)
    state = ns["run_bunker_maxi"](spec=spec, duration=ns["SIM_TIME"], buff_delay=ns["BUFF_DELAY"],
                                  order=ns["ORDER_ORIGIN"], ascent_extra=ex)
    return ns, state


# ---------------------------------------------------------------------------------------------
# 4. 분석 (새 분석은 여기에 추가)
# ---------------------------------------------------------------------------------------------
# 점유율 목록에 같이 보여 줄 스킬 레벨 (입력 탭의 스킬 레벨 변수). 오라 웨폰, 플레게톤처럼 레벨 입력이 없는 스킬은 없다
LEVEL_VAR = {"벙커 버스터": "BUNK_BUST_LVL", "릴리즈 파일 벙커": "RPB_LVL", "버스트 파일 벙커": "RPB_LVL", "리볼빙 캐논": "CANNON_LVL",
             "리볼빙 캐논 마스터리": "MASTERY_LVL", "더블 팡": "MF_LVL", "매그넘 펀치": "MF_LVL", "발칸 펀치": "VULCAN_LVL",
             "버닝 브레이커": "BURN_BRK_LVL", "애프터이미지 쇼크": "AFT_SHCK_LVL", "인팬트리": "INFANTRY_LVL", "해머 스매시": "HAMM_LVL",
             "파이널 디스트로이어": "ORIGIN_LVL", "오버히트 펀치": "OH_LVL", "솔 헤카테": "HECATE_LVL", "스틱스": "HECATE_LVL",
             "뱅가드 임팩트": "VANGUARD_LVL"}


# ---- 키 입력 수 (분석 탭): 시뮬레이션 행동 순서를 "누르는 키" 토큰으로 바꿔서 화면에 넘긴다 (데미지 계산은 건드리지 않는다) ----
_KEY_SKILL = {"릴리즈 파일 벙커": "R", "버스트 파일 벙커": "R", "오버히트 펀치": "O", "인팬트리": "I", "버닝 브레이커": "BB",
              "발칸 펀치": "V", "오리진": "OR", "어센트": "A", "소울 컨트랙트": "E"}
_KEY_SKIP = {"쿨 대기", "극딜 시작 대기", "대기"}


def _key_data(ns, state):
    sim = float(ns["SIM_TIME"])
    maxi = [(float(a), float(b)) for nm, a, b, c in getattr(state, "buff_log", []) if nm == "맥시마이즈 캐논" and float(b) < 1e9]
    limit = 24
    for v in ns.values():
        if isinstance(v, ns["BuffSkill"]) and v.name == "맥시마이즈 캐논":
            limit = int((getattr(v, "use_limits", None) or {}).get("해머 스매시", limit))
    acts = [(float(t), str(n)) for t, n in getattr(state, "trace", []) if str(n) not in _KEY_SKIP]
    toks, runs, used = [], [], {}
    for ai, (t, n) in enumerate(acts):
        nxt = acts[ai + 1][0] if ai + 1 < len(acts) else min(sim, t + 0.5)
        wi = next((i for i, (a, b) in enumerate(maxi) if a <= t < b), None)
        if n == "매그팡":
            for k in ("M", "D"):
                toks.append([round(t, 3), k, 1 if (wi is not None and used.get(wi, 0) < limit) else 0])
            runs.append([round(t, 3), round(nxt, 3), "매그팡"])
        elif n == "해매팡":
            for k in ("H", "M", "D"):
                ok = wi is not None and used.get(wi, 0) < limit
                toks.append([round(t, 3), k, 1 if ok else 0])
                if k == "H" and wi is not None:
                    used[wi] = used.get(wi, 0) + 1
            if runs and runs[-1][2] == "해매팡" and runs[-1][3] == ai - 1:
                runs[-1][1] = round(nxt, 3); runs[-1][3] = ai
            else:
                runs.append([round(t, 3), round(nxt, 3), "해매팡", ai])
        else:
            k = _KEY_SKILL.get(n, "B" if "+" in n else None)
            if k:
                toks.append([round(t, 3), k, 1 if (wi is not None and used.get(wi, 0) < limit) else 0])
    return {"sim": sim, "t0": float(ns["t_0"]), "tn": float(ns["t_n"]), "hammer_limit": limit,
            "maxi": [[round(a, 2), round(min(b, sim), 2)] for a, b in maxi if a < sim],
            "toks": toks, "runs": [[r[0], r[1]] for r in runs]}


def analyze(ns, state):
    log = state.log                           # (t, 스킬, 데미지)
    sim_time = float(ns["SIM_TIME"])
    t0, tn = float(ns["t_0"]), float(ns["t_n"])
    total = sum(d for _, _, d in log)

    # 스킬별 합계
    by = {}
    for t, s, d in log:
        a = by.setdefault(s, [0, 0.0, 0.0])
        a[0] += 1
        a[1] += d
        a[2] = max(a[2], d)
    skills = [{"name": s, "count": c, "total": tot, "share": tot / total if total else 0, "max_hit": mx,
               "level": int(ns[LEVEL_VAR[s]]) if s in LEVEL_VAR and LEVEL_VAR[s] in ns else None}
              for s, (c, tot, mx) in by.items()]
    skills.sort(key=lambda r: -r["total"])

    # 누적 데미지(1초 간격)와 초당 데미지
    n = int(sim_time) + 1
    sec = [0.0] * n
    for t, s, d in log:
        sec[min(int(t), n - 1)] += d
    cum, run = [], 0.0
    for v in sec:
        run += v
        cum.append(run)

    # 구간(t_0~t_n) 안의 스킬별 초당 데미지 (스택 막대용)
    w0, w1 = int(t0), int(tn)
    win = {}
    for t, s, d in log:
        if w0 <= t < w1:
            win.setdefault(s, [0.0] * (w1 - w0))[int(t) - w0] += d

    # 행동 순서(콤보 시작 시각)
    rotation = []
    for item in getattr(state, "trace", []):
        try:
            rotation.append({"t": round(float(item[0]), 3), "name": getattr(item[1], "name", str(item[1]))})
        except Exception:
            pass

    ascent_times = [round(float(t), 2) for t, n in getattr(state, "trace", []) if n == "어센트"]

    # 타임라인용: 버프를 켠 구간(쿨타임이 있는 버프만, 도핑/상시 버프 제외)과 공격 스킬별 발동 시각(0.1초 단위로 합침)
    # 추가타 횟수가 정해진 버프(애프터이미지 쇼크 49회)는 마지막 추가타를 친 시각에 막대가 끝난다 (그림만 바뀌고 계산과 쿨타임은 그대로)
    proc_cap = {}
    for v in ns.values():
        if isinstance(v, ns["BuffSkill"]):
            for pr in v.procs:
                if getattr(pr, "limit", None):
                    proc_cap[v.name] = (pr.skill.name, int(pr.limit))
    hit_at = {}
    for t, sname, d in log:
        hit_at.setdefault(sname, []).append(float(t))

    def used_up(nm, a, b):
        if nm not in proc_cap:
            return b
        sk, cap = proc_cap[nm]
        ts = [t for t in hit_at.get(sk, []) if a <= t < b]
        return ts[cap - 1] if len(ts) >= cap else b

    buff_log = [{"name": nm, "start": round(float(a), 2), "end": round(float(used_up(nm, float(a), float(b))), 2), "ready": round(float(c), 2)}
                for nm, a, b, c in getattr(state, "buff_log", []) if float(c) > float(a) and float(b) < 1e9]
    hit_times = {}
    for t, sname, d in log:
        hit_times.setdefault(sname, set()).add(round(float(t), 1))
    hits = [{"name": sname, "total": by[sname][1], "times": sorted(ts)} for sname, ts in hit_times.items()]
    hits.sort(key=lambda r: -r["total"])
    return {
        "ascent_times": ascent_times, "ascent_uses": int(ns["ASCENT_USES"]),
        "total": total, "sim_time": sim_time, "window": [t0, tn],
        "per_second_total": total / sim_time if sim_time else 0,
        "skills": skills, "sec": sec, "cum": cum, "window_by_skill": win, "rotation": rotation, "buff_log": buff_log, "hits": hits,
        "keys": _key_data(ns, state),
    }


def recommend_times(overrides_json="{}", extra_json="{}"):
    """지금 입력(쿨감 등)으로 극딜/준극딜이 시작되는 시각(인팬트리를 누르는 시각)을 구한다. 시뮬레이션 시간을 정할 때 참고한다.
    시뮬레이션 시간은 극딜이 시작하기 직전(내림한 정수 초)으로 맞추면 마지막 극딜이 잘리지 않는다."""
    import math
    overrides = dict(json.loads(overrides_json or "{}"))
    overrides["SIM_TIME"] = 900
    overrides["BIG_COUNT"] = None
    overrides["MINI_COUNT"] = None
    ns, state = simulate(overrides, json.loads(extra_json or "{}"))
    tr = state.trace
    big, mini = [], []
    for i, (t, n) in enumerate(tr):
        if n == "극딜 시작 대기":
            nxt = tr[i + 1:i + 8]
            start = next((t2 for t2, n2 in nxt if n2 == "인팬트리"), t)       # 인팬트리를 누르는 시각이 극딜의 시작
            for t2, n2 in nxt:
                if n2.startswith("벙커 버스터"):
                    big.append(start); break
                if n2 == "소울 컨트랙트":
                    mini.append(start); break
    rows = [{"kind": "극딜", "n": k + 1, "start": round(t, 1), "sim": int(math.floor(t))} for k, t in enumerate(big[:5])]
    rows += [{"kind": "준극딜", "n": k + 1, "start": round(t, 1), "sim": int(math.floor(t))} for k, t in enumerate(mini[:5])]
    rows.sort(key=lambda r: r["start"])
    return json.dumps(rows, ensure_ascii=False)


def run_total(overrides_json="{}", extra_json="{}"):
    """총 데미지만 빠르게 구한다 (추가 스펙을 넣지 않은 값과 비교할 때 쓴다)."""
    ns, state = simulate(json.loads(overrides_json or "{}"), json.loads(extra_json or "{}"))
    return sum(d for _, _, d in state.log)


def sens_point(overrides_json="{}", extra_json="{}", n_big=0, horizon=0):
    """스탯 효율용: 한 번 실행해서 (1) 시뮬레이션 시간 안의 총 데미지, (2) 극딜 시작 시각 목록,
    (3) n_big번째 극딜이 시작되기 직전까지의 초당 데미지를 돌려준다. 극딜 시작 시각이 달라지는 입력(쿨감, 딜레이)을
    같은 길이로 비교하기 위해 (2), (3)을 쓴다. 시뮬레이션은 시간을 더 길게(horizon) 돌린 뒤 시뮬레이션 시간에서 자른다."""
    overrides = dict(json.loads(overrides_json or "{}"))
    sim_time = float(overrides.get("SIM_TIME", _default_ns()["SIM_TIME"]))
    overrides["SIM_TIME"] = max(sim_time, float(horizon or 0))
    ns, state = simulate(overrides, json.loads(extra_json or "{}"))
    tr = state.trace
    starts = []
    for i, (t, n) in enumerate(tr):
        if n == "인팬트리" and t > 1.0 and any("벙커 버스터" in n2 for _, n2 in tr[i + 1:i + 4]):
            starts.append(round(float(t), 2))                 # 인팬트리를 누르는 시각 = 극딜 시작 (t=0의 첫 극딜은 제외)
    total = sum(d for t, _, d in state.log if t < sim_time)
    end = starts[n_big - 1] if n_big and len(starts) >= n_big else sim_time
    dmg = sum(d for t, _, d in state.log if t < end)
    return json.dumps({"total": total, "starts": starts, "end": end, "norm": dmg / end if end else 0}, ensure_ascii=False)


# ---------------------------------------------------------------------------------------------
# 헥사 스킬 효율: 스킬 코어를 한 칸 올릴 때의 총 데미지 증가율과 강화 비용(솔 에르다 / 솔 에르다 조각)
# ---------------------------------------------------------------------------------------------
HEXA_HAMMER = "해머+리볼빙 캐논 마스터리"
HEXA_TIME = 1200            # 헥사 스킬 효율은 항상 이 시간(초) 안에서 발생한 데미지만 센다
# (이름, 레벨 변수, 코어 종류, 이 스킬의 데미지로 세는 공격 이름들)
HEXA_SKILLS = [
    ("매그팡", "MF_LVL", "마스터리", ("매그넘 펀치", "더블 팡")),
    ("릴파벙", "RPB_LVL", "마스터리", ("릴리즈 파일 벙커", "버스트 파일 벙커")),
    (HEXA_HAMMER, "HAMM_LVL", "마스터리", ("해머 스매시", "리볼빙 캐논 마스터리")),      # 해머와 리볼빙 캐논 마스터리는 같은 레벨을 쓴다(MASTERY_LVL = HAMM_LVL)
    ("리볼빙 캐논", "CANNON_LVL", "마스터리", ("리볼빙 캐논",)),
    ("벙버", "BUNK_BUST_LVL", "강화", ("벙커 버스터",)),
    ("발칸", "VULCAN_LVL", "강화", ("발칸 펀치",)),
    ("버브", "BURN_BRK_LVL", "강화", ("버닝 브레이커",)),
    ("앺숔", "AFT_SHCK_LVL", "강화", ("애프터이미지 쇼크",)),
    ("오리진", "ORIGIN_LVL", "스킬", ("파이널 디스트로이어",)),
    ("어센트", "VANGUARD_LVL", "스킬", ("뱅가드 임팩트",)),
    ("오버히트", "OH_LVL", "3rd", ("오버히트 펀치",)),
    ("헤카테", "HECATE_LVL", "공용", ("솔 헤카테", "스틱스", "플레게톤")),
    ("인팬트리", "INFANTRY_LVL", "직업군", ("인팬트리",)),
]
# 강화 비용표: 줄 하나가 레벨 n -> n+1 (첫 줄은 0 -> 1), 칸 하나가 '솔 에르다 솔 에르다 조각'. 칸 순서: 스킬, 3rd 스킬, 마스터리, 강화, 공용, 직업군 공용 코어
_HEXA_COST_TEXT = """5 100|7 140|3 50|4 75|7 125|4 90
1 30|1 21|1 15|1 23|2 38|1 25
1 35|1 26|1 18|1 27|2 44|1 30
1 40|1 30|1 20|1 30|2 50|1 35
2 45|1 34|1 23|2 34|3 57|2 40
2 50|2 38|1 25|2 38|3 63|2 45
2 55|2 43|1 28|2 42|3 69|2 50
3 60|2 47|2 30|3 45|5 75|3 55
3 65|2 51|2 33|3 49|5 82|3 60
10 200|8 142|5 100|8 150|14 300|9 180
3 80|2 62|2 40|3 60|5 110|3 73
3 90|2 69|2 45|3 68|5 124|3 81
4 100|3 77|2 50|3 75|6 138|3 90
4 110|3 83|2 55|3 83|6 152|3 98
4 120|3 91|2 60|3 90|6 165|4 107
4 130|3 98|2 65|3 98|6 179|4 115
4 140|3 105|2 70|3 105|6 193|4 124
4 150|3 112|2 75|3 113|6 207|4 132
5 160|3 120|3 80|4 120|7 220|4 141
15 350|12 252|8 175|12 263|17 525|14 315
5 170|4 128|3 85|4 128|7 234|4 151
5 180|4 136|3 90|4 135|7 248|5 160
5 190|4 145|3 95|4 143|7 262|5 170
5 200|4 152|3 100|4 150|7 275|5 179
5 210|4 161|3 105|4 158|7 289|5 189
6 220|4 168|3 110|5 165|9 303|5 198
6 230|5 177|3 115|5 173|9 317|5 208
6 240|5 184|3 120|5 180|9 330|5 217
7 250|5 193|4 125|6 188|10 344|6 227
20 500|14 357|10 250|15 375|20 750|18 450"""
_HEXA_CORES = ["스킬", "3rd", "마스터리", "강화", "공용", "직업군"]
HEXA_COST = {c: [] for c in _HEXA_CORES}                    # HEXA_COST[코어][n] = (솔 에르다, 조각): 레벨 n -> n+1
for _line in _HEXA_COST_TEXT.split("\n"):
    for _i, _cell in enumerate(_line.split("|")):
        _e, _p = _cell.split()
        HEXA_COST[_HEXA_CORES[_i]].append((int(_e), int(_p)))
# 0 -> 30 합계가 게임 표와 같은지 확인 (표를 옮겨 적다 틀리면 바로 알 수 있게)
_HEXA_TOTAL = {"스킬": (150, 4500), "3rd": (117, 3442), "마스터리": (83, 2252), "강화": (123, 3383), "공용": (208, 6268), "직업군": (137, 4035)}
for _c, _t in _HEXA_TOTAL.items():
    assert (sum(e for e, _ in HEXA_COST[_c]), sum(p for _, p in HEXA_COST[_c])) == _t, f"헥사 강화 비용표 {_c} 코어 합계가 맞지 않음"


def _spec_dict(name, overrides):
    """스탯 입력칸(base_spec 등)의 값: 입력으로 바꾼 값이 있으면 그것, 없으면 Skills.py 위쪽에 적힌 기본값."""
    if isinstance(overrides.get(name), dict):
        return dict(overrides[name])
    return dict(next(i["value"] for i in parse_inputs() if i["name"] == name))


def hexa_basis(overrides):
    """헥사 스킬 효율의 계산 기준: 시뮬레이션 1200초 + 방무 노블을 뺀 풀도핑 + 어센트 3회 + 준극딜 11회. 나머지는 입력 그대로.
    극딜 횟수(BIG_COUNT)는 호출하는 쪽이 정해서 넘긴다(화면에서 11회/12회 선택). 입력 탭의 값은 쓰지 않는다."""
    d = dict(overrides)
    base = _default_ns()
    dop = {k: False for k in base["DOPING_ON"]}
    for k in ("노블(크게 한방)", "노블(길드의 이름으로)", "노블(보스 킬링 머신)", "영메", "세이람", "콜렉터", "고급 무기 제련", "챔피언의 가호 5단계"):
        dop[k] = True                                       # 택1 항목은 가장 강한 쪽 (고급 무기 제련, 챔피언의 가호 5단계)
    d["DOPING_ON"] = dop
    d["ASCENT_DOPING_ON"] = {k: True for k in base["ASCENT_DOPING_ON"]}      # 붕어빵은 30분짜리를 쓴다 (15분짜리와 택1)
    d.update(SIM_TIME=HEXA_TIME, NOBLE_CRIT=30, NOBLE_DAMAGE=30, NOBLE_BOSS=30, NOBLE_IGNORE=0, ASCENT_USES=3, MINI_COUNT=11)
    if overrides.get("NOBLE_PASSIVE", base["NOBLE_PASSIVE"]):
        # 노블이 패시브가 된 뒤에는 입력한 스탯창에 사용자의 노블 효과가 이미 들어 있다. 그 효과를 빼고 기준의 노블(3종 30%, 방무 노블 제외)을 더한다
        CI = base["CharaInfo"]
        spec = _spec_dict("base_spec", overrides)
        mine = CI(critDamage=overrides.get("NOBLE_CRIT", base["NOBLE_CRIT"]), damage=overrides.get("NOBLE_DAMAGE", base["NOBLE_DAMAGE"]),
                  bossDamage=overrides.get("NOBLE_BOSS", base["NOBLE_BOSS"]), armorIgnore=overrides.get("NOBLE_IGNORE", base["NOBLE_IGNORE"]))
        adj = CI(**spec) - mine + CI(critDamage=30, damage=30, bossDamage=30)
        d["base_spec"] = {k: getattr(adj, k) for k in spec}
    return d


def hexa_info(overrides_json="{}"):
    """스킬 후보별 지금 레벨과, 30레벨까지 올릴 때의 누적 비용(솔 에르다 / 조각)."""
    ns = build_namespace(hexa_basis(json.loads(overrides_json or "{}")))
    out = []
    for name, var, core, own in HEXA_SKILLS:
        lvl = int(ns[var])
        steps = HEXA_COST[core][max(lvl, 0):30]
        erda, piece = [0], [0]
        for e, p in steps:
            erda.append(erda[-1] + e)
            piece.append(piece[-1] + p)
        out.append({"name": name, "core": core, "var": var, "lvl": lvl, "erda": erda, "piece": piece})
    return json.dumps(out, ensure_ascii=False)


def hexa_probe(overrides_json="{}", extra_json="{}"):
    """지금 입력(쿨감 등)으로 극딜이 시작하는 시각 목록(1500초까지, 첫 극딜 포함). 12번째 극딜이 1200초 안에 가능한지 알아내는 데 쓴다."""
    ov = hexa_basis(json.loads(overrides_json or "{}"))
    ov.update(SIM_TIME=1500, BIG_COUNT=None, MINI_COUNT=None)         # 횟수 제한 없이 자연스럽게 시작하는 시각을 본다
    ns, state = simulate(ov, json.loads(extra_json or "{}"))
    tr, starts = state.trace, []
    for i, (t, n) in enumerate(tr):
        if n == "인팬트리" and any("벙커 버스터" in n2 for _, n2 in tr[i + 1:i + 4]):
            starts.append(round(float(t), 1))
    return json.dumps({"starts": starts}, ensure_ascii=False)


def hexa_run(overrides_json="{}", extra_json="{}", levels_json="{}"):
    """계산 기준에서 스킬 레벨을 levels({레벨 변수: 레벨})로 바꿔 한 번 실행한다. 총 데미지와 후보별 데미지를 돌려준다."""
    ov = hexa_basis(json.loads(overrides_json or "{}"))
    ov.update({k: int(v) for k, v in json.loads(levels_json or "{}").items()})
    ns, state = simulate(ov, json.loads(extra_json or "{}"))
    per = {}
    for t, s, d in state.log:
        if t < HEXA_TIME:                                   # 항상 1200초 안에 발생한 데미지만 센다
            per[s] = per.get(s, 0.0) + d
    cand = {name: sum(per.get(a, 0.0) for a in own) for name, _, _, own in HEXA_SKILLS}
    tr = state.trace
    big = mini = 0
    for i, (t, n) in enumerate(tr):
        if n == "인팬트리" and t < HEXA_TIME:       # 인팬트리 뒤에 벙커 버스터가 든 버프 묶음이 오면 극딜, 아니면 준극딜
            if any("벙커 버스터" in n2 for _, n2 in tr[i + 1:i + 4]):
                big += 1
            else:
                mini += 1
    ascent = sum(1 for t, n in tr if n == "어센트" and t < HEXA_TIME)
    return json.dumps({"total": sum(per.values()), "cand": cand, "bursts": {"big": big, "mini": mini, "ascent": ascent}}, ensure_ascii=False)

# ---------------------------------------------------------------------------------------------
# 헥사 스탯: 코어마다 메인 1개와 부가 2개를 고르고, 스탯 종류를 바꿔도 각 칸의 레벨은 그대로다 (20강화를 마친 코어만 바꾼다)
# ---------------------------------------------------------------------------------------------
HEXA_STAT_TYPES = ["crit", "boss", "ign", "dmg", "atk", "stat"]
HEXA_STAT_NAMES = {"crit": "크리티컬 데미지", "boss": "보스 데미지", "ign": "방어율 무시", "dmg": "데미지", "atk": "공격력", "stat": "% 미적용 주스탯"}
HEXA_STAT_FIELD = {"crit": "critDamage", "boss": "bossDamage", "ign": "armorIgnore", "dmg": "damage", "atk": "attack", "stat": "fixedMainStat"}
HEXA_STAT_MAIN = {"crit": [0.35, 0.70, 1.05, 1.40, 2.10, 2.80, 3.50, 4.55, 5.60, 7.00],
                  "boss": [1, 2, 3, 4, 6, 8, 10, 13, 16, 20], "ign": [1, 2, 3, 4, 6, 8, 10, 13, 16, 20],
                  "dmg": [0.75, 1.50, 2.25, 3, 4.50, 6, 7.50, 9.75, 12, 15],
                  "atk": [5, 10, 15, 20, 30, 40, 50, 65, 80, 100], "stat": [100 * i for i in range(1, 11)]}
HEXA_STAT_SUB = {"crit": [0.35, 0.70, 1.05, 1.40, 1.75, 2.10, 2.45, 2.80, 3.15, 3.50],
                 "boss": list(range(1, 11)), "ign": list(range(1, 11)),
                 "dmg": [0.75, 1.50, 2.25, 3, 3.75, 4.50, 5.25, 6, 6.75, 7.50],
                 "atk": [5 * i for i in range(1, 11)], "stat": [100 * i for i in range(1, 11)]}
HEXA_STAT_CORES = 6          # 입력 칸 수 (지금은 4개까지 개방할 수 있다)
HEXA_STAT_UPGRADES = 20      # 코어 하나의 강화 횟수 = 메인과 부가 레벨의 합
HEXA_STAT_SUB_CAP = 2        # 같은 종류의 부가 스탯은 모든 코어를 통틀어 2개까지
HEXA_STAT_PRESETS = [(10.0, "crit", 5), (10.0, "boss", 10), (10.0, "dmg", 10), (50.0, "atk", 50), (500.0, "stat", 500), (5.0, "ign", 5)]
_hs_ns_cache = {}


def hexa_stat_tables():
    return {"types": HEXA_STAT_TYPES, "names": HEXA_STAT_NAMES, "main": HEXA_STAT_MAIN, "sub": HEXA_STAT_SUB,
            "cores": HEXA_STAT_CORES, "upgrades": HEXA_STAT_UPGRADES, "cap": HEXA_STAT_SUB_CAP}


def _hs_basis(overrides):
    """헥사 스탯 계산의 기준: 시뮬레이션 시간만 1200초로 고정하고, 도핑, 극딜/준극딜 횟수, 어센트 횟수 등 나머지는 입력 그대로 쓴다."""
    d = dict(overrides)
    d["SIM_TIME"] = HEXA_TIME
    return d


def _hs_ns(ov):
    key = json.dumps(ov, sort_keys=True, default=str)
    if key not in _hs_ns_cache:
        if len(_hs_ns_cache) > 3:
            _hs_ns_cache.clear()
        _hs_ns_cache[key] = build_namespace(ov)
    return _hs_ns_cache[key]


def _hs_effect(CI, cores):
    """코어 목록(코어마다 [[종류, 레벨] x 3])이 스탯창에 더하는 값. 방어율 무시는 곱연산으로 합친다."""
    kw, ign = {}, 0.0
    for c in cores:
        for slot, (t, lv) in enumerate(c):
            if not t or lv <= 0:
                continue
            v = (HEXA_STAT_MAIN if slot == 0 else HEXA_STAT_SUB)[t][lv - 1]
            if t == "ign":
                ign = 100 - (100 - ign) * (100 - v) / 100
            else:
                kw[HEXA_STAT_FIELD[t]] = kw.get(HEXA_STAT_FIELD[t], 0.0) + v
    if ign:
        kw["armorIgnore"] = ign
    return CI(**kw)


def _hs_total(ns, ex):
    spec = ns["base_spec"] if ex is None else ns["base_spec"] + ex
    st = ns["run_bunker_maxi"](spec=spec, duration=ns["SIM_TIME"], buff_delay=ns["BUFF_DELAY"], order=ns["ORDER_ORIGIN"], ascent_extra=ex)
    return sum(d for t, _, d in st.log if t < HEXA_TIME)


def _hs_split(cores):
    """코어를 (현재 효과를 내는 코어 전체, 바꿀 수 있는 코어 번호). 20강화를 모두 마치고 종류 3개가 다 있는 코어만 바꾼다."""
    used = [i for i, c in enumerate(cores) if any(t for t, _ in c) or any(lv for _, lv in c)]
    opt = [i for i in used if sum(lv for _, lv in cores[i]) == HEXA_STAT_UPGRADES and all(t for t, _ in cores[i])]
    return used, opt


def hexa_stat_prepare(overrides_json="{}", extra_json="{}", cores_json="[]"):
    """현재 배치를 기준으로 민감도를 재고, 근사값이 높은 후보 배치를 추려서 돌려준다. 실제 총 데미지는 hexa_stat_eval이 한 배치씩 계산한다."""
    ov = _hs_basis(json.loads(overrides_json or "{}"))
    cores = json.loads(cores_json)
    ns = _hs_ns(ov)
    CI = ns["CharaInfo"]
    user_ex = extra_spec(ns, json.loads(extra_json or "{}"))
    used, opt = _hs_split(cores)
    base = _hs_total(ns, user_ex)
    sens = {}
    for delta, t, _ in HEXA_STAT_PRESETS:
        ex = CI(**{HEXA_STAT_FIELD[t]: delta})
        tot = _hs_total(ns, ex if user_ex is None else user_ex + ex)
        sens[t] = math.log(tot / base) / delta
    if not opt:
        return json.dumps({"base": base, "sens": sens, "opt": [], "cands": []}, ensure_ascii=False)
    fixed = [i for i in used if i not in opt]
    mains_fixed = {cores[i][0][0] for i in fixed if cores[i][0][0]}
    cnt0 = [0] * 6
    for i in fixed:
        for t, _ in cores[i][1:]:
            if t:
                cnt0[HEXA_STAT_TYPES.index(t)] += 1
    T = HEXA_STAT_TYPES

    def val(t, slot, lv):
        return sens[t] * (HEXA_STAT_MAIN if slot == 0 else HEXA_STAT_SUB)[t][lv - 1] if lv > 0 else 0.0
    L, NC = 8, 40
    states = {(frozenset(mains_fixed), tuple(cnt0)): [(0.0, ())]}
    for i in opt:
        (_, ml), (_, l1), (_, l2) = cores[i]
        opts = [(m, a, b, val(m, 0, ml) + val(a, 1, l1) + val(b, 2, l2)) for m in T for a in T for b in T if len({m, a, b}) == 3]
        nxt = {}
        for (mask, cnt), lst in states.items():
            for m, a, b, v in opts:
                if m in mask:
                    continue
                ia, ib = T.index(a), T.index(b)
                if cnt[ia] >= HEXA_STAT_SUB_CAP or cnt[ib] >= HEXA_STAT_SUB_CAP:
                    continue
                c2 = list(cnt)
                c2[ia] += 1
                c2[ib] += 1
                key = (mask | {m}, tuple(c2))
                bucket = nxt.setdefault(key, [])
                for sc, path in lst:
                    bucket.append((sc + v, path + ((m, a, b),)))
        for key, bucket in nxt.items():
            bucket.sort(key=lambda x: -x[0])
            del bucket[L:]
        states = nxt
    allc = [x for lst in states.values() for x in lst]
    allc.sort(key=lambda x: -x[0])
    cands, seen = [], set()
    for _, path in allc:                      # 레벨이 같은 두 부가 칸의 종류만 서로 바뀐 배치는 같은 배치라서 하나만 남긴다
        key = tuple((m, tuple(sorted([(a, cores[i][1][1]), (b, cores[i][2][1])]))) for i, (m, a, b) in zip(opt, path))
        if key in seen:
            continue
        seen.add(key)
        cands.append([list(t) for t in path])
        if len(cands) >= NC:
            break
    return json.dumps({"base": base, "sens": sens, "opt": opt, "cands": cands}, ensure_ascii=False)


def hexa_stat_eval(overrides_json="{}", extra_json="{}", cores_json="[]", layout_json="[]"):
    """고른 배치(바꿀 코어 순서대로 [메인, 부가1, 부가2] 종류)의 총 데미지. 현재 헥사 스탯 효과를 빼고 바꾼 효과를 더해서 계산한다."""
    ov = _hs_basis(json.loads(overrides_json or "{}"))
    cores = json.loads(cores_json)
    layout = json.loads(layout_json)
    ns = _hs_ns(ov)
    CI = ns["CharaInfo"]
    user_ex = extra_spec(ns, json.loads(extra_json or "{}"))
    used, opt = _hs_split(cores)
    new = [[list(x) for x in c] for c in cores]
    for i, types in zip(opt, layout):
        for slot in range(3):
            new[i][slot][0] = types[slot]
    delta = _hs_effect(CI, [new[i] for i in used]) - _hs_effect(CI, [cores[i] for i in used])
    ex = delta if user_ex is None else user_ex + delta
    return json.dumps({"total": _hs_total(ns, ex)}, ensure_ascii=False)



def run_sim(overrides_json="{}", extra_json="{}"):
    overrides = json.loads(overrides_json or "{}")
    ns, state = simulate(overrides, json.loads(extra_json or "{}"))
    return json.dumps(analyze(ns, state), ensure_ascii=False)
