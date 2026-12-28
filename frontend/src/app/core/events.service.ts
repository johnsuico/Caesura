import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable, map, mergeMap, of } from 'rxjs';

import type { PaginatedResponse } from './inventory.service';

export type EventType = 'rehearsal' | 'game' | 'competition' | 'travel' | 'other';
export type AttendanceStatus = 'present' | 'tardy' | 'excused' | 'absent' | 'no_call';

export interface Event {
  id: number;
  school: number;
  school_year: number;
  ensemble: number | null;
  title: string;
  event_type: EventType;
  starts_at: string;
  ends_at: string | null;
  call_time: string | null;
  location: string;
  requires_uniform: boolean;
  travel_notes: string;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface AttendanceRecord {
  id: number;
  event: number;
  student: number;
  status: AttendanceStatus;
  recorded_by: number | null;
  note: string;
  created_at: string;
  updated_at: string;
}

export interface AttendanceSummaryRow {
  student: number;
  full_name: string;
  grade: number;
  section: string;
  instrument: string;
  present: number;
  tardy: number;
  excused: number;
  absent: number;
  no_call: number;
  total: number;
  present_pct: number | null;
}

export interface AttendanceSummarySection {
  section: string;
  present: number;
  tardy: number;
  excused: number;
  absent: number;
  no_call: number;
  total: number;
  students: number;
}

export interface AttendanceSummary {
  school_year: number;
  section: string | null;
  ensemble: string | null;
  by_student: AttendanceSummaryRow[];
  by_section: AttendanceSummarySection[];
}

export interface EventPayload {
  school: number;
  school_year: number;
  ensemble?: number | null;
  title: string;
  event_type: EventType;
  starts_at: string;
  ends_at?: string | null;
  call_time?: string | null;
  location?: string;
  requires_uniform?: boolean;
  travel_notes?: string;
  notes?: string;
}

/** Thin client over the Phase 1B events/attendance endpoints (auth via interceptor). */
@Injectable({ providedIn: 'root' })
export class EventsService {
  private readonly http = inject(HttpClient);

  private listAll<T>(path: string): Observable<T[]> {
    const fetchAll = (url: string): Observable<T[]> =>
      this.http.get<PaginatedResponse<T>>(this.toRelative(url)).pipe(
        mergeMap((page) =>
          (page.next ? fetchAll(page.next) : of([] as T[])).pipe(map((rest) => [...page.results, ...rest])),
        ),
      );
    return fetchAll(path);
  }

  private toRelative(url: string): string {
    if (url.startsWith('http://') || url.startsWith('https://')) {
      const parsed = new URL(url);
      return parsed.pathname + parsed.search;
    }
    return url;
  }

  listEvents(upcoming = false): Observable<Event[]> {
    return this.listAll<Event>(upcoming ? '/api/events/?upcoming=1' : '/api/events/');
  }

  createEvent(payload: EventPayload): Observable<Event> {
    return this.http.post<Event>('/api/events/', payload);
  }

  listAttendance(eventId?: number): Observable<AttendanceRecord[]> {
    return this.listAll<AttendanceRecord>(
      eventId ? `/api/attendance/?event=${eventId}` : '/api/attendance/',
    );
  }

  markAttendance(
    event: number,
    records: { student: number; status: AttendanceStatus; note?: string }[],
  ): Observable<AttendanceRecord[]> {
    return this.http.post<AttendanceRecord[]>('/api/attendance/mark/', { event, records });
  }

  getSummary(schoolYear: number, section?: string): Observable<AttendanceSummary> {
    const query = new URLSearchParams({ school_year: String(schoolYear) });
    if (section) { query.set('section', section); }
    return this.http.get<AttendanceSummary>(`/api/attendance/summary/?${query.toString()}`);
  }
}
