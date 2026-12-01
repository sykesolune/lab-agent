from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.database import get_db
from app.utils.jwt import decode_access_token
from fastapi import HTTPException, status
from app.models.user import User
from app.common.exceptions import BusinessException

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme),db:Session = Depends(get_db)) -> User:
    """JWT token鉴权验证合法性"""
    try:
        payload = decode_access_token(token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
             detail="登录已失效,请重新登录")

    #获取用户ID
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
             detail="无效的登录凭证")
    #从数据库根据用户ID获取用户信息
    user =db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
             detail="用户不存在")
    return user

def get_current_admin(current_user:User=Depends(get_current_user)):
    """"只有管理员才能访问"""
    if current_user.role != "admin":
        raise BusinessException(message="无权限访问",code=403)
    return current_user