import os
from datetime import datetime
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..database import get_db
from ..models import LoanOfficer, Branch

router = APIRouter()
TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "..", "templates")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


@router.get("/officers", response_class=HTMLResponse)
async def get_officers(request: Request, db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(LoanOfficer).order_by(LoanOfficer.created_at.desc()))
        officers = result.scalars().all()
        br = await db.execute(select(Branch).order_by(Branch.branch_name))
        branches = br.scalars().all()
    except Exception:
        officers, branches = [], []
    return templates.TemplateResponse("officers.html", {
        "request": request, "officers": officers, "branches": branches
    })


@router.post("/officers")
async def create_officer(
    request: Request,
    employee_id: str = Form(...),
    full_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(""),
    designation: str = Form(...),
    branch_id: str = Form(""),
    joined_at: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    officer = LoanOfficer(
        employee_id=employee_id,
        full_name=full_name,
        email=email,
        phone=phone or None,
        designation=designation,
        branch_id=branch_id if branch_id else None,
        joined_at=datetime.strptime(joined_at, "%Y-%m-%d").date(),
    )
    db.add(officer)
    await db.commit()
    return RedirectResponse(url="/officers", status_code=303)


@router.get("/api/officers")
async def api_officers(db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(LoanOfficer).order_by(LoanOfficer.full_name))
        officers = result.scalars().all()
        return [
            {"officer_id": str(o.officer_id), "employee_id": o.employee_id,
             "full_name": o.full_name, "designation": o.designation,
             "branch_id": str(o.branch_id) if o.branch_id else None}
            for o in officers
        ]
    except Exception:
        return []
