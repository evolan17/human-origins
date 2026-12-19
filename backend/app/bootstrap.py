import os
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import select

from .auth import Credentials, hasher
from .db import Session, User


def create(email, password):
    try:
        c = Credentials(email=email, password=password)
    except ValidationError:
        raise SystemExit("邮箱或密码格式无效，密码需 10–128 位")
    with Session.begin() as db:
        if db.scalar(select(User).where(User.email == c.email.lower())):
            raise SystemExit("邮箱已存在，请用新邮箱创建管理员")
        db.add(User(email=c.email.lower(), password_hash=hasher.hash(c.password), role="admin"))


if __name__ == "__main__":
    create(
        os.getenv("ADMIN_EMAIL") or input("管理员邮箱 > "),
        os.getenv("ADMIN_PASSWORD") or getpass("管理员密码 > "),
    )
    print("管理员已创建")
