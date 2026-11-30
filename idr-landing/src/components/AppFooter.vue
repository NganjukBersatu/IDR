<script setup>
import Icon from './Icon.vue'
import footerLogo from '../assets/footer-logo.png'
import { socials, WA_NUMBER } from '../data/pages.js'
</script>

<template>
  <footer>
    <div class="wrap">
      <div class="fg">
        <div>
          <img class="logo" :src="footerLogo" alt="IDR" width="98" height="30" loading="lazy">
          <p style="display:block">Integrated Digital Retail. Aplikasi kasir modern untuk usaha yang ingin bertumbuh.</p>
          <div class="soc">
            <a v-for="s in socials" :key="s.label" :href="s.href" target="_blank" rel="noopener" :aria-label="s.label">
              <Icon :name="s.icon" :class="{ f: s.filled }" />
            </a>
          </div>
        </div>

        <div>
          <h4>Menu</h4>
          <RouterLink to="/">Beranda</RouterLink>
          <RouterLink to="/fitur">Fitur</RouterLink>
          <RouterLink to="/harga">Harga</RouterLink>
          <RouterLink to="/testimoni">Testimoni</RouterLink>
          <RouterLink to="/tentang">Tentang</RouterLink>
          <RouterLink to="/kontak">Kontak</RouterLink>
        </div>

        <div>
          <h4>Produk</h4>
          <RouterLink to="/fitur">Kasir</RouterLink>
          <RouterLink to="/fitur">Stok</RouterLink>
          <RouterLink to="/fitur">Laporan</RouterLink>
          <RouterLink to="/harga">Paket harga</RouterLink>
        </div>

        <div>
          <h4>Bantuan</h4>
          <RouterLink to="/kontak">Konsultasi</RouterLink>
          <RouterLink to="/harga">Paket harga</RouterLink>
          <RouterLink to="/kontak">Hubungi kami</RouterLink>
          <RouterLink to="/testimoni">Testimoni</RouterLink>
        </div>

        <div>
          <h4>Kontak</h4>
          <p>
            <Icon name="mail" />
            <a href="mailto:idrofficialcorp@gmail.com">idrofficialcorp@gmail.com</a>
          </p>
          <p>
            <Icon name="phone" />
            <a :href="`https://wa.me/${WA_NUMBER}`" target="_blank" rel="noopener">+62 851-1996-6640</a>
          </p>
          <p class="alamat">
            <Icon name="pin" />
            <a
              href="https://www.google.com/maps/place/Sanggar+Seni+Gratis/@-7.6630738,111.9929512,17z/data=!3m1!4b1!4m6!3m5!1s0x2e784f93d2028ed7:0x669b4760263b49e2!8m2!3d-7.6630791!4d111.9955261!16s%2Fg%2F11qgb5dfmk?entry=ttu&g_ep=EgoyMDI2MTEyMy4wIKXMDSoASAFQAw%3D%3D"
              target="_blank"
              rel="noopener"
            >Dsn. Batur, Ds. Sumberkepuh, Kec. Tanjunganom, Kab. Nganjuk, Prov. Jawa Timur, Indonesia</a>
          </p>
        </div>
      </div>

      <div class="copy">© 2026 IDR – Integrated Digital Retail. Hak cipta dilindungi.</div>
    </div>
  </footer>
</template>