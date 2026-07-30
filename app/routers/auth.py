from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.auth import create_user, get_user_by_email, verify_password

router = APIRouter()


def redirect(path: str) -> RedirectResponse:
    return RedirectResponse(path, status_code=status.HTTP_303_SEE_OTHER)


@router.post("/signup")
def signup(request: Request, name: str = Form(), email: str = Form(), password: str = Form(), db: Session = Depends(get_db)):
    if len(name.strip()) < 2 or "@" not in email or len(password) < 8:
        return redirect("/?auth_error=Use a valid name, email, and an 8-character password.")
    if get_user_by_email(db, email):
        return redirect("/?auth_error=An account already exists for that email.")
    user = create_user(db, name, email, password)
    request.session["user_id"] = user.id
    return redirect("/dashboard")


@router.post("/login")
def login(request: Request, email: str = Form(), password: str = Form(), db: Session = Depends(get_db)):
    user = get_user_by_email(db, email)
    if not user or not verify_password(password, user.password_hash):
        return redirect("/?auth_error=Email or password is incorrect.")
    request.session["user_id"] = user.id
    return redirect("/dashboard")


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return redirect("/")
