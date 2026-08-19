<script setup lang="ts">
import type { BriefRead } from '../api/types';

defineProps<{ brief: BriefRead | null }>();
</script>

<template>
  <aside class="preview-section" aria-labelledby="preview-title">
    <div class="section-heading compact">
      <div>
        <p class="eyebrow">MOBILE VIEW</p>
        <h2 id="preview-title">手机端结构预览</h2>
      </div>
      <span v-if="brief" class="published-dot">已发布</span>
    </div>

    <div v-if="brief" class="phone-preview">
      <div class="phone-status"><span>09:41</span><span>● ●●</span></div>
      <div class="phone-content">
        <p class="phone-date">{{ brief.brief_date.replaceAll('-', '.') }} · V{{ brief.version }}</p>
        <h3>{{ brief.title }}</h3>
        <p class="phone-summary">{{ brief.summary }}</p>
        <div v-if="brief.payload.highlights.length" class="phone-highlight">
          <small>30 SECOND VIEW</small>
          <strong>{{ brief.payload.highlights[0] }}</strong>
        </div>
        <section v-for="section in brief.payload.sections.slice(0, 3)" :key="section.name">
          <small>{{ section.name }}</small>
          <ul>
            <li v-for="item in section.items.slice(0, 3)" :key="item">{{ item }}</li>
          </ul>
        </section>
      </div>
    </div>
    <div v-else class="preview-empty">
      <span>01</span>
      <p>上传日报后，这里会立即显示 APP 的结构化阅读顺序。</p>
    </div>
  </aside>
</template>
