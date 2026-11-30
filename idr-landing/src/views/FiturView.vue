<script setup>
import Icon from '../components/Icon.vue'
import FaqList from '../components/FaqList.vue'
import { features } from '../data/pages.js'
</script>

<template>
  <div class="page show">
    <div class="wrap pgh fitur-head">
      <h1>Fitur lengkap, <br>tanpa ribet.</h1>
      <p class="lead">Semua yang dibutuhkan untuk menjalankan retail modern dalam satu aplikasi.</p>
    </div>

    <section class="fitur-list">
      <div class="wrap">
        <div class="grid" style="margin-top:0">
          <div v-for="f in features" :key="f.title" class="card">
            <div class="ic"><Icon :name="f.icon" /></div>
            <h3>{{ f.title }}</h3>
            <p>{{ f.desc }}</p>
          </div>
        </div>
      </div>
    </section>

    <section class="faqs">
      <div class="wrap"><FaqList /></div>
    </section>
  </div>
</template>

<style scoped>
/* rapatkan jarak judul ke kartu */
.fitur-head {
  padding-bottom: 28px;
}
.fitur-head .lead {
  margin-bottom: 0;
}
/* !important diperlukan karena main.css punya .pgh+section{padding-top:64px!important} */
.fitur-list {
  padding-top: 0 !important;
  padding-bottom: 72px;
}

@media (max-width: 900px) {
  .fitur-head {
    padding-bottom: 20px;
  }
  .fitur-list {
    padding-bottom: 56px;
  }
}
</style>