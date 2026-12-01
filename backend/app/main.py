import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, logger
from fastapi.staticfiles import StaticFiles
from app.models.user import User
from app.models.equipment import Equipment
from app.models.lab import Lab
from app.models.reservation import Reservation
from app.database import engine, Base
from app.api import api
from app.services.reservation_service import expire_pengding_reservations_task
from app.common.exceptions import (
    BusinessException,
    business_exception_handler,
    http_exception_handler,
    validation_exception_handler,
    global_exception_handler,
)

from fastapi.exceptions import RequestValidationError
from fastapi import HTTPException
from app.common.exceptions import BusinessException
from starlette.middleware.cors import CORSMiddleware

from app.config import UPLOAD_DIR
from app.services import kb_service

Base.metadata.create_all(bind=engine)  # 自动创建数据库表

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await asyncio.to_thread(kb_service.warmup)
    except Exception:
        logger.exceptioin("向量库预热失败，服务器继续启动")

    task = asyncio.create_task(expire_pengding_reservations_task())
    yield
    task.cancel()  # 取消任务


app = FastAPI(lifespan=lifespan)

# 中间件配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,  # 允许的前端源，不要直接写 ["*"]
    allow_credentials=True,  # ✅ 关键：允许前端携带 Authorization token
    allow_methods=["*"],  # 允许所有请求方法 GET POST PUT DELETE OPTIONS
    allow_headers=["*"],  # 允许所有请求头（包含Authorization）
)

app.include_router(api)

# 注册异常处理器
app.add_exception_handler(BusinessException, business_exception_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
# 注册全局异常处理器，必须放在最后
app.add_exception_handler(Exception, global_exception_handler)

# 挂载静态的文件目录 http://127.0.0.1:8000/uploads/xxxx.jpg
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")


@app.get("/")
def root():
    return {"message": "Hello World"}
