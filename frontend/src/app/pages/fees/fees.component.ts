import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { CurrencyPipe, DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { forkJoin } from 'rxjs';
import { ApiService } from '../../core/api.service';
import {
  FeeCategory,
  FeeSummary,
  FeesService,
  Payment,
  PaymentMethod,
  StudentFee,
} from '../../core/fees.service';
import { SchoolYear, Student, StudentsService } from '../../core/students.service';

const PAYMENT_METHODS: PaymentMethod[] = ['cash', 'check', 'card', 'other'];
const STATUS_STYLES: Record<string, string> = {
  paid: 'bg-emerald-100 text-emerald-800',
  partial: 'bg-amber-100 text-amber-800',
  unpaid: 'bg-red-100 text-red-800',
};

@Component({
  selector: 'app-fees',
  standalone: true,
  imports: [CurrencyPipe, DatePipe, FormsModule],
  template: `
    <main class="mx-auto max-w-6xl px-6 py-10">
      <h1 class="text-3xl font-bold tracking-tight">Fees</h1>
      <p class="mt-2 text-slate-600">Assessments and recorded payments. Balances are derived from payments.</p>
      @if (loading()) {
        <p class="mt-8 text-slate-500">Loading fees\u2026</p>
      } @else if (error()) {
        <p class="mt-8 rounded bg-red-50 px-4 py-3 text-red-700" role="alert">{{ error() }}</p>
      } @else {
        @if (notice()) {
          <p class="mt-6 rounded bg-emerald-50 px-4 py-3 text-emerald-800" role="status">{{ notice() }}</p>
        }
        @if (summary(); as s) {
          <section class="mt-8 flex flex-wrap gap-3" aria-label="Fee totals">
            <span class="rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-sm">Assessed: <strong>{{ s.totals.assessed | currency }}</strong></span>
            <span class="rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-sm">Paid: <strong>{{ s.totals.paid | currency }}</strong></span>
            <span class="rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-sm">Outstanding: <strong>{{ s.totals.balance | currency }}</strong></span>
            <span class="rounded-lg border border-slate-200 bg-white px-4 py-3 shadow-sm">{{ s.totals.fees }} fees \u00b7 {{ s.totals.students }} students</span>
          </section>
        }
        @if (api.isStaff()) {
          <section class="mt-8 grid gap-8 lg:grid-cols-2">
            <div class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm" aria-label="Add fee category">
              <h2 class="text-xl font-semibold">Add fee category</h2>
              <form class="mt-3 space-y-3" (ngSubmit)="createCategory()">
                <div><label class="block text-sm font-medium" for="cat-name">Name</label>
                  <input id="cat-name" name="categoryName" type="text" required [(ngModel)]="categoryForm.name" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                <div><label class="block text-sm font-medium" for="cat-desc">Description</label>
                  <input id="cat-desc" name="categoryDescription" type="text" [(ngModel)]="categoryForm.description" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Add category</button>
              </form>
              <ul class="mt-4 space-y-1 text-sm text-slate-600">
                @for (category of categories(); track category.id) { <li>{{ category.name }}@if (category.description) { \u2014 {{ category.description }} }</li> }
              </ul>
            </div>
            <div class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm" aria-label="Assign fee">
              <h2 class="text-xl font-semibold">Assign fee</h2>
              <form class="mt-3 space-y-3" (ngSubmit)="createStudentFee()">
                <div><label class="block text-sm font-medium" for="fee-student">Student</label>
                  <select id="fee-student" name="feeStudentId" required [(ngModel)]="feeForm.studentId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                    <option value="">Select a student\u2026</option>
                    @for (student of students(); track student.id) { <option [value]="student.id">{{ student.full_name }} ({{ student.grade }})</option> }
                  </select></div>
                <div><label class="block text-sm font-medium" for="fee-category">Category</label>
                  <select id="fee-category" name="feeCategoryId" required [(ngModel)]="feeForm.categoryId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                    <option value="">Select a category\u2026</option>
                    @for (category of categories(); track category.id) { <option [value]="category.id">{{ category.name }}</option> }
                  </select></div>
                <div><label class="block text-sm font-medium" for="fee-amount">Amount</label>
                  <input id="fee-amount" name="feeAmount" type="number" step="0.01" min="0" required [(ngModel)]="feeForm.amount" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                <div><label class="block text-sm font-medium" for="fee-due">Due date</label>
                  <input id="fee-due" name="feeDueDate" type="date" [(ngModel)]="feeForm.dueDate" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Assign fee</button>
              </form>
            </div>
          </section>
          <section class="mt-8 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" aria-label="Record payment">
            <h2 class="text-xl font-semibold">Record payment</h2>
            <form class="mt-3 grid gap-3 sm:grid-cols-2" (ngSubmit)="recordPayment()">
              <div class="sm:col-span-2"><label class="block text-sm font-medium" for="pay-fee">Fee</label>
                <select id="pay-fee" name="paymentFeeId" required [(ngModel)]="paymentForm.feeId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                  <option value="">Select a fee\u2026</option>
                  @for (fee of studentFees(); track fee.id) {
                    <option [value]="fee.id">{{ fee.student_full_name }} \u2014 {{ fee.category_name }}: {{ fee.balance | currency }} due</option>
                  }
                </select></div>
              <div><label class="block text-sm font-medium" for="pay-amount">Amount</label>
                <input id="pay-amount" name="paymentAmount" type="number" step="0.01" min="0.01" required [(ngModel)]="paymentForm.amount" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div><label class="block text-sm font-medium" for="pay-method">Method</label>
                <select id="pay-method" name="paymentMethod" [(ngModel)]="paymentForm.method" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                  @for (method of paymentMethods; track method) { <option [value]="method">{{ method }}</option> }
                </select></div>
              <div><label class="block text-sm font-medium" for="pay-date">Date</label>
                <input id="pay-date" name="paymentDate" type="date" [(ngModel)]="paymentForm.date" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div><label class="block text-sm font-medium" for="pay-reference">Reference (check #)</label>
                <input id="pay-reference" name="paymentReference" type="text" [(ngModel)]="paymentForm.reference" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
              <div class="sm:col-span-2"><button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Record payment</button></div>
            </form>
          </section>
        }
        <section class="mt-8" aria-label="Student fees">
          <h2 class="text-xl font-semibold">Student fees ({{ studentFees().length }})</h2>
          <div class="mt-3 flex flex-wrap gap-2">
            @for (status of ['all', 'paid', 'partial', 'unpaid']; track status) {
              <button type="button" (click)="setStatusFilter(status)" [class]="statusFilter() === status ? 'rounded-full bg-slate-900 px-3 py-1 text-sm font-medium text-white' : 'rounded-full border border-slate-300 bg-white px-3 py-1 text-sm'">{{ status }}</button>
            }
          </div>
          <table class="mt-4 w-full text-left text-sm">
            <thead><tr class="border-b"><th class="py-2 pr-4">Student</th><th class="py-2 pr-4">Category</th><th class="py-2 pr-4">Year</th><th class="py-2 pr-4">Amount</th><th class="py-2 pr-4">Paid</th><th class="py-2 pr-4">Balance</th><th class="py-2 pr-4">Due</th><th class="py-2">Status</th></tr></thead>
            <tbody>
              @for (fee of filteredFees(); track fee.id) {
                <tr class="border-b border-slate-100">
                  <td class="py-2 pr-4">{{ fee.student_full_name }}</td>
                  <td class="py-2 pr-4">{{ fee.category_name }}</td>
                  <td class="py-2 pr-4">{{ fee.school_year_label }}</td>
                  <td class="py-2 pr-4">{{ fee.amount | currency }}</td>
                  <td class="py-2 pr-4">{{ fee.paid_amount | currency }}</td>
                  <td class="py-2 pr-4">{{ fee.balance | currency }}</td>
                  <td class="py-2 pr-4">{{ fee.due_date ? (fee.due_date | date: 'mediumDate') : '\u2014' }}</td>
                  <td class="py-2"><span [class]="'rounded-full px-2 py-0.5 text-xs font-medium ' + statusStyle(fee.status)">{{ fee.status }}</span></td>
                </tr>
              }
            </tbody>
          </table>
        </section>
        <section class="mt-8" aria-label="Recent payments">
          <h2 class="text-xl font-semibold">Payments ({{ payments().length }})</h2>
          <ul class="mt-3 space-y-2">
            @for (payment of payments(); track payment.id) {
              <li class="rounded-lg border border-slate-200 bg-white p-3 text-sm shadow-sm">
                {{ payment.student_name }} \u2014 {{ payment.category_name }}: {{ payment.amount | currency }} ({{ payment.method }}) on {{ payment.paid_at | date: 'mediumDate' }}@if (payment.reference) { \u00b7 ref {{ payment.reference }} }
              </li>
            } @empty { <li class="text-slate-500">No payments recorded yet.</li> }
          </ul>
        </section>
      }
    </main>
  `,
})
export class FeesComponent implements OnInit {
  protected readonly api = inject(ApiService);
  private readonly feesService = inject(FeesService);
  private readonly studentsService = inject(StudentsService);

  protected readonly paymentMethods = PAYMENT_METHODS;

  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly submitting = signal(false);
  protected readonly categories = signal<FeeCategory[]>([]);
  protected readonly studentFees = signal<StudentFee[]>([]);
  protected readonly payments = signal<Payment[]>([]);
  protected readonly students = signal<Student[]>([]);
  protected readonly schoolYears = signal<SchoolYear[]>([]);
  protected readonly summary = signal<FeeSummary | null>(null);
  protected readonly statusFilter = signal<string>('all');

  protected readonly currentYear = computed(() =>
    this.schoolYears().find((year) => year.is_current) ?? this.schoolYears()[0],
  );
  protected readonly filteredFees = computed(() =>
    this.statusFilter() === 'all'
      ? this.studentFees()
      : this.studentFees().filter((fee) => fee.status === this.statusFilter()),
  );

  protected readonly categoryForm = { name: '', description: '' };
  protected readonly feeForm = { studentId: '', categoryId: '', amount: '' as string | number, dueDate: '' };
  protected readonly paymentForm = { feeId: '', amount: '' as string | number, method: 'cash' as PaymentMethod, date: '', reference: '' };

  ngOnInit(): void {
    forkJoin({
      categories: this.feesService.listCategories(),
      studentFees: this.feesService.listStudentFees(),
      payments: this.feesService.listPayments(),
      students: this.studentsService.listStudents(),
      schoolYears: this.studentsService.listSchoolYears(),
    }).subscribe({
      next: (data) => {
        this.categories.set(data.categories);
        this.studentFees.set(data.studentFees);
        this.payments.set(data.payments);
        this.students.set(data.students);
        this.schoolYears.set(data.schoolYears);
        this.loading.set(false);
        const current = data.schoolYears.find((year) => year.is_current) ?? data.schoolYears[0];
        if (current) { this.loadSummary(current.id); }
      },
      error: () => { this.error.set('Could not load fees. Please sign in and try again.'); this.loading.set(false); },
    });
  }

  protected statusStyle(status: string): string {
    return STATUS_STYLES[status] ?? 'bg-slate-100 text-slate-700';
  }

  protected setStatusFilter(status: string): void {
    this.statusFilter.set(status);
  }

  private loadSummary(schoolYearId: number): void {
    this.feesService.getSummary(schoolYearId).subscribe({
      next: (summary) => this.summary.set(summary),
      error: () => this.error.set('Could not load the fee summary.'),
    });
  }

  protected refresh(): void {
    const current = this.currentYear();
    forkJoin({
      studentFees: this.feesService.listStudentFees(),
      payments: this.feesService.listPayments(),
    }).subscribe({
      next: (data) => {
        this.studentFees.set(data.studentFees);
        this.payments.set(data.payments);
        if (current) { this.loadSummary(current.id); }
      },
      error: () => this.error.set('Could not refresh fees.'),
    });
  }

  protected createCategory(): void {
    const school = this.api.currentUser()?.school;
    if (!school) { this.error.set('No school on your account; cannot add a category.'); return; }
    this.submitting.set(true);
    this.feesService.createCategory({
      school, name: this.categoryForm.name, description: this.categoryForm.description || undefined,
    }).subscribe({
      next: (category) => {
        this.categories.update((list) => [...list, category]);
        this.notice.set(`Category "${category.name}" added.`);
        this.submitting.set(false);
      },
      error: () => { this.error.set('Could not add the category (duplicate name?).'); this.submitting.set(false); },
    });
  }

  protected createStudentFee(): void {
    const year = this.currentYear();
    if (!year) { this.error.set('No school year available.'); return; }
    this.submitting.set(true);
    this.feesService.createStudentFee({
      student: Number(this.feeForm.studentId),
      category: Number(this.feeForm.categoryId),
      school_year: year.id,
      amount: String(this.feeForm.amount),
      due_date: this.feeForm.dueDate || null,
    }).subscribe({
      next: (fee) => {
        this.notice.set(`Fee of ${fee.amount} assessed for ${fee.student_full_name}.`);
        this.submitting.set(false);
        this.refresh();
      },
      error: () => { this.error.set('Could not assign the fee.'); this.submitting.set(false); },
    });
  }

  protected recordPayment(): void {
    this.submitting.set(true);
    this.feesService.recordPayment({
      student_fee: Number(this.paymentForm.feeId),
      amount: String(this.paymentForm.amount),
      method: this.paymentForm.method,
      paid_at: this.paymentForm.date || undefined,
      reference: this.paymentForm.reference || undefined,
    }).subscribe({
      next: (payment) => {
        this.notice.set(`Payment of ${payment.amount} recorded for ${payment.student_name}.`);
        this.submitting.set(false);
        this.refresh();
      },
      error: () => { this.error.set('Could not record the payment (amount must be greater than zero).'); this.submitting.set(false); },
    });
  }
}
