import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import {
  ApiService,
  ExportKind,
  ImportCommitResponse,
  ImportKind,
  ImportErrorRow,
  ImportPreviewResponse,
} from '../../core/api.service';

const IMPORT_KINDS: ImportKind[] = ['students', 'inventory', 'music'];
const EXPORT_KINDS: ExportKind[] = ['students', 'inventory', 'music', 'attendance', 'fees'];

@Component({
  selector: 'app-import-export',
  standalone: true,
  imports: [FormsModule],
  template: `
    <main class="mx-auto max-w-6xl px-6 py-10">
      <h1 class="text-3xl font-bold tracking-tight">Import / Export</h1>
      <p class="mt-2 text-slate-600">
        Bulk-load students, inventory, and music from CSV, or download current data as CSV.
      </p>

      @if (!api.isStaff()) {
        <p class="mt-8 rounded bg-amber-50 px-4 py-3 text-amber-800" role="status">
          Staff only \u2014 sign in as a director or assistant to import or export data.
        </p>
      } @else {
        <section class="mt-8 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" aria-label="Import CSV">
          <h2 class="text-xl font-semibold">Import</h2>
          <form class="mt-3 space-y-3" (ngSubmit)="preview()">
            <div class="grid gap-3 sm:grid-cols-2">
              <div>
                <label class="block text-sm font-medium" for="ie-kind">Kind</label>
                <select
                  id="ie-kind"
                  name="ieKind"
                  [(ngModel)]="kind"
                  (ngModelChange)="resetResults()"
                  class="mt-1 w-full rounded border border-slate-300 px-3 py-2"
                >
                  @for (option of importKinds; track option) {
                    <option [value]="option">{{ option }}</option>
                  }
                </select>
              </div>
              <div>
                <label class="block text-sm font-medium" for="ie-file">CSV file</label>
                <input
                  id="ie-file"
                  name="ieFile"
                  type="file"
                  accept=".csv,text/csv"
                  (change)="onFileSelected($event)"
                  class="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
            </div>
            <div class="flex gap-3">
              <button
                type="submit"
                [disabled]="!file() || busy()"
                class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50"
              >
                Preview
              </button>
              <button
                type="button"
                [disabled]="!previewResult() || busy()"
                (click)="commit()"
                class="rounded border border-slate-300 px-4 py-2 font-medium hover:bg-slate-50 disabled:opacity-50"
              >
                Commit {{ previewResult() ? '(' + previewResult()!.valid_rows + ' valid rows)' : '' }}
              </button>
            </div>
          </form>

          @if (error()) {
            <p class="mt-4 rounded bg-red-50 px-4 py-3 text-red-700" role="alert">{{ error() }}</p>
          }
          @if (notice()) {
            <p class="mt-4 rounded bg-emerald-50 px-4 py-3 text-emerald-800" role="status">{{ notice() }}</p>
          }

          @if (previewResult(); as result) {
            <div class="mt-6 border-t border-slate-100 pt-4">
              <h3 class="font-semibold">Preview \u2014 {{ result.kind }}</h3>
              <p class="mt-1 text-sm text-slate-600">
                {{ result.total_rows }} data rows \u00b7 {{ result.valid_rows }} valid \u00b7
                {{ result.error_count }} error{{ result.error_count === 1 ? '' : 's' }}
                @if (result.school) { \u00b7 school #{{ result.school }} }
              </p>

              @if (result.errors.length) {
                <div class="mt-3 overflow-x-auto">
                  <table class="min-w-full text-sm">
                    <thead>
                      <tr class="border-b border-slate-200 text-left text-slate-500">
                        <th class="py-1 pr-4 font-medium">Row</th>
                        <th class="py-1 pr-4 font-medium">Field</th>
                        <th class="py-1 pr-4 font-medium">Value</th>
                        <th class="py-1 font-medium">Message</th>
                      </tr>
                    </thead>
                    <tbody>
                      @for (err of result.errors; track err.row + '-' + err.field) {
                        <tr class="border-b border-slate-100">
                          <td class="py-1 pr-4">{{ err.row }}</td>
                          <td class="py-1 pr-4">{{ err.field }}</td>
                          <td class="py-1 pr-4 text-slate-600">{{ err.value ?? '' }}</td>
                          <td class="py-1 text-red-700">{{ err.message }}</td>
                        </tr>
                      }
                    </tbody>
                  </table>
                </div>
              }

              @if (result.preview.length) {
                <p class="mt-4 text-sm font-medium">
                  First {{ result.preview.length }} valid row{{ result.preview.length === 1 ? '' : 's' }} (normalized):
                </p>
                <div class="mt-2 overflow-x-auto">
                  <table class="min-w-full text-sm">
                    <thead>
                      <tr class="border-b border-slate-200 text-left text-slate-500">
                        @for (column of previewColumns(result); track column) {
                          <th class="py-1 pr-4 font-medium">{{ column }}</th>
                        }
                      </tr>
                    </thead>
                    <tbody>
                      @for (row of result.preview; track $index) {
                        <tr class="border-b border-slate-100">
                          @for (column of previewColumns(result); track column) {
                            <td class="py-1 pr-4 text-slate-700">{{ formatCell(row[column]) }}</td>
                          }
                        </tr>
                      }
                    </tbody>
                  </table>
                </div>
              } @else {
                <p class="mt-4 text-sm text-slate-500">No valid rows to preview.</p>
              }
            </div>
          }

          @if (commitResult(); as result) {
            <div class="mt-6 border-t border-slate-100 pt-4">
              <h3 class="font-semibold">Commit result \u2014 {{ result.kind }}</h3>
              <p class="mt-1 text-sm text-slate-600">
                {{ result.total_rows }} rows processed \u00b7 {{ result.created }} created \u00b7
                {{ result.updated }} updated \u00b7 {{ result.skipped }} skipped
              </p>
              @if (result.errors.length) {
                <p class="mt-2 text-sm text-slate-600">
                  {{ result.errors.length }} error{{ result.errors.length === 1 ? '' : 's' }} (see preview above for details).
                </p>
              }
            </div>
          }
        </section>

        <section class="mt-8 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" aria-label="Export CSV">
          <h2 class="text-xl font-semibold">Export</h2>
          <p class="mt-1 text-sm text-slate-600">
            Downloads a CSV for your school. Attendance and fees exports include the current paid/balance figures.
          </p>
          <div class="mt-3 flex flex-wrap gap-3">
            @for (option of exportKinds; track option) {
              <button
                type="button"
                [disabled]="exporting() === option"
                (click)="export(option)"
                class="rounded border border-slate-300 px-4 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-50"
              >
                {{ exporting() === option ? 'Exporting\u2026' : 'Export ' + option }}
              </button>
            }
          </div>
        </section>
      }
    </main>
  `,
})
export class ImportExportComponent {
  protected readonly api = inject(ApiService);

  protected readonly importKinds = IMPORT_KINDS;
  protected readonly exportKinds = EXPORT_KINDS;

  protected kind: ImportKind = 'students';
  protected readonly file = signal<File | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly previewResult = signal<ImportPreviewResponse | null>(null);
  protected readonly commitResult = signal<ImportCommitResponse | null>(null);
  protected readonly exporting = signal<ExportKind | null>(null);

  protected onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.file.set(input.files && input.files.length ? input.files[0] : null);
    this.resetResults();
  }

  protected resetResults(): void {
    this.previewResult.set(null);
    this.commitResult.set(null);
    this.error.set(null);
    this.notice.set(null);
  }

  protected preview(): void {
    const file = this.file();
    if (!file) return;
    this.busy.set(true);
    this.error.set(null);
    this.notice.set(null);
    this.commitResult.set(null);
    this.api.importExportPreview(this.kind, file).subscribe({
      next: (result) => {
        this.previewResult.set(result);
        this.busy.set(false);
      },
      error: () => {
        this.error.set('Preview failed. Check the file and try again.');
        this.previewResult.set(null);
        this.busy.set(false);
      },
    });
  }

  protected commit(): void {
    const file = this.file();
    const result = this.previewResult();
    if (!file || !result) return;
    const confirmed = window.confirm(
      `Commit ${result.valid_rows} valid ${this.kind} row(s)? ` +
        `Matching records will be updated. This cannot be undone.`,
    );
    if (!confirmed) return;
    this.busy.set(true);
    this.error.set(null);
    this.api.importExportCommit(this.kind, file).subscribe({
      next: (committed) => {
        this.commitResult.set(committed);
        this.notice.set(
          `Committed: ${committed.created} created, ${committed.updated} updated, ${committed.skipped} skipped.`,
        );
        this.busy.set(false);
      },
      error: () => {
        this.error.set('Commit failed. No rows were written.');
        this.busy.set(false);
      },
    });
  }

  protected export(kind: ExportKind): void {
    this.exporting.set(kind);
    this.error.set(null);
    this.api.exportCsv(kind).subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download = `caesura-${kind}.csv`;
        anchor.click();
        URL.revokeObjectURL(url);
        this.exporting.set(null);
        this.notice.set(`Exported ${kind} as caesura-${kind}.csv.`);
      },
      error: () => {
        this.error.set(`Export of ${kind} failed.`);
        this.exporting.set(null);
      },
    });
  }

  protected previewColumns(result: ImportPreviewResponse): string[] {
    const columns = new Set<string>();
    for (const row of result.preview) {
      for (const key of Object.keys(row)) columns.add(key);
    }
    return [...columns];
  }

  protected formatCell(value: unknown): string {
    if (value === null || value === undefined || value === '') return '\u2014';
    return String(value);
  }
}