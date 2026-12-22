<script setup>
import Icon from '../components/Icon.vue'
</script>

<template>
  <div class="page show">
    <div class="wrap pgh center">
      <h1>Halaman tidak ditemukan</h1>
      <p class="lead">Alamat yang Anda buka tidak tersedia atau sudah dipindahkan. Kembali ke beranda untuk melanjutkan.</p>
      <div class="cta" style="justify-content: center">
        <RouterLink class="btn" to="/">Kembali ke beranda <Icon name="arrow" /></RouterLink>
        <RouterLink class="btn o" to="/kontak">Hubungi kami</RouterLink>
      </div>
    </div>
  </div>
</template>
