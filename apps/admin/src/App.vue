<script setup lang="ts">
import { onMounted, ref } from 'vue';

import { ApiError, createApiClient } from './api/client';
import type { AdminSession, BriefRead } from './api/types';
import BriefHistory from './components/BriefHistory.vue';
import BriefPreview from './components/BriefPreview.vue';
import BriefUploader from './components/BriefUploader.vue';
import LoginPanel from './components/LoginPanel.vue';

const api = createApiClient();
const session = ref<AdminSession | null>(api.getSession());
const briefs = ref<BriefRead[]>([]);
const selectedBrief = ref<BriefRead | null>(null);
const loginLoading = ref(false);
const historyLoading = ref(false);
const uploading = ref(false);
const error = ref('');
const success = ref('');

onMounted(() => {
  if (session.value) void loadBriefs();
});

function errorMessage(cause: unknown): string {
  return cause instanceof ApiError ? cause.message : '操作失败，请检查网络后重试';
}

async function login(credentials: { username: string; password: string }): Promise<void> {
  loginLoading.value = true;
  error.value = '';
  try {
    session.value = await api.login(credentials.username, credentials.password);
    await loadBriefs();
  } catch (cause) {
    error.value = errorMessage(cause);
  } finally {
    loginLoading.value = false;
  }
}

async function loadBriefs(): Promise<void> {
  historyLoading.value = true;
  try {
    const response = await api.listBriefs();
    briefs.value = response.items;
    if (!selectedBrief.value) {
      selectedBrief.value = response.items.find((item) => item.status === 'published') ?? null;
    }
  } catch (cause) {
    error.value = errorMessage(cause);
    if (cause instanceof ApiError && cause.status === 401) session.value = null;
  } finally {
    historyLoading.value = false;
  }
}

async function upload(file: File): Promise<void> {
  uploading.value = true;
  error.value = '';
  success.value = '';
  try {
    const published = await api.uploadBrief(file);
    selectedBrief.value = published;
    success.value = `发布成功 · ${published.brief_date} · V${published.version}`;
    await loadBriefs();
  } catch (cause) {
    error.value = errorMessage(cause);
    if (cause instanceof ApiError && cause.status === 401) session.value = null;
  } finally {
    uploading.value = false;
  }
}

async function logout(): Promise<void> {
  await api.logout();
  session.value = null;
  briefs.value = [];
  selectedBrief.value = null;
  success.value = '';
  error.value = '';
}
</script>

<template>
  <LoginPanel v-if="!session" :error="error" :loading="loginLoading" @submit="login" />

  <div v-else class="admin-shell">
    <aside class="sidebar">
      <div class="sidebar-brand">
        <div class="brand-symbol small" aria-hidden="true"><span></span><span></span></div>
        <div><strong>合润</strong><small>INTERNAL RESEARCH</small></div>
      </div>
      <nav aria-label="管理后台导航">
        <button class="nav-item active" type="button">
          <svg viewBox="0 0 24 24"><path d="M5 4h14v16H5zM8 8h8M8 12h8M8 16h5" /></svg>
          日报发布
        </button>
      </nav>
      <div class="sidebar-foot">
        <span><i></i> 后端服务已连接</span>
        <small>上传即发布，无审核步骤</small>
      </div>
    </aside>

    <main class="workspace">
      <header class="workspace-header">
        <div>
          <p class="eyebrow">CONTENT OPERATIONS</p>
          <h1>日报发布台</h1>
          <p>本地 HTML 上传后自动转换为结构化日报并写入后端内容库。</p>
        </div>
        <div class="account-menu">
          <span><strong>{{ session.user.full_name || session.user.username }}</strong><small>内部管理员</small></span>
          <button type="button" @click="logout">退出</button>
        </div>
      </header>

      <p v-if="success" class="success-banner" role="status">
        <span>✓</span>{{ success }}<small>后端内容已更新</small>
      </p>

      <div class="workbench">
        <div class="workbench-main">
          <BriefUploader :error="error" :uploading="uploading" @file-selected="upload" />
          <BriefHistory :briefs="briefs" :loading="historyLoading" />
        </div>
        <BriefPreview :brief="selectedBrief" />
      </div>
    </main>
  </div>
</template>
