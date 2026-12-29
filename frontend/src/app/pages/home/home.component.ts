import { Component, inject, OnInit, signal } from '@angular/core';
import { CurrencyPipe, DatePipe, TitleCasePipe } from '@angular/common';
import { RouterLink } from '@angular/router';

import { ApiService } from '../../core/api.service';
import { DashboardResponse, DashboardService } from '../../core/dashboard.service';

/**
 * Home / dashboard (SPEC 5.1, Phase 1B Slice 6). Signed-in users get the
 * aggregate from GET /api/dashboard/; signed-out visitors get the
 * public welcome + backend health check from Phase 0.
 */
@Component({
  selector: 'app-home',
  standalone: true,
  imports: [CurrencyPipe, DatePipe, RouterLink, TitleCasePipe],
  template: `
    @if (!api.isLoggedIn()) {
      <main class="mx-auto max-w-3xl px-6 py-16">
        <h1 class="text-4xl font-bold tracking-tight">Caesura Core</h1>
        <p class="mt-3 text-lg text-slate-600">
          Open source marching band management. One place for students, rehearsals,
          games, instruments, uniforms, music, fees, and announcements.
        </p>

        <div class="mt-8 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
          <p class="font-medium">Backend status</p>
          @if (healthLoading()) {
            <p class="text-slate-500">Checking /api/health/ ...</p>
          } @else if (apiUp()) {
            <p class="text-emerald-700">API is up: {{ service() }}</p>
          } @else {
            <p class="text-red-700">API unreachable. Is the backend running on :8000?</p>
          }
        </div>

        <p class="mt-6 text-sm text-slate-500">
          <a class="font-medium text-slate-700 underline" routerLink="/login">Sign in</a>
          to see today's events, overdue checkouts, fees, and announcements.
        </p>
      </main>
    } @else {
      <main class="mx-auto max-w-6xl px-6 py-10">
        <h1 class="text-3xl font-bold tracking-tight">Dashboard</h1>
        <p class="mt-1 text-slate-600">
          @if (dashboard()?.school; as school) {
            {{ school.name }}
          } @else {
            Caesura Core
          }
          @if (dashboard()?.school_year; as year) { · School year {{ year.label }} }
          @if (api.currentUser(); as user) { · Signed in as {{ user.full_name || user.username }} ({{ user.role }}) }
        </p>

        @if (loading()) {
          <p class="mt-8 text-slate-500">Loading dashboard…</p>
        } @else if (error()) {
          <p class="mt-8 text-red-700">Could not load the dashboard. Is the backend running?</p>
        } @else {
          @if (dashboard(); as d) {
          <div class="mt-8 grid gap-6 md:grid-cols-2">
            <section class="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
              <div class="flex items-baseline justify-between">
                <h2 class="text-lg font-semibold">Today</h2>
                <a class="text-sm font-medium text-slate-700 underline" routerLink="/events">All events</a>
              </div>
              @if (d.today.events.length === 0) {
                <p class="mt-3 text-sm text-slate-500">Nothing scheduled today.</p>
              } @else {
                <ul class="mt-3 divide-y divide-slate-100">
                  @for (event of d.today.events; track event.id) {
                    <li class="py-2">
                      <p class="font-medium">{{ event.title }}</p>
                      <p class="text-sm text-slate-600">
                        {{ event.event_type | titlecase }} · {{ event.starts_at | date: 'shortTime' }}
                        @if (event.call_time) { · Call time {{ event.call_time | date: 'shortTime' }} }
                        @if (event.location) { · {{ event.location }} }
                        @if (event.requires_uniform) { · Uniform required }
                      </p>
                    </li>
                  }
                </ul>
              }
            </section>

            <section class="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
              <div class="flex items-baseline justify-between">
                <h2 class="text-lg font-semibold">Upcoming games &amp; competitions</h2>
                <a class="text-sm font-medium text-slate-700 underline" routerLink="/events">Schedule</a>
              </div>
              @if (d.upcoming_games.length === 0) {
                <p class="mt-3 text-sm text-slate-500">No games or competitions coming up.</p>
              } @else {
                <ul class="mt-3 divide-y divide-slate-100">
                  @for (event of d.upcoming_games; track event.id) {
                    <li class="py-2">
                      <p class="font-medium">{{ event.title }}</p>
                      <p class="text-sm text-slate-600">
                        {{ event.event_type | titlecase }} · {{ event.starts_at | date: 'mediumDate' }}
                        @if (event.call_time) { · Call time {{ event.call_time | date: 'shortTime' }} }
                        @if (event.location) { · {{ event.location }} }
                      </p>
                    </li>
                  }
                </ul>
              }
            </section>

            <section class="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
              <div class="flex items-baseline justify-between">
                <h2 class="text-lg font-semibold">Overdue checkouts</h2>
                <a class="text-sm font-medium text-slate-700 underline" routerLink="/inventory">Inventory</a>
              </div>
              @if (d.overdue_checkouts.count === 0) {
                <p class="mt-3 text-sm text-emerald-700">Nothing overdue. 🎺</p>
              } @else {
                <p class="mt-2 text-sm font-medium text-red-700">{{ d.overdue_checkouts.count }} overdue</p>
                <ul class="mt-2 divide-y divide-slate-100">
                  @for (checkout of d.overdue_checkouts.items; track checkout.id) {
                    <li class="py-2 text-sm">
                      {{ checkout.equipment_name }} — {{ checkout.student_full_name }}
                      <span class="text-slate-500">(due {{ checkout.due_back | date: 'mediumDate' }})</span>
                    </li>
                  }
                </ul>
              }
            </section>

            <section class="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
              <div class="flex items-baseline justify-between">
                <h2 class="text-lg font-semibold">Pending repairs</h2>
                <a class="text-sm font-medium text-slate-700 underline" routerLink="/inventory">Inventory</a>
              </div>
              @if (d.pending_repairs.count === 0) {
                <p class="mt-3 text-sm text-emerald-700">No open repair tickets.</p>
              } @else {
                <p class="mt-2 text-sm font-medium text-amber-700">{{ d.pending_repairs.count }} open</p>
                <ul class="mt-2 divide-y divide-slate-100">
                  @for (ticket of d.pending_repairs.items; track ticket.id) {
                    <li class="py-2 text-sm">
                      {{ ticket.equipment_name }} — {{ ticket.issue }}
                      <span class="text-slate-500">({{ ticket.status }} · {{ ticket.priority }} · reported {{ ticket.reported_at | date: 'mediumDate' }})</span>
                    </li>
                  }
                </ul>
              }
            </section>

            <section class="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
              <div class="flex items-baseline justify-between">
                <h2 class="text-lg font-semibold">Fees outstanding</h2>
                <a class="text-sm font-medium text-slate-700 underline" routerLink="/fees">Fees</a>
              </div>
              @if (!d.fees_outstanding) {
                <p class="mt-3 text-sm text-slate-500">No current school year.</p>
              } @else {
                <p class="mt-3 text-sm text-slate-600">
                  School year {{ d.fees_outstanding.school_year_label }} ·
                  {{ d.fees_outstanding.totals.fees }} fees for {{ d.fees_outstanding.totals.students }} students
                </p>
                <p class="mt-1 text-sm">
                  Assessed {{ d.fees_outstanding.totals.assessed | currency: 'USD': 'symbol': '1.2-2' }} ·
                  Paid {{ d.fees_outstanding.totals.paid | currency: 'USD': 'symbol': '1.2-2' }} ·
                  <strong>Balance {{ d.fees_outstanding.totals.balance | currency: 'USD': 'symbol': '1.2-2' }}</strong>
                </p>
                <p class="mt-1 text-sm text-slate-500">
                  {{ d.fees_outstanding.by_status.unpaid }} unpaid ·
                  {{ d.fees_outstanding.by_status.partial }} partial ·
                  {{ d.fees_outstanding.by_status.paid }} paid
                </p>
                @if (d.fees_outstanding.outstanding.length) {
                  <ul class="mt-2 divide-y divide-slate-100">
                    @for (fee of d.fees_outstanding.outstanding; track fee.id) {
                      <li class="py-2 text-sm">
                        {{ fee.student_full_name }} — {{ fee.category_name }}
                        <span class="text-slate-500">(balance {{ fee.balance | currency: 'USD': 'symbol': '1.2-2' }})</span>
                      </li>
                    }
                  </ul>
                }
              }
            </section>

            <section class="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
              <div class="flex items-baseline justify-between">
                <h2 class="text-lg font-semibold">Recent announcements</h2>
                <a class="text-sm font-medium text-slate-700 underline" routerLink="/announcements">Feed</a>
              </div>
              @if (d.recent_announcements.length === 0) {
                <p class="mt-3 text-sm text-slate-500">No announcements yet.</p>
              } @else {
                <ul class="mt-3 divide-y divide-slate-100">
                  @for (post of d.recent_announcements; track post.id) {
                    <li class="py-2">
                      <p class="font-medium">
                        @if (post.is_pinned) { 📌 }
                        {{ post.title }}
                      </p>
                      <p class="text-sm text-slate-500">{{ post.audience_label }} · {{ post.created_at | date: 'mediumDate' }}</p>
                    </li>
                  }
                </ul>
              }
            </section>
          </div>
          } @else {
            <p class="mt-8 text-slate-500">No dashboard data yet.</p>
          }
        }
      </main>
    }
  `,
})
export class HomeComponent implements OnInit {
  protected readonly api = inject(ApiService);
  private readonly dashboardService = inject(DashboardService);

  readonly loading = signal(false);
  readonly error = signal(false);
  readonly dashboard = signal<DashboardResponse | null>(null);

  readonly healthLoading = signal(true);
  readonly apiUp = signal(false);
  readonly service = signal('');

  ngOnInit(): void {
    if (this.api.isLoggedIn()) {
      this.loading.set(true);
      this.dashboardService.getDashboard().subscribe({
        next: (data) => {
          this.dashboard.set(data);
          this.loading.set(false);
        },
        error: () => {
          this.error.set(true);
          this.loading.set(false);
        },
      });
    } else {
      this.api.health().subscribe({
        next: (res) => {
          this.apiUp.set(res.status === 'ok');
          this.service.set(res.service);
          this.healthLoading.set(false);
        },
        error: () => this.healthLoading.set(false),
      });
    }
  }
}
