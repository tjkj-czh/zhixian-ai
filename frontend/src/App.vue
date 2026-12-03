<script setup lang="ts">
import { RouterView } from 'vue-router'
import { useGlobalBehaviors } from './composables/globalBehaviors'

/** 正式应用根组件：RouterView 渲染真实页面组件（布局层提供页面壳）。 */
useGlobalBehaviors()
</script>

<template>
  <RouterView />
</template>
