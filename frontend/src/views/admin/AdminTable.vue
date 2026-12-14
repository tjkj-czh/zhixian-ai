<script setup lang="ts">
defineProps<{ title?: string; headers: string[]; rows: (string | number | string[])[][]; empty?: string }>()
</script>

<template>
  <section class="panel">
    <h2 v-if="title">{{ title }}</h2>
    <p v-if="!rows.length">{{ empty || '暂无记录' }}</p>
    <table v-else class="song-table">
      <thead><tr><th v-for="header in headers" :key="header">{{ header }}</th></tr></thead>
      <tbody>
        <tr v-for="(row, index) in rows" :key="index">
          <td v-for="(value, column) in row" :key="column">
            <template v-if="Array.isArray(value)">
              <div v-for="(line, lineIndex) in value" :key="lineIndex">{{ line }}</div>
            </template>
            <template v-else>{{ value }}</template>
          </td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
