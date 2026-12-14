from django.urls import path

from core import hier_views, quote_views, views, volume_views

urlpatterns = [
    path('health/', views.HealthView.as_view(), name='health'),

    # Session auth (S6 UI substrate) + read-only calc config
    path('auth/me/', views.AuthMeView.as_view(), name='auth-me'),
    path('auth/login/', views.AuthLoginView.as_view(), name='auth-login'),
    path('auth/logout/', views.AuthLogoutView.as_view(), name='auth-logout'),
    path('config/', views.ConfigView.as_view(), name='config'),
    path('config/history/', views.CalcConfigHistoryView.as_view(),
         name='config-history'),
    path('config/append/', views.CalcConfigAppendView.as_view(),
         name='config-append'),
    # OPERABILITY-1 slice A (s107 follow-on 20): the two config stores that
    # had audited services and no API. Same shape as calc config.
    path('recon/config/', views.ReconConfigView.as_view(),
         name='recon-config'),
    path('recon/config/append/', views.ReconConfigAppendView.as_view(),
         name='recon-config-append'),
    path('documents/config/', views.DocumentConfigView.as_view(),
         name='document-config'),
    path('documents/config/append/',
         views.DocumentConfigAppendView.as_view(),
         name='document-config-append'),
    # OPERABILITY-1 slice B: the ENGINE's grid, read-only (the legacy
    # /grids/ routes below serve the flat table the engine does not read).
    path('grids/catalog/', views.GridCatalogView.as_view(),
         name='grid-catalog'),
    # OPERABILITY-1 slice C: the month load as a STAGED surface (lint ->
    # review -> DRAFT -> review -> ACTIVATE; each POST its own audited act).
    path('grids/loads/', views.GridLoadListView.as_view(),
         name='grid-load-list'),
    path('grids/loads/<int:pk>/', views.GridLoadDetailView.as_view(),
         name='grid-load-detail'),
    path('grids/loads/<int:pk>/draft/', views.GridLoadDraftView.as_view(),
         name='grid-load-draft'),
    path('grids/loads/<int:pk>/activate/',
         views.GridLoadActivateView.as_view(), name='grid-load-activate'),
    path('grids/loads/<int:pk>/abandon/',
         views.GridLoadAbandonView.as_view(), name='grid-load-abandon'),
    path('grids/catalog/versions/<int:pk>/',
         views.GridVersionDetailView.as_view(),
         name='grid-catalog-version'),

    # M1 - ingestion
    path('ingestion/upload/', views.IngestionUploadView.as_view(),
         name='ingestion-upload'),
    path('ingestion/batches/', views.IngestionBatchListView.as_view(),
         name='ingestion-batch-list'),
    path('ingestion/batches/<int:pk>/',
         views.IngestionBatchDetailView.as_view(), name='ingestion-batch'),
    path('ingestion/batches/<int:pk>/consolidate/',
         views.IngestionConsolidateView.as_view(),
         name='ingestion-consolidate'),
    path('ingestion/batches/<int:pk>/retire/',
         views.IngestionRetireView.as_view(),
         name='ingestion-retire'),
    path('ingestion/rows/<int:pk>/confirm-distinct/',
         views.IngestionRowConfirmDistinctView.as_view(),
         name='ingestion-row-confirm-distinct'),
    path('ingestion/batches/<int:pk>/revalidate/',
         views.IngestionRevalidateView.as_view(),
         name='ingestion-revalidate'),
    path('ingestion/templates/', views.SourceTemplateListView.as_view(),
         name='ingestion-templates'),
    # OPERABILITY-1 slice D: editing a layout as PROPOSE -> REVIEW -> APPLY
    # (the ensure_source_template --update-map refusal, as a reviewable act).
    path('ingestion/templates/sample/', views.TemplateSampleView.as_view(),
         name='template-sample'),
    path('ingestion/templates/proposals/',
         views.TemplateProposalListView.as_view(),
         name='template-proposal-list'),
    path('ingestion/templates/proposals/<int:pk>/',
         views.TemplateProposalDetailView.as_view(),
         name='template-proposal-detail'),
    path('ingestion/templates/proposals/<int:pk>/apply/',
         views.TemplateProposalApplyView.as_view(),
         name='template-proposal-apply'),
    path('ingestion/templates/proposals/<int:pk>/discard/',
         views.TemplateProposalDiscardView.as_view(),
         name='template-proposal-discard'),

    # M2 - referral grids
    path('grids/', views.GridListView.as_view(), name='grid-list'),
    path('grids/upload/', views.GridUploadView.as_view(), name='grid-upload'),
    path('grids/resolve/', views.RateResolvePreviewView.as_view(),
         name='grid-resolve'),

    # M3 output - Master Payout (read-only list + derivation detail)
    path('payouts/', views.PayoutListView.as_view(), name='payout-list'),
    # The calc-run trigger. Listed BEFORE payouts/<int:pk>/ for clarity;
    # 'run' could never match the int converter anyway.
    path('payouts/run/', views.PayoutRunView.as_view(), name='payout-run'),
    path('payouts/<int:pk>/', views.PayoutDetailView.as_view(),
         name='payout-detail'),
    path('payouts/<int:pk>/correct-premium/',
         views.PayoutCorrectPremiumView.as_view(),
         name='payout-correct-premium'),
    path('payouts/<int:pk>/unlink/',
         views.PayoutUnlinkView.as_view(),
         name='payout-unlink'),
    path('payouts/<int:pk>/confirm-hold/',
         views.PayoutHoldConfirmView.as_view(), name='payout-confirm-hold'),
    # REL-1: the renewal 50% hold - who meets the 30%, and the release.
    path('payouts/renewal-holds/', views.RenewalHoldsView.as_view(),
         name='renewal-holds'),
    path('payouts/renewal-holds/release/',
         views.RenewalHoldReleaseView.as_view(), name='renewal-hold-release'),
    path('payouts/renewal-holds/<int:partner_id>/',
         views.RenewalHoldDetailView.as_view(), name='renewal-hold-detail'),

    # Dashboard (read-only aggregate over the cycle's records + recon + approvals)
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),
    # OPEN-ON-MONTH-1: the cycles that hold a book; the shell opens on the
    # newest one.
    path('cycles/', views.CyclesView.as_view(), name='cycles'),

    # M4 - reconciliation
    path('recon/upload/', views.ReconciliationUploadView.as_view(),
         name='recon-upload'),
    path('recon/runs/', views.ReconciliationRunListView.as_view(),
         name='recon-run-list'),
    path('recon/runs/<int:pk>/', views.ReconciliationRunDetailView.as_view(),
         name='recon-run'),
    path('recon/holds/', views.HoldQueueView.as_view(), name='recon-holds'),
    path('recon/standing/', views.ReconStandingView.as_view(),
         name='recon-standing'),
    path('recon/uploads/', views.StatementUploadsView.as_view(),
         name='recon-uploads'),
    path('recon/uploads/<int:pk>/', views.StatementUploadDetailView.as_view(),
         name='recon-upload-detail'),
    path('recon/runs/<int:pk>/withdraw/',
         views.StatementWithdrawView.as_view(),
         name='recon-run-withdraw'),
    path('recon/statement-tracker/', views.StatementTrackerView.as_view(),
         name='recon-statement-tracker'),
    path('recon/no-statement/', views.ReconNoStatementView.as_view(),
         name='recon-no-statement'),
    path('recon/items/<int:pk>/release/',
         views.ReconciliationReleaseView.as_view(), name='recon-release'),
    path('recon/mappings/', views.MisMappingListCreateView.as_view(),
         name='recon-mappings'),
    path('recon/mappings/<int:pk>/', views.MisMappingUpdateView.as_view(),
         name='recon-mapping'),
    # DR-1b - insurer master (the read sources the mapping editor's picker;
    # POST create + the alias route are the master-onboarding writes -
    # Ops/Finance/Admin-gated, audited; a picker still never auto-creates)
    path('insurers/', views.InsurerListView.as_view(), name='insurer-list'),
    path('insurers/<int:pk>/aliases/',
         views.InsurerAliasCreateView.as_view(), name='insurer-alias-add'),
    path('insurers/<int:pk>/aliases/<int:alias_pk>/',
         views.InsurerAliasDeleteView.as_view(), name='insurer-alias-remove'),

    # M5 / M10 - approval workflow + audit
    path('approvals/overview/', views.ApprovalOverviewView.as_view(),
         name='approval-overview'),
    path('approvals/queue/', views.ApprovalQueueView.as_view(),
         name='approval-queue'),
    path('approvals/records/<int:pk>/submit/',
         views.ApprovalSubmitView.as_view(), name='approval-submit'),
    path('approvals/records/<int:pk>/history/',
         views.ApprovalHistoryView.as_view(), name='approval-history'),
    path('approvals/records/<int:pk>/decide/',
         views.ApprovalDecideView.as_view(), name='approval-decide'),

    # M10 - audit log (read-only, paginated, newest-first compliance timeline)
    path('audit/', views.AuditLogListView.as_view(), name='audit-list'),
    path('audit/export/', views.AuditLogExportView.as_view(),
         name='audit-export'),

    # Global top-bar search (U-1(iv); read-only)
    path('search/', views.SearchView.as_view(), name='search'),

    # M7 - Reports & MIS (U-9). Read-only report payloads + .xlsx exports
    # (K-2 internal artifacts). The master-payout export route is listed BEFORE
    # the generic <key> so it is never captured as a report key.
    path('reports/', views.ReportIndexView.as_view(), name='report-index'),
    path('reports/master-payout/export/',
         views.MasterPayoutExportView.as_view(), name='report-master-payout'),
    path('reports/<slug:key>/', views.ReportView.as_view(), name='report'),
    path('reports/<slug:key>/export/', views.ReportExportView.as_view(),
         name='report-export'),

    # M6 - Partner MIS & Invoices (U-10). Per-partner payout batches + the two
    # outbound documents + generate / stage-for-send (Finance/Admin; STAGED only,
    # no dispatch - seam (b)). The fixed 'send-log' route is listed BEFORE the
    # /partner/<id> routes so it is never captured as a partner segment.
    # PARTNER-PORTAL-1: the portal surface (PortalSurface-only views) and
    # the ops side of the partner-request queue.
    path('portal/summary/', views.PortalSummaryView.as_view(),
         name='portal-summary'),
    path('portal/document/', views.PortalDocumentView.as_view(),
         name='portal-document'),
    path('portal/adjustments/', views.PortalAdjustmentsView.as_view(),
         name='portal-adjustments'),
    path('portal/tickets/', views.PortalTicketView.as_view(),
         name='portal-tickets'),
    path('adjustments/tickets/', views.AdjustmentTicketListView.as_view(),
         name='adjustment-tickets'),
    path('adjustments/tickets/<int:pk>/resolve/',
         views.AdjustmentTicketResolveView.as_view(),
         name='adjustment-ticket-resolve'),

    path('invoices/', views.InvoiceIndexView.as_view(), name='invoice-index'),
    path('invoices/send-log/', views.InvoiceSendLogView.as_view(),
         name='invoice-send-log'),
    path('invoices/partner/<int:partner_id>/',
         views.InvoiceDetailView.as_view(), name='invoice-detail'),
    path('invoices/partner/<int:partner_id>/generate/',
         views.InvoiceGenerateView.as_view(), name='invoice-generate'),
    path('invoices/partner/<int:partner_id>/stage/',
         views.InvoiceStageView.as_view(), name='invoice-stage'),
    # Declared BEFORE the <slug:doc> catch-all below, exactly as generate/stage
    # are - otherwise 'withdraw' is swallowed as a document slug.
    path('invoices/partner/<int:partner_id>/withdraw/',
         views.InvoiceWithdrawView.as_view(), name='invoice-withdraw'),
    # SIGNED-INVOICE-1: also before the <slug:doc> catch-all, like withdraw.
    path('invoices/partner/<int:partner_id>/signed/',
         views.SignedInvoiceView.as_view(), name='invoice-signed'),
    path('invoices/partner/<int:partner_id>/<slug:doc>/',
         views.InvoiceDocumentView.as_view(), name='invoice-document'),
    path('invoices/partner/<int:partner_id>/<slug:doc>/export/',
         views.InvoiceDocumentExportView.as_view(), name='invoice-document-export'),

    # U-5 - partner master directory (read) + alias / slab writes (role-gated)
    path('partners/', views.PartnerListView.as_view(), name='partner-list'),
    path('partners/slabs/', views.PartnerSlabListView.as_view(),
         name='partner-slabs'),
    path('partners/<int:pk>/', views.PartnerDetailView.as_view(),
         name='partner-detail'),
    path('partners/<int:pk>/aliases/', views.PartnerAliasView.as_view(),
         name='partner-alias-add'),
    path('partners/<int:pk>/aliases/<int:alias_pk>/',
         views.PartnerAliasDeleteView.as_view(), name='partner-alias-delete'),
    path('partners/<int:pk>/payable/', views.PartnerPayableView.as_view(),
         name='partner-payable'),
    path('partners/<int:pk>/slab/', views.PartnerSlabAssignView.as_view(),
         name='partner-slab-assign'),
    # PARTNER-FIX-1 - correct a partner's name / code, merge a duplicate,
    # and the look-alike read Create partner checks before the press
    path('partners/lookalike/', views.PartnerLookalikeView.as_view(),
         name='partner-lookalike'),
    path('partners/<int:pk>/identity/', views.PartnerIdentityView.as_view(),
         name='partner-identity'),
    path('partners/<int:pk>/merge/', views.PartnerMergeView.as_view(),
         name='partner-merge'),

    # U-7 - Users & Roles (Admin-only: directory + derived permissions matrix +
    # audited activate/deactivate + role change)
    path('users/', views.UserListView.as_view(), name='user-list'),
    path('users/<int:pk>/active/', views.UserActiveView.as_view(),
         name='user-active'),
    path('users/<int:pk>/partner/', views.UserPartnerView.as_view(),
         name='user-partner'),
    path('users/<int:pk>/role/', views.UserRoleView.as_view(),
         name='user-role'),

    # U-8 - Notifications (in-app feed + send log; STAGED only, no dispatch -
    # seam (b)). Read + read/unread acknowledgement; any authenticated user.
    path('notifications/', views.NotificationListView.as_view(),
         name='notification-list'),
    path('notifications/read-all/', views.NotificationReadAllView.as_view(),
         name='notification-read-all'),
    path('notifications/<int:pk>/read/', views.NotificationReadView.as_view(),
         name='notification-read'),

    # DR-3 - Vendor / Partner sync (stage -> review -> commit). Staging never
    # touches the Partner master; commit is Finance/Admin-gated (the seam-(c)-
    # sensitive act when the payload is real). The fixed 'import' route is
    # listed BEFORE the <int:pk> routes for readability (an int converter
    # cannot capture it anyway).
    path('vendors/sync/', views.VendorSyncListView.as_view(),
         name='vendor-sync-list'),
    path('vendors/sync/import/', views.VendorSyncImportView.as_view(),
         name='vendor-sync-import'),
    path('vendors/sync/<int:pk>/', views.VendorSyncDetailView.as_view(),
         name='vendor-sync-batch'),
    path('vendors/sync/<int:pk>/commit/',
         views.VendorSyncCommitView.as_view(), name='vendor-sync-commit'),

    # GAP-S5a R1 (D-61) - cancellations and recoveries. The index is a read;
    # recording a cancellation is the closure write tier; settling / writing
    # off is the Finance tier (recoveries.RECOVERY_*_ROLES) - all audited.
    path('recoveries/', views.RecoveryIndexView.as_view(),
         name='recoveries-index'),
    path('recoveries/cancellations/', views.CancellationRecordView.as_view(),
         name='recoveries-record-cancellation'),
    path('recoveries/<int:pk>/settle-direct/',
         views.RecoverySettleDirectView.as_view(),
         name='recoveries-settle-direct'),
    path('recoveries/<int:pk>/write-off/',
         views.RecoveryWriteOffView.as_view(), name='recoveries-write-off'),
    # E5 - Payment / TDS / GST accounting ledger. The list is read-only (any
    # authenticated role); the record endpoints are Finance/Admin-gated
    # (ledger.LEDGER_EDIT_ROLES) and audited - they RECORD a fact, they
    # execute no payment (seam (b) uncrossed).
    path('ledger/', views.LedgerIndexView.as_view(), name='ledger-index'),
    path('ledger/batch/<int:pk>/payment/',
         views.LedgerRecordPaymentView.as_view(), name='ledger-record-payment'),
    path('ledger/batch/<int:pk>/payment/reset/',
         views.LedgerResetPaymentView.as_view(), name='ledger-reset-payment'),
    path('ledger/batch/<int:pk>/tds/',
         views.LedgerRecordTdsView.as_view(), name='ledger-record-tds'),
    path('ledger/batch/<int:pk>/gst/',
         views.LedgerRecordGstView.as_view(), name='ledger-record-gst'),
    # ADJ-1 (D-39) - partner adjustments: an amount owed outside any policy
    # row. View = every role; raise / sign / archive gated per action in the
    # service (adjustments.py) and audited; release is FAIL-CLOSED until the
    # advice prints the line. Nothing sends, nothing pays.
    path('adjustments/', views.AdjustmentIndexView.as_view(),
         name='adjustments-index'),
    path('adjustments/<int:pk>/', views.AdjustmentDetailView.as_view(),
         name='adjustments-detail'),
    path('adjustments/<int:pk>/submit/', views.AdjustmentSubmitView.as_view(),
         name='adjustments-submit'),
    path('adjustments/<int:pk>/decide/', views.AdjustmentDecideView.as_view(),
         name='adjustments-decide'),
    path('adjustments/<int:pk>/archive/', views.AdjustmentArchiveView.as_view(),
         name='adjustments-archive'),

    # GRID-API-1 (2026-12-14): the commission estimate for a quote. The
    # first two take an API KEY (the Beyond platform's server); the rest are
    # staff. Pricing is the frozen engine on an unsaved policy and writes
    # nothing. Making or revoking a key is Admin only, audited.
    path('quote/estimate/', quote_views.QuoteEstimateView.as_view(),
         name='quote-estimate'),
    path('quote/reference/', quote_views.QuoteReferenceView.as_view(),
         name='quote-reference'),
    path('quote/preview/', quote_views.QuotePreviewView.as_view(),
         name='quote-preview'),
    path('quote/beyond-leads/', quote_views.BeyondLeadsView.as_view(),
         name='quote-beyond-leads'),
    path('api-clients/', quote_views.ApiClientListView.as_view(),
         name='api-client-list'),
    path('api-clients/<int:pk>/revoke/',
         quote_views.ApiClientRevokeView.as_view(),
         name='api-client-revoke'),

    # HIER-1 (2026-12-14): a partner's own team and the split of its
    # commission down it. Staff routes name the partner; the portal routes
    # use the login's own partner; the member routes use the login's own
    # member. Nothing here prices or pays: it reads stored records.
    # VOLUME-GRIDS-1: each volume partner's month and the slab it earns.
    path('volume-slabs/', volume_views.VolumeSlabsView.as_view(),
         name='volume-slabs'),
    path('volume-slabs/settings/',
         volume_views.VolumeSettingAppendView.as_view(),
         name='volume-slabs-settings'),
    path('hierarchy/', hier_views.HierarchyIndexView.as_view(),
         name='hier-index'),
    path('hierarchy/team-template/',
         hier_views.HierarchyTemplateView.as_view(), name='hier-template'),
    path('hierarchy/rules/<int:rule_id>/',
         hier_views.StaffRuleView.as_view(), name='hier-rule'),
    path('hierarchy/rules/<int:rule_id>/decide/',
         hier_views.HierarchyRuleDecideView.as_view(),
         name='hier-rule-decide'),
    path('hierarchy/<int:partner_id>/',
         hier_views.StaffOverviewView.as_view(), name='hier-overview'),
    path('hierarchy/<int:partner_id>/model/',
         hier_views.HierarchyModelView.as_view(), name='hier-model'),
    path('hierarchy/<int:partner_id>/team/',
         hier_views.StaffTeamView.as_view(), name='hier-team'),
    path('hierarchy/<int:partner_id>/team/upload/',
         hier_views.StaffUploadView.as_view(), name='hier-team-upload'),
    path('hierarchy/<int:partner_id>/team/<int:member_id>/',
         hier_views.StaffMemberView.as_view(), name='hier-member'),
    path('hierarchy/<int:partner_id>/rules/',
         hier_views.StaffRulesView.as_view(), name='hier-rules'),
    path('hierarchy/<int:partner_id>/splits/',
         hier_views.StaffSplitsView.as_view(), name='hier-splits'),
    path('hierarchy/<int:partner_id>/splits/run/',
         hier_views.HierarchyRunView.as_view(), name='hier-run'),
    path('hierarchy/<int:partner_id>/logins/',
         hier_views.HierarchyLoginsView.as_view(), name='hier-logins'),
    path('hierarchy/<int:partner_id>/history/',
         hier_views.StaffHistoryView.as_view(), name='hier-history'),
    path('hierarchy/<int:partner_id>/export/<slug:slug>/',
         hier_views.StaffExportView.as_view(), name='hier-export'),

    path('portal/team/', hier_views.PortalOverviewView.as_view(),
         name='portal-team-overview'),
    path('portal/team/template/', hier_views.PortalTemplateView.as_view(),
         name='portal-team-template'),
    path('portal/team/members/', hier_views.PortalTeamView.as_view(),
         name='portal-team-members'),
    path('portal/team/members/upload/',
         hier_views.PortalUploadView.as_view(), name='portal-team-upload'),
    path('portal/team/members/<int:member_id>/',
         hier_views.PortalMemberView.as_view(), name='portal-team-member'),
    path('portal/team/rules/', hier_views.PortalRulesView.as_view(),
         name='portal-team-rules'),
    path('portal/team/rules/<int:rule_id>/',
         hier_views.PortalRuleView.as_view(), name='portal-team-rule'),
    path('portal/team/splits/', hier_views.PortalSplitsView.as_view(),
         name='portal-team-splits'),
    path('portal/team/history/', hier_views.PortalHistoryView.as_view(),
         name='portal-team-history'),
    path('portal/team/export/<slug:slug>/',
         hier_views.PortalExportView.as_view(), name='portal-team-export'),

    path('member/', hier_views.MemberOverviewView.as_view(),
         name='member-overview'),
    path('member/statement/', hier_views.MemberStatementView.as_view(),
         name='member-statement'),
    path('member/statement/export/', hier_views.MemberExportView.as_view(),
         name='member-export'),
]
