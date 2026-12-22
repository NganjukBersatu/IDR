package id.kongstudio.cafe.feature.tasks

/** Tugas yang belum selesai dan tenggatnya sudah lewat; satu aturan untuk Beranda dan halaman Tugas, sama dengan isLate di web dan isOverdue di PWA. [nowEpochSeconds] diambil pemanggil dari ServerClock supaya fungsi ini tetap murni. */
internal fun isOverdue(dueEpochSeconds: Long?, done: Boolean, nowEpochSeconds: Long): Boolean =
    !done && dueEpochSeconds != null && dueEpochSeconds < nowEpochSeconds
