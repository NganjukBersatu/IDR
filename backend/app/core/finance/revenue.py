# Satu pintu omzet untuk semua laporan: pajak bukan omzet, dan diskon struk dibagi rata ke baris menunya.
from sqlalchemy import func

from app.models.order import Order
from app.models.order_item import OrderItem

SALES = Order.total - Order.tax_amount

# Bagian subtotal yang benar-benar dibayar setelah diskon; layanan tidak dibagi ke menu.
_after_discount = Order.total - Order.tax_amount - Order.service_amount + Order.partner_covered
LINE_SALES = func.round(OrderItem.subtotal * func.coalesce(_after_discount / func.nullif(_after_discount + Order.discount, 0), 0), 2)
