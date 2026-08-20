<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';

import { ApiError, createApiClient } from './api/client';
import type { AdminBriefListFilters, AdminSession, BriefRead, BriefStatus } from './api/types';
import BriefListTable from './components/BriefListTable.vue';
import BriefPreview from './components/BriefPreview.vue';
import BriefUploader from './components/BriefUploader.vue';
import LoginPanel from './components/LoginPanel.vue';

const api = createApiClient();
const route = useRoute();
const router = useRouter();

const session = ref<AdminSession | null>(api.getSession());
const briefs = ref<BriefRead[]>([]);
const selectedBrief = ref<BriefRead | null>(null);
const highlightedBriefId = ref<string | null>(null);
const loginLoading = ref(false);
const listLoading = ref(false);
const uploading = ref(false);
const error = ref('');
const success = ref('');
const pagination = ref({ page: 1, pageSize: 20, total: 0 });
const filters = ref<{
  query: string;
  status: 'all' | BriefStatus;
  dateFrom: string;
  dateTo: string;
}>({
  dateFrom: '',
  dateTo: '',
  query: '',
  status: 'all',
});

const isUploadView = computed(() => route.path === '/briefs/upload');
const primaryActionLabel = computed(() => (isUploadView.value ? '返回列表' : '上传日报'));

onMounted(() => {
  if (session.value) void loadBriefs();
});

watch(
  () => route.path,
  (path) => {
    if (session.value && path === '/briefs' && briefs.value.length === 0) {
      void loadBriefs();
    }
  },
);

function errorMessage(cause: unknown): string {
  return cause instanceof ApiError ? cause.message : '操作失败，请检查网络后重试';
}

function buildFilters(): AdminBriefListFilters {
  return {
    dateFrom: filters.value.dateFrom || undefined,
    dateTo: filters.value.dateTo || undefined,
    page: pagination.value.page,
    pageSize: pagination.value.pageSize,
    query: filters.value.query.trim() || undefined,
    status: filters.value.status === 'all' ? undefined : filters.value.status,
  };
}

function syncSelectedBrief(items: BriefRead[]): void {
  const activeId = selectedBrief.value?.id;
  if (!activeId) {
    selectedBrief.value = items[0] ?? null;
    return;
  }
  selectedBrief.value = items.find((item) => item.id === activeId) ?? items[0] ?? null;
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
  listLoading.value = true;
  error.value = '';
  try {
    const response = await api.listAdminBriefs(buildFilters());
    briefs.value = response.items;
    pagination.value = {
      page: response.page,
      pageSize: response.page_size,
      total: response.total,
    };
    syncSelectedBrief(response.items);
  } catch (cause) {
    error.value = errorMessage(cause);
    if (cause instanceof ApiError && cause.status === 401) session.value = null;
  } finally {
    listLoading.value = false;
  }
}

function selectBrief(brief: BriefRead): void {
  selectedBrief.value = brief;
}

async function changePage(page: number): Promise<void> {
  pagination.value.page = page;
  await loadBriefs();
}

async function applyFilters(): Promise<void> {
  pagination.value.page = 1;
  await loadBriefs();
}

async function resetFilters(): Promise<void> {
  filters.value = {
    dateFrom: '',
    dateTo: '',
    query: '',
    status: 'all',
  };
  pagination.value.page = 1;
  await loadBriefs();
}

async function upload(file: File): Promise<void> {
  uploading.value = true;
  error.value = '';
  success.value = '';
  try {
    const published = await api.uploadBrief(file);
    highlightedBriefId.value = published.id;
    success.value = `发布成功 · ${published.brief_date} · V${published.version}`;
    await router.push('/briefs');
    await loadBriefs();
    selectedBrief.value = briefs.value.find((item) => item.id === published.id) ?? published;
  } catch (cause) {
    error.value = errorMessage(cause);
    if (cause instanceof ApiError && cause.status === 401) session.value = null;
  } finally {
    uploading.value = false;
  }
}

async function openList(): Promise<void> {
  await router.push('/briefs');
}

async function openUpload(): Promise<void> {
  error.value = '';
  await router.push('/briefs/upload');
}

async function openPrimaryAction(): Promise<void> {
  if (isUploadView.value) {
    await openList();
    return;
  }
  await openUpload();
}

async function downloadSource(): Promise<void> {
  if (!selectedBrief.value?.source_filename) return;
  try {
    await api.downloadBriefSource(selectedBrief.value.id, selectedBrief.value.source_filename);
  } catch (cause) {
    error.value = errorMessage(cause);
  }
}

async function logout(): Promise<void> {
  await api.logout();
  session.value = null;
  briefs.value = [];
  selectedBrief.value = null;
  highlightedBriefId.value = null;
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
        <button
          :class="['nav-item', !isUploadView && 'active']"
          type="button"
          @click="openList"
        >
          <svg viewBox="0 0 24 24"><path d="M5 4h14v16H5zM8 8h8M8 12h8M8 16h5" /></svg>
          日报列表
        </button>
        <button
          :class="['nav-item', isUploadView && 'active']"
          type="button"
          @click="openUpload"
        >
          <svg viewBox="0 0 24 24"><path d="M12 16V4m0 0L7 9m5-5 5 5M5 15v4h14v-4" /></svg>
          上传日报
        </button>
      </nav>
      <div class="sidebar-foot">
        <span><i></i> 先筛选列表，再上传日报</span>
        <small>上传完成后会自动返回列表</small>
      </div>
    </aside>

    <main class="workspace">
      <header class="workspace-header">
        <div v-if="!isUploadView">
          <p class="eyebrow">CONTENT OPERATIONS</p>
          <h1>日报列表</h1>
          <p>先查当日与历史版本，再决定是否补传或替换。</p>
        </div>
        <div v-else>
          <p class="eyebrow">PUBLISH CENTER</p>
          <h1>上传日报</h1>
          <p>本地 HTML 单独上传，解析完成后自动回到列表并高亮新版本。</p>
        </div>

        <div class="header-actions">
          <button
            class="secondary-button"
            data-testid="open-upload"
            type="button"
            @click="openPrimaryAction"
          >
            {{ primaryActionLabel }}
          </button>
          <div class="account-menu">
            <span>
              <strong>{{ session.user.full_name || session.user.username }}</strong>
              <small>内部管理员</small>
            </span>
            <button type="button" @click="logout">退出</button>
          </div>
        </div>
      </header>

      <p v-if="success" class="success-banner" role="status">
        <span>✓</span>{{ success }}<small>后端内容已更新</small>
      </p>

      <template v-if="!isUploadView">
        <section class="briefs-screen">
          <div class="filter-panel" aria-label="日报筛选">
            <div>
              <p class="eyebrow">SCREEN</p>
              <h2>筛选当日与历史版本</h2>
              <p>按标题、状态和日期范围定位目标日报，再决定是否补传或替换。</p>
            </div>
            <div class="filter-bar">
              <label>
                <span>关键词</span>
                <input v-model="filters.query" placeholder="标题、摘要、来源文件" type="text" />
              </label>
              <label>
                <span>状态</span>
                <select v-model="filters.status">
                  <option value="all">全部状态</option>
                  <option value="published">已发布</option>
                  <option value="archived">已归档</option>
                  <option value="reviewing">处理中</option>
                  <option value="draft">草稿</option>
                </select>
              </label>
              <label>
                <span>起始日期</span>
                <input v-model="filters.dateFrom" type="date" />
              </label>
              <label>
                <span>结束日期</span>
                <input v-model="filters.dateTo" type="date" />
              </label>
              <div class="filter-actions">
                <button class="secondary-button" type="button" @click="resetFilters">重置</button>
                <button class="primary-button" type="button" @click="applyFilters">查询</button>
              </div>
            </div>
            <p v-if="error" class="form-error" role="alert">{{ error }}</p>
          </div>

          <div class="briefs-layout">
            <div class="briefs-main">
              <BriefListTable
                :briefs="briefs"
                :highlighted-id="highlightedBriefId"
                :loading="listLoading"
                :page="pagination.page"
                :page-size="pagination.pageSize"
                :selected-id="selectedBrief?.id ?? null"
                :total="pagination.total"
                @page-change="changePage"
                @select="selectBrief"
              />
            </div>
            <aside class="inspector-panel">
              <section v-if="selectedBrief" class="inspector-card" aria-label="日报详情">
                <div class="section-heading compact">
                  <div>
                    <p class="eyebrow">DETAIL</p>
                    <h2>当前记录</h2>
                  </div>
                  <span :class="['status-label', selectedBrief.status]">
                    {{
                      selectedBrief.status === 'reviewing'
                        ? '处理中'
                        : selectedBrief.status === 'published'
                          ? '已发布'
                          : selectedBrief.status === 'archived'
                            ? '已归档'
                            : '草稿'
                    }}
                  </span>
                </div>
                <dl class="inspector-meta">
                  <div><dt>标题</dt><dd>{{ selectedBrief.title }}</dd></div>
                  <div><dt>版本</dt><dd>V{{ selectedBrief.version }}</dd></div>
                  <div><dt>日期</dt><dd>{{ selectedBrief.brief_date }}</dd></div>
                  <div><dt>来源文件</dt><dd>{{ selectedBrief.source_filename ?? '—' }}</dd></div>
                </dl>
                <button
                  v-if="selectedBrief.source_filename"
                  class="secondary-button"
                  data-testid="download-source"
                  type="button"
                  @click="downloadSource"
                >
                  下载原始 HTML
                </button>
              </section>
              <BriefPreview :brief="selectedBrief" />
            </aside>
          </div>
        </section>
      </template>

      <div v-else class="upload-screen">
        <div class="upload-stage">
          <div class="section-heading compact">
            <div>
              <p class="eyebrow">UPLOAD FLOW</p>
              <h2>上传日报</h2>
            </div>
            <span class="direct-badge">发布后返回列表</span>
          </div>
          <BriefUploader :error="error" :uploading="uploading" @file-selected="upload" />
        </div>
        <aside class="upload-sidebar">
          <div class="upload-notes">
            <p class="eyebrow">UPLOAD CHECK</p>
            <h2>上传要求</h2>
            <ol>
              <li>文件格式只支持 `.html` 或 `.htm`。</li>
              <li>系统会保留原始 HTML，便于后台后续追溯与下载。</li>
              <li>上传成功后自动回到列表，并高亮当前新版本。</li>
            </ol>
          </div>
          <BriefPreview :brief="selectedBrief" />
        </aside>
      </div>
    </main>
  </div>
</template>
