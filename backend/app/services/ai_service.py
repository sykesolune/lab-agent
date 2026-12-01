from unittest import result
import traceback
from openai import OpenAI
from requests import Session

from app.common.exceptions import BusinessException
from app.config import settings
from app.schemas.ai import ChatMessage, ChatRequest
from app.services import kb_service
import json

from app.services import equipment_service, lab_service

SYSTEM_PROMPT = """你是智能实验室预约系统的助手，回答要简洁。
如果下面提供了实验室资料，请依据资料回答规则、安全、文档里的开放时间说明。
查询当前有哪些开放实验室、某实验室有哪些设备时，必须调用工具，不要编造。
你不能替用户提交预约，也不能直接改数据库。
如果用户要预约，请说明去「实验室列表」选择后提交，等待管理员审核。
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_open_labs",
            "description": "查询当前开放中的实验室列表,可以按名称关键字来筛选",
            "parameters": {
                "type": "object",
                "properties": {
                    "keywords": {
                        "type": "string",
                        "description": "实验室的名称关键字，可以为空",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_lab_equipments",
            "description": "查询某个实验室的设备列表,可以按名称关键字来筛选",
            "parameters": {
                "type": "object",
                "properties": {
                    "lab_id": {"type": "integer", "description": "实验室的ID"},
                    "keywords": {
                        "type": "string",
                        "description": "设备的名称关键字，可以为空",
                    },
                },
            },
        },
    },
]


def run_tool(db: Session, name: str, arguments: str) -> str:
    """运行工具"""
    try:
        args = json.loads(arguments or "{}")
    except Exception as e:
        return json.dumps({"error": "参数不是合法的json"}, ensure_ascii=False)

    try:
        if name == "list_open_labs":
            keywords = (args.get("keywords") or "").strip() or None
            page = lab_service.get_lab_page_list(
                db, page=1, page_size=10, keywords=keywords, status=1
            )

            rows = [
                {
                    "id": item.id,
                    "name": item.name,
                    "location": item.location,
                    "capacity": item.capacity,
                    "open_time": item.open_time,
                    "close_time": item.close_time,
                }
                for item in page.list
            ]
            return json.dumps(
                {
                    "total": page.total,
                    "labs": rows,
                },
                ensure_ascii=False,
            )
        if name == "list_lab_equipments":
            lab_id = args.get("lab_id")
            if not lab_id:
                return json.dumps(
                    {"error": "参数缺少实验室ID lab_id"}, ensure_ascii=False
                )
            keywords = (args.get("keywords") or "").strip() or None
            page = equipment_service.get_equipment_page_list(
                db,
                page=1,
                page_size=10,
                keywords=keywords,
                status=1,
                lab_id=int(lab_id),
            )

            rows = [
                {
                    "id": item.id,
                    "name": item.name,
                    "lab_id": item.lab_id,
                    "lab_name": item.lab_name,
                    "spec": item.spec,
                    "quantity": item.quantity,
                    "status": item.status,
                }
                for item in page.list
            ]
            return json.dumps(
                {
                    "total": page.total,
                    "equipments": rows,
                },
                ensure_ascii=False,
            )
        return json.dumps({"error": f"未找到工具:{name}"}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)


def get_client() -> OpenAI:
    """获取OpenAI客户端"""
    if not settings.LLM_API_KEY:
        raise BusinessException(message="LLM API Key未配置,请在.env文件中配置")
    return OpenAI(api_key=settings.LLM_API_KEY, base_url=settings.LLM_BASE_URL)


def chat(db: Session, data: ChatRequest):
    if not data.messages:
        raise BusinessException(message="对话内容为空")
    history = []
    for msg in data.messages:
        if msg.role in ("user", "assistant") and msg.content.strip():
            history.append(msg.model_dump())
    if not history:
        raise BusinessException(message="请输入你要的对话内容")

    question = next(
        (item["content"] for item in reversed(history) if item["role"] == "user"), ""
    )

    knowledge = (
        kb_service.search(question) if question else ""
    )  # 先搜索知识库，确保知识库已加载
    system_prompt = SYSTEM_PROMPT
    if knowledge:
        system_prompt += f"\n\n以下是检索到的实验室资料:\n{knowledge}"

    client = get_client()

    messages = [
        ChatMessage(role="system", content=system_prompt).model_dump(),
        *history,
    ]

    try:
        for _ in range(3):
            res = client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
            )
            msg = res.choices[0].message
            tool_calls = msg.tool_calls or []

            if not tool_calls:
                content = msg.content
                if not content or not content.strip():
                    raise BusinessException(message="LLM服务没有返回内容")
                return content

            messages.append(
                {
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {
                                "name": call.function.name,
                                "arguments": call.function.arguments,
                            },
                        }
                        for call in tool_calls
                    ],
                }
            )
            for call in tool_calls:
                result = run_tool(db, call.function.name, call.function.arguments)
                messages.append(
                    {"role": "tool", "content": result, "tool_call_id": call.id}
                )
        res = client.chat.completions.create(
            model=settings.LLM_MODEL, messages=messages, tools=TOOLS, tool_choice="none"
        )
        content = res.choices[0].message.content
        # 模型仍可能没有返回正文，此时交给已有异常处理返回错误提示
        if not content or not content.strip():
            raise BusinessException(message="LLM服务异常,请稍后再试")
        return content
    except Exception as e:

        traceback.print_exc()  # 看真实堆栈
        raise BusinessException(message=f"LLM服务异常,请稍后再试: {e}")
