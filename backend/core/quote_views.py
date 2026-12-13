"""GRID-API-1: the HTTP surface of the commission-estimate API.

TWO KINDS OF CALLER, KEPT APART.
  * The Beyond platform's SERVER, with an API key (X-API-Key, or
    Authorization: Bearer). It reaches /quote/estimate/ and
    /quote/reference/ and nothing else in Concord. A key is not a login:
    session-only views never see it.
  * BeyondSure STAFF, signed in. They reach the preview, the Beyond lead
    check and the key screen. Making or revoking a key is Admin only.

A partner-portal login reaches none of this (the route sweep in
tests_portal proves it for every route).

Pricing is core.quote_api; it calls the frozen engine and writes nothing.
"""
import datetime

from django.utils import timezone
from rest_framework import status
from rest_framework.authentication import (BaseAuthentication,
                                           SessionAuthentication)
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.parsers import JSONParser
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from core import api_clients, beyond_leads, models, permissions, quote_api

KEY_HEADER = 'X-API-Key'


class ApiClientUser:
    """What request.user is for a call made with an API key. Not a staff
    account: it has no role, no partner and no session."""
    is_authenticated = True
    is_active = True
    is_staff = False
    is_superuser = False
    role = None
    partner_id = None
    pk = None

    def __init__(self, client):
        self.client = client

    def get_username(self):
        return 'api:%s' % self.client.name


class ApiKeyAuthentication(BaseAuthentication):
    """X-API-Key: <key>, or Authorization: Bearer <key>. No key -> not
    this scheme (None). A key that is wrong or revoked -> 401."""

    def authenticate_header(self, request):
        return 'Bearer realm="concord-quote-api"'

    def authenticate(self, request):
        key = request.META.get('HTTP_X_API_KEY', '').strip()
        if not key:
            header = request.META.get('HTTP_AUTHORIZATION', '')
            scheme, _sep, value = header.partition(' ')
            if scheme.lower() == 'bearer':
                key = value.strip()
        if not key:
            return None
        client = api_clients.authenticate(key)
        if client is None:
            raise AuthenticationFailed('The API key is not valid.')
        return ApiClientUser(client), client


class IsApiClient(BasePermission):
    message = 'Send your API key in the X-API-Key header.'

    def has_permission(self, request, view):
        return isinstance(request.auth, models.ApiClient)


class IsApiClientOrStaff(BasePermission):
    message = 'Send your API key in the X-API-Key header.'

    def has_permission(self, request, view):
        if isinstance(request.auth, models.ApiClient):
            return True
        return permissions.InternalSurface().has_permission(request, view)


class ApiClientRateThrottle(SimpleRateThrottle):
    """Calls per minute, per key. The limit is the key's own."""
    scope = 'quote_api'
    rate = '120/min'

    def get_cache_key(self, request, view):
        client = request.auth
        if not isinstance(client, models.ApiClient):
            return None
        return 'throttle_quote_api_%s' % client.pk

    def allow_request(self, request, view):
        client = request.auth
        if isinstance(client, models.ApiClient):
            self.num_requests = client.rate_limit_per_min
            self.duration = 60
        return super().allow_request(request, view)


def _quotes_from(body):
    """(payloads, is_batch, error). One quote is a JSON object; a batch is
    {"quotes": [...]} of up to MAX_BATCH."""
    if not isinstance(body, dict):
        return None, False, 'Send a JSON object.'
    if 'quotes' not in body:
        return [body], False, None
    quotes = body['quotes']
    if not isinstance(quotes, list) or not quotes:
        return None, True, '"quotes" must be a list with at least one quote.'
    if len(quotes) > quote_api.MAX_BATCH:
        return None, True, ('At most %d quotes in one call.'
                            % quote_api.MAX_BATCH)
    return quotes, True, None


def _answer(body, show_detail, invalid_status=status.HTTP_400_BAD_REQUEST):
    payloads, is_batch, error = _quotes_from(body)
    if error:
        return None, Response({'detail': error},
                              status=status.HTTP_400_BAD_REQUEST)
    answers = quote_api.estimate_many(payloads, show_detail=show_detail)
    if is_batch:
        return answers, Response({'count': len(answers), 'results': answers})
    answer = answers[0]
    code = (invalid_status
            if answer['status'] == quote_api.INVALID else status.HTTP_200_OK)
    return answers, Response(answer, status=code)


class QuoteEstimateView(APIView):
    """POST one quote, or {"quotes": [...]}. API key only."""
    authentication_classes = [ApiKeyAuthentication]
    permission_classes = [IsApiClient]
    throttle_classes = [ApiClientRateThrottle]
    parser_classes = [JSONParser]

    def post(self, request):
        client = request.auth
        answers, response = _answer(request.data, client.include_detail)
        api_clients.record_usage(client, answers or [])
        return response


class QuoteReferenceView(APIView):
    """GET the fields and the accepted values. API key or staff."""
    authentication_classes = [ApiKeyAuthentication, SessionAuthentication]
    permission_classes = [IsApiClientOrStaff]

    def get(self, request):
        return Response(quote_api.reference())


class QuotePreviewView(APIView):
    """POST a quote as staff and see the answer WITH its provenance (the
    grid cell, the rules applied, the engine's own hold reason). Read-only;
    the same pricing the key holders get. An unreadable quote is answered
    200 with status INVALID, so the screen can show each field's error."""
    parser_classes = [JSONParser]

    def post(self, request):
        _answers, response = _answer(request.data, True,
                                     invalid_status=status.HTTP_200_OK)
        return response


def _parse_day(value, default):
    if not value:
        return default
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


class BeyondLeadsView(APIView):
    """GET ?from=&upto=&page= -> one page of the Beyond platform's leads,
    each with the estimate it would get. Staff only, read-only, nothing
    stored, no customer detail in the answer."""

    def get(self, request):
        if not beyond_leads.is_configured():
            return Response({'configured': False, 'rows': [],
                             'detail': 'The Beyond API token is not set '
                                       'up on this server.'})
        today = timezone.localdate()
        day_from = _parse_day(request.query_params.get('from'),
                              today - datetime.timedelta(days=6))
        day_upto = _parse_day(request.query_params.get('upto'), today)
        if day_from is None or day_upto is None or day_from > day_upto:
            return Response({'detail': 'from and upto must be dates, '
                                       'YYYY-MM-DD, from first.'},
                            status=status.HTTP_400_BAD_REQUEST)
        if (day_upto - day_from).days > 92:
            return Response({'detail': 'Pick a range of at most 3 months.'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            page = max(1, int(request.query_params.get('page', '1')))
        except ValueError:
            page = 1
        try:
            leads, pagination = beyond_leads.fetch_leads(
                day_from, day_upto, page)
        except beyond_leads.BeyondError as exc:
            return Response({'configured': True, 'rows': [],
                             'detail': str(exc)},
                            status=status.HTTP_502_BAD_GATEWAY)
        rows = []
        counts = {'priced': 0, 'not_available': 0, 'not_ready': 0}
        for lead in leads:
            row = beyond_leads.summary(lead)
            quote, why = beyond_leads.to_quote(lead)
            if quote is None:
                row['estimate'] = None
                row['not_ready'] = why
                counts['not_ready'] += 1
            else:
                row['request'] = quote
                row['estimate'] = quote_api.estimate(quote, show_detail=True)
                if row['estimate']['status'] == quote_api.OK:
                    counts['priced'] += 1
                else:
                    counts['not_available'] += 1
            rows.append(row)
        return Response({
            'configured': True,
            'from': day_from.isoformat(),
            'upto': day_upto.isoformat(),
            'page': page,
            'last_page': pagination.get('last_page'),
            'total': pagination.get('total'),
            'counts': counts,
            'rows': rows,
        })


def _clients_payload(user):
    return {'clients': api_clients.list_rows(),
            'can_admin': api_clients.can_admin(user),
            'key_header': KEY_HEADER}


class ApiClientListView(APIView):
    """GET the keys (never the key itself). POST {name, rate_limit_per_min,
    include_detail} makes one and returns the key ONCE. Admin only."""
    parser_classes = [JSONParser]

    def get(self, request):
        if not api_clients.can_admin(request.user):
            return Response({'detail': 'Only Admin may see API keys.'},
                            status=status.HTTP_403_FORBIDDEN)
        return Response(_clients_payload(request.user))

    def post(self, request):
        if not api_clients.can_admin(request.user):
            return Response({'detail': 'Only Admin may make an API key.'},
                            status=status.HTTP_403_FORBIDDEN)
        body = request.data if isinstance(request.data, dict) else {}
        try:
            client, key = api_clients.create(
                body.get('name'), request.user,
                rate_limit_per_min=body.get('rate_limit_per_min', 120),
                include_detail=body.get('include_detail', False))
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        payload = _clients_payload(request.user)
        payload['created'] = {'id': client.pk, 'name': client.name,
                              'key': key}
        return Response(payload, status=status.HTTP_201_CREATED)


class ApiClientRevokeView(APIView):
    """POST -> revoke a key for good. Admin only."""

    def post(self, request, pk):
        if not api_clients.can_admin(request.user):
            return Response({'detail': 'Only Admin may revoke an API key.'},
                            status=status.HTTP_403_FORBIDDEN)
        client = models.ApiClient.objects.filter(pk=pk).first()
        if client is None:
            return Response({'detail': 'No such API key.'},
                            status=status.HTTP_404_NOT_FOUND)
        api_clients.revoke(client, request.user)
        return Response(_clients_payload(request.user))
