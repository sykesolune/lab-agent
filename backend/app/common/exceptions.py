from fastapi.responses import JSONResponse
from fastapi import Request
from app.common.response import Response
from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError

class BusinessException(Exception):
    """自定义的业务异常"""

    def __init__(self, message: str, code: int = 500):
        self.message = message
        self.code = code
        super().__init__(message)

async def business_exception_handler(request: Request, exc: BusinessException):
    """自定义业务异常处理器"""
    return JSONResponse(
        status_code=200,
        content=Response.error(message=exc.message, code=exc.code).model_dump()
    )

async def http_exception_handler(request: Request, exc: HTTPException):
    """http异常处理器"""
    return JSONResponse(
        status_code=exc.status_code,
        content=Response.error(message=exc.detail, code=exc.status_code).model_dump()
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """参数异常处理器"""

    errors = [
        {
            "field": ".".join(str(x) for x in e.get("loc", [])),
            "msg": e.get("msg"),
            "type": e.get("type"),
        }
        for e in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content=Response.error(message="请求参数校验错误", code=422).model_dump()| {"data": errors},
    )


async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理器"""
    return JSONResponse(
        status_code=500,
        content=Response.error(message="服务器内部错误", code=500).model_dump(),
    )
