"""Skills.py와 Skills.ipynb의 코드가 같은지 확인한다(주석과 빈 줄은 무시).

사용법: python3 tests/check_sync.py
두 파일은 주석, 배너 줄, 빈 줄이 다를 수 있다. 코드(문법 트리)가 같으면 같은 것으로 본다.
"""
import ast
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    with open(os.path.join(ROOT, "Skills.py"), encoding="utf-8") as f:
        py = f.read()
    with open(os.path.join(ROOT, "Skills.ipynb"), encoding="utf-8") as f:
        nb = json.load(f)
    code = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    a, b = ast.parse(py).body, ast.parse(code).body
    if ast.dump(ast.Module(a, [])) == ast.dump(ast.Module(b, [])):
        print(f"같습니다: 최상위 문장 {len(a)}개, 코드가 일치(주석, 빈 줄은 무시)")
        return 0
    for i, (x, y) in enumerate(zip(a, b)):
        if ast.dump(x) != ast.dump(y):
            print(f"달라졌습니다: {i + 1}번째 최상위 문장 (Skills.py {x.lineno}번째 줄 근처)")
            break
    else:
        print(f"달라졌습니다: 최상위 문장 개수 Skills.py {len(a)}개, Skills.ipynb {len(b)}개")
    return 1


if __name__ == "__main__":
    sys.exit(main())
