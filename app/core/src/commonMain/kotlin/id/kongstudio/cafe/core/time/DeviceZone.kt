package id.kongstudio.cafe.core.time

/** Selisih zona waktu perangkat terhadap UTC, dalam menit, pada saat [epochSeconds]. */
expect fun deviceOffsetMinutes(epochSeconds: Long): Int
