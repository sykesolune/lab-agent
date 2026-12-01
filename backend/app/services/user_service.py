import email
from operator import or_
from os import name

from sqlalchemy import RollbackToSavepointClause

from app.models.user import User
from app.schemas.user import PasswordUpdateRequest, UserCreateRequest, UserResponse, UserUpdateRequest
from sqlalchemy.orm import Session

from app.common.exceptions import BusinessException
from app.utils.password import hash_password, verify_password
from app.common.response import PageResponse
from app.utils import password


def get_user_info(user:User)->UserResponse:
    return UserResponse.model_validate(user)


def update_user_info(db:Session,user:User,user_dict:dict):
    for field,value in user_dict.items():
        setattr(user,field,value)
    db.commit()
    db.refresh(user)
    return UserResponse.model_validate(user)


def update_password(db: Session, user: User, data: PasswordUpdateRequest):
    """"修改密码"""
    if not verify_password(data.old_password,user.password):
        raise BusinessException(message='原密码错误')
    if data.old_password == data.new_password:
        raise BusinessException(message='新密码不能跟原密码相同')
    user.password = hash_password(data.new_password)
    db.commit()

def get_user_page_list(
        db:Session,page:int,page_size:int,keywords:str|None
):
    query = db.query(User)
    if keywords:
        query = query.filter(
            or_(
                User.username.ilike(f"%{keywords}"), 
                User.name.ilike(f"%{keywords}")
            )
        )

    total = query.count()
    items = (
        query.order_by(User.id.desc())
        .offset((page-1)*page_size)
        .limit(page_size)
        .all()
    )
    return PageResponse(
        list=[UserResponse.model_validate(item) for item in items],
        total=total
    )

def create_user(db:Session,data:UserCreateRequest):
    """"新增用户"""
    exit = db.query(User).filter(User.username==data.username).first()
    if exit:
        raise BusinessException(message="账号已存在")

    user = User(
        username=data.username,
        name=data.name,
        password=hash_password(data.password),
        role=data.role,
        email=data.email,
        phone=data.phone,
        avatar=data.avatar,
        status=data.status
    )

    db.add(user)
    db.commit()
    db.refresh(user)
    return UserResponse.model_validate(user)

def update_user(db:Session,user_id: int,data:UserUpdateRequest):
    """"更新用户"""
    user = db.query(User).filter(User.id==user_id).first()
    if not user:
        raise BusinessException(message="用户不存在")

    payload = data.model_dump(exclude_none=True)

    for filed,value in payload.items():
        setattr(user,filed,value)

    db.commit()
    db.refresh(user)
    return UserUpdateRequest.model_validate(user)

def delete_user(db:Session,user_id:int,current_user:User):
    """"删除用户"""
    if user_id==current_user.id:
        raise BusinessException(message="不能删除当前登录的账号")

    user = db.query(User).filter(User.id==user_id).first()
    if not user:
        raise BusinessException(message="用户不存在")
    db.delete(user)
    db.commit()
