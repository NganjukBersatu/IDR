<script setup>
import { ref, computed } from 'vue'
import Icon from './Icon.vue'
import { solusi } from '../data/home'

const active = ref(0)
const cur = computed(() => solusi[active.value])
const tabs = ref(null)

function select(i, focus = false) {
  active.value = (i + solusi.length) % solusi.length
  if (focus) tabs.value?.querySelectorAll('[role="tab"]')[active.value]?.focus()
}
function onKey(e) {
  if (e.key === 'ArrowRight') { e.preventDefault(); select(active.value + 1, true) }
  else if (e.key === 'ArrowLeft') { e.preventDefault(); select(active.value - 1, true) }
  else if (e.key === 'Home') { e.preventDefault(); select(0, true) }
  else if (e.key === 'End') { e.preventDefault(); select(solusi.length - 1, true) }
}
</script>

<template>
  <div ref="tabs" class="tabs" role="tablist" aria-label="Solusi sesuai jenis usaha" @keydown="onKey">
    <button
      v-for="(s, i) in solusi"
      :id="`solusi-tab-${i}`"
      :key="s.name"
      type="button"
      role="tab"
      :aria-selected="active === i"
      aria-controls="solusi-panel"
      :tabindex="active === i ? 0 : -1"
      :class="{ on: active === i }"
      @click="select(i)"
    >
      {{ s.name }}
    </button>
  </div>
  <div id="solusi-panel" class="sol" role="tabpanel" :aria-labelledby="`solusi-tab-${active}`" style="text-align: left">
    <div>
      <h3>{{ cur.name }}</h3>
      <p>{{ cur.desc }}</p>
      <ul>
        <li v-for="l in cur.points" :key="l"><Icon name="check" />{{ l }}</li>
      </ul>
      <RouterLink class="btn" to="/kontak">Konsultasikan usaha saya <Icon name="arrow" /></RouterLink>
    </div>
    <div class="types"><span v-for="t in cur.types" :key="t">{{ t }}</span></div>
  </div>
</template>