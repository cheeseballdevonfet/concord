"""Bounds for an .xlsx that arrived from outside (OPERABILITY-1 slice D).

An .xlsx is a zip. openpyxl unpacks it, so a small upload can expand to
gigabytes of XML and take the process down before a single validation rule
has run. Every surface that opens an uploaded workbook checks the ARCHIVE
first - member count, per-member unpacked size, total unpacked size - and
refuses on the declared sizes, without unpacking anything.

Pure bytes in, findings out: this module imports nothing from core, touches
no database and computes no money.

NOTE: `grid_month_load` carries the original copy of this guard with its own
caps (a monthly rate book is a different size class from a closure export,
and its constants are patched by name in its tests). When either changes,
change both - they are the same rule, deliberately parameterised rather than
shared through a single tuple of constants.
"""
import zipfile

# The whole workbook, unpacked. Generous for a real closure export (the
# client's largest is under 3 MB packed) and far under what would hurt.
MAX_UNCOMPRESSED_BYTES = 64 * 1024 * 1024
MAX_MEMBER_BYTES = 32 * 1024 * 1024
MAX_MEMBERS = 4000

UNREADABLE_ERRORS = (zipfile.BadZipFile, zipfile.LargeZipFile, KeyError,
                     ValueError, TypeError)


def archive_finding(data, filename, max_unpacked=None, max_member=None,
                    max_members=None):
    """None when the archive is safe to open, else a finding dict
    ({code, where, message}) saying which bound it broke. Reads only the zip
    DIRECTORY - nothing is unpacked to decide this.

    The caps resolve from the module at CALL time (not as default arguments,
    which bind once at import): a test that lowers a cap must actually lower
    it, or the guard it is checking never runs."""
    max_unpacked = MAX_UNCOMPRESSED_BYTES if max_unpacked is None else max_unpacked
    max_member = MAX_MEMBER_BYTES if max_member is None else max_member
    max_members = MAX_MEMBERS if max_members is None else max_members
    try:
        with zipfile.ZipFile(_buffer(data)) as zf:
            infos = zf.infolist()
    except UNREADABLE_ERRORS as exc:
        return {'code': 'book_unreadable', 'where': filename,
                'message': 'the file is not an .xlsx workbook (%s)'
                           % type(exc).__name__}
    if len(infos) > max_members:
        return {'code': 'book_too_many_members', 'where': filename,
                'message': 'the archive declares %d members (max %d) - '
                           'refused unopened' % (len(infos), max_members)}
    total = 0
    for info in infos:
        if info.file_size > max_member:
            return {'code': 'book_member_too_large', 'where': info.filename,
                    'message': 'one archive member unpacks to %d bytes (max '
                               '%d) - refused unopened'
                               % (info.file_size, max_member)}
        total += info.file_size
        if total > max_unpacked:
            return {'code': 'book_too_large', 'where': filename,
                    'message': 'the archive unpacks to more than %d bytes '
                               '(max %d) - refused unopened'
                               % (total, max_unpacked)}
    return None


def _buffer(data):
    import io
    return io.BytesIO(data)
