"""学习侧评估的统一入口：一次跑完，给出一张可比较的表。

这是 Day 63 的**可运行交付物**——把散在五处的学习侧评估汇到一个入口 ✓✓::

    uv run python examples/learning_evaluation.py

**它量什么** ✓✓：

| 评估 | 量的是 | 数据集 |
| ---- | ------ | ------ |
| **评分一致性** ✓✓ | **规则评分器与人工标注的 agreement** ✓✓ | `evals/assessment.json` ✓✓ |
| **Mastery Update** ✓✓ | **掌握度估计的回归** ✓✓ | `evals/mastery.json` ✓✓ |
| **引用质量** ✓✓ | **引用准不准、漏不漏、编不编** ✓✓ | `evals/citations.json` ✓✓ |
| **教学回答质量** ✓✓ | **教学管道通不通** ✓✓ | `evals/teaching.json` ✓✓ |
| **苏格拉底引导** ✓✓ | **判断与模式选择对不对** ✓✓ | `evals/socratic.json` ✓✓ |
| **学习效果指标** ✓✓ | **计划完成率、阻塞率、重规划回退、估时误差** ✓✓ | **合成旅程** ✓✓ |

**最后一行是新的** ✓✓--**Day 63 新写的口径** ✓✓（`core/learning/metrics.py` ✓✓）。

**它不宣称「学得好」** ✗✗--**最后一行在合成数据上只是演示** ✗✗--**学习效果要真实
学习者** ✗✗ ✓✓。

**完全离线** ✓✓：脚本化模型 + 人工合成语料 ✓✓，**不联网、不连数据库** ✓✓ ✓✓。
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from agent_learning_coach.core.application.socratic import (  # noqa: E402
    SocraticAssessment,
    SocraticCase,
    SocraticCaseResult,
    choose_next_mode,
    evaluate_socratic,
)
from agent_learning_coach.core.application.teaching import (  # noqa: E402
    DirectTeacher,
    TeachingCaseResult,
    TeachingRequest,
    evaluate_teaching,
    load_teaching_cases,
)
from agent_learning_coach.core.application.tutor_context import TutorContextRequest  # noqa: E402
from agent_learning_coach.core.learning.assessment_evaluation import (  # noqa: E402
    evaluate_cases,
    load_assessment_cases,
)
from agent_learning_coach.core.learning.domain import (  # noqa: E402
    CourseId,
    GoalId,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.mastery_evaluation import (  # noqa: E402
    evaluate_mastery_cases,
    load_mastery_cases,
)
from agent_learning_coach.core.learning.metrics import (  # noqa: E402
    estimation_error,
    plan_completion,
    revision_outcome,
)
from agent_learning_coach.core.learning.planning import (  # noqa: E402
    LearningPlan,
    LearningUnit,
)
from agent_learning_coach.core.learning.progress import (  # noqa: E402
    LearningProgress,
)
from agent_learning_coach.core.learning.session import (  # noqa: E402
    LearningSession,
)
from agent_learning_coach.core.learning.versions import (  # noqa: E402
    PlanBasis,
    PlanDelta,
    PlanId,
    PlanVersion,
    PlanVersionId,
)
from agent_learning_coach.core.llm.mock import MockLLMClient  # noqa: E402
from agent_learning_coach.core.rag.citation import CitationSet  # noqa: E402
from agent_learning_coach.core.rag.citation_evaluation import (  # noqa: E402
    evaluate_citations,
    load_citation_cases,
)

EVALS = ROOT / "evals"


def show_assessment() -> None:
    """**评分一致性** ✓✓--**规则评分器与人工标注差多少** ✓✓ ✓✓。"""
    cases = load_assessment_cases(EVALS / "assessment.json")
    report = evaluate_cases(cases)
    print("== 评分一致性（规则评分器 vs 人工标注）==")
    print(f"  一致率 {report.human_agreement:.2f}")
    print(f"  假阳性 {report.false_positive_rate:.2f}（规则比人宽松）")
    print(f"  假阴性 {report.false_negative_rate:.2f}（规则比人严格）")
    for result in report.disagreements:
        print(f"  · {result.describe()}")
    print()


def show_mastery() -> None:
    """**Mastery Update** ✓✓--**掌握度估计的回归** ✓✓ ✓✓。"""
    cases = load_mastery_cases(EVALS / "mastery.json")
    report = evaluate_mastery_cases(cases)
    print("== Mastery Update（掌握度回归）==")
    for result in report.results:
        print(f"  · {result.describe()}")
    print(f"  {report.summary()}")
    print()


def show_citations() -> None:
    """**引用质量** ✓✓--**准不准、漏不漏、编不编** ✓✓ ✓✓。"""
    cases = load_citation_cases(EVALS / "citations.json")
    metrics = evaluate_citations(cases)
    print("== 引用质量 ==")
    print(f"  引用精确率 {metrics.citation_precision:.2f}")
    print(f"  引用覆盖率 {metrics.citation_coverage:.2f}")
    print(f"  编造率     {metrics.fabrication_rate:.2f}")
    print()


def show_teaching() -> None:
    """**教学回答质量** ✓✓--**管道通不通** ✓✓ ✓✓。"""
    cases = load_teaching_cases(EVALS / "teaching.json")
    payload = json.dumps(
        {
            "explanation": "闭包是函数加上它定义时所处的环境[1]。",
            "examples": [{"title": "例子", "steps": ["一步"], "question": "为什么？"}],
            "citations": ["1"],
            "follow_up": "接下来看什么？",
        },
        ensure_ascii=False,
    )
    teacher = DirectTeacher(client=MockLLMClient(text=payload))
    results = []
    for case in cases:
        request = TeachingRequest(
            question=case.question,
            context=TutorContextRequest(
                question=case.question,
                citations=CitationSet(),
            ),
        )
        turn = asyncio.run(teacher.teach(request))
        results.append(TeachingCaseResult(case=case, turn=turn))
    metrics = evaluate_teaching(results)
    print("== 教学回答质量（管道层）==")
    print(f"  {metrics.summary()}")
    print()


def show_socratic() -> None:
    """**苏格拉底引导** ✓✓--**判断与模式选择对不对** ✓✓ ✓✓。"""
    cases = json.loads((EVALS / "socratic.json").read_text(encoding="utf-8"))["cases"]
    results = []
    for index, case in enumerate(cases):
        assessment = SocraticAssessment(
            understanding="partial",
            reasoning="脚本化模型的固定回答",
            next_step="probe",
        )
        results.append(
            SocraticCaseResult(
                case=SocraticCase.from_dict(case, index=index),
                assessment=assessment,
                decision=choose_next_mode(assessment),
            ),
        )
    metrics = evaluate_socratic(results)
    print("== 苏格拉底引导（判断与模式选择）==")
    print(f"  {metrics.summary()}")
    print()


def _journey() -> tuple[
    LearningPlan,
    LearningProgress,
    tuple[PlanVersion, ...],
    tuple[LearningSession, ...],
]:
    """**造一段合成的学习旅程** ✓✓--**三个单元、一条依赖链** ✓✓。

    **它用来演示口径** ✓✓--**不是效果证据** ✗✗ ✓✓。

    Returns:
        计划、进度、版本与会话 ✓✓。
    """
    learner = LearnerId("learner-1")
    course = CourseId("course-1")
    goal = GoalId("goal-1")
    k1 = KnowledgePointId("k1")
    k2 = KnowledgePointId("k2")
    k3 = KnowledgePointId("k3")

    units = (
        LearningUnit(point_id=k1, title="作用域", reason="目标要求掌握它"),
        LearningUnit(
            point_id=k2,
            title="闭包",
            reason="目标是闭包",
            depends_on=(k1,),
            day=1,
        ),
        LearningUnit(
            point_id=k3,
            title="装饰器",
            reason="它是闭包的前置",
            depends_on=(k2,),
            day=2,
        ),
    )
    plan = LearningPlan(goal_id=goal, units=units)

    progress = LearningProgress(learner_id=learner, course_id=course)
    progress = progress.assess(k1, at=1_000.0, reason="诊断判定已掌握")

    basis = PlanBasis(
        goal_id=goal,
        learner_id=learner,
        course_id=course,
        required_points=(k1, k2),
    )
    first = PlanVersion(
        id=PlanVersionId("v1"),
        plan_id=PlanId("p1"),
        number=1,
        plan=plan,
        basis=basis,
        reason="首次规划",
        at=1_000.0,
    )
    narrowed = LearningPlan(
        goal_id=goal,
        units=tuple(unit for unit in units if unit.point_id != k3),
    )
    second = PlanVersion(
        id=PlanVersionId("v2"),
        plan_id=PlanId("p1"),
        number=2,
        plan=narrowed,
        basis=basis,
        reason="收窄范围",
        at=2_000.0,
        delta=PlanDelta(removed=(k3,)),
    )

    sessions = (
        LearningSession(
            session_id="s1",
            learner_id=learner,
            course_id=course,
            focus_point_id=str(k1),
            created_at=1_000.0,
            updated_at=1_000.0 + 25 * 60,
        ),
    )
    return plan, progress, (first, second), sessions


def show_journey() -> None:
    """**学习效果指标** ✓✓--**口径的演示** ✓✓，**不是效果证据** ✗✗ ✓✓。

    **这里的数全是合成数据算出来的** ✗✗--**真实学习者来了才有意义** ✗✗ ✓✓。
    """
    plan, progress, versions, sessions = _journey()
    completion = plan_completion(plan, progress)
    revision = revision_outcome(versions, progress)
    estimation = estimation_error(plan, sessions)
    print("== 学习效果指标（合成数据上的口径演示，不是效果证据）==")
    print(f"  计划完成：{completion.render()}")
    print(f"  重规划：  {revision.render()}")
    print(f"  估时：    {estimation.render()}")
    print()


def main() -> int:
    """跑完学习侧评估 ✓✓。

    Returns:
        退出码 ✓✓--**恒为 0** ✓✓（**这些评估是报告，不是门禁** ✗✗）✓✓。
    """
    print(f"学习侧评估，数据集在 {EVALS}\n")
    show_assessment()
    show_mastery()
    show_citations()
    show_teaching()
    show_socratic()
    show_journey()
    print("说明：上面的数全是**合成数据**上的——量的是管道与规则，")
    print("      不是「学得好不好」。后者要真实学习者（Day 63 报告 §5）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
