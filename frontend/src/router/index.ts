import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import PhotoDeliveryView from '@/views/PhotoDeliveryView.vue'
import PostDeliveryView from '@/views/PostDeliveryView.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    // 摄影录像与善后收尾改用成片补交视图：检索缺片、认领、开单、关联与签收。
    { path: '/photo_video', name: 'photo_delivery', component: PhotoDeliveryView },
    { path: '/post_wedding', name: 'post_delivery', component: PostDeliveryView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
