import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { forkJoin } from 'rxjs';
import { ApiService } from '../../core/api.service';
import {
  Ensemble,
  SchoolYear,
  Section,
  Student,
  StudentEnsemble,
  StudentsService,
} from '../../core/students.service';

const INSTRUMENTS = [
  'Flute', 'Oboe', 'Clarinet', 'Bass Clarinet', 'Alto Saxophone', 'Tenor Saxophone',
  'Baritone Saxophone', 'Trumpet', 'French Horn', 'Trombone', 'Euphonium', 'Tuba',
  'Snare Drum', 'Tenor Drum', 'Bass Drum', 'Cymbals', 'Front Ensemble', 'Color Guard',
  'Flag', 'Rifle', 'Saber', 'Other',
];
const SECTIONS = ['Woodwinds', 'Brass', 'Percussion', 'Front Ensemble', 'Colorguard', 'Drumline', 'Other'];
const MEMBERSHIP_ROLES = ['member', 'section_leader', 'captain'];

@Component({
  selector: 'app-students',
  standalone: true,
  imports: [DatePipe, FormsModule],
  template: `
    <main class="mx-auto max-w-6xl px-6 py-10">
      <h1 class="text-3xl font-bold tracking-tight">Students &amp; Ensembles</h1>
      <p class="mt-2 text-slate-600">Roster, guardian contacts, and per-school-year ensemble membership.</p>
      @if (loading()) {
        <p class="mt-8 text-slate-500">Loading students\u2026</p>
      } @else if (error()) {
        <p class="mt-8 rounded bg-red-50 px-4 py-3 text-red-700" role="alert">{{ error() }}</p>
      } @else {
        @if (notice()) {
          <p class="mt-6 rounded bg-emerald-50 px-4 py-3 text-emerald-800" role="status">{{ notice() }}</p>
        }
        @if (api.isStaff()) {
          <section class="mt-8 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" aria-label="Add student">
            <h2 class="text-xl font-semibold">Add student</h2>
            <form class="mt-3 grid gap-3 sm:grid-cols-2" (ngSubmit)="createStudent()">
              <div><label class="block text-sm font-medium" for="first-name">First name</label>
                <input id="first-name" name="firstName" type="text" required [(ngModel)]="studentForm.firstName" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div><label class="block text-sm font-medium" for="last-name">Last name</label>
                <input id="last-name" name="lastName" type="text" required [(ngModel)]="studentForm.lastName" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div><label class="block text-sm font-medium" for="grade">Grade</label>
                <select id="grade" name="grade" required [(ngModel)]="studentForm.grade" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                  @for (grade of [9, 10, 11, 12]; track grade) { <option [value]="grade">{{ grade }}th</option> }
                </select></div>
              <div><label class="block text-sm font-medium" for="instrument">Instrument</label>
                <select id="instrument" name="instrument" required [(ngModel)]="studentForm.instrument" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                  @for (instrument of instruments; track instrument) { <option [value]="instrument">{{ instrument }}</option> }
                </select></div>
              <div><label class="block text-sm font-medium" for="section">Section</label>
                <select id="section" name="section" required [(ngModel)]="studentForm.section" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                  @for (section of sectionsList; track section) { <option [value]="section">{{ section }}</option> }
                </select></div>
              <div><label class="block text-sm font-medium" for="email">Email</label>
                <input id="email" name="email" type="email" [(ngModel)]="studentForm.email" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div class="sm:col-span-2"><button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Add student</button></div>
            </form>
          </section>
        }
        <section class="mt-8" aria-label="Students">
          <h2 class="text-xl font-semibold">Students ({{ students().length }})</h2>
          <ul class="mt-3 space-y-3">
            @for (student of students(); track student.id) {
              <li class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
                <p class="font-medium">{{ student.full_name }} \u2014 {{ student.grade_display }}, {{ student.instrument }} ({{ student.section }})</p>
                <p class="mt-1 text-sm text-slate-600">
                  @if (student.email) { {{ student.email }} \u00b7 } @if (student.phone) { {{ student.phone }} \u00b7 }
                  @if (student.date_of_birth) { DOB {{ student.date_of_birth | date: 'mediumDate' }} \u00b7 }
                  @if (student.emergency_contact_name) { Emergency: {{ student.emergency_contact_name }} {{ student.emergency_contact_phone }} }
                </p>
                @if (student.guardian_contacts.length) {
                  <p class="mt-1 text-sm text-slate-600">Guardians:
                    @for (guardian of student.guardian_contacts; track guardian.id) {
                      <span>{{ guardian.name }} ({{ guardian.relationship }}){{ guardian.is_primary ? ' \u00b7 primary' : '' }}{{ guardian.user ? ' \u00b7 linked account' : '' }}; </span>
                    }
                  </p>
                }
              </li>
            }
          </ul>
        </section>
        <section class="mt-8 grid gap-8 lg:grid-cols-2">
          <div aria-label="Ensembles">
            <h2 class="text-xl font-semibold">Ensembles</h2>
            <ul class="mt-3 space-y-2">
              @for (ensemble of ensembles(); track ensemble.id) {
                <li class="rounded-lg border border-slate-200 bg-white p-3 shadow-sm text-sm">
                  {{ ensemble.name }}@if (ensemble.section_name) { \u00b7 {{ ensemble.section_name }} }
                </li>
              }
            </ul>
            <h2 class="mt-6 text-xl font-semibold">Memberships ({{ memberships().length }})</h2>
            <ul class="mt-3 max-h-80 space-y-2 overflow-auto">
              @for (membership of memberships(); track membership.id) {
                <li class="rounded-lg border border-slate-200 bg-white p-3 text-sm shadow-sm">
                  {{ membership.student_full_name }} \u2192 {{ membership.ensemble_name }} ({{ membership.school_year_label }})@if (membership.section_name) { \u00b7 {{ membership.section_name }} } \u00b7 {{ membership.role }}
                </li>
              }
            </ul>
          </div>
          @if (api.isStaff()) {
            <section aria-label="Add membership">
              <h2 class="text-xl font-semibold">Add membership</h2>
              <p class="mt-1 text-sm text-slate-600">Membership is tracked per school year; adding a new year never overwrites history.</p>
              <form class="mt-3 space-y-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" (ngSubmit)="createMembership()">
                <div><label class="block text-sm font-medium" for="m-student">Student</label>
                  <select id="m-student" name="membershipStudentId" required [(ngModel)]="membershipForm.studentId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                    <option value="">Select a student\u2026</option>
                    @for (student of students(); track student.id) { <option [value]="student.id">{{ student.full_name }}</option> }
                  </select></div>
                <div><label class="block text-sm font-medium" for="m-ensemble">Ensemble</label>
                  <select id="m-ensemble" name="membershipEnsembleId" required [(ngModel)]="membershipForm.ensembleId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                    <option value="">Select an ensemble\u2026</option>
                    @for (ensemble of ensembles(); track ensemble.id) { <option [value]="ensemble.id">{{ ensemble.name }}</option> }
                  </select></div>
                <div><label class="block text-sm font-medium" for="m-year">School year</label>
                  <select id="m-year" name="membershipYearId" required [(ngModel)]="membershipForm.schoolYearId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                    @for (year of schoolYears(); track year.id) { <option [value]="year.id">{{ year.label }}{{ year.is_current ? ' (current)' : '' }}</option> }
                  </select></div>
                <div><label class="block text-sm font-medium" for="m-section">Section</label>
                  <select id="m-section" name="membershipSectionId" [(ngModel)]="membershipForm.sectionId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                    <option value="">None</option>
                    @for (section of sections(); track section.id) { <option [value]="section.id">{{ section.name }}</option> }
                  </select></div>
                <div><label class="block text-sm font-medium" for="m-role">Role</label>
                  <select id="m-role" name="membershipRole" [(ngModel)]="membershipForm.role" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                    @for (role of membershipRoles; track role) { <option [value]="role">{{ role }}</option> }
                  </select></div>
                <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Add membership</button>
              </form>
            </section>
          }
        </section>
      }
    </main>
  `,
})
export class StudentsComponent implements OnInit {
  protected readonly api = inject(ApiService);
  private readonly service = inject(StudentsService);

  protected readonly instruments = INSTRUMENTS;
  protected readonly sectionsList = SECTIONS;
  protected readonly membershipRoles = MEMBERSHIP_ROLES;

  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly submitting = signal(false);
  protected readonly students = signal<Student[]>([]);
  protected readonly ensembles = signal<Ensemble[]>([]);
  protected readonly sections = signal<Section[]>([]);
  protected readonly schoolYears = signal<SchoolYear[]>([]);
  protected readonly memberships = signal<StudentEnsemble[]>([]);
  protected readonly currentYear = computed(() =>
    this.schoolYears().find((year) => year.is_current) ?? this.schoolYears()[0],
  );

  protected readonly studentForm = {
    firstName: '', lastName: '', grade: 9, instrument: 'Flute', section: 'Woodwinds', email: '',
  };
  protected readonly membershipForm = {
    studentId: '', ensembleId: '', schoolYearId: '', sectionId: '', role: 'member',
  };

  ngOnInit(): void {
    forkJoin({
      students: this.service.listStudents(),
      ensembles: this.service.listEnsembles(),
      sections: this.service.listSections(),
      schoolYears: this.service.listSchoolYears(),
      memberships: this.service.listMemberships(),
    }).subscribe({
      next: (data) => {
        this.students.set(data.students);
        this.ensembles.set(data.ensembles);
        this.sections.set(data.sections);
        this.schoolYears.set(data.schoolYears);
        this.memberships.set(data.memberships);
        const current = data.schoolYears.find((year) => year.is_current) ?? data.schoolYears[0];
        if (current) { this.membershipForm.schoolYearId = String(current.id); }
        this.loading.set(false);
      },
      error: () => { this.error.set('Could not load students. Please sign in and try again.'); this.loading.set(false); },
    });
  }

  protected createStudent(): void {
    const school = this.api.currentUser()?.school;
    if (!school) { this.error.set('No school on your account; cannot add a student.'); return; }
    this.submitting.set(true);
    this.service.createStudent({
      school, first_name: this.studentForm.firstName, last_name: this.studentForm.lastName,
      grade: this.studentForm.grade, instrument: this.studentForm.instrument,
      section: this.studentForm.section, email: this.studentForm.email || undefined,
    }).subscribe({
      next: (student) => {
        this.students.update((list) => [...list, student]);
        this.notice.set(`${student.full_name} added.`);
        this.submitting.set(false);
      },
      error: () => { this.error.set('Could not add the student.'); this.submitting.set(false); },
    });
  }

  protected createMembership(): void {
    this.submitting.set(true);
    this.service.createMembership({
      student: Number(this.membershipForm.studentId),
      ensemble: Number(this.membershipForm.ensembleId),
      school_year: Number(this.membershipForm.schoolYearId),
      section: this.membershipForm.sectionId ? Number(this.membershipForm.sectionId) : null,
      role: this.membershipForm.role,
    }).subscribe({
      next: (membership) => {
        this.memberships.update((list) => [...list, membership]);
        this.notice.set(`${membership.student_full_name} added to ${membership.ensemble_name} (${membership.school_year_label}).`);
        this.submitting.set(false);
      },
      error: () => { this.error.set('Could not add the membership (duplicate for that year?).'); this.submitting.set(false); },
    });
  }
}
