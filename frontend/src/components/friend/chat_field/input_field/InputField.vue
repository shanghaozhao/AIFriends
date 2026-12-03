<script setup lang="ts">
import SendIcon from "@/components/friend/icons/SendIcon.vue";
import MicIcon from "@/components/friend/icons/MicIcon.vue";
import {ref, useTemplateRef} from "vue";
import api from "@/js/http/api.ts";
import streamApi from "@/js/http/streamApi.ts";
import Microphone from "@/components/friend/chat_field/input_field/Microphone.vue";

const props = defineProps(['friendId'])
const emit = defineEmits(['pushBackMessage', 'addToLastMessage'])
const inputRef = useTemplateRef('input-ref')
const message = ref('')
let processId = 0
const showMicrophone = ref(false)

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
}
function handleStop(){
  ++ processId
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