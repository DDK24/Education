"""公开课（课程管理）服务：课程 CRUD、发布/下架、学员学习统计。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import Course, CourseCategory, CourseLearner, now_str

COURSE_TYPES = ("视频", "文档", "图文", "音频")
FILE_FORMATS = ("视频", "文档", "图文", "音频")
STATUSES = ("草稿", "已发布", "已下架")
DEFAULT_CATEGORIES = ("汽车行情", "金融", "保险", "政务反诈", "通用")


def course_to_dict(c: Course, learned: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": c.id,
        "title": c.title,
        "category": c.category,
        "courseType": c.course_type,
        "chapterCount": c.chapter_count,
        "fileFormat": c.file_format,
        "audience": c.audience,
        "status": c.status,
        "description": c.description,
        "content": c.content,
        "learners": c.learners,
        "creator": c.creator,
        "createdAt": c.created_at,
        "updatedAt": c.updated_at,
    }
    if learned:
        data["learned"] = True
    return data


def _as_int(value: Any, default: int) -> int:
    try:
        n = int(value)
        return n if n > 0 else default
    except (TypeError, ValueError):
        return default


def _clean_options(data: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if data.get("title") is not None:
        title = str(data["title"]).strip()
        if not title:
            raise ApiError("请输入课程名称")
        out["title"] = title[:100]
    if data.get("category") is not None:
        out["category"] = (str(data["category"]).strip() or "通用")[:40]
    if data.get("courseType") is not None:
        ct = str(data["courseType"]).strip() or "视频"
        out["course_type"] = ct if ct in COURSE_TYPES else "视频"
    if data.get("fileFormat") is not None:
        ff = str(data["fileFormat"]).strip() or "视频"
        out["file_format"] = ff if ff in FILE_FORMATS else "视频"
    if data.get("chapterCount") is not None:
        out["chapter_count"] = min(999, _as_int(data["chapterCount"], 1))
    if data.get("audience") is not None:
        out["audience"] = (str(data["audience"]).strip() or "所有人")[:40]
    if data.get("status") is not None:
        st = str(data["status"]).strip()
        if st not in STATUSES:
            raise ApiError("课程状态仅支持：草稿 / 已发布 / 已下架")
        out["status"] = st
    if data.get("description") is not None:
        out["description"] = str(data["description"]).strip()[:2000]
    if data.get("content") is not None:
        out["content"] = str(data["content"]).strip()[:20000]
    return out


def get_course_row(db: Session, course_id: int) -> Course:
    row = db.get(Course, course_id)
    if not row:
        raise ApiError("公开课不存在或已被删除", 404)
    return row


def list_courses(
    db: Session,
    keyword: str = "",
    category: str = "",
    course_type: str = "",
    status: str = "",
) -> list[dict[str, Any]]:
    kw = (keyword or "").strip()
    rows = db.scalars(select(Course).order_by(Course.updated_at.desc(), Course.id.desc())).all()
    result: list[dict[str, Any]] = []
    for c in rows:
        if kw and kw not in c.title and kw not in (c.description or ""):
            continue
        if category and c.category != category:
            continue
        if course_type and c.course_type != course_type:
            continue
        if status and c.status != status:
            continue
        result.append(course_to_dict(c))
    return result


def get_course(db: Session, course_id: int) -> dict[str, Any]:
    return course_to_dict(get_course_row(db, course_id))


def create_course(db: Session, data: dict[str, Any], creator: str = "admin") -> dict[str, Any]:
    if not str(data.get("title") or "").strip():
        raise ApiError("请输入课程名称")
    cleaned = _clean_options(data)
    now = now_str()
    row = Course(
        title=cleaned.get("title") or "未命名课程",
        category=cleaned.get("category", "通用"),
        course_type=cleaned.get("course_type", "视频"),
        chapter_count=cleaned.get("chapter_count", 1),
        file_format=cleaned.get("file_format", "视频"),
        audience=cleaned.get("audience", "所有人"),
        status=cleaned.get("status", "草稿"),
        description=cleaned.get("description", ""),
        content=cleaned.get("content", ""),
        learners=0,
        creator=creator[:60],
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return course_to_dict(row)


def update_course(db: Session, course_id: int, data: dict[str, Any]) -> dict[str, Any]:
    row = get_course_row(db, course_id)
    cleaned = _clean_options(data)
    for field, value in cleaned.items():
        setattr(row, field, value)
    row.updated_at = now_str()
    db.commit()
    db.refresh(row)
    return course_to_dict(row)


def delete_course(db: Session, course_id: int) -> dict[str, bool]:
    row = get_course_row(db, course_id)
    for link in db.scalars(select(CourseLearner).where(CourseLearner.course_id == course_id)).all():
        db.delete(link)
    db.delete(row)
    db.commit()
    return {"ok": True}


def set_publish(db: Session, course_id: int, publish: bool) -> dict[str, Any]:
    row = get_course_row(db, course_id)
    row.status = "已发布" if publish else "已下架"
    row.updated_at = now_str()
    db.commit()
    db.refresh(row)
    return course_to_dict(row)


def list_published(db: Session, keyword: str = "") -> list[dict[str, Any]]:
    kw = (keyword or "").strip()
    rows = db.scalars(
        select(Course).where(Course.status == "已发布").order_by(Course.updated_at.desc(), Course.id.desc())
    ).all()
    return [course_to_dict(c) for c in rows if not kw or kw in c.title or kw in c.category]


def _ensure_categories(db: Session) -> None:
    """首次访问时初始化分类字典：默认分类 + 现有课程里出现过的分类。"""
    existing = {c.name for c in db.scalars(select(CourseCategory)).all()}
    names = list(DEFAULT_CATEGORIES)
    for row in db.scalars(select(Course)).all():
        if row.category and row.category not in names:
            names.append(row.category)
    changed = False
    for idx, name in enumerate(names):
        if name not in existing:
            db.add(CourseCategory(name=name[:60], sort=idx + 1, created_at=now_str()))
            changed = True
    if changed:
        db.commit()


def list_categories(db: Session) -> list[dict[str, Any]]:
    _ensure_categories(db)
    rows = db.scalars(select(CourseCategory).order_by(CourseCategory.sort.asc(), CourseCategory.id.asc())).all()
    counts: dict[str, int] = {}
    for c in db.scalars(select(Course)).all():
        counts[c.category] = counts.get(c.category, 0) + 1
    return [
        {"id": r.id, "name": r.name, "sort": r.sort, "courseCount": counts.get(r.name, 0), "createdAt": r.created_at}
        for r in rows
    ]


def create_category(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    _ensure_categories(db)
    name = str(data.get("name") or "").strip()
    if not name:
        raise ApiError("请输入分类名称")
    if db.scalar(select(CourseCategory).where(CourseCategory.name == name)):
        raise ApiError("分类名称已存在")
    sort = int(data.get("sort") or 0)
    if sort <= 0:
        max_sort = max([c.sort for c in db.scalars(select(CourseCategory)).all()] or [0])
        sort = max_sort + 1
    row = CourseCategory(name=name[:60], sort=sort, created_at=now_str())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "name": row.name, "sort": row.sort, "courseCount": 0, "createdAt": row.created_at}


def update_category(db: Session, category_id: int, data: dict[str, Any]) -> dict[str, Any]:
    row = db.get(CourseCategory, category_id)
    if not row:
        raise ApiError("分类不存在或已被删除", 404)
    old_name = row.name
    if data.get("name") is not None:
        name = str(data["name"]).strip()
        if not name:
            raise ApiError("请输入分类名称")
        dup = db.scalar(select(CourseCategory).where(CourseCategory.name == name, CourseCategory.id != category_id))
        if dup:
            raise ApiError("分类名称已存在")
        row.name = name[:60]
        if name != old_name:
            # 分类改名时同步更新引用该分类的课程
            for c in db.scalars(select(Course).where(Course.category == old_name)).all():
                c.category = row.name
    if data.get("sort") is not None:
        row.sort = int(data["sort"])
    db.commit()
    db.refresh(row)
    count = len([c for c in db.scalars(select(Course)).all() if c.category == row.name])
    return {"id": row.id, "name": row.name, "sort": row.sort, "courseCount": count, "createdAt": row.created_at}


def delete_category(db: Session, category_id: int) -> dict[str, bool]:
    row = db.get(CourseCategory, category_id)
    if not row:
        raise ApiError("分类不存在或已被删除", 404)
    used = [c for c in db.scalars(select(Course)).all() if c.category == row.name]
    if used:
        raise ApiError(f"该分类下仍有 {len(used)} 门课程，请先调整课程分类后再删除")
    db.delete(row)
    db.commit()
    return {"ok": True}


def learn_course(db: Session, course_id: int, user: Any) -> dict[str, Any]:
    """学员学习公开课：按「课程 + 学员」去重累计学习人数。"""
    row = get_course_row(db, course_id)
    is_teacher = getattr(user, "role", "student") in ("teacher", "admin")
    if row.status != "已发布" and not is_teacher:
        raise ApiError("该公开课尚未发布，暂不可学习", 400)
    existing = db.scalar(
        select(CourseLearner).where(CourseLearner.course_id == row.id, CourseLearner.user_id == int(user.id))
    )
    if existing is None:
        db.add(CourseLearner(course_id=row.id, user_id=int(user.id), created_at=now_str()))
        row.learners = (row.learners or 0) + 1
        db.commit()
        db.refresh(row)
    return course_to_dict(row, learned=True)
