import os
from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..database import get_db
from ..models import Branch

router = APIRouter()
TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "..", "templates")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


@router.get("/branches", response_class=HTMLResponse)
async def get_branches(request: Request, db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(Branch).order_by(Branch.created_at.desc()))
        branches = result.scalars().all()
    except Exception:
        branches = []
    return templates.TemplateResponse("branches.html", {"request": request, "branches": branches})


@router.post("/branches")
async def create_branch(
    request: Request,
    branch_name: str = Form(...),
    city: str = Form(...),
    region: str = Form(...),
    ifsc_code: str = Form(...),
    address: str = Form(""),
    phone: str = Form(""),
    db: AsyncSession = Depends(get_db),
):
    branch = Branch(
        branch_name=branch_name, city=city, region=region,
        ifsc_code=ifsc_code, address=address, phone=phone,
    )
    db.add(branch)
    await db.commit()
    return RedirectResponse(url="/branches", status_code=303)


@router.get("/api/branches")
async def api_branches(db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(Branch).order_by(Branch.branch_name))
        branches = result.scalars().all()
        return [
            {"branch_id": str(b.branch_id), "branch_name": b.branch_name,
             "city": b.city, "region": b.region, "ifsc_code": b.ifsc_code}
            for b in branches
        ]
    except Exception as e:
        return []
