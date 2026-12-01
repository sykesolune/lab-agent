import email
from xml.dom.pulldom import START_DOCUMENT

from sqlalchemy.orm import Session
from app.schemas.auth import LoginRequest, RegisterRequest
from app.models.user import User
from app.schemas.user import UserResponse
from app.utils.password import hash_password, verify_password
from app.utils.jwt import create_access_token
from app.common.response import Response
from app.common.exceptions import BusinessException
from app.schemas.auth import LoginResponse

from app.schemas.auth import LoginRequest
from app.utils import password

def login(db:Session,data:LoginRequest):
    user = db.query(User).filter(User.username == data.username).first()

    # 判断账号和密码是否正确
    if not user or not verify_password(data.password, user.password):
        raise BusinessException(message="账号或密码错误")

    # 验证用户状态
    if user.status != "1":
        raise BusinessException(message="账号已被禁用")

    # 创建JWT token
    token = create_access_token(user.id)

    # 返回信息
    return LoginResponse(token=token, user=UserResponse.model_validate(user))

def register(db:Session,data:RegisterRequest):
    user = db.query(User).filter(User.username==data.username).first()
    if user:
        raise BusinessException(message='已存在账号')
    user_model =User(
        username=data.username,
        password=hash_password(data.password),
        name = data.name or data.username,
        email = "123@qq.com",
        phone = "123",
        role="student",
        avatar=data.avatar,
        status = 1
    )

    db.add(user_model)
    db.commit()
    db.reflush()
