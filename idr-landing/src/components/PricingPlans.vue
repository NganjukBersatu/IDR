<script setup>
import Icon from './Icon.vue'
import { plans } from '../data/home'
</script>

<template>
  <div class="plans-box">
    <div class="plans">
      <div v-for="p in plans" :key="p.name" class="plan" :class="{ pop: p.pop }">
        <div v-if="p.pop" class="tag"><Icon name="star" f />Paling populer</div>
        <h3>{{ p.name }}</h3>
        <div class="d">{{ p.desc }}</div>
        <div class="price" :class="{ ask: p.ask }">{{ p.price }}<small v-if="p.unit"> {{ p.unit }}</small></div>
        <div class="was">{{ p.note }}</div>
        <ul>
          <li v-for="f in p.features" :key="f"><Icon name="check" />{{ f }}</li>
        </ul>
        <RouterLink class="btn" :class="{ o: !p.pop }" to="/kontak">{{ p.cta }}</RouterLink>
      </div>
    </div>

    <div class="note">
      <span><Icon name="gift" />Konsultasi gratis sebelum berlangganan</span>
    </div>
  </div>
</template>