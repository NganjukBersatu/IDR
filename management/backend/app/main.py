"""Aplikasi API produk Management."""

import asyncio
import logging
import threading
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.businesses.routes import router as businesses_router
from app.businesses.settings_routes import router as business_settings_router
from app.capital.routes import router as capital_router
from app.core import live
from app.core.errors import DomainError, domain_refused, framework_refused, unexpected_failure, validation_failed
from app.core.request_id import RequestId
from app.core.settings import settings
from app.entry.routes import router as entry_router
from app.expense_categories.classification_routes import router as expenses_router
from app.expense_categories.routes import router as expense_categories_router
from app.financial_statements.routes import router as financial_statements_router
from app.fixed_assets.routes import router as fixed_assets_router
from app.health import router as health_router
from app.jobs.worker import run_until_stopped
from app.ledger.payment_routes import router as payment_methods_router
from app.ledger.routes import router as ledger_router
from app.live_stream import router as live_router
from app.loans.routes import router as loans_router
from app.members.routes import router as members_router
from app.opening_balances.routes import router as opening_balances_router
from app.operating_expenses.routes import router as operating_expenses_router
from app.other_receipts.routes import router as other_receipts_router
from app.page_guides.routes import router as page_guides_router
from app.payables.routes import router as payables_router
from app.payroll.component_routes import router as payroll_components_router
from app.payroll.employee_routes import router as employees_router
from app.payroll.run_routes import router as payroll_runs_router
from app.pos_sync.follower import Follower
from app.sales_tax.routes import router as sales_tax_router
from app.setup_guide.routes import router as setup_guide_router
from app.stock.routes import router as stock_router
from app.suppliers.routes import router as suppliers_router

log = logging.getLogger("management.api")

if settings.railway_deployment_id and not settings.app_db_password:
    raise RuntimeError("APP_DB_PASSWORD belum diatur: isi dengan kata sandi acak minimal 32 karakter untuk role mgmt_runtime")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    """Pekerjaan harian dan sinkron otomatis dari kasir menumpang di proses API dan dihentikan bersama API."""
    loop = asyncio.get_running_loop()
    live.hub.bind(loop)
    live.close_on_shutdown_signal(loop)
    stopping = threading.Event()
    daily_jobs = threading.Thread(target=run_until_stopped, args=(stopping,), name="daily-jobs")
    daily_jobs.start()
    follower = Follower(settings.redis_url) if settings.redis_url else None
    if follower is None:
        log.warning("REDIS_URL kosong: data kasir hanya masuk lewat tombol Ambil data awal")
    else:
        follower.start()
    yield
    live.hub.close()
    stopping.set()
    if follower is not None:
        await asyncio.to_thread(follower.stop)
    await asyncio.to_thread(daily_jobs.join)


# Dokumentasi API memperlihatkan semua rute, jadi hanya dibuka bila ENABLE_API_DOCS diisi (pengembangan).
DOCS_ON = settings.enable_api_docs
app = FastAPI(
    title="Management",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if DOCS_ON else None,
    redoc_url=None,
    openapi_url="/openapi.json" if DOCS_ON else None,
)

app.add_exception_handler(DomainError, domain_refused)
app.add_exception_handler(RequestValidationError, validation_failed)
app.add_exception_handler(StarletteHTTPException, framework_refused)
app.add_exception_handler(Exception, unexpected_failure)

app.include_router(health_router)
app.include_router(live_router)
app.include_router(ledger_router)
app.include_router(payment_methods_router)
app.include_router(members_router)
app.include_router(stock_router)
app.include_router(entry_router)
app.include_router(businesses_router)
app.include_router(business_settings_router)
app.include_router(suppliers_router)
app.include_router(expense_categories_router)
app.include_router(expenses_router)
app.include_router(payables_router)
app.include_router(employees_router)
app.include_router(payroll_components_router)
app.include_router(payroll_runs_router)
app.include_router(other_receipts_router)
app.include_router(operating_expenses_router)
app.include_router(capital_router)
app.include_router(opening_balances_router)
app.include_router(loans_router)
app.include_router(fixed_assets_router)
app.include_router(financial_statements_router)
app.include_router(sales_tax_router)
app.include_router(page_guides_router)
app.include_router(setup_guide_router)
app.add_middleware(RequestId)
if settings.cors_origins:
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Content-Type"], allow_credentials=True)
