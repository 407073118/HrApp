<script setup lang="ts">
import { ref, watch } from 'vue';

const props = defineProps<{
  error?: string;
  uploading: boolean;
}>();

const emit = defineEmits<{
  'file-selected': [file: File];
}>();

const input = ref<HTMLInputElement | null>(null);
const dragging = ref(false);
const localError = ref('');
const selectedFilename = ref('');

watch(
  () => props.uploading,
  (uploading, wasUploading) => {
    if (wasUploading && !uploading) selectedFilename.value = '';
  },
);

function openPicker(): void {
  if (!props.uploading) input.value?.click();
}

function acceptFile(file: File | undefined): void {
  if (!file || props.uploading) return;
  const extension = file.name.split('.').pop()?.toLowerCase();
  if (!extension || !['html', 'htm'].includes(extension)) {
    localError.value = '只支持 .html 或 .htm 日报';
    selectedFilename.value = '';
    return;
  }
  if (file.size > 25 * 1024 * 1024) {
    localError.value = '日报文件不能超过 25MB';
    selectedFilename.value = '';
    return;
  }
  localError.value = '';
  selectedFilename.value = file.name;
  emit('file-selected', file);
}

function onDrop(event: DragEvent): void {
  dragging.value = false;
  acceptFile(event.dataTransfer?.files[0]);
}

function onInput(event: Event): void {
  acceptFile((event.target as HTMLInputElement).files?.[0]);
}
</script>

<template>
  <section class="upload-section" aria-labelledby="upload-title">
    <div class="section-heading">
      <div>
        <p class="eyebrow">PUBLISH</p>
        <h2 id="upload-title">上传日报</h2>
      </div>
      <span class="direct-badge">上传后直接发布</span>
    </div>

    <button
      class="dropzone"
      :class="{ dragging, uploading }"
      data-testid="dropzone"
      :disabled="uploading"
      type="button"
      @click="openPicker"
      @dragenter.prevent="dragging = true"
      @dragover.prevent="dragging = true"
      @dragleave.prevent="dragging = false"
      @drop.prevent="onDrop"
    >
      <input ref="input" accept=".html,.htm,text/html" hidden type="file" @change="onInput" />
      <span class="upload-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24"><path d="M12 16V4m0 0L7 9m5-5 5 5M5 15v4h14v-4" /></svg>
      </span>
      <template v-if="selectedFilename">
        <strong>{{ uploading ? '正在解析并发布' : '正在发布' }} {{ selectedFilename }}</strong>
        <span>{{ uploading ? '请勿关闭页面' : '文件已交给发布服务' }}</span>
      </template>
      <template v-else>
        <strong>拖入今天的 HTML 日报</strong>
        <span>或点击选择文件 · 最大 25MB</span>
      </template>
    </button>

    <p v-if="localError || error" class="upload-error" role="alert">
      {{ localError || error }}
    </p>
    <div class="upload-rules" aria-label="上传处理说明">
      <span>识别标题与日期</span><i></i><span>提取摘要与章节</span><i></i><span>写入内容库</span>
    </div>
  </section>
</template>
