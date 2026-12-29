"""The website's start-up data: decides which courses and whose work a user may see."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUser
from app.models.quizzes import Quiz
from app.repositories import workspace as repo
from app.schemas.workspace import WorkspaceOut
from app.services.attempts import close_expired


async def load(session: AsyncSession, user: CurrentUser) -> WorkspaceOut:
    """Learners: enrolled courses, published work, their own results. Trainers: own courses. Admins: all."""
    learner = None if user.is_staff else user.user_id
    owner = user.user_id if user.role == "trainer" else None
    courses = await repo.courses(session, learner, owner)
    ids = [c["id"] for c in courses]
    await close_expired(session, Quiz.course_id.in_(ids))
    if user.is_staff:
        enrolled = await repo.enrolled_users(session, ids)
        for course in courses:
            course["enrolled_user_ids"] = enrolled.get(course["id"], [])
    assignments = await repo.assignments(session, ids, published_only=not user.is_staff)
    data = {
        "courses": courses,
        "topics": await repo.topics(session, ids),
        "documents": await repo.documents(session, ids) if user.is_staff else [],
        "quizzes": await repo.quizzes(session, ids, published_only=not user.is_staff),
        "attempts": await repo.attempts(session, ids, learner),
        "assignments": assignments,
        "submissions": await repo.submissions(session, [a["id"] for a in assignments], learner),
        "topic_accuracy": await repo.topic_accuracy(session, ids, learner),
    }
    # An attempt still in progress must not reveal how many answers are right.
    for attempt in data["attempts"]:
        if attempt["status"] != "submitted":
            attempt["correct_count"] = 0
    return WorkspaceOut.model_validate(data)
