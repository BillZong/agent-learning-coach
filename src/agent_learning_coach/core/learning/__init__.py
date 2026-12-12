"""学习领域（Learning Domain）。

Phase 1 的业务核心：学习者、课程与知识点、学习目标。

- **实体**（身份来自 id）：``Learner``、``Course``、``KnowledgePoint``、
  ``LearningGoal``。
- **值对象**（按值相等）：四类 id、``KnowledgeStructure``、
  ``KnowledgeRelation``、``TimeWindow``、``DailyEffort``、
  ``CapabilityRequirement``、``GoalTransition``。
- **聚合边界**：``Course`` 拥有知识结构（知识点 + 关系）；``LearningGoal`` 用
  id 引用学习者与课程，是三者之间的关联，而不是任何一方的子对象。
- **知识表示**：``KnowledgeStructure`` 提供派生查询——学习顺序 ``order()``、
  前置闭包 ``prerequisite_closure()``、影响范围 ``dependent_closure()``、
  主题层级 ``parent_of()`` / ``children_of()``。
- **目标状态机**：``LearningGoal`` 的状态由迁移历史派生；合法迁移表在
  ``goal.py``，每次迁移都留理由与时间。
- **跨聚合一致**：``consistency.check_goal_against_course`` 检查目标引用的
  知识点是否真实存在。
- **不变量**：知识点 id 唯一、关系端点存在且不重复、``requires`` 无环、
  ``part_of`` 是树、目标至少一条学习结果、能力要求与前置条件不重复、迁移历史
  不断链。违反时抛 ``DomainError``。

它与 Agent 运行时的关系是单向的：``to_goal_spec`` 把 ``LearningGoal`` 映射成
``GoalSpec``，运行时因此不需要认识学习领域（ADR-0013 §10、ADR-0015）。

导入约定：调用方统一从 ``agent_learning_coach.core.learning`` 导入公开符号。
"""

from agent_learning_coach.core.learning.assessment import (
    AssessmentResult,
    DegradationReport,
    ExactMatchGrader,
    Grader,
    Grading,
    assess_diagnosis,
)
from agent_learning_coach.core.learning.assessment_record import (
    AssessmentRecord,
    derive_assessment_id,
)
from agent_learning_coach.core.learning.bridge import to_goal_spec, to_unit_goal_spec
from agent_learning_coach.core.learning.consistency import (
    GoalIssue,
    GoalIssueCode,
    ProgressIssue,
    ProgressIssueCode,
    check_goal_against_course,
    check_progress_against_course,
)
from agent_learning_coach.core.learning.diagnosis import (
    Diagnosis,
    DiagnosisPlan,
    DiagnosticEvidence,
    DiagnosticExercise,
    DiagnosticSubmission,
    DiagnosticVerdict,
    EvidenceKind,
    Verdict,
    diagnosis_plan,
)
from agent_learning_coach.core.learning.documents import (
    CourseDocument,
    DocumentKind,
    document_id,
    infer_kind,
)
from agent_learning_coach.core.learning.domain import (
    Course,
    CourseId,
    DiagnosisId,
    DomainError,
    GoalId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    Learner,
    LearnerId,
    PlanId,
    PlanVersionId,
    RelationKind,
)
from agent_learning_coach.core.learning.evaluation import (
    CriterionDivergence,
    CriterionEvaluation,
    CriterionVerdict,
    ErrorFinding,
    ErrorKind,
    EvaluationDivergence,
    Judgement,
    RubricEvaluation,
    compare_evaluations,
    evaluate_rubric,
    judge_answer,
)
from agent_learning_coach.core.learning.evidence import (
    AssessmentEvidence,
    EvidenceSource,
    derive_evidence_id,
    evidence_from_evaluation,
    evidence_from_judgement,
)
from agent_learning_coach.core.learning.exercise import (
    Difficulty,
    Exercise,
    ExerciseChoice,
    ExerciseType,
    KnowledgeMapping,
    derive_exercise_id,
)
from agent_learning_coach.core.learning.exercise_generation import (
    ExercisePointBrief,
    GeneratedChoice,
    PracticeExerciseGenerationError,
    PracticeExerciseGenerator,
    PracticeExerciseRequest,
    PracticeExerciseSchema,
)
from agent_learning_coach.core.learning.explanation import (
    Explanation,
    ExplanationClaim,
    check_adaptation_explanation,
    check_plan_change_explanation,
    check_weakness_explanation,
    explain_adaptation,
    explain_plan_change,
    explain_weakness,
)
from agent_learning_coach.core.learning.generation import (
    ExerciseGenerationError,
    ExerciseGenerator,
    ExerciseRequest,
    ExerciseSchema,
)
from agent_learning_coach.core.learning.goal import (
    CapabilityRequirement,
    DailyEffort,
    GoalStatus,
    GoalTransition,
    LearningGoal,
    TimeWindow,
)
from agent_learning_coach.core.learning.judge import (
    JudgeCriterionOutput,
    JudgeError,
    JudgeSchema,
    LLMRubricJudge,
)
from agent_learning_coach.core.learning.mastery import (
    EstimatedMastery,
    difficulty_reliability,
    estimate_mastery,
)
from agent_learning_coach.core.learning.planning import (
    DEFAULT_UNIT_MINUTES,
    DailyLoad,
    EffortEstimator,
    LearningPlan,
    LearningUnit,
    PlanOverload,
    UniformEffort,
    generate_plan,
    review_units,
)
from agent_learning_coach.core.learning.progress import (
    GoalCompletion,
    LearningProgress,
    LearningState,
    PointProgress,
    PointSource,
    PointTransition,
    blocked_points,
    goal_completion,
    ready_points,
)
from agent_learning_coach.core.learning.review import (
    DEFAULT_REVIEW_INTERVAL_DAYS,
    DEFAULT_REVIEW_MULTIPLIER,
    ReviewHistory,
    ReviewRecord,
    ReviewTask,
    due_reviews,
    review_interval,
)
from agent_learning_coach.core.learning.rubric import (
    AssessmentLevel,
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    RubricStructure,
    check_rubric_matches_exercise,
    derive_rubric_id,
)
from agent_learning_coach.core.learning.session import (
    LearningMessage,
    LearningSession,
    MessageRole,
    SessionMode,
    session_id,
)
from agent_learning_coach.core.learning.submission import (
    Submission,
    SubmissionStatus,
    SubmittedAnswer,
    advance_status,
    check_answer_matches_exercise,
    derive_submission_id,
)
from agent_learning_coach.core.learning.versions import (
    PlanBasis,
    PlanChange,
    PlanDelta,
    PlanVersion,
    compare_versions,
    current_plan_version,
    fingerprint_structure,
    next_version_id,
    plan_change_history,
    plan_versions,
    revise_plan,
    start_plan,
)
from agent_learning_coach.core.learning.weakness import (
    Weakness,
    detect_weaknesses,
)

__all__ = [
    "DEFAULT_REVIEW_INTERVAL_DAYS",
    "DEFAULT_REVIEW_MULTIPLIER",
    "DEFAULT_UNIT_MINUTES",
    "AssessmentEvidence",
    "AssessmentLevel",
    "AssessmentRecord",
    "AssessmentResult",
    "CapabilityRequirement",
    "Course",
    "CourseDocument",
    "CourseId",
    "CriterionDivergence",
    "CriterionEvaluation",
    "CriterionVerdict",
    "DailyEffort",
    "DailyLoad",
    "DegradationReport",
    "Diagnosis",
    "DiagnosisId",
    "DiagnosisPlan",
    "DiagnosticEvidence",
    "DiagnosticExercise",
    "DiagnosticSubmission",
    "DiagnosticVerdict",
    "Difficulty",
    "DocumentKind",
    "DomainError",
    "EffortEstimator",
    "ErrorFinding",
    "ErrorKind",
    "EstimatedMastery",
    "EvaluationDivergence",
    "EvidenceKind",
    "EvidenceSource",
    "ExactMatchGrader",
    "Exercise",
    "ExerciseChoice",
    "ExerciseGenerationError",
    "ExerciseGenerator",
    "ExercisePointBrief",
    "ExerciseRequest",
    "ExerciseSchema",
    "ExerciseType",
    "Explanation",
    "ExplanationClaim",
    "GeneratedChoice",
    "GoalCompletion",
    "GoalId",
    "GoalIssue",
    "GoalIssueCode",
    "GoalStatus",
    "GoalTransition",
    "Grader",
    "Grading",
    "JudgeCriterionOutput",
    "JudgeError",
    "JudgeSchema",
    "Judgement",
    "KnowledgeMapping",
    "KnowledgePoint",
    "KnowledgePointId",
    "KnowledgeRelation",
    "KnowledgeStructure",
    "LLMRubricJudge",
    "Learner",
    "LearnerId",
    "LearningGoal",
    "LearningMessage",
    "LearningPlan",
    "LearningProgress",
    "LearningSession",
    "LearningState",
    "LearningUnit",
    "MessageRole",
    "PerformanceLevel",
    "PlanBasis",
    "PlanChange",
    "PlanDelta",
    "PlanId",
    "PlanOverload",
    "PlanVersion",
    "PlanVersionId",
    "PointProgress",
    "PointSource",
    "PointTransition",
    "PracticeExerciseGenerationError",
    "PracticeExerciseGenerator",
    "PracticeExerciseRequest",
    "PracticeExerciseSchema",
    "ProgressIssue",
    "ProgressIssueCode",
    "RelationKind",
    "ReviewHistory",
    "ReviewRecord",
    "ReviewTask",
    "Rubric",
    "RubricCriterion",
    "RubricEvaluation",
    "RubricStructure",
    "SessionMode",
    "Submission",
    "SubmissionStatus",
    "SubmittedAnswer",
    "TimeWindow",
    "UniformEffort",
    "Verdict",
    "Weakness",
    "advance_status",
    "assess_diagnosis",
    "blocked_points",
    "check_adaptation_explanation",
    "check_answer_matches_exercise",
    "check_goal_against_course",
    "check_plan_change_explanation",
    "check_progress_against_course",
    "check_rubric_matches_exercise",
    "check_weakness_explanation",
    "compare_evaluations",
    "compare_versions",
    "current_plan_version",
    "derive_assessment_id",
    "derive_evidence_id",
    "derive_exercise_id",
    "derive_rubric_id",
    "derive_submission_id",
    "detect_weaknesses",
    "diagnosis_plan",
    "difficulty_reliability",
    "document_id",
    "due_reviews",
    "estimate_mastery",
    "evaluate_rubric",
    "evidence_from_evaluation",
    "evidence_from_judgement",
    "explain_adaptation",
    "explain_plan_change",
    "explain_weakness",
    "fingerprint_structure",
    "generate_plan",
    "goal_completion",
    "infer_kind",
    "judge_answer",
    "next_version_id",
    "plan_change_history",
    "plan_versions",
    "ready_points",
    "review_interval",
    "review_units",
    "revise_plan",
    "session_id",
    "start_plan",
    "to_goal_spec",
    "to_unit_goal_spec",
]
