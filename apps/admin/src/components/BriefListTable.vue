<script setup lang="ts">
import type { BriefRead } from '../api/types';
import { formatBackendTime } from '../utils/date';

const props = defineProps<{
  briefs: BriefRead[];
  selectedId?: string | null;
  highlightedId?: string | null;
  loading: boolean;
  total: number;
  page: number;
  pageSize: number;
}>();

const emit = defineEmits<{
  'page-change': [page: number];
  select: [brief: BriefRead];
}>();

const statusLabels: Record<BriefRead['status'], string> = {
  archived: '已归档',
  draft: '草稿',
  published: '已发布',
  reviewing: '处理中',
};

function totalPages(): number {
  return Math.max(1, Math.ceil(props.total / props.pageSize));
}

function canGoPrevious(): boolean {
  return props.page > 1;
}

function canGoNext(): boolean {
  return props.page < totalPages();
}

function resolveSourceName(brief: BriefRead): string {
  return brief.source_filename ?? brief.payload.source?.filename ?? '—';
}

function rowClasses(brief: BriefRead): string[] {
  return [
    'brief-table-row',
    'brief-table-button',
    brief.id === props.selectedId ? 'is-active' : '',
    brief.id === props.highlightedId ? 'is-highlighted' : '',
  ].filter(Boolean);
}
</script>

<template>
  <section class="brief-list-section" aria-labelledby="brief-list-title">
    <div class="section-heading compact">
      <div>
        <p class="eyebrow">OPERATIONS</p>
        <h2 id="brief-list-title">日报列表</h2>
      </div>
      <span>{{ total }} 条记录 · 第 {{ page }} 页</span>
    </div>

    <div class="brief-table" role="table" aria-label="日报管理列表">
      <div class="brief-table-row brief-table-head" role="row">
        <span>日期</span>
        <span>标题</span>
        <span>版本</span>
        <span>状态</span>
        <span>来源文件</span>
        <span>更新时间</span>
      </div>

      <p v-if="loading" class="brief-table-empty">正在读取日报列表…</p>
      <p v-else-if="briefs.length === 0" class="brief-table-empty">
        当前筛选条件下没有日报记录。
      </p>

      <button
        v-for="brief in briefs"
        v-else
        :key="brief.id"
        :class="rowClasses(brief)"
        :data-brief-row-id="brief.id"
        type="button"
        role="row"
        @click="emit('select', brief)"
      >
        <span class="brief-index">{{ brief.brief_date.slice(5).replace('-', '.') }}</span>
        <span class="brief-title-cell">
          <strong>{{ brief.title }}</strong>
          <small>{{ brief.summary }}</small>
        </span>
        <span class="brief-version">V{{ brief.version }}</span>
        <span :class="['status-label', brief.status]">{{ statusLabels[brief.status] }}</span>
        <span class="brief-source">{{ resolveSourceName(brief) }}</span>
        <span>{{ formatBackendTime(brief.updated_at) }}</span>
      </button>
    </div>

    <div class="pager">
      <span>每页 {{ pageSize }} 条，默认按日期、发布时间、更新时间倒序展示。</span>
      <div class="pager-actions">
        <button
          class="ghost-button"
          data-testid="page-prev"
          :disabled="!canGoPrevious()"
          type="button"
          @click="emit('page-change', page - 1)"
        >
          上一页
        </button>
        <button
          class="ghost-button"
          data-testid="page-next"
          :disabled="!canGoNext()"
          type="button"
          @click="emit('page-change', page + 1)"
        >
          下一页
        </button>
      </div>
    </div>
  </section>
</template>
