"""변경 전후 비교 테스트.

사용법 (저장소 맨 위 폴더에서):
  python3 tests/snapshot.py            # 저장해 둔 값(tests/snapshot.json)과 지금 결과를 비교
  python3 tests/snapshot.py --update    # 의도한 변경일 때만: 지금 결과를 새 기준으로 저장

비교하는 것: 입력 몇 가지로 돌린 총 데미지, 스킬별 사용 횟수와 합계, 어센트 사용 횟수, 버프 시작 시각,
그리고 웹이 Skills.py에서 읽어 만드는 입력 항목 목록(이름, 종류, 그룹, 기본값).
저장소에는 사용자의 스탯을 넣지 않고, 웹의 기본값(스킬 레벨 30 등, web_api.WEB_DEFAULTS)을 기준으로 한 입력만 쓴다.
주의: 스킬 레벨, 시뮬레이션 시간, 어센트 횟수, 장비, 링크 레벨은 웹이 Skills.py 대신 자체 기본값을 쓴다.
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import web_api as w                                                    # noqa: E402

SNAP = os.path.join(HERE, "snapshot.json")
REL = 1e-9                                                             # 이보다 작은 오차는 같은 값으로 본다


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def cases(defaults):
    """(이름, 입력 덮어쓰기, 추가 스펙). 기본값에서 한 가지씩만 바꾼다."""
    spec = json.loads(json.dumps(defaults["base_spec"]))
    spec_cd = dict(spec, cooldown=spec.get("cooldown", 0) + 4)
    return [
        ("기본값", {}, {}),
        ("시뮬레이션 700초", {"SIM_TIME": 700}, {}),
        ("데스티니 무기 2차 초월", {"DESTINY_WEAPON_2": True}, {}),
        ("어센트 3회", {"ASCENT_USES": 3}, {}),
        ("매그넘 펀치 레벨 20", {"MF_LVL": 20}, {}),
        ("릴파벙 먼저 쓰기 끔", {"PILE_FIRST": False}, {}),
        ("쿨이 차면 바로 극딜 끔", {"BURST_ON_READY": False}, {}),
        ("노블 패시브 끔(예전 방식)", {"NOBLE_PASSIVE": False}, {}),
        ("쿨타임 감소 +4초", {"base_spec": spec_cd}, {}),
        ("극딜 11회, 준극딜 11회", {"BIG_COUNT": 11, "MINI_COUNT": 11}, {}),
        ("추가 스펙(공격력, 최종 데미지)", {}, {"attack": 100, "finalDamage": 5}),
        ("없는 입력 이름은 무시", {"NO_SUCH_INPUT": 123}, {}),
    ]


def run_case(ov, ex):
    r = json.loads(w.run_sim(json.dumps(ov), json.dumps(ex)))
    return {
        "total": r["total"],
        "ascent_uses": r["ascent_uses"],
        "skills": {s["name"]: [s["count"], s["total"]] for s in r["skills"]},
        "buffs": [[b["name"], b["start"], b["end"]] for b in r["buff_log"]],
    }


def input_list():
    d = json.loads(w.describe_inputs())
    return [[i["name"], i["kind"], i["group"], i["value"]] for i in d["items"]]


def close(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return math.isclose(a, b, rel_tol=REL, abs_tol=1e-9)
    return a == b


def diff_case(name, old, new, out):
    if old is None:
        out.append(f"[{name}] 저장된 값이 없습니다(새 케이스). --update로 저장하세요.")
        return
    if not close(old["total"], new["total"]):
        out.append(f"[{name}] 총 데미지 {old['total']:.6e} -> {new['total']:.6e} ({(new['total'] / old['total'] - 1) * 100:+.4f}%)")
    if old["ascent_uses"] != new["ascent_uses"]:
        out.append(f"[{name}] 어센트 사용 횟수 {old['ascent_uses']} -> {new['ascent_uses']}")
    for s in sorted(set(old["skills"]) | set(new["skills"])):
        a, b = old["skills"].get(s), new["skills"].get(s)
        if a is None or b is None:
            out.append(f"[{name}] 스킬 {s}: {'새로 생김' if a is None else '사라짐'}")
        elif a[0] != b[0] or not close(a[1], b[1]):
            pct = f"{(b[1] / a[1] - 1) * 100:+.4f}%" if a[1] else "-"
            out.append(f"[{name}] 스킬 {s}: 횟수 {a[0]} -> {b[0]}, 합계 {pct}")
    if len(old["buffs"]) != len(new["buffs"]) or any(
            x[0] != y[0] or not close(x[1], y[1]) or not close(x[2], y[2]) for x, y in zip(old["buffs"], new["buffs"])):
        out.append(f"[{name}] 버프 시작/종료 시각이 달라졌습니다")


def main():
    update = "--update" in sys.argv
    w.set_sources(read("Skills.py"), read("Attribute.py"))
    try:
        d = json.loads(w.describe_inputs())
    except Exception as e:                                             # 주석 형식이 깨지면 웹이 입력 칸을 못 만든다
        print(f"입력 항목을 읽지 못했습니다(구분선이나 주석 형식을 확인하세요): {type(e).__name__}: {str(e)[:150]}")
        return 1
    defaults = {i["name"]: i["value"] for i in d["items"]}
    now = {"inputs": input_list(), "cases": {}}
    failed = []
    for name, ov, ex in cases(defaults):
        try:
            now["cases"][name] = run_case(ov, ex)
        except Exception as e:                                         # 계산이 아예 실패한 경우도 어느 케이스인지 알려 준다
            failed.append(f"[{name}] 계산 실패: {type(e).__name__}: {str(e)[:120]}")
    if failed:
        print("계산이 실패했습니다:")
        for m in failed:
            print(" -", m)
        return 1
    # 값이 달라도 괜찮은 불변식: 없는 입력 이름을 넣어도 기본값과 같아야 한다
    inv = []
    if not close(now["cases"]["기본값"]["total"], now["cases"]["없는 입력 이름은 무시"]["total"]):
        inv.append("없는 입력 이름을 넣었더니 총 데미지가 달라졌습니다")
    if update:
        with open(SNAP, "w", encoding="utf-8") as f:
            json.dump(now, f, ensure_ascii=False, indent=1)
        print(f"저장했습니다: tests/snapshot.json (입력 {len(now['inputs'])}개, 케이스 {len(now['cases'])}개)")
        for m in inv:
            print("주의:", m)
        return 1 if inv else 0
    if not os.path.exists(SNAP):
        print("tests/snapshot.json이 없습니다. 처음 한 번은 --update로 저장하세요.")
        return 2
    with open(SNAP, encoding="utf-8") as f:
        old = json.load(f)
    out = list(inv)
    if old["inputs"] != now["inputs"]:
        a = {x[0]: x for x in old["inputs"]}
        b = {x[0]: x for x in now["inputs"]}
        for k in sorted(set(a) | set(b)):
            if k not in b:
                out.append(f"[입력 항목] {k}: 사라짐")
            elif k not in a:
                out.append(f"[입력 항목] {k}: 새로 생김")
            elif a[k] != b[k]:
                out.append(f"[입력 항목] {k}: {a[k][1:]} -> {b[k][1:]}")
        if [x[0] for x in old["inputs"]] != [x[0] for x in now["inputs"]] and not any(s.startswith("[입력 항목]") for s in out):
            out.append("[입력 항목] 순서가 달라졌습니다")
    for name in now["cases"]:
        diff_case(name, old["cases"].get(name), now["cases"][name], out)
    for name in old["cases"]:
        if name not in now["cases"]:
            out.append(f"[{name}] 케이스가 없어졌습니다")
    if out:
        print("달라진 곳:")
        for m in out:
            print(" -", m)
        print("의도한 변경이면 python3 tests/snapshot.py --update 로 새 기준을 저장하세요.")
        return 1
    print(f"같습니다: 입력 {len(now['inputs'])}개, 케이스 {len(now['cases'])}개 모두 저장된 값과 일치")
    return 0


if __name__ == "__main__":
    sys.exit(main())
