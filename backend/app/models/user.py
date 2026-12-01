from app.database import Base
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String
class User(Base):
    __tablename__ = "users"
    __table_args__ = {"comment": "用户表"}

    username: Mapped[str] = mapped_column(String(50),nullable=False, comment="账号")
    password: Mapped[str] = mapped_column(String(50),nullable=False, comment="密码")
    name: Mapped[str] = mapped_column(String(50),nullable=False, comment="名称")
    role: Mapped[str] = mapped_column(String(50),nullable=False,comment="角色:student-学生 admin-管理员")
    email: Mapped[str] = mapped_column(String(50),nullable=False, comment="邮箱")
    phone: Mapped[str] = mapped_column(String(50),nullable=False, comment="手机号")
    avatar: Mapped[str] = mapped_column(String(50),nullable=True, comment="头像")
    status: Mapped[str] = mapped_column(String(50),nullable=False, comment="状态:1-正常 0-禁用")
