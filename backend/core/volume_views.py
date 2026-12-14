"""VOLUME-GRIDS-1: the API of the Volume Slabs screen.

  GET  /api/volume-slabs/?month=YYYY-MM[&all=1]   any internal role reads
  POST /api/volume-slabs/settings/                Finance / Admin set a value

The views hold no rule: volume_slabs measures, names the slab and words every
refusal. Nothing here computes or changes a payout.
"""
import datetime

from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core import volume_slabs


def _month(value):
    """'2026-11' or '2026-11-01' -> the first of that month, else None."""
    text = str(value or '').strip()
    try:
        parts = text.split('-')
        return datetime.date(int(parts[0]), int(parts[1]), 1)
    except (ValueError, IndexError):
        return None


def _payload(user, month, volume_only):
    body = volume_slabs.month_view(month, volume_only=volume_only)
    body['can_edit'] = volume_slabs.can_edit_volume_config(user)
    body['volume_only'] = volume_only
    return body


def _volume_only(request):
    return str(request.query_params.get('all') or '') not in ('1', 'true')


class VolumeSlabsView(APIView):
    """GET ?month=YYYY-MM -> every volume partner's month: the fresh premium
    with each insurer, the slab it earns, the slab the grid is read at and
    the conditions. ?all=1 shows every partner (what each would earn)."""

    def get(self, request):
        raw = request.query_params.get('month')
        month = _month(raw) if raw else timezone.now().date().replace(day=1)
        if month is None:
            return Response({'detail': 'month must be YYYY-MM.'},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(_payload(request.user, month, _volume_only(request)))


class VolumeSettingAppendView(APIView):
    """POST {key, value, effective_month, note} -> append one volume setting
    (append-only; a later month supersedes at read time). Finance / Admin
    only; audited (volume_config_created)."""

    def post(self, request):
        if not volume_slabs.can_edit_volume_config(request.user):
            return Response(
                {'detail': 'Only Finance and Admin may change a volume '
                           'setting.'},
                status=status.HTTP_403_FORBIDDEN)
        data = request.data
        try:
            effective_month = datetime.date.fromisoformat(
                str(data.get('effective_month') or '').strip())
        except ValueError:
            effective_month = None
        if effective_month is None or effective_month.day != 1:
            return Response(
                {'detail': 'effective_month must be a date (YYYY-MM-DD), '
                           'the first of the month.'},
                status=status.HTTP_400_BAD_REQUEST)
        try:
            volume_slabs.append_config(
                key=data.get('key', ''), value=data.get('value'),
                effective_month=effective_month, actor=request.user,
                note=str(data.get('note') or '').strip())
        except (ValueError, ArithmeticError) as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        month = _month(request.query_params.get('month')) or effective_month
        return Response(_payload(request.user, month, _volume_only(request)),
                        status=status.HTTP_201_CREATED)
