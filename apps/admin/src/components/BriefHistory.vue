<script setup lang="ts">
import type { BriefRead } from '../api/types';
import { formatBackendTime } from '../utils/date';

defineProps<{
  briefs: BriefRead[];
  loading: boolean;
}>();

</script>

<template>
  <section class="history-section" aria-labelledby="history-title">
    <div class="section-heading compact">
      <div>
        <p class="eyebrow">RECENT</p>
        <h2 id="history-title">最近发布</h2>
      </div>
      <span>{{ briefs.length }} 个版本</span>
    </div>

    <div class="history-table" role="table" aria-label="最近发布日报">
      <div class="history-row history-header" role="row">
        <span>日期 / 标题</span><span>版本</span><span>状态</span><span>发布时间</span>
      </div>
      <p v-if="loading" class="history-empty">正在读取发布记录…</p>
      <p v-else-if="briefs.length === 0" class="history-empty">还没有发布记录，上传第一份日报即可开始。</p>
      <div v-for="brief in briefs" v-else :key="brief.id" class="history-row" role="row">
        <span class="history-title">
          <strong>{{ brief.brief_date }}</strong>
          <small>{{ brief.title }}</small>
        </span>
        <span>V{{ brief.version }}</span>
        <span :class="['status-label', brief.status]">
          {{ brief.status === 'published' ? '已发布' : brief.status === 'archived' ? '已替换' : brief.status }}
        </span>
        <span>{{ formatBackendTime(brief.published_at) }}</span>
      </div>
    </div>
  </section>
</template>
