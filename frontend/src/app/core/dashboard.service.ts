import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import type { Announcement } from './announcements.service';
import type { Event } from './events.service';
import type { StudentFee } from './fees.service';
import type { Checkout, RepairTicket } from './inventory.service';

export interface DashboardSchool {
  id: number;
  name: string;
}

export interface DashboardSchoolYear {
  id: number;
  label: string;
}

export interface DashboardToday {
  date: string;
  events: Event[];
}

export interface DashboardFeesTotals {
  assessed: string;
  paid: string;
  balance: string;
  fees: number;
  students: number;
}

export interface DashboardFees {
  school_year: number;
  school_year_label: string;
  totals: DashboardFeesTotals;
  by_status: { paid: number; partial: number; unpaid: number };
  outstanding: StudentFee[];
}

/**
 * Response of GET /api/dashboard/ (Phase 1B Slice 6). Read-only aggregate:
 * each section reuses that section's own read scoping server-side, so
 * parents/students only ever see their own checkouts, fees, and
 * announcements here too.
 */
export interface DashboardResponse {
  school: DashboardSchool | null;
  school_year: DashboardSchoolYear | null;
  generated_at: string;
  today: DashboardToday;
  upcoming_games: Event[];
  overdue_checkouts: { count: number; items: Checkout[] };
  pending_repairs: { count: number; items: RepairTicket[] };
  fees_outstanding: DashboardFees | null;
  recent_announcements: Announcement[];
}

/** Thin client over the dashboard aggregate (auth via interceptor). */
@Injectable({ providedIn: 'root' })
export class DashboardService {
  private readonly http = inject(HttpClient);

  getDashboard(): Observable<DashboardResponse> {
    return this.http.get<DashboardResponse>('/api/dashboard/');
  }
}
