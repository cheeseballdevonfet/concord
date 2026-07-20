"""URL configuration for concord.

/admin and /api are Django's own. EVERYTHING ELSE falls through to the built
React SPA's index.html (history-API deep links like /payouts or /audit must
render the app, not a Django 404). WhiteNoise already serves the SPA's real
files (assets, favicon, index at "/") via WHITENOISE_ROOT before URL routing
runs, so this catch-all only ever sees virtual SPA routes. When the frontend
has not been built (common locally - the Vite dev server owns dev), it returns
a plain 404 explaining that, never a misleading blank app.
"""
from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, HttpResponseNotFound
from django.urls import include, path, re_path


def spa_index(request, unmatched=''):
    index = settings.FRONTEND_DIST / 'index.html'
    if index.exists():
        return FileResponse(open(index, 'rb'), content_type='text/html')
    return HttpResponseNotFound(
        'Concord frontend is not built. Run `npm run build` in frontend/ '
        '(production) or use the Vite dev server (local dev).')


urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('core.urls')),
    re_path(r'^(?P<unmatched>(?!admin/|api/|static/).*)$', spa_index),
]
