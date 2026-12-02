<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import UserLayout from './components/layout/UserLayout.vue'
import AdminLayout from './components/layout/AdminLayout.vue'

const route = useRoute()
const isLoginPage = computed(() => route.path === '/login')
const isAdmin = computed(() => !!route.meta.admin)
</script>

<template>
  <router-view v-if="isLoginPage" />
  <AdminLayout v-else-if="isAdmin" />
  <UserLayout v-else />
</template>
