import json
from pprint import pprint

from django.http import StreamingHttpResponse
from langchain_core.messages import HumanMessage, BaseMessage, BaseMessageChunk, AIMessage, SystemMessage
from rest_framework.renderers import BaseRenderer
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from web.models.friend import Friend, Message, SystemPrompt
from web.views.friend.message.chat.graph import ChatGraph
from web.views.friend.message.memory.update import update_memory


# 让他支持这个SSE 流式返回
class SSERenderer(BaseRenderer):
    media_type = 'text/event-stream'
    format = 'txt'
    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data

def add_system_prompt(state, friend):
    msgs = state['messages']
    system_prompts = SystemPrompt.objects.filter(title='回复').order_by('order_number')
    prompt = ''
    for sp in system_prompts:
        prompt += sp.prompt
    prompt += f'\n【角色性格】\n{friend.character.profile}\n'
    prompt += f'\n【历史记忆】\n{friend.memory}\n'
    return {'messages': [SystemMessage(prompt)] + msgs}

# 加上最后的十轮对话
def add_recent_messages(state, friend):
    msgs = state['messages']
    message_raw = list(Message.objects.filter(friend=friend).order_by('-id')[:10])
    message_raw.reverse() # 这里让模型按正常的时间顺序理解对话，从旧到新
    messages = []
    for m in message_raw:
        messages.append(HumanMessage(m.user_message))
        messages.append(AIMessage(m.output))
    return {'messages': msgs[:1] + messages + msgs[-1:]} # 这里是把最后的十轮对话加到消息中间

class MessageChatAPIView(APIView):
    permission_classes = (IsAuthenticated,)
    renderer_classes = (SSERenderer,)
    def post(self, request):
        friend_id = request.data.get('friend_id')
        message = request.data.get('message').strip()
        if not message:
            return Response({'error': 'Message is required'})
        friends = Friend.objects.filter(id=friend_id, me__user=request.user)
        if not friends.exists():
            return Response({'error': 'Friend not found'})

        friend = friends.first()

        app = ChatGraph.create_app()
        inputs = {
            "messages": [HumanMessage(content=message)]
        }
        inputs = add_system_prompt(inputs, friend)
        inputs = add_recent_messages(inputs, friend)
        # 这里实现这里出来就是 [systemMes + 历史对话  + 用户的提问]
        # pprint(inputs)

        # 使用这个stream_model就可以实现这里的流式返回了，但是返回的东西需要使用这个事件来使用
        def event_stream():
            full_output = ""
            full_usage = {}
            for msg, metadata in app.stream(inputs,stream_mode="messages"):
                if isinstance(msg, AIMessage): # 代码这写的是 BaseMessageChunk
                    if msg.content:
                        full_output += msg.content
                        yield f"data: {json.dumps({'content' : msg.content},ensure_ascii=False)}\n\n"
                    if hasattr(msg, "usage_metadata") and msg.usage_metadata:
                        full_usage = msg.usage_metadata

            yield 'data: [DONE]\n\n'
            # print(full_usage)
            #{'input_tokens': 62, 'output_tokens': 82, 'total_tokens': 144, 'input_token_details': {'cache_read': 0}, 'output_token_details': {'reasoning': 34}}
            input_tokens = full_usage.get('input_tokens', 0)
            output_tokens = full_usage.get('output_tokens', 0)
            total_tokens = full_usage.get('total_tokens', 0)
            Message.objects.create(
                friend=friend,
                user_message=message[:500],
                # 这里是把模型的东西都拿出来，不管是用户的输出，可能后面还有上下文的信息
                # HumanMessage 是 Pydantic 模型对象，不能直接 json.dumps() 序列化。model_dump() 把它转成普通字典
                input=json.dumps(
                    [m.model_dump() for m in inputs["messages"]],
                    ensure_ascii=False
                )[:10000],
                output=full_output[:500],
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens
            )

            if Message.objects.filter(friend=friend).count() % 1 == 0:
                update_memory(friend)

        # 这里设置为流式响应
        response = StreamingHttpResponse(event_stream(), content_type="text/event-stream")
        response['Cache-Control'] = 'no-cache'
        return response