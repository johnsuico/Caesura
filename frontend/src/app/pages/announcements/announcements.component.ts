import { Component, inject, OnInit, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import {
  Announcement,
  AnnouncementPayload,
  AnnouncementsService,
  AudienceType,
} from '../../core/announcements.service';
import { Ensemble, StudentsService } from '../../core/students.service';

@Component({
  selector: 'app-announcements',
  standalone: true,
  imports: [DatePipe, FormsModule],
  template: `
    <main class="mx-auto max-w-6xl px-6 py-10">
      <h1 class="text-3xl font-bold tracking-tight">Announcements</h1>
      <p class="mt-2 text-slate-600">Pinned posts first, then newest. Non-staff only see posts targeted at them (all, their grade, section, or ensemble).</p>
      @if (loading()) {
        <p class="mt-8 text-slate-500">Loading announcements\u2026</p>
      } @else if (error()) {
        <p class="mt-8 rounded bg-red-50 px-4 py-3 text-red-700" role="alert">{{ error() }}</p>
      } @else {
        @if (notice()) {
          <p class="mt-6 rounded bg-emerald-50 px-4 py-3 text-emerald-800" role="status">{{ notice() }}</p>
        }
        @if (api.isStaff()) {
          <section class="mt-8 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" aria-label="Post announcement">
            <h2 class="text-xl font-semibold">Post announcement</h2>
            <form class="mt-3 space-y-3" (ngSubmit)="createAnnouncement()">
              <div><label class="block text-sm font-medium" for="ann-title">Title</label>
                <input id="ann-title" name="annTitle" type="text" required [(ngModel)]="form.title" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div><label class="block text-sm font-medium" for="ann-body">Body</label>
                <textarea id="ann-body" name="annBody" rows="4" required [(ngModel)]="form.body" class="mt-1 w-full rounded border border-slate-300 px-3 py-2"></textarea></div>
              <div class="grid grid-cols-2 gap-3">
                <div><label class="block text-sm font-medium" for="ann-audience">Audience</label>
                  <select id="ann-audience" name="annAudience" [(ngModel)]="form.audienceType" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                    <option value="all">All students</option>
                    <option value="grade">By grade</option>
                    <option value="section">By section</option>
                    <option value="ensemble">By ensemble</option>
                  </select></div>
                @if (form.audienceType === 'grade') {
                  <div><label class="block text-sm font-medium" for="ann-grade">Grade</label>
                    <select id="ann-grade" name="annGrade" [(ngModel)]="form.audienceTarget" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                      <option value="9">9th</option><option value="10">10th</option>
                      <option value="11">11th</option><option value="12">12th</option>
                    </select></div>
                } @else if (form.audienceType === 'section') {
                  <div><label class="block text-sm font-medium" for="ann-section">Section</label>
                    <input id="ann-section" name="annSection" type="text" required [(ngModel)]="form.audienceTarget" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                } @else if (form.audienceType === 'ensemble') {
                  <div><label class="block text-sm font-medium" for="ann-ensemble">Ensemble</label>
                    <select id="ann-ensemble" name="annEnsemble" required [(ngModel)]="form.ensembleId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                      <option value="">Select an ensemble\u2026</option>
                      @for (ensemble of ensembles(); track ensemble.id) { <option [value]="ensemble.id">{{ ensemble.name }}</option> }
                    </select></div>
                }
              </div>
              <div class="grid grid-cols-2 gap-3">
                <div><label class="block text-sm font-medium" for="ann-published">Published at (optional)</label>
                  <input id="ann-published" name="annPublished" type="datetime-local" [(ngModel)]="form.publishedAt" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                <div><label class="block text-sm font-medium" for="ann-expires">Expires at (optional)</label>
                  <input id="ann-expires" name="annExpires" type="datetime-local" [(ngModel)]="form.expiresAt" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              </div>
              <label class="flex items-center gap-2 text-sm font-medium"><input type="checkbox" name="annPinned" [(ngModel)]="form.isPinned" class="h-4 w-4" /> Pin to top of feed</label>
              <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Post announcement</button>
            </form>
          </section>
        }
        @if (announcements().length === 0) {
          <p class="mt-8 rounded bg-slate-50 px-4 py-3 text-slate-600">No announcements for you yet.</p>
        } @else {
          <section class="mt-8 space-y-4" aria-label="Announcement feed">
            @for (announcement of announcements(); track announcement.id) {
              <article class="rounded-lg border bg-white p-4 shadow-sm {{ announcement.is_pinned ? 'border-amber-300 ring-1 ring-amber-200' : 'border-slate-200' }}">
                <header class="flex items-start justify-between gap-4">
                  <h2 class="text-lg font-semibold">{{ announcement.title }}</h2>
                  @if (announcement.is_pinned) { <span class="shrink-0 rounded bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800">Pinned</span> }
                </header>
                <p class="mt-1 text-sm text-slate-500">{{ announcement.audience_label }} \u00b7 {{ announcement.author_name || 'Caesura Core' }} \u00b7 {{ announcement.created_at | date: 'medium' }}</p>
                <p class="mt-3 whitespace-pre-line text-slate-800">{{ announcement.body }}</p>
                @if (announcement.expires_at) { <p class="mt-2 text-sm text-slate-500">Expires {{ announcement.expires_at | date: 'medium' }}</p> }
                @if (api.isStaff()) {
                  <button type="button" (click)="deleteAnnouncement(announcement.id)" class="mt-3 rounded border border-red-300 px-3 py-1 text-sm font-medium text-red-700 hover:bg-red-50">Delete</button>
                }
              </article>
            }
          </section>
        }
      }
    </main>
  `,
})
export class AnnouncementsComponent implements OnInit {
  protected readonly api = inject(ApiService);
  private readonly announcementsService = inject(AnnouncementsService);
  private readonly studentsService = inject(StudentsService);

  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly submitting = signal(false);
  protected readonly announcements = signal<Announcement[]>([]);
  protected readonly ensembles = signal<Ensemble[]>([]);

  protected readonly form = {
    title: '', body: '', audienceType: 'all' as AudienceType, audienceTarget: '11',
    ensembleId: '', publishedAt: '', expiresAt: '', isPinned: false,
  };

  ngOnInit(): void {
    if (this.api.isStaff()) {
      this.studentsService.listEnsembles().subscribe({
        next: (ensembles) => this.ensembles.set(ensembles),
        error: () => undefined,
      });
    }
    this.announcementsService.listAnnouncements().subscribe({
      next: (announcements) => { this.announcements.set(announcements); this.loading.set(false); },
      error: () => { this.error.set('Could not load announcements.'); this.loading.set(false); },
    });
  }

  protected createAnnouncement(): void {
    const schoolId = this.api.currentUser()?.school;
    if (!schoolId) { this.error.set('No school on your account; announcements cannot be posted.'); return; }
    const payload: AnnouncementPayload = {
      school: schoolId,
      title: this.form.title.trim(),
      body: this.form.body.trim(),
      audience_type: this.form.audienceType,
      is_pinned: this.form.isPinned,
    };
    if (this.form.audienceType === 'grade' || this.form.audienceType === 'section') {
      payload.audience_target = this.form.audienceTarget;
    } else if (this.form.audienceType === 'ensemble') {
      payload.ensemble = Number(this.form.ensembleId);
    }
    if (this.form.publishedAt) { payload.published_at = new Date(this.form.publishedAt).toISOString(); }
    if (this.form.expiresAt) { payload.expires_at = new Date(this.form.expiresAt).toISOString(); }
    this.submitting.set(true);
    this.announcementsService.createAnnouncement(payload).subscribe({
      next: (created) => {
        this.announcements.update((all) => [created, ...all]);
        this.form.title = ''; this.form.body = ''; this.form.audienceType = 'all';
        this.form.ensembleId = ''; this.form.publishedAt = ''; this.form.expiresAt = '';
        this.form.isPinned = false; this.submitting.set(false);
        this.notice.set('Announcement posted.');
      },
      error: (err: { error?: unknown }) => {
        this.submitting.set(false);
        this.error.set(`Could not post announcement: ${JSON.stringify(err.error ?? 'unknown error')}`);
      },
    });
  }

  protected deleteAnnouncement(id: number): void {
    this.announcementsService.deleteAnnouncement(id).subscribe({
      next: () => {
        this.announcements.update((all) => all.filter((a) => a.id !== id));
        this.notice.set('Announcement deleted.');
      },
      error: () => this.error.set('Could not delete announcement.'),
    });
  }
}
