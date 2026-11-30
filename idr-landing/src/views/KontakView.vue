<script setup>
import { ref, nextTick, onMounted, onUnmounted } from 'vue'
import Icon from '../components/Icon.vue'
import { businessTypes, contactInfo, socials, WA_NUMBER } from '../data/pages.js'

const open = ref(false)
const selected = ref(businessTypes[0].value)
const sent = ref(false)
const waUrl = ref('')
const btn = ref(null)
const list = ref(null)

function pick(value) {
  selected.value = value
  open.value = false
  btn.value?.focus()
}
function close() {
  open.value = false
}
function onKey(e) {
  if (e.key === 'Escape') close()
}

/* Dropdown jenis usaha: bisa dipakai dengan keyboard */
function focusOption(i) {
  const items = list.value?.querySelectorAll('[role="option"]')
  if (!items || !items.length) return
  items[(i + items.length) % items.length].focus()
}
function openList() {
  open.value = true
  const idx = businessTypes.findIndex((b) => b.value === selected.value)
  nextTick(() => focusOption(idx < 0 ? 0 : idx))
}
function onButtonKey(e) {
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault()
    openList()
  }
}
function onOptionKey(e, i) {
  if (e.key === 'ArrowDown') { e.preventDefault(); focusOption(i + 1) }
  else if (e.key === 'ArrowUp') { e.preventDefault(); focusOption(i - 1) }
  else if (e.key === 'Home') { e.preventDefault(); focusOption(0) }
  else if (e.key === 'End') { e.preventDefault(); focusOption(businessTypes.length - 1) }
  else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(businessTypes[i].value) }
  else if (e.key === 'Escape') { e.stopPropagation(); open.value = false; btn.value?.focus() }
  else if (e.key === 'Tab') { open.value = false }
}

/* Kirim: rangkai pesan lalu buka WhatsApp. Situs tidak bisa tahu apakah
   pesan benar-benar dikirim di WhatsApp, jadi teks status bersifat netral. */
function submit(e) {
  const data = new FormData(e.target)
  const text =
    'Halo IDR, saya ingin konsultasi.\n\n' +
    `Nama: ${data.get('nama')}\n` +
    `Email/WhatsApp: ${data.get('kontak')}\n` +
    `Jenis usaha: ${selected.value}\n` +
    `Pesan: ${data.get('pesan') || '-'}`

  waUrl.value = `https://wa.me/${WA_NUMBER}?text=${encodeURIComponent(text)}`
  const w = window.open(waUrl.value, '_blank')
  if (!w) window.location.href = waUrl.value
  sent.value = true
}

onMounted(() => {
  document.addEventListener('click', close)
  document.addEventListener('keydown', onKey)
})
onUnmounted(() => {
  document.removeEventListener('click', close)
  document.removeEventListener('keydown', onKey)
})
</script>

<template>
  <div class="page show">
    <div class="wrap pgh kontak-head">
      <h1>Konsultasi gratis, <br>hubungi kami</h1>
      <p class="lead">Isi formulir untuk menjadwalkan konsultasi atau minta demo. Tim kami akan menghubungi Anda.</p>
    </div>

    <section class="kontak-body">
      <div class="wrap two" style="align-items:start">
        <form @submit.prevent="submit">
          <label>Nama<input name="nama" required autocomplete="name" placeholder="Nama lengkap"></label>
          <label>Email / WhatsApp<input name="kontak" required placeholder="email@contoh.com"></label>

          <div class="lb"><span id="jenis-label">Jenis usaha</span>
            <div class="dd" :class="{ open }">
              <button
                id="jenis-btn"
                ref="btn"
                type="button"
                class="dd-b"
                aria-haspopup="listbox"
                aria-controls="jenis-list"
                aria-labelledby="jenis-label jenis-btn"
                :aria-expanded="open"
                @click.stop="open = !open"
                @keydown="onButtonKey"
              >
                <span>{{ selected }}</span>
                <Icon name="chev" />
              </button>
              <ul id="jenis-list" ref="list" class="dd-l" role="listbox" aria-labelledby="jenis-label">
                <li
                  v-for="(b, i) in businessTypes"
                  :key="b.value"
                  role="option"
                  tabindex="-1"
                  :aria-selected="selected === b.value"
                  :class="{ sel: selected === b.value }"
                  @click.stop="pick(b.value)"
                  @keydown="onOptionKey($event, i)"
                >
                  <Icon :name="b.icon" />{{ b.value }}
                </li>
              </ul>
              <input type="hidden" name="jenis" :value="selected">
            </div>
          </div>

          <label>Pesan<textarea name="pesan" rows="4" placeholder="Ceritakan kebutuhan Anda"></textarea></label>
          <button class="btn" type="submit">Kirim permintaan konsultasi <Icon name="arrow" /></button>
          <div role="status" aria-live="polite">
            <div v-if="sent" class="ok">
              <span>WhatsApp dibuka di tab baru. Tekan Kirim di WhatsApp untuk menyelesaikan permintaan Anda.</span>
              <a :href="waUrl" target="_blank" rel="noopener">Buka WhatsApp lagi</a>
            </div>
          </div>
        </form>

        <div class="info">
          <div v-for="c in contactInfo" :key="c.label">
            <div class="ic"><Icon :name="c.icon" /></div>
            <span><b>{{ c.label }}</b>{{ c.value }}</span>
          </div>
          <div class="sc">
            <span><b>Ikuti kami</b>@idrofficialcorp</span>
            <div class="soc">
              <a v-for="s in socials" :key="s.label" :href="s.href" target="_blank" rel="noopener" :aria-label="s.label">
                <Icon :name="s.icon" :class="{ f: s.filled }" />
              </a>
            </div>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
/* rapatkan jarak judul ke formulir */
.kontak-head {
  padding-bottom: 36px;
}
.kontak-head .lead {
  margin-bottom: 0;
}
/* !important diperlukan karena main.css punya .pgh+section{padding-top:64px!important} */
.kontak-body {
  padding-top: 0 !important;
  padding-bottom: 72px;
}

@media (max-width: 900px) {
  .kontak-head {
    padding-bottom: 24px;
  }
  .kontak-body {
    padding-bottom: 56px;
  }
}
</style>