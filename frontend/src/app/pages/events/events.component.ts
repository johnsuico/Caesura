import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { forkJoin } from 'rxjs';
import { ApiService } from '../../core/api.service';
import {
  AttendanceStatus,
  AttendanceSummary,
  Event,
  EventsService,
} from '../../core/events.service';
import { SchoolYear, Student, StudentsService } from '../../core/students.service';

const EVENT_TYPES = ['rehearsal', 'game', 'competition', 'travel', 'other'] as const;
const ATTENDANCE_STATUSES: AttendanceStatus[] = ['present', 'tardy', 'excused', 'absent', 'no_call'];

@Component({
  selector: 'app-events',
  standalone: true,
  imports: [DatePipe, FormsModule],
  template: `
    <main class="mx-auto max-w-6xl px-6 py-10">
      <h1 class="text-3xl font-bold tracking-tight">Events &amp; Attendance</h1>
      <p class="mt-2 text-slate-600">Schedule with call times, attendance marking, and season summaries.</p>
      @if (loading()) {
        <p class="mt-8 text-slate-500">Loading events\u2026</p>
      } @else if (error()) {
        <p class="mt-8 rounded bg-red-50 px-4 py-3 text-red-700" role="alert">{{ error() }}</p>
      } @else {
        @if (notice()) {
          <p class="mt-6 rounded bg-emerald-50 px-4 py-3 text-emerald-800" role="status">{{ notice() }}</p>
        }
        @if (api.isStaff()) {
          <section class="mt-8 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" aria-label="Add event">
            <h2 class="text-xl font-semibold">Add event</h2>
            <form class="mt-3 grid gap-3 sm:grid-cols-2" (ngSubmit)="createEvent()">
              <div class="sm:col-span-2"><label class="block text-sm font-medium" for="ev-title">Title</label>
                <input id="ev-title" name="eventTitle" type="text" required [(ngModel)]="eventForm.title" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div><label class="block text-sm font-medium" for="ev-type">Type</label>
                <select id="ev-type" name="eventType" [(ngModel)]="eventForm.type" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                  @for (type of eventTypes; track type) { <option [value]="type">{{ type }}</option> }
                </select></div>
              <div><label class="block text-sm font-medium" for="ev-date">Date</label>
                <input id="ev-date" name="eventDate" type="date" required [(ngModel)]="eventForm.date" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div><label class="block text-sm font-medium" for="ev-start">Start time</label>
                <input id="ev-start" name="eventStartTime" type="time" required [(ngModel)]="eventForm.startTime" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div><label class="block text-sm font-medium" for="ev-end">End time</label>
                <input id="ev-end" name="eventEndTime" type="time" [(ngModel)]="eventForm.endTime" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div><label class="block text-sm font-medium" for="ev-call">Call time</label>
                <input id="ev-call" name="eventCallTime" type="time" [(ngModel)]="eventForm.callTime" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div class="sm:col-span-2"><label class="block text-sm font-medium" for="ev-location">Location</label>
                <input id="ev-location" name="eventLocation" type="text" [(ngModel)]="eventForm.location" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div class="sm:col-span-2"><label class="flex items-center gap-2 text-sm font-medium"><input type="checkbox" name="eventUniform" [(ngModel)]="eventForm.requiresUniform" /> Requires uniform</label></div>
              <div class="sm:col-span-2"><label class="block text-sm font-medium" for="ev-notes">Notes for students</label>
                <textarea id="ev-notes" name="eventNotes" rows="2" [(ngModel)]="eventForm.notes" class="mt-1 w-full rounded border border-slate-300 px-3 py-2"></textarea></div>
              <div class="sm:col-span-2"><button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Add event</button></div>
            </form>
          </section>
        }
        <section class="mt-8" aria-label="Upcoming events">
          <h2 class="text-xl font-semibold">Upcoming ({{ upcomingEvents().length }})</h2>
          <ul class="mt-3 space-y-3">
            @for (event of upcomingEvents(); track event.id) {
              <li class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
                <p class="font-medium">{{ event.title }} <span class="text-slate-500">({{ event.event_type }})</span></p>
                <p class="mt-1 text-sm text-slate-600">
                  {{ event.starts_at | date: 'medium' }}@if (event.call_time) { \u00b7 Call {{ event.call_time | date: 'shortTime' }} }
                  @if (event.location) { \u00b7 {{ event.location }} } @if (event.requires_uniform) { \u00b7 Uniform required }
                </p>
                @if (event.notes) { <p class="mt-1 text-sm">{{ event.notes }}</p> }
                @if (event.travel_notes) { <p class="mt-1 text-sm text-slate-600">Travel: {{ event.travel_notes }}</p> }
              </li>
            } @empty { <li class="text-slate-500">No upcoming events.</li> }
          </ul>
        </section>
        <section class="mt-8" aria-label="Past events">
          <h2 class="text-xl font-semibold">Past ({{ pastEvents().length }})</h2>
          <ul class="mt-3 space-y-3">
            @for (event of pastEvents(); track event.id) {
              <li class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
                <p class="font-medium">{{ event.title }} <span class="text-slate-500">({{ event.event_type }})</span></p>
                <p class="mt-1 text-sm text-slate-600">{{ event.starts_at | date: 'medium' }}@if (event.location) { \u00b7 {{ event.location }} }</p>
              </li>
            } @empty { <li class="text-slate-500">No past events.</li> }
          </ul>
        </section>
        @if (api.isStaff()) {
          <section class="mt-8 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" aria-label="Mark attendance">
            <h2 class="text-xl font-semibold">Mark attendance</h2>
            <label class="mt-3 block text-sm font-medium" for="mark-event">Event</label>
            <select id="mark-event" name="markEventId" (change)="selectEvent($any($event.target).value)" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
              <option value="">Select an event\u2026</option>
              @for (event of events(); track event.id) {
                <option [value]="event.id" [selected]="selectedEventId() === event.id">{{ event.title }} \u2014 {{ event.starts_at | date: 'mediumDate' }}</option>
              }
            </select>
            @if (selectedEventId()) {
              <table class="mt-4 w-full text-left text-sm">
                <thead><tr class="border-b"><th class="py-2 pr-4">Student</th><th class="py-2 pr-4">Grade</th><th class="py-2 pr-4">Instrument</th><th class="py-2">Status</th></tr></thead>
                <tbody>
                  @for (student of students(); track student.id) {
                    <tr class="border-b border-slate-100">
                      <td class="py-2 pr-4">{{ student.full_name }}</td>
                      <td class="py-2 pr-4">{{ student.grade }}</td>
                      <td class="py-2 pr-4">{{ student.instrument }}</td>
                      <td class="py-2"><select [attr.aria-label]="'Status for ' + student.full_name" [value]="markFor(student.id)" (change)="setMark($any($event.target).value, student.id)" class="rounded border border-slate-300 px-2 py-1">
                        @for (status of attendanceStatuses; track status) { <option [value]="status">{{ status }}</option> }
                      </select></td>
                    </tr>
                  }
                </tbody>
              </table>
              <button type="button" (click)="saveAttendance()" [disabled]="submitting()" class="mt-4 rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Save attendance</button>
            }
          </section>
        }
        <section class="mt-8" aria-label="Season summary">
          <h2 class="text-xl font-semibold">Season summary</h2>
          <label class="mt-3 block text-sm font-medium" for="summary-year">School year</label>
          <select id="summary-year" name="summaryYearId" [(ngModel)]="summaryYearId" (ngModelChange)="loadSummary()" class="mt-1 rounded border border-slate-300 px-3 py-2">
            @for (year of schoolYears(); track year.id) { <option [value]="year.id">{{ year.label }}{{ year.is_current ? ' (current)' : '' }}</option> }
          </select>
          @if (summary(); as s) {
            <div class="mt-4 flex flex-wrap gap-2">
              @for (section of s.by_section; track section.section) {
                <span class="rounded-full border border-slate-300 bg-white px-3 py-1 text-sm">{{ section.section }}: {{ section.present }} present \u00b7 {{ section.tardy }} tardy \u00b7 {{ section.absent }} absent</span>
              }
            </div>
            <table class="mt-4 w-full text-left text-sm">
              <thead><tr class="border-b"><th class="py-2 pr-4">Student</th><th class="py-2 pr-4">Present</th><th class="py-2 pr-4">Tardy</th><th class="py-2 pr-4">Excused</th><th class="py-2 pr-4">Absent</th><th class="py-2 pr-4">No call</th><th class="py-2 pr-4">Total</th><th class="py-2">Present %</th></tr></thead>
              <tbody>
                @for (row of s.by_student; track row.student) {
                  <tr class="border-b border-slate-100">
                    <td class="py-2 pr-4">{{ row.full_name }} <span class="text-slate-500">({{ row.section }})</span></td>
                    <td class="py-2 pr-4">{{ row.present }}</td>
                    <td class="py-2 pr-4">{{ row.tardy }}</td>
                    <td class="py-2 pr-4">{{ row.excused }}</td>
                    <td class="py-2 pr-4">{{ row.absent }}</td>
                    <td class="py-2 pr-4">{{ row.no_call }}</td>
                    <td class="py-2 pr-4">{{ row.total }}</td>
                    <td class="py-2">{{ row.present_pct ?? '\u2014' }}%</td>
                  </tr>
                }
              </tbody>
            </table>
          }
        </section>
      }
    </main>
  `,
})
export class EventsComponent implements OnInit {
  protected readonly api = inject(ApiService);
  private readonly eventsService = inject(EventsService);
  private readonly studentsService = inject(StudentsService);

  protected readonly eventTypes = EVENT_TYPES;
  protected readonly attendanceStatuses = ATTENDANCE_STATUSES;

  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly submitting = signal(false);
  protected readonly events = signal<Event[]>([]);
  protected readonly students = signal<Student[]>([]);
  protected readonly schoolYears = signal<SchoolYear[]>([]);
  protected readonly summary = signal<AttendanceSummary | null>(null);
  protected readonly selectedEventId = signal<number | null>(null);
  protected readonly marks = signal<Record<number, AttendanceStatus>>({});
  protected summaryYearId = '';

  protected readonly upcomingEvents = computed(() =>
    this.events().filter((event) => new Date(event.starts_at).getTime() >= Date.now()),
  );
  protected readonly pastEvents = computed(() =>
    this.events().filter((event) => new Date(event.starts_at).getTime() < Date.now()),
  );

  protected readonly eventForm = {
    title: '', type: 'rehearsal' as typeof EVENT_TYPES[number], date: '', startTime: '15:00',
    endTime: '', callTime: '', location: '', requiresUniform: false, notes: '', travelNotes: '',
  };

  ngOnInit(): void {
    forkJoin({
      events: this.eventsService.listEvents(),
      students: this.studentsService.listStudents(),
      schoolYears: this.studentsService.listSchoolYears(),
    }).subscribe({
      next: (data) => {
        this.events.set(data.events);
        this.students.set(data.students);
        this.schoolYears.set(data.schoolYears);
        const current = data.schoolYears.find((year) => year.is_current) ?? data.schoolYears[0];
        if (current) { this.summaryYearId = String(current.id); }
        this.loading.set(false);
        this.loadSummary();
      },
      error: () => { this.error.set('Could not load events. Please sign in and try again.'); this.loading.set(false); },
    });
  }

  protected loadSummary(): void {
    if (!this.summaryYearId) { return; }
    this.eventsService.getSummary(Number(this.summaryYearId)).subscribe({
      next: (summary) => this.summary.set(summary),
      error: () => this.error.set('Could not load the attendance summary.'),
    });
  }

  protected selectEvent(rawValue: string): void {
    const eventId = rawValue ? Number(rawValue) : null;
    this.selectedEventId.set(eventId);
    if (!eventId) { this.marks.set({}); return; }
    this.eventsService.listAttendance(eventId).subscribe({
      next: (records) => {
        const marks: Record<number, AttendanceStatus> = {};
        for (const student of this.students()) { marks[student.id] = 'present'; }
        for (const record of records) { marks[record.student] = record.status; }
        this.marks.set(marks);
      },
      error: () => this.error.set('Could not load existing attendance for this event.'),
    });
  }

  protected markFor(studentId: number): AttendanceStatus {
    return this.marks()[studentId] ?? 'present';
  }

  protected setMark(rawValue: string, studentId: number): void {
    this.marks.update((current) => ({ ...current, [studentId]: rawValue as AttendanceStatus }));
  }

  protected saveAttendance(): void {
    const eventId = this.selectedEventId();
    if (!eventId) { return; }
    this.submitting.set(true);
    this.eventsService.markAttendance(
      eventId,
      this.students().map((student) => ({ student: student.id, status: this.markFor(student.id) })),
    ).subscribe({
      next: () => { this.notice.set('Attendance saved.'); this.submitting.set(false); },
      error: () => { this.error.set('Could not save attendance.'); this.submitting.set(false); },
    });
  }

  protected createEvent(): void {
    const school = this.api.currentUser()?.school;
    const yearId = Number(this.summaryYearId);
    if (!school || !yearId) { this.error.set('No school or school year available for this account.'); return; }
    this.submitting.set(true);
    const iso = (time: string): string | null =>
      time ? new Date(`${this.eventForm.date}T${time}:00`).toISOString() : null;
    this.eventsService.createEvent({
      school,
      school_year: yearId,
      title: this.eventForm.title,
      event_type: this.eventForm.type,
      starts_at: iso(this.eventForm.startTime) as string,
      ends_at: iso(this.eventForm.endTime),
      call_time: iso(this.eventForm.callTime),
      location: this.eventForm.location,
      requires_uniform: this.eventForm.requiresUniform,
      notes: this.eventForm.notes,
    }).subscribe({
      next: (event) => {
        this.events.update((list) => [...list, event].sort((a, b) => a.starts_at.localeCompare(b.starts_at)));
        this.notice.set(`Event "${event.title}" added.`);
        this.submitting.set(false);
      },
      error: () => { this.error.set('Could not add the event (check call time is before start time).'); this.submitting.set(false); },
    });
  }
}
