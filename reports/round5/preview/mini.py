from fastapi import FastAPI; from prepzy_check.site_routes import site_router
app=FastAPI(); app.include_router(site_router)
