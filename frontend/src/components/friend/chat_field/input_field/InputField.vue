<script setup lang="ts">
import SendIcon from "@/components/friend/icons/SendIcon.vue";
import MicIcon from "@/components/friend/icons/MicIcon.vue";
import {onUnmounted, ref, useTemplateRef} from "vue";
import api from "@/js/http/api.ts";
import streamApi from "@/js/http/streamApi.ts";
import Microphone from "@/components/friend/chat_field/input_field/Microphone.vue";

const props = defineProps(['friendId'])
const emit = defineEmits(['pushBackMessage', 'addToLastMessage'])
const inputRef = useTemplateRef('input-ref')
const message = ref('')
let processId = 0
const showMicrophone = ref(false)

//引入音频播放模块
let mediaSource = null;
let sourceBuffer = null;
let audioPlayer = new Audio(); // 全局播放器实例
let audioQueue = [];           // 待写入 Buffer 的二进制队列
let isUpdating = false;        // Buffer 是否正在写入（MSE 同一时刻只允许一个 appendBuffer）

const initAudioStream = () => {
    audioPlayer.pause();
    audioQueue = [];
    isUpdating = false;

    mediaSource = new MediaSource();
    audioPlayer.src = URL.createObjectURL(mediaSource);

    // MediaSource 就绪后才能创建 SourceBuffer
    mediaSource.addEventListener('sourceopen', () => {
        try {
            sourceBuffer = mediaSource.addSourceBuffer('audio/mpeg');
            // 每次 appendBuffer 完成触发 updateend → 取下一块继续写，形成事件链
            sourceBuffer.addEventListener('updateend', () => {
                isUpdating = false;
                processQueue();
            });
        } catch (e) {
            console.error("MSE AddSourceBuffer Error:", e);
        }
    });

    audioPlayer.play().catch(e => console.error("等待用户交互以播放音频"));
};

const processQueue = () => {
    // 四重守卫：正在写 / 队列空 / buffer 不存在 / buffer 忙 → 都不写
    if (isUpdating || audioQueue.length === 0 || !sourceBuffer || sourceBuffer.updating) {
        return;
    }

    isUpdating = true;
    const chunk = audioQueue.shift();
    try {
        sourceBuffer.appendBuffer(chunk); // 异步写入，完成后触发 updateend
    } catch (e) {
        console.error("SourceBuffer Append Error:", e);
        isUpdating = false;
    }
};

const stopAudio = () => {
    audioPlayer.pause();
    audioQueue = [];
    isUpdating = false;

    if (mediaSource) {
        if (mediaSource.readyState === 'open') {
            try {
                mediaSource.endOfStream(); // 通知 MSE 数据结束
            } catch (e) {
            }
        }
        mediaSource = null;
    }

    if (audioPlayer.src) {
        URL.revokeObjectURL(audioPlayer.src); // 释放 objectURL 防内存泄漏
        audioPlayer.src = '';
    }
};

const handleAudioChunk = (base64Data) => {  // 将语音片段添加到播放器队列中
    try {
        // base64 → 二进制字符串 → Uint8Array
        const binaryString = atob(base64Data);
        const len = binaryString.length;
        const bytes = new Uint8Array(len);
        for (let i = 0; i < len; i++) {
            bytes[i] = binaryString.charCodeAt(i);
        }

        audioQueue.push(bytes); // 先入队，不直接写（可能上一块还没写完）
        processQueue();         // 尝试立即写，写不了就等 updateend 再写
    } catch (e) {
        console.error("Base64 Decode Error:", e);
    }
};

onUnmounted(() => {
    audioPlayer.pause();
    audioPlayer.src = '';
});

function focus() {
  inputRef.value.focus()
}
//event是默认就有的参数，我们将语音消息传递给audio_msg接受
async function handleSend(event,audio_msg){

  let content
  if (audio_msg) {
    content = audio_msg.trim()
  } else {
    content = message.value.trim()
  }
  if (!content) return

  initAudioStream()

  let curId = ++ processId

  message.value = ''

  emit('pushBackMessage', {role: 'user', content: content, id: crypto.randomUUID()})
  emit('pushBackMessage', {role: 'ai', content: '', id: crypto.randomUUID()})


  try{
    await streamApi('/api/friend/message/chat/',{
      //以下这些实在api中定义好的
      body:{
        friend_id: props.friendId,
        message: content
      },
      //每次传过来一个数据这里会接受，isDone判断是否结束
      onmessage(data,isDone){
        // 前端判断当前的processId和curId不相等
        // 效果就是直接停止当前的对话转向下次的对话
        if (curId !== processId) return

        if (data.content){
          // console.log(data.content)
          emit('addToLastMessage', data.content)
        }
        if (data.audio){
          handleAudioChunk(data.audio)
        }
      },
      onerror(error){
      }
    })
  }catch(error){

  }
}
function close() {
  ++ processId
  showMicrophone.value = false
  stopAudio()
}
function handleStop(){
  ++ processId
  stopAudio()
}
defineExpose({
  focus,
  close
})
</script>

<template>
  <form v-if="!showMicrophone" @submit.prevent="handleSend" class="absolute bottom-4 left-2 h-12 w-86 flex items-center">
    <input
        ref="input-ref"
        v-model="message"
        class="input bg-black/30 backdrop-blur-sm text-white text-base w-full h-full rounded-2xl pr-20"
        type="text"
        placeholder="文本输入..."
    >
    <div @click="handleSend" class="absolute right-2 w-8 h-8 flex justify-center items-center cursor-pointer">
      <SendIcon />
    </div>
    <div @click="showMicrophone = true" class="absolute right-10 w-8 h-8 flex justify-center items-center cursor-pointer">
      <MicIcon />
    </div>
  </form>
  <Microphone
      v-else
      @close="showMicrophone = false"
      @send="handleSend"
      @stop="handleStop"
  />
</template>


<style scoped>

</style>