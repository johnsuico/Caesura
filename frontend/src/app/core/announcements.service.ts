import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable, map, mergeMap, of } from 'rxjs';

import type { PaginatedResponse } from './inventory.service';

export type AudienceType = 'all' | 'grade' | 'section' | 'ensemble';

export interface Announcement {
  id: number;
  school: number;
  author: number | null;
  author_name: string | null;
  title: string;
  body: string;
  audience_type: AudienceType;
  audience_target: string;
  ensemble: number | null;
  audience_label: string;
  is_pinned: boolean;
  published_at: string | null;
  expires_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AnnouncementPayload {
  school: number;
  title: string;
  body: string;
  audience_type?: AudienceType;
  audience_target?: string;
  ensemble?: number | null;
  is_pinned?: boolean;
  published_at?: string | null;
  expires_at?: string | null;
}

/** Thin client over the Phase 1B announcements endpoints (auth via interceptor).
 * Visibility is computed server-side from the caller's students, so the
 * feed only ever contains announcements the caller should see. */
@Injectable({ providedIn: 'root' })
export class AnnouncementsService {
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

  listAnnouncements(): Observable<Announcement[]> {
    return this.listAll<Announcement>('/api/announcements/');
  }

  createAnnouncement(payload: AnnouncementPayload): Observable<Announcement> {
    return this.http.post<Announcement>('/api/announcements/', payload);
  }

  deleteAnnouncement(id: number): Observable<unknown> {
    return this.http.delete(`/api/announcements/${id}/`);
  }
}
