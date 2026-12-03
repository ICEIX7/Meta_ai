# Generic Office Automation: Stage 1 (v57)

NIVA now has a chat-scoped preparation workbench, opened with the Workflow icon
or `เตรียมงานกรอกข้อมูล`. It is not tied to a particular accounting program.

## Available

- Import UTF-8 CSV or XLSX, choose a sheet, and preview up to ten rows.
- Up to 2 MB, 500 records, 40 columns, and 2,000 characters per cell.
- Choose a record identifier, select source columns, name destination fields,
  and specify the desired website or desktop application.
- Flag every duplicate identifier, missing mapped values, and formula-like text.
- Reject Excel formulas/macros, dangerous XML, and oversized archive expansion.
- Preserve textual identifiers, numeric precision in CSV, and simple Excel zero
  formatting. Excel numeric cells already rounded by Excel cannot be recovered.
- Save mapped data only; unselected columns and original workbook bytes are not
  saved. Stored data remains local and can contain personal information: review
  the selected columns before saving, and delete plans when no longer needed.
- Reload and explicitly delete saved plans in the same chat. Repeated identical
  preparations reuse the same plan. This deduplication is NOT target-side
  idempotency or proof that a record has never been submitted externally.
- Deleting a chat through the chat picker first deletes its prepared batches;
  if that deletion cannot be confirmed, the chat is retained with an error.

Plans always report `prepared_not_executed`, `execution_available=false`, and
zero completed records. There is deliberately no execution endpoint or Run
button. User-selected target names and field names are data, not executable
instructions or selectors. No AI-generated code, shell, or target clicks run.

## Older Background Work

Background job summaries persist in a separate local SQLite journal. Only one
backend may own the journal. Jobs active at an unclean exit become
`needs_attention`; they are never replayed. The user must inspect the target
and explicitly acknowledge the uncertain job before starting another job in
that chat. Acknowledgement neither marks success nor resumes the old command.
Queued work must be persisted successfully before the runner is invoked.

The packaged app stores both databases under Electron userData/state, outside
versioned application bundles. CLI development defaults to backend/data.
Earlier releases had in-memory jobs only; there is no historical journal to
migrate. Existing secretary plans and ordinary chat functions are unchanged.

## Still Required For Real Filling

1. Target-specific adapters that discover stable fields and pin the correct
   browser tab/window or desktop document. Unsupported targets must stop.
2. A typed adapter contract for field types, transformations, file downloads,
   required fields, readback verification, and per-record checkpoints.
3. User-reviewed execution approval, additional approval for irreversible
   submission/payment, and target-side duplicate checks before each write.
4. Persist intent before a write and receipt after confirmed readback. On
   uncertain interruption, reconcile with the target rather than retry.
5. A bounded executor with pause/cancel, recovery, and representative tests
   against each supported website/app. Accessibility permissions alone do not
   establish support for every desktop application.

No claim of universal website/desktop execution, live microphone improvement,
or unattended operation during macOS sleep is made by this release.
