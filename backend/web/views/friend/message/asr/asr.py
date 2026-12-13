import asyncio
import json
import os
import uuid

import websockets
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated


class ASRView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        audio = request.FILES.get('audio')
        if not audio:
            return Response({
                'result': '音频不存在'
            })
        pcm_data = audio.read()
        text = asyncio.run(self.run_asr_tasks(pcm_data))
        return Response({
            'result': 'success',
            'text': text,
        })


    async def asr_sender(self, pcm_data, ws, task_id):
        chunk = 3200 # 使用pcm16 100ms内块为3200字节
        for i in range(0, len(pcm_data), chunk):
            await ws.send(pcm_data[i: i + chunk])
            await asyncio.sleep(0.01)
        await ws.send(json.dumps({
            "header": {
                "action": "finish-task",
                "task_id": task_id,
                "streaming": "duplex"
            },
            "payload": {
                "input": {}
            }
        }))


    async def asr_receiver(self, ws):
        text = ''
        async for msg in ws:
            data = json.loads(msg)
            event = data['header']['event']
            if event == 'result-generated':
                output = data['payload']['output']
                # print(output['sentence']) 最后结束的时候会有这个sentence_end =True
                if output.get('sentence', None) and output['sentence']['sentence_end']:
                    text += output['sentence']['text']
            elif event in ['task-finished', 'task-failed']:
                break
        return text


    async def run_asr_tasks(self, pcm_data):
        task_id = uuid.uuid4().hex
        api_key = os.getenv('API_KEY')
        wss_url = os.getenv('WSS_URL')
        headers = {
            "Authorization": f"Bearer {api_key}"
        }
        async with websockets.connect(wss_url, additional_headers=headers) as ws:
            # 首先发送run-task指令,请求建立连接
            await ws.send(json.dumps({
                "header": {
                    "streaming": "duplex",
                    "task_id": task_id,
                    "action": "run-task"
                },
                "payload": {
                    "model": "qwen-audio-3.1-asr-flash-streaming",
                    "parameters": {
                        "sample_rate": 16000,
                        "format": "pcm",
                        "transcription_enabled": True,
                    },
                    "input": {},
                    "task": "asr",
                    "task_group": "audio",
                    "function": "recognition"
                }
            }))
            # 这里是等待服务器建立连接
            async for msg in ws:
                if json.loads(msg)['header']['event'] == 'task-started':
                    break

            # 接下来开始发送数据，使用协程进行发送和接收，同步进行io.gather，直到执行完为止
            _, text = await asyncio.gather(
                self.asr_sender(pcm_data, ws, task_id),
                self.asr_receiver(ws),
            )
            return text

# # 下面是阿里云进行语音识别的实例代码
# import os
# import json
# import time
# import uuid
# import threading
# from urllib.parse import urlsplit
# import websocket
#
# api_key = os.environ.get('DASHSCOPE_API_KEY')
# url = f"wss://{urlsplit(os.environ['DASHSCOPE_BASE_URL']).netloc}/api-ws/v1/inference"  # WebSocket服务器地址
# audio_file = 'asr_example.wav'  # 替换为您的音频文件路径
#
# # 生成32位随机ID
# TASK_ID = uuid.uuid4().hex[:32]
#
# task_started = False  # 标记任务是否已启动
#
# # 发送run-task指令
# def send_run_task(ws):
#     run_task_message = {
#         'header': {
#             'action': 'run-task',
#             'task_id': TASK_ID,
#             'streaming': 'duplex'
#         },
#         'payload': {
#             'task_group': 'audio',
#             'task': 'asr',
#             'function': 'recognition',
#             'model': 'qwen-audio-3.1-asr-flash-streaming',
#             'parameters': {
#                 'sample_rate': 16000,
#                 'format': 'wav'
#             },
#             'input': {}
#         }
#     }
#     ws.send(json.dumps(run_task_message))
#
# # 发送finish-task指令
# def send_finish_task(ws):
#     finish_task_message = {
#         'header': {
#             'action': 'finish-task',
#             'task_id': TASK_ID,
#             'streaming': 'duplex'
#         },
#         'payload': {
#             'input': {}
#         }
#     }
#     ws.send(json.dumps(finish_task_message))
#
# # 发送音频流（每100ms发送一个二进制chunk）
# def send_audio_stream(ws):
#     chunk_size = 3200  # 100ms @ 16kHz 16bit 单声道
#     try:
#         with open(audio_file, 'rb') as f:
#             while True:
#                 chunk = f.read(chunk_size)
#                 if not chunk:
#                     break
#                 ws.send(chunk, opcode=websocket.ABNF.OPCODE_BINARY)
#                 time.sleep(0.1)
#         print('音频流结束')
#         send_finish_task(ws)
#     except Exception as e:
#         print('读取音频文件错误：', e)
#         ws.close()
#
# # 连接打开时发送run-task指令
# def on_open(ws):
#     print('连接到服务器')
#     send_run_task(ws)
#
# # 接收消息处理
# def on_message(ws, data):
#     global task_started
#     message = json.loads(data)
#     event = message['header']['event']
#     if event == 'task-started':
#         print('任务开始')
#         task_started = True
#         threading.Thread(target=send_audio_stream, args=(ws,), daemon=True).start()
#     elif event == 'result-generated':
#         print('识别结果：', message['payload']['output']['sentence']['text'])
#         if message['payload'].get('usage'):
#             print('任务音频时长（秒）：', message['payload']['usage']['duration'])
#     elif event == 'task-finished':
#         print('任务完成')
#         ws.close()
#     elif event == 'task-failed':
#         print('任务失败：', message['header'].get('error_message'))
#         ws.close()
#     else:
#         print('未知事件：', event)
#
# # 如果没有收到task-started事件，关闭连接
# def on_close(ws, close_status_code, close_msg):
#     if not task_started:
#         print('任务未启动，关闭连接')
#
# # 错误处理
# def on_error(ws, error):
#     print('WebSocket错误：', error)
#
# if __name__ == '__main__':
#     ws = websocket.WebSocketApp(
#         url,
#         header={'Authorization': f'bearer {api_key}'},
#         on_open=on_open,
#         on_message=on_message,
#         on_error=on_error,
#         on_close=on_close
#     )
#     ws.run_forever()
