"""评估评估报告：**规则评分器准不准、偏哪边、哪些用例在偏**。

四段演示：

1. **评估集长什么样** ✓✓——**两套期望** ✓✓：规则应该给的 ✓✓ 与人应该给的 ✓✓；
2. **一致率与两个方向的偏差** ✓✓——**假阳性比假阴性危险** ✓✓；
3. **失败案例逐条列出来** ✓✓——**漂移要能查** ✓✓；
4. **掌握度回归** ✓✓——**规则改了，数字要变，而且要有人知道** ✓✓。

**这份报告量的是「规则评分器」** ✓✓——**不是判官** ✓✓：**判官的一致性要真实模
型** ✓✓，**离线量不了** ✓✓（ADR-0044 §边界 ✓✓）✓✓。
"""

from __future__ import annotations

from pathlib import Path

from agent_learning_coach.core.learning.assessment_evaluation import (
    evaluate_cases,
    load_assessment_cases,
)
from agent_learning_coach.core.learning.mastery_evaluation import (
    evaluate_mastery_cases,
    load_mastery_cases,
)

ROOT = Path(__file__).resolve().parents[1]
ASSESSMENT_DATASET = ROOT / "evals" / "assessment.json"
MASTERY_DATASET = ROOT / "evals" / "mastery.json"


def show_dataset() -> None:
    """演示评估集的样子 ✓✓。"""
    cases = load_assessment_cases(ASSESSMENT_DATASET)
    print("=== 1. 评估集 ===\n")
    for case in cases:
        print(f"  · {case.name}（{case.category}）：{case.note}")
    print()
    print("（**每条用例有两套期望** ✓✓：`expect_rule` 是按标记规则推得出来的 ✓✓，")
    print("  `expect_human` 是人读完作答会判的 ✓✓——**不一致的地方就是规则的偏差**")
    print("  ✓✓，**那不是 bug，是已知的口径** ✓✓）")
    print("（**评估集是人工合成的** ✓✓——它量的是**机制** ✓✓，不是真实学生的答案 ✓✓）\n")


def show_metrics() -> None:
    """演示一致率与两个方向的偏差 ✓✓。"""
    cases = load_assessment_cases(ASSESSMENT_DATASET)
    report = evaluate_cases(cases)
    print("=== 2. 一致率与偏差 ===\n")
    print(f"  {report.summary()}")
    print()
    print("（**假阳性 = 规则比人宽松** ✓✓——**更危险** ✓✓：**规则说「对」，掌握度就")
    print("  往上写** ✓✓，**这是会写进学习者档案的错误** ✓✓）")
    print("（**假阴性 = 规则比人严格** ✓✓——**我们低估了他** ✓✓，**下次再练就是了** ✓✓）")
    print("（**两个方向要分开报** ✓✓——**合在一起就看不出偏哪边** ✓✓ ✓✓）\n")


def show_failures() -> None:
    """演示失败案例 ✓✓。"""
    cases = load_assessment_cases(ASSESSMENT_DATASET)
    report = evaluate_cases(cases)
    print("=== 3. 失败案例 ===\n")
    for result in report.disagreements:
        print(f"  · {result.describe()}")
    print()
    print("（**两个方向各有各的成因** ✓✓：")
    print("  **假阳性** ✓✓——**标记齐全但内容不对** ✓✓（关键词堆砌 ✓✓、解释是错的 ✓✓）；")
    print("  **假阴性** ✓✓——**说得对但没用 rubric 的词** ✓✓)")
    print("（**标记规则看不出内容对不对** ✓✓——**这是设计上的取舍** ✓✓：**规则评分要")
    print("  的是确定性** ✓✓，**代价就是认不出「说错了」** ✓✓）")
    print("（**要认得出，就得靠判官** ✓✓——**那是 Day 41 的另一条路** ✓✓）\n")


def show_mastery_regression() -> None:
    """演示掌握度回归 ✓✓。"""
    cases = load_mastery_cases(MASTERY_DATASET)
    report = evaluate_mastery_cases(cases)
    print("=== 4. 掌握度回归 ===\n")
    for result in report.results:
        print(f"  · {result.describe()}")
    print()
    print(f"  {report.summary()}")
    print()
    print("（**它锁的是估计规则的形状** ✓✓——**掌握度与置信度一起锁** ✓✓，**只锁一个")
    print("  的话另一个悄悄漂了没人知道** ✓✓）")
    print("（**它不是正确性证明** ✓✓——**真值要靠真实数据** ✓✓（Day 46 §边界 ✓✓）✓✓）")


def main() -> None:
    """跑一遍评估评估报告。"""
    show_dataset()
    show_metrics()
    show_failures()
    show_mastery_regression()


if __name__ == "__main__":
    main()
