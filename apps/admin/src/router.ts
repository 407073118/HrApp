import { createRouter, createWebHistory } from 'vue-router';

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      redirect: '/briefs',
    },
    {
      path: '/briefs',
      name: 'briefs-list',
      component: { template: '<div />' },
    },
    {
      path: '/briefs/upload',
      name: 'briefs-upload',
      component: { template: '<div />' },
    },
  ],
});
