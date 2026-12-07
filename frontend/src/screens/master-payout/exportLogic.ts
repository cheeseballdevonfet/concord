// EXPORT-MP-1 (2026-12-07): the Export button on the Master Payout screen.
// It was a disabled placeholder ("coming in a later sprint") while the same
// file was already built for the Reports screen. The SERVER builds the file
// (reports_export.build_master_payout_xlsx - the A1b 36-column contract; a
// held figure exports the HOLD marker, never a number). This module only
// names the file and words the button and a failure.

/** The name the downloaded file is saved under. */
export function masterExportFilename(cycle: string): string {
  return `concord-master-payout-${cycle}.xlsx`;
}

/** The button's tooltip: the file is the whole month, not the filtered view. */
export const EXPORT_TITLE = 'Download the whole Master Payout sheet for this '
  + 'month (.xlsx). It has every record, whatever the filters show.';

/** A failure in the server's words when it gave any, else a plain line. */
export function exportFailure(serverMessage: string | null): string {
  const said = (serverMessage ?? '').trim();
  return said !== '' ? said
    : 'Could not export the Master Payout sheet. Try again.';
}
