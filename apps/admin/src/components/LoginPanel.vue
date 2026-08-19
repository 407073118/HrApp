<script setup lang="ts">
import { ref } from 'vue';

defineProps<{
  error?: string;
  loading: boolean;
}>();

const emit = defineEmits<{
  submit: [credentials: { username: string; password: string }];
}>();

const username = ref('');
const password = ref('');

function submit(): void {
  emit('submit', { username: username.value.trim(), password: password.value });
}
</script>

<template>
  <main class="login-page">
    <section class="login-brand" aria-label="合润日报管理后台">
      <div class="brand-symbol" aria-hidden="true"><span></span><span></span></div>
      <div>
        <p class="brand-name">合润</p>
        <p class="brand-english">INTERNAL RESEARCH</p>
      </div>
    </section>

    <section class="login-panel">
      <p class="eyebrow">DAILY BRIEF OPERATIONS</p>
      <h1>日报发布台</h1>
      <p class="login-description">上传本地生成的 HTML 日报，系统自动解析并直接发布。</p>

      <form @submit.prevent="submit">
        <label>
          <span>内部账号</span>
          <input
            v-model="username"
            autocomplete="username"
            name="username"
            placeholder="请输入账号"
            required
          />
        </label>
        <label>
          <span>密码</span>
          <input
            v-model="password"
            autocomplete="current-password"
            name="password"
            placeholder="请输入密码"
            required
            type="password"
          />
        </label>
        <p v-if="error" class="form-error" role="alert">{{ error }}</p>
        <button class="primary-button" :disabled="loading" type="submit">
          {{ loading ? '正在登录…' : '进入发布台' }}
        </button>
      </form>
    </section>

    <p class="login-footnote">仅限合润内部网络与授权账号使用</p>
  </main>
</template>
