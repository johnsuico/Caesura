import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable, map, mergeMap, of } from 'rxjs';

import type { PaginatedResponse } from './inventory.service';

export interface MusicPart {
  id: number;
  selection: number;
  instrument: string;
  copies: number;
  location: string;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface MusicSelection {
  id: number;
  school: number;
  title: string;
  composer: string;
  arranger: string;
  grade_level: string | null;
  duration_seconds: number | null;
  publisher: string;
  storage_location: string;
  notes: string;
  pdf_file?: string | null;
  pdf_filename?: string | null;
  pdf_url?: string | null;
  part_count: number;
  parts: MusicPart[];
  created_at: string;
  updated_at: string;
}

export interface Setlist {
  id: number;
  school: number;
  event: number;
  event_title: string;
  title: string;
  notes: string;
  item_count: number;
  created_at: string;
  updated_at: string;
}

export interface SetlistItem {
  id: number;
  setlist: number;
  setlist_title: string;
  selection: number;
  selection_title: string;
  order: number;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface MusicSelectionPayload {
  school: number;
  title: string;
  composer?: string;
  arranger?: string;
  grade_level?: string | null;
  duration_seconds?: number | null;
  publisher?: string;
  storage_location?: string;
  notes?: string;
}

/** Thin client over the Phase 1B music endpoints (auth via interceptor). */
@Injectable({ providedIn: 'root' })
export class MusicService {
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

  listSelections(): Observable<MusicSelection[]> {
    return this.listAll<MusicSelection>('/api/music-selections/');
  }

  createSelection(payload: MusicSelectionPayload): Observable<MusicSelection> {
    return this.http.post<MusicSelection>('/api/music-selections/', payload);
  }

  /** Attach (or replace) a selection's score PDF via multipart PATCH (D28). */
  uploadPdf(selectionId: number, file: File): Observable<MusicSelection> {
    const form = new FormData();
    form.append('pdf_file', file, file.name);
    return this.http.patch<MusicSelection>(`/api/music-selections/${selectionId}/`, form);
  }

  createPart(payload: { selection: number; instrument: string; copies: number; location?: string; notes?: string }): Observable<MusicPart> {
    return this.http.post<MusicPart>('/api/music-parts/', payload);
  }

  listSetlists(): Observable<Setlist[]> {
    return this.listAll<Setlist>('/api/setlists/');
  }

  createSetlist(payload: { school: number; event: number; title: string; notes?: string }): Observable<Setlist> {
    return this.http.post<Setlist>('/api/setlists/', payload);
  }

  listSetlistItems(setlistId: number): Observable<SetlistItem[]> {
    return this.listAll<SetlistItem>(`/api/setlist-items/?setlist=${setlistId}`);
  }

  addSetlistItem(payload: { setlist: number; selection: number; order: number; notes?: string }): Observable<SetlistItem> {
    return this.http.post<SetlistItem>('/api/setlist-items/', payload);
  }
}
