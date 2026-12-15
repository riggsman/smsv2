"""On-demand school documents: admission letters, certificates, report cards,
transcripts, invoices and receipts.

Every document is rendered in memory with reportlab and streamed to the
client. Nothing is written to disk and no generated file is stored; a QR code
on each document links to a signed verification page that re-checks the facts
against the database.
"""
