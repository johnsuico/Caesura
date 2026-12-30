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
      <main class="mx-auto flex max-w-3xl flex-col items-center px-6 py-24 text-center">
        <span class="grid h-14 w-14 place-items-center rounded-2xl bg-gradient-to-br from-[#5B8CFF] to-[#EC4899] text-2xl font-black text-white">C</span>
        <h1 class="mt-6 text-4xl font-bold tracking-tight sm:text-5xl">Caesura Core</h1>
        <p class="mt-4 max-w-xl text-lg text-[#9AA3AD]">
          Open source marching band management. One place for students, rehearsals,
          games, instruments, uniforms, music, fees, and announcements.
        </p>

        <div class="panel mt-10 w-full max-w-md text-left">
          <p class="panel-title">Backend status</p>
          @if (healthLoading()) {
            <p class="mt-2 text-sm text-[#6B747E]">Checking /api/health/ ...</p>
          } @else if (apiUp()) {
            <p class="mt-2 flex items-center gap-2 text-sm text-emerald-400">
              <span class="h-2 w-2 rounded-full bg-emerald-400" aria-hidden="true"></span>
              API is up: {{ service() }}
            </p>
          } @else {
            <p class="mt-2 flex items-center gap-2 text-sm text-red-400">
              <span class="h-2 w-2 rounded-full bg-red-400" aria-hidden="true"></span>
              API unreachable. Is the backend running on :8000?
            </p>
          }
        </div>

        <p class="mt-8 text-sm text-[#6B747E]">
          <a class="link" routerLink="/login">Sign in</a>
          to see today's events, overdue checkouts, fees, and announcements.
        </p>
      </main>
    } @else {
      <main class="mx-auto max-w-6xl px-6 py-10">
        <h1 class="text-3xl font-bold tracking-tight">Welcome in, {{ firstName() }}</h1>
        <p class="mt-1 text-[#9AA3AD]">
          @if (dashboard()?.school; as school) {
            {{ school.name }}
          } @else {
            Caesura Core
          }
          @if (dashboard()?.school_year; as year) { · School year {{ year.label }} }
          @if (api.currentUser(); as user) { · {{ user.role }} }
        </p>

        @if (loading()) {
          <p class="mt-8 text-[#6B747E]">Loading dashboard…</p>
        } @else if (error()) {
          <p class="mt-8 rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-red-400" role="alert">
            Could not load the dashboard. Is the backend running?
          </p>
        } @else {
          @if (dashboard(); as d) {
            <div class="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <a routerLink="/inventory"
                 class="panel group transition-colors hover:border-white/20 {{ d.overdue_checkouts.count > 0 ? 'border-red-500/30 bg-red-500/5' : '' }}">
                <p class="panel-title">Overdue checkouts</p>
                <p class="kpi-value mt-2 {{ d.overdue_checkouts.count > 0 ? 'text-red-400' : '' }}">{{ d.overdue_checkouts.count }}</p>
                <p class="mt-1 text-xs text-[#6B747E] group-hover:text-[#9AA3AD]">Needs attention</p>
              </a>
              <a routerLink="/inventory"
                 class="panel group transition-colors hover:border-white/20 {{ d.pending_repairs.count > 0 ? 'border-amber-500/30 bg-amber-500/5' : '' }}">
                <p class="panel-title">Pending repairs</p>
                <p class="kpi-value mt-2 {{ d.pending_repairs.count > 0 ? 'text-amber-400' : '' }}">{{ d.pending_repairs.count }}</p>
                <p class="mt-1 text-xs text-[#6B747E] group-hover:text-[#9AA3AD]">Open tickets</p>
              </a>
              @if (d.fees_outstanding) {
                <a routerLink="/fees" class="panel group transition-colors hover:border-white/20">
                  <p class="panel-title">Fees balance</p>
                  <p class="kpi-value mt-2 text-[#5B8CFF]">{{ d.fees_outstanding.totals.balance | currency: 'USD': 'symbol': '1.0-0' }}</p>
                  <p class="mt-1 text-xs text-[#6B747E] group-hover:text-[#9AA3AD]">Outstanding this year</p>
                </a>
              }
              <a routerLink="/events"
                 class="panel group transition-colors hover:border-white/20 {{ d.upcoming_games.length > 0 ? 'border-emerald-500/30 bg-emerald-500/5' : '' }}">
                <p class="panel-title">Upcoming games</p>
                <p class="kpi-value mt-2 text-[#34D399]">{{ d.upcoming_games.length }}</p>
                <p class="mt-1 text-xs text-[#6B747E] group-hover:text-[#9AA3AD]">Games &amp; competitions</p>
              </a>
            </div>

            <div class="mt-4 grid gap-4 lg:grid-cols-3">
              <section class="panel lg:col-span-2">
                <div class="flex items-baseline justify-between">
                  <h2 class="text-lg font-semibold">Today</h2>
                  <a class="link text-sm" routerLink="/events">All events</a>
                </div>
                @if (d.today.events.length === 0) {
                  <p class="mt-3 text-sm text-[#6B747E]">Nothing scheduled today.</p>
                } @else {
                  <ul class="mt-3 divide-y divide-white/5">
                    @for (event of d.today.events; track event.id) {
                      <li class="py-2">
                        <p class="font-medium">{{ event.title }}</p>
                        <p class="text-sm text-[#9AA3AD]">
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

              <section class="panel">
                <div class="flex items-baseline justify-between">
                  <h2 class="text-lg font-semibold">Upcoming games &amp; competitions</h2>
                  <a class="link text-sm" routerLink="/events">Schedule</a>
                </div>
                @if (d.upcoming_games.length === 0) {
                  <p class="mt-3 text-sm text-[#6B747E]">No games or competitions coming up.</p>
                } @else {
                  <ul class="mt-3 divide-y divide-white/5">
                    @for (event of d.upcoming_games; track event.id) {
                      <li class="py-2">
                        <p class="font-medium">{{ event.title }}</p>
                        <p class="text-sm text-[#9AA3AD]">
                          {{ event.event_type | titlecase }} · {{ event.starts_at | date: 'mediumDate' }}
                          @if (event.call_time) { · Call time {{ event.call_time | date: 'shortTime' }} }
                          @if (event.location) { · {{ event.location }} }
                        </p>
                      </li>
                    }
                  </ul>
                }
              </section>

              <section class="panel {{ d.overdue_checkouts.count > 0 ? 'border-red-500/30' : '' }}">
                <div class="flex items-baseline justify-between">
                  <h2 class="text-lg font-semibold">Overdue checkouts</h2>
                  <a class="link text-sm" routerLink="/inventory">Inventory</a>
                </div>
                @if (d.overdue_checkouts.count === 0) {
                  <p class="mt-3 flex items-center gap-2 text-sm text-emerald-400">
                    <span class="h-2 w-2 rounded-full bg-emerald-400" aria-hidden="true"></span>
                    Nothing overdue. 🎺
                  </p>
                } @else {
                  <p class="mt-2 text-sm font-medium text-red-400">{{ d.overdue_checkouts.count }} overdue</p>
                  <ul class="mt-2 divide-y divide-white/5">
                    @for (checkout of d.overdue_checkouts.items; track checkout.id) {
                      <li class="py-2 text-sm">
                        {{ checkout.equipment_name }} — {{ checkout.student_full_name }}
                        <span class="text-[#6B747E]">(due {{ checkout.due_back | date: 'mediumDate' }})</span>
                      </li>
                    }
                  </ul>
                }
              </section>

              <section class="panel {{ d.pending_repairs.count > 0 ? 'border-amber-500/30' : '' }}">
                <div class="flex items-baseline justify-between">
                  <h2 class="text-lg font-semibold">Pending repairs</h2>
                  <a class="link text-sm" routerLink="/inventory">Inventory</a>
                </div>
                @if (d.pending_repairs.count === 0) {
                  <p class="mt-3 flex items-center gap-2 text-sm text-emerald-400">
                    <span class="h-2 w-2 rounded-full bg-emerald-400" aria-hidden="true"></span>
                    No open repair tickets.
                  </p>
                } @else {
                  <p class="mt-2 text-sm font-medium text-amber-400">{{ d.pending_repairs.count }} open</p>
                  <ul class="mt-2 divide-y divide-white/5">
                    @for (ticket of d.pending_repairs.items; track ticket.id) {
                      <li class="py-2 text-sm">
                        {{ ticket.equipment_name }} — {{ ticket.issue }}
                        <span class="text-[#6B747E]">({{ ticket.status }} · {{ ticket.priority }} · reported {{ ticket.reported_at | date: 'mediumDate' }})</span>
                      </li>
                    }
                  </ul>
                }
              </section>

              <section class="panel">
                <div class="flex items-baseline justify-between">
                  <h2 class="text-lg font-semibold">Fees outstanding</h2>
                  <a class="link text-sm" routerLink="/fees">Fees</a>
                </div>
                @if (!d.fees_outstanding) {
                  <p class="mt-3 text-sm text-[#6B747E]">No current school year.</p>
                } @else {
                  <div class="mt-3 h-2 w-full overflow-hidden rounded-full bg-white/10" role="img"
                       [attr.aria-label]="paidPercent(d) + '% of assessed fees paid'">
                    <div class="h-full rounded-full bg-[#34D399]" [style.width.%]="paidPercent(d)"></div>
                  </div>
                  <p class="mt-2 text-sm text-[#9AA3AD]">
                    {{ paidPercent(d) }}% paid of
                    {{ d.fees_outstanding.totals.assessed | currency: 'USD': 'symbol': '1.2-2' }}
                    assessed
                  </p>
                  <p class="mt-1 text-sm">
                    Paid {{ d.fees_outstanding.totals.paid | currency: 'USD': 'symbol': '1.2-2' }} ·
                    <strong class="text-[#F2F4F6]">Balance {{ d.fees_outstanding.totals.balance | currency: 'USD': 'symbol': '1.2-2' }}</strong>
                  </p>
                  <div class="mt-3 flex flex-wrap gap-2">
                    <span class="badge badge-red">{{ d.fees_outstanding.by_status.unpaid }} unpaid</span>
                    <span class="badge badge-amber">{{ d.fees_outstanding.by_status.partial }} partial</span>
                    <span class="badge badge-green">{{ d.fees_outstanding.by_status.paid }} paid</span>
                  </div>
                  @if (d.fees_outstanding.outstanding.length) {
                    <ul class="mt-3 divide-y divide-white/5">
                      @for (fee of d.fees_outstanding.outstanding; track fee.id) {
                        <li class="py-2 text-sm">
                          {{ fee.student_full_name }} — {{ fee.category_name }}
                          <span class="text-[#6B747E]">(balance {{ fee.balance | currency: 'USD': 'symbol': '1.2-2' }})</span>
                        </li>
                      }
                    </ul>
                  }
                }
              </section>

              <section class="panel lg:col-span-2">
                <div class="flex items-baseline justify-between">
                  <h2 class="text-lg font-semibold">Recent announcements</h2>
                  <a class="link text-sm" routerLink="/announcements">Feed</a>
                </div>
                @if (d.recent_announcements.length === 0) {
                  <p class="mt-3 text-sm text-[#6B747E]">No announcements yet.</p>
                } @else {
                  <ul class="mt-3 divide-y divide-white/5">
                    @for (post of d.recent_announcements; track post.id) {
                      <li class="py-2">
                        <p class="font-medium">
                          @if (post.is_pinned) { 📌 }
                          {{ post.title }}
                        </p>
                        <p class="text-sm text-[#6B747E]">{{ post.audience_label }} · {{ post.created_at | date: 'mediumDate' }}</p>
                      </li>
                    }
                  </ul>
                }
              </section>
            </div>
          } @else {
            <p class="mt-8 text-[#6B747E]">No dashboard data yet.</p>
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

  /** First name from full_name, falling back to the username. */
  firstName(): string {
    const user = this.api.currentUser();
    const source = (user?.full_name || user?.username || '').trim();
    if (!source) return 'there';
    return source.split(/\s+/)[0];
  }

  /** Paid share of assessed fees, 0-100; safe against missing/zero/NaN values. */
  paidPercent(d: DashboardResponse): number {
    const totals = d.fees_outstanding?.totals;
    if (!totals) return 0;
    const paid = Number(totals.paid);
    const assessed = Number(totals.assessed);
    if (!Number.isFinite(paid) || !Number.isFinite(assessed) || assessed <= 0) return 0;
    const pct = (paid / assessed) * 100;
    return Math.min(100, Math.max(0, Math.round(pct)));
  }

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