"""任务报表导出：把任务统计与练习记录写成 Excel（openpyxl）。"""
from __future__ import annotations

import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from . import dashboard_service

HEADER_FILL = PatternFill("solid", fgColor="2F6BFF")
HEADER_FONT = Font(bold=True, color="FFFFFF")


def _style_header(ws, row_idx: int = 1) -> None:
    for cell in ws[row_idx]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")


def _autofit(ws, widths: list[int]) -> None:
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def export_task_report(db: Session, task_id: int) -> tuple[bytes, str]:
    report: dict[str, Any] = dashboard_service.task_report(db, task_id)
    wb = Workbook()

    # Sheet 1：任务概览
    ws = wb.active
    ws.title = "任务概览"
    ws.append(["指标", "数值"])
    _style_header(ws)
    overview_rows = [
        ("任务名称", report["taskName"]),
        ("任务状态", report["status"]),
        ("练习模式", report["mode"]),
        ("要求次数", report["requiredTimes"]),
        ("通关分", report["passScore"]),
        ("练过人数", report["practicedCount"]),
        ("已完成次数", report["completedTimes"]),
        ("要求达成状态", report["requirementStatus"]),
        ("已生成报告数", report["evaluationCount"]),
        ("平均得分", report["avgScore"]),
        ("最高得分", report["maxScore"]),
        ("最低得分", report["minScore"]),
        ("通关率(%)", report["passRate"]),
    ]
    for row in overview_rows:
        ws.append(list(row))
    ws.append([])
    ws.append(["得分分布", "人数"])
    header_row = ws.max_row
    _style_header(ws, header_row)
    for item in report["distribution"]:
        ws.append([item["label"], item["value"]])
    _autofit(ws, [18, 28])

    # Sheet 2：练习记录
    ws2 = wb.create_sheet("练习记录")
    headers = ["序号", "会话ID", "客户角色", "总分", "是否通过", "完成次数", "要求次数", "要求状态", "用时(秒)", "练习时间"]
    ws2.append(headers)
    _style_header(ws2)
    for idx, r in enumerate(report["recent"], start=1):
        ws2.append(
            [
                idx,
                r["sessionId"],
                r["roleName"],
                r["totalScore"],
                "通过" if r["passResult"] == "passed" else "未通过",
                r["completedTimes"],
                r["requiredTimes"],
                r["requirementStatus"],
                round((r.get("durationMs") or 0) / 1000, 1),
                r["createdAt"],
            ]
        )
    _autofit(ws2, [6, 26, 12, 8, 10, 10, 10, 10, 10, 26])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), f"任务报表_{report['taskName']}_{task_id}.xlsx"
