package id.kongstudio.cafe.core.time

import java.util.TimeZone

actual fun deviceOffsetMinutes(epochSeconds: Long): Int = TimeZone.getDefault().getOffset(epochSeconds * 1000L) / 60_000
