import { Component, inject, OnInit, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { forkJoin } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { Event as MusicEvent, EventsService } from '../../core/events.service';
import {
  MusicPart,
  MusicSelection,
  MusicService,
  Setlist,
  SetlistItem,
} from '../../core/music.service';

@Component({
  selector: 'app-music',
  standalone: true,
  imports: [DatePipe, FormsModule],
  template: `
    <main class="mx-auto max-w-6xl px-6 py-10">
      <h1 class="text-3xl font-bold tracking-tight">Music Library</h1>
      <p class="mt-2 text-slate-600">Selections, parts, and setlists with PDF score attachments.</p>
      @if (loading()) {
        <p class="mt-8 text-slate-500">Loading music\u2026</p>
      } @else if (error()) {
        <p class="mt-8 rounded bg-red-50 px-4 py-3 text-red-700" role="alert">{{ error() }}</p>
      } @else {
        @if (notice()) {
          <p class="mt-6 rounded bg-emerald-50 px-4 py-3 text-emerald-800" role="status">{{ notice() }}</p>
        }
        @if (api.isStaff()) {
          <section class="mt-8 grid gap-8 lg:grid-cols-2">
            <div class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm" aria-label="Add selection">
              <h2 class="text-xl font-semibold">Add selection</h2>
              <form class="mt-3 space-y-3" (ngSubmit)="createSelection()">
                <div><label class="block text-sm font-medium" for="sel-title">Title</label>
                  <input id="sel-title" name="selTitle" type="text" required [(ngModel)]="selectionForm.title" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                <div><label class="block text-sm font-medium" for="sel-composer">Composer</label>
                  <input id="sel-composer" name="selComposer" type="text" [(ngModel)]="selectionForm.composer" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                <div class="grid grid-cols-2 gap-3">
                  <div><label class="block text-sm font-medium" for="sel-grade">Grade level</label>
                    <input id="sel-grade" name="selGrade" type="number" step="0.1" min="0" [(ngModel)]="selectionForm.gradeLevel" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                  <div><label class="block text-sm font-medium" for="sel-duration">Duration (seconds)</label>
                    <input id="sel-duration" name="selDuration" type="number" min="0" [(ngModel)]="selectionForm.durationSeconds" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                </div>
                <div><label class="block text-sm font-medium" for="sel-publisher">Publisher</label>
                  <input id="sel-publisher" name="selPublisher" type="text" [(ngModel)]="selectionForm.publisher" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                <div><label class="block text-sm font-medium" for="sel-location">Storage location</label>
                  <input id="sel-location" name="selLocation" type="text" [(ngModel)]="selectionForm.storageLocation" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Add selection</button>
              </form>
            </div>
            <div class="space-y-8">
              <div class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm" aria-label="Add part">
                <h2 class="text-xl font-semibold">Add part</h2>
                <form class="mt-3 space-y-3" (ngSubmit)="createPart()">
                  <div><label class="block text-sm font-medium" for="part-selection">Selection</label>
                    <select id="part-selection" name="partSelectionId" required [(ngModel)]="partForm.selectionId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                      <option value="">Select a selection\u2026</option>
                      @for (selection of selections(); track selection.id) { <option [value]="selection.id">{{ selection.title }}</option> }
                    </select></div>
                  <div><label class="block text-sm font-medium" for="part-instrument">Instrument</label>
                    <input id="part-instrument" name="partInstrument" type="text" required [(ngModel)]="partForm.instrument" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                  <div class="grid grid-cols-2 gap-3">
                    <div><label class="block text-sm font-medium" for="part-copies">Copies</label>
                      <input id="part-copies" name="partCopies" type="number" min="1" [(ngModel)]="partForm.copies" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                    <div><label class="block text-sm font-medium" for="part-location">Location</label>
                      <input id="part-location" name="partLocation" type="text" [(ngModel)]="partForm.location" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                  </div>
                  <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Add part</button>
                </form>
              </div>
              <div class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm" aria-label="Build setlist">
                <h2 class="text-xl font-semibold">Build setlist</h2>
                <form class="mt-3 space-y-3" (ngSubmit)="createSetlist()">
                  <div><label class="block text-sm font-medium" for="set-event">Event</label>
                    <select id="set-event" name="setlistEventId" required [(ngModel)]="setlistForm.eventId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                      <option value="">Select an event\u2026</option>
                      @for (event of events(); track event.id) { <option [value]="event.id">{{ event.title }} ({{ event.starts_at | date: 'mediumDate' }})</option> }
                    </select></div>
                  <div><label class="block text-sm font-medium" for="set-title">Setlist title</label>
                    <input id="set-title" name="setlistTitle" type="text" required [(ngModel)]="setlistForm.title" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                  <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Create setlist</button>
                </form>
                <form class="mt-5 space-y-3 border-t border-slate-100 pt-4" (ngSubmit)="addSetlistItem()">
                  <div><label class="block text-sm font-medium" for="item-setlist">Setlist</label>
                    <select id="item-setlist" name="itemSetlistId" required [(ngModel)]="itemForm.setlistId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                      <option value="">Select a setlist\u2026</option>
                      @for (setlist of setlists(); track setlist.id) { <option [value]="setlist.id">{{ setlist.event_title }}: {{ setlist.title }}</option> }
                    </select></div>
                  <div><label class="block text-sm font-medium" for="item-selection">Selection</label>
                    <select id="item-selection" name="itemSelectionId" required [(ngModel)]="itemForm.selectionId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                      <option value="">Select a selection\u2026</option>
                      @for (selection of selections(); track selection.id) { <option [value]="selection.id">{{ selection.title }}</option> }
                    </select></div>
                  <div><label class="block text-sm font-medium" for="item-order">Position</label>
                    <input id="item-order" name="itemOrder" type="number" min="1" [(ngModel)]="itemForm.order" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                  <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Add to setlist</button>
                </form>
              </div>
            </div>
          </section>
        }
        <section class="mt-8" aria-label="Selections">
          <h2 class="text-xl font-semibold">Selections ({{ selections().length }})</h2>
          <ul class="mt-3 space-y-3">
            @for (selection of selections(); track selection.id) {
              <li class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
                <p class="font-semibold">{{ selection.title }}@if (selection.composer) { <span class="font-normal text-slate-600"> \u2014 {{ selection.composer }}</span> }</p>
                <p class="mt-1 text-sm text-slate-600">@if (selection.grade_level) { Grade {{ selection.grade_level }} \u00b7 }@if (selection.duration_seconds) { {{ selection.duration_seconds }}s \u00b7 }@if (selection.publisher) { {{ selection.publisher }} \u00b7 }{{ selection.part_count }} parts@if (selection.storage_location) { \u00b7 {{ selection.storage_location }} }</p>
                @if (selection.pdf_url) {
                  <p class="mt-1 text-sm">PDF attached: <a [href]="selection.pdf_url" class="text-blue-700 underline">{{ selection.pdf_filename }}</a> (<a [href]="selection.pdf_url" class="text-blue-700 underline" download>Download</a>)</p>
                }
                @if (api.isStaff()) {
                  <div class="mt-2">
                    <label class="block text-xs font-medium text-slate-500" [for]="'pdf-' + selection.id">Attach PDF</label>
                    <input [id]="'pdf-' + selection.id" type="file" accept=".pdf" [disabled]="uploadingPdf()" (change)="attachPdf(selection.id, $event)" class="mt-1 block text-sm" />
                  </div>
                }
                @if (selection.parts.length) {
                  <ul class="mt-2 flex flex-wrap gap-2 text-sm">
                    @for (part of selection.parts; track part.id) {
                      <li class="rounded-full bg-slate-100 px-3 py-1">{{ part.instrument }} \u00d7{{ part.copies }}@if (part.location) { \u00b7 {{ part.location }} }</li>
                    }
                  </ul>
                }
              </li>
            } @empty { <li class="text-slate-500">No selections yet.</li> }
          </ul>
        </section>
        <section class="mt-8" aria-label="Setlists">
          <h2 class="text-xl font-semibold">Setlists ({{ setlists().length }})</h2>
          <ul class="mt-3 space-y-3">
            @for (setlist of setlists(); track setlist.id) {
              <li class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
                <p class="font-semibold">{{ setlist.event_title }}: {{ setlist.title }} <span class="font-normal text-slate-500">({{ setlist.item_count }} items)</span></p>
                <ol class="mt-2 list-decimal space-y-1 pl-5 text-sm text-slate-700">
                  @for (item of itemsFor(setlist.id); track item.id) { <li>{{ item.selection_title }}@if (item.notes) { \u2014 {{ item.notes }} }</li> }
                </ol>
              </li>
            } @empty { <li class="text-slate-500">No setlists yet.</li> }
          </ul>
        </section>
      }
    </main>
  `,
})
export class MusicComponent implements OnInit {
  protected readonly api = inject(ApiService);
  private readonly musicService = inject(MusicService);
  private readonly eventsService = inject(EventsService);

  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly submitting = signal(false);
  protected readonly uploadingPdf = signal(false);
  protected readonly selections = signal<MusicSelection[]>([]);
  protected readonly setlists = signal<Setlist[]>([]);
  protected readonly setlistItems = signal<SetlistItem[]>([]);
  protected readonly events = signal<MusicEvent[]>([]);

  protected readonly selectionForm = {
    title: '', composer: '', gradeLevel: '' as string | number, durationSeconds: '' as string | number,
    publisher: '', storageLocation: '',
  };
  protected readonly partForm = { selectionId: '', instrument: '', copies: 1, location: '' };
  protected readonly setlistForm = { eventId: '', title: '' };
  protected readonly itemForm = { setlistId: '', selectionId: '', order: 1 };

  ngOnInit(): void {
    forkJoin({
      selections: this.musicService.listSelections(),
      setlists: this.musicService.listSetlists(),
      events: this.eventsService.listEvents(),
    }).subscribe({
      next: (data) => {
        this.selections.set(data.selections);
        this.setlists.set(data.setlists);
        this.events.set(data.events);
        this.loading.set(false);
        // Load items for every setlist; demo-scale data makes this fine.
        data.setlists.forEach((setlist) =>
          this.musicService.listSetlistItems(setlist.id).subscribe({
            next: (items) => this.setlistItems.update((all) => [...all, ...items]),
            error: () => undefined,
          }),
        );
      },
      error: () => { this.error.set('Could not load music. Please sign in and try again.'); this.loading.set(false); },
    });
  }

  protected itemsFor(setlistId: number): SetlistItem[] {
    return this.setlistItems().filter((item) => item.setlist === setlistId).sort((a, b) => a.order - b.order);
  }

  /** Attach (or replace) a selection's score PDF; staff-only in the UI and
   *  enforced server-side (D28). */
  protected attachPdf(selectionId: number, event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) { return; }
    this.uploadingPdf.set(true);
    this.musicService.uploadPdf(selectionId, file).subscribe({
      next: (selection) => {
        this.selections.update((list) =>
          list.map((s) => (s.id === selection.id ? { ...s, ...selection } : s)),
        );
        this.notice.set(`PDF "${selection.pdf_filename ?? file.name}" attached to "${selection.title}".`);
        this.uploadingPdf.set(false);
        input.value = '';
      },
      error: () => {
        this.error.set('Could not attach the PDF (PDF files only, 25 MB max).');
        this.uploadingPdf.set(false);
        input.value = '';
      },
    });
  }

  protected createSelection(): void {
    const school = this.api.currentUser()?.school;
    if (!school) { this.error.set('No school on your account; cannot add a selection.'); return; }
    this.submitting.set(true);
    this.musicService.createSelection({
      school,
      title: this.selectionForm.title,
      composer: this.selectionForm.composer || undefined,
      grade_level: this.selectionForm.gradeLevel !== '' ? String(this.selectionForm.gradeLevel) : null,
      duration_seconds: this.selectionForm.durationSeconds !== '' ? Number(this.selectionForm.durationSeconds) : null,
      publisher: this.selectionForm.publisher || undefined,
      storage_location: this.selectionForm.storageLocation || undefined,
    }).subscribe({
      next: (selection) => {
        this.selections.update((list) => [...list, selection].sort((a, b) => a.title.localeCompare(b.title)));
        this.notice.set(`Selection "${selection.title}" added.`);
        this.submitting.set(false);
      },
      error: () => { this.error.set('Could not add the selection.'); this.submitting.set(false); },
    });
  }

  protected createPart(): void {
    this.submitting.set(true);
    this.musicService.createPart({
      selection: Number(this.partForm.selectionId),
      instrument: this.partForm.instrument,
      copies: Number(this.partForm.copies),
      location: this.partForm.location || undefined,
    }).subscribe({
      next: (part) => {
        this.selections.update((list) =>
          list.map((selection) =>
            selection.id === part.selection
              ? { ...selection, parts: [...selection.parts, part], part_count: selection.part_count + 1 }
              : selection,
          ),
        );
        this.notice.set(`Part ${part.instrument} \u00d7${part.copies} added.`);
        this.submitting.set(false);
      },
      error: () => { this.error.set('Could not add the part (duplicate instrument for this selection?).'); this.submitting.set(false); },
    });
  }

  protected createSetlist(): void {
    const school = this.api.currentUser()?.school;
    if (!school) { this.error.set('No school on your account; cannot create a setlist.'); return; }
    this.submitting.set(true);
    this.musicService.createSetlist({
      school,
      event: Number(this.setlistForm.eventId),
      title: this.setlistForm.title,
    }).subscribe({
      next: (setlist) => {
        const eventTitle = this.events().find((e) => e.id === setlist.event)?.title ?? '';
        this.setlists.update((list) => [...list, { ...setlist, event_title: eventTitle }]);
        this.notice.set(`Setlist "${setlist.title}" created.`);
        this.submitting.set(false);
      },
      error: () => { this.error.set('Could not create the setlist.'); this.submitting.set(false); },
    });
  }

  protected addSetlistItem(): void {
    this.submitting.set(true);
    this.musicService.addSetlistItem({
      setlist: Number(this.itemForm.setlistId),
      selection: Number(this.itemForm.selectionId),
      order: Number(this.itemForm.order),
    }).subscribe({
      next: (item) => {
        this.setlistItems.update((all) => [...all, item]);
        this.notice.set(`"${item.selection_title}" added at position ${item.order}.`);
        this.submitting.set(false);
      },
      error: () => { this.error.set('Could not add the item (already on this setlist?).'); this.submitting.set(false); },
    });
  }
}
