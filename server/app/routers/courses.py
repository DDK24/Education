"""公开课（课程管理）接口：教学端 CRUD/发布，学员端已发布课程与学习统计。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_teacher
from ..models import User
from ..schemas import CourseCategoryPayload, CoursePayload, CoursePublish
from ..services import audit_service, course_service

router = APIRouter(prefix="/api", tags=["公开课"])


@router.get("/courses")
def list_courses(
    keyword: str = Query(""),
    category: str = Query(""),
    courseType: str = Query(""),
    status: str = Query(""),
    db: Session = Depends(get_db),
    _: User = Depends(require_teacher),
) -> list[dict]:
    return course_service.list_courses(db, keyword, category, courseType, status)


@router.post("/courses")
def create_course(payload: CoursePayload, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    created = course_service.create_course(db, payload.model_dump(exclude_unset=True), creator=user.username or "admin")
    audit_service.log(db, user, "创建公开课", created["title"], f"id={created['id']} 状态={created['status']}")
    return created


@router.get("/courses/{course_id}")
def get_course(course_id: int, db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    return course_service.get_course(db, course_id)


@router.put("/courses/{course_id}")
def update_course(course_id: int, payload: CoursePayload, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    updated = course_service.update_course(db, course_id, payload.model_dump(exclude_unset=True))
    audit_service.log(db, user, "更新公开课", updated["title"], f"id={course_id}")
    return updated


@router.delete("/courses/{course_id}")
def delete_course(course_id: int, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    row = course_service.get_course(db, course_id)
    result = course_service.delete_course(db, course_id)
    audit_service.log(db, user, "删除公开课", row["title"], f"id={course_id}")
    return result


@router.post("/courses/{course_id}/publish")
def publish_course(course_id: int, payload: CoursePublish, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    updated = course_service.set_publish(db, course_id, payload.publish)
    audit_service.log(db, user, "发布公开课" if payload.publish else "下架公开课", updated["title"], f"id={course_id}")
    return updated


@router.get("/course-categories")
def list_course_categories(db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> list[dict]:
    return course_service.list_categories(db)


@router.post("/course-categories")
def create_course_category(
    payload: CourseCategoryPayload, db: Session = Depends(get_db), user: User = Depends(require_teacher)
) -> dict:
    created = course_service.create_category(db, payload.model_dump(exclude_unset=True))
    audit_service.log(db, user, "新增课程分类", created["name"], f"id={created['id']}")
    return created


@router.put("/course-categories/{category_id}")
def update_course_category(
    category_id: int, payload: CourseCategoryPayload, db: Session = Depends(get_db), user: User = Depends(require_teacher)
) -> dict:
    updated = course_service.update_category(db, category_id, payload.model_dump(exclude_unset=True))
    audit_service.log(db, user, "更新课程分类", updated["name"], f"id={category_id}")
    return updated


@router.delete("/course-categories/{category_id}")
def delete_course_category(
    category_id: int, db: Session = Depends(get_db), user: User = Depends(require_teacher)
) -> dict:
    result = course_service.delete_category(db, category_id)
    audit_service.log(db, user, "删除课程分类", f"id={category_id}", "")
    return result


@router.get("/student/courses")
def student_courses(keyword: str = Query(""), db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> list[dict]:
    return course_service.list_published(db, keyword)


@router.post("/student/courses/{course_id}/study")
def study_course(course_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    return course_service.learn_course(db, course_id, user)
