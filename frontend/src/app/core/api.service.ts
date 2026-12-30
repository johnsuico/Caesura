import { HttpClient } from '@angular/common/http';
import { inject, Injectable, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';

export type ImportKind = 'students' | 'inventory' | 'music';
export type ExportKind = ImportKind | 'attendance' | 'fees';

export interface ImportTemplateField {
  name: string;
  required: boolean;
  aliases: string[];
  example: string;
}

export interface ImportTemplatesResponse {
  kind: ImportKind;
  fields: ImportTemplateField[];
  sample_csv: string;
}

export interface ImportErrorRow {
  row: number;
  field: string;
  message: string;
  value: string | null;
}

export interface ImportPreviewResponse {
  kind: ImportKind;
  school: number | null;
  total_rows: number;
  valid_rows: number;
  error_count: number;
  errors: ImportErrorRow[];
  preview: Record<string, unknown>[];
}

export interface ImportCommitResponse {
  kind: ImportKind;
  school: number | null;
  total_rows: number;
  created: number;
  updated: number;
  skipped: number;
  errors: ImportErrorRow[];
}

export interface HealthResponse {
  status: string;
  service: string;
}

export interface TokenResponse {
  access: string;
  refresh: string;
  role: string;
  school_id: number | null;
  full_name: string;
}

export interface UserProfile {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  phone: string;
  role: string;
  school: number | null;
}

export interface RefreshResponse {
  access: string;
  refresh: string;
}

export interface CreateUserPayload {
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  phone?: string;
  password: string;
  role: string;
}

/** Thin client over the Caesura Core REST API. Base URL is /api (proxied in dev). */
@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly accessToken = signal<string | null>(
    localStorage.getItem('caesura_core_access_token'),
  );
  /** Raw role value from the token claims ('director' | 'assistant' | ...). */
  readonly role = signal<string | null>(localStorage.getItem('caesura_core_role'));
  readonly currentUser = signal<UserProfile | null>(null);

  health(): Observable<HealthResponse> {
    return this.http.get<HealthResponse>('/api/health/');
  }

  getAccessToken(): string | null {
    return this.accessToken();
  }

  login(username: string, password: string): Observable<TokenResponse> {
    return this.http
      .post<TokenResponse>('/api/auth/token/', { username, password })
      .pipe(
        tap((tokens) => {
          this.accessToken.set(tokens.access);
          this.role.set(tokens.role);
          localStorage.setItem('caesura_core_access_token', tokens.access);
          localStorage.setItem('caesura_core_refresh_token', tokens.refresh);
          localStorage.setItem('caesura_core_role', tokens.role);
        }),
      );
  }

  /** Exchange the stored refresh token for a fresh access token. */
  refresh(): Observable<RefreshResponse> {
    const refresh = localStorage.getItem('caesura_core_refresh_token');
    return this.http
      .post<RefreshResponse>('/api/auth/token/refresh/', { refresh })
      .pipe(
        tap((tokens) => {
          this.accessToken.set(tokens.access);
          localStorage.setItem('caesura_core_access_token', tokens.access);
          localStorage.setItem('caesura_core_refresh_token', tokens.refresh);
        }),
      );
  }

  /** Fetch /api/auth/me/ and cache the profile in the currentUser signal. */
  loadCurrentUser(): Observable<UserProfile> {
    return this.me().pipe(tap((profile) => this.currentUser.set(profile)));
  }

  me(): Observable<UserProfile> {
    const token = this.accessToken();
    return this.http.get<UserProfile>('/api/auth/me/', {
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    });
  }

  isLoggedIn(): boolean {
    return this.accessToken() !== null;
  }

  logout(): void {
    this.accessToken.set(null);
    this.role.set(null);
    this.currentUser.set(null);
    localStorage.removeItem('caesura_core_access_token');
    localStorage.removeItem('caesura_core_refresh_token');
    localStorage.removeItem('caesura_core_role');
  }

  isStaff(): boolean {
    return this.role() === 'director' || this.role() === 'assistant';
  }

  isDirector(): boolean {
    return this.role() === 'director';
  }

  // --- Admin user management (Phase 3, DECISIONS D32) ---

  /** Director-only: create a user (any role, including director) in the caller's school. */
  createUser(payload: CreateUserPayload): Observable<UserProfile> {
    return this.http.post<UserProfile>('/api/auth/users/', payload);
  }

  /** Director-only: list users of the caller's school. */
  listUsers(): Observable<UserProfile[]> {
    return this.http.get<UserProfile[]>('/api/auth/users/');
  }

  // --- Import & Export (Phase 1B Slice 7, SPEC section 5.8) ---

  importTemplates(kind: ImportKind): Observable<ImportTemplatesResponse> {
    return this.http.get<ImportTemplatesResponse>('/api/import-export/templates/', {
      params: { kind },
    });
  }

  /** POST a CSV for dry-run validation. Never writes to the database. */
  importExportPreview(kind: ImportKind, file: File, school?: number): Observable<ImportPreviewResponse> {
    const form = new FormData();
    form.append('kind', kind);
    form.append('file', file);
    if (school) form.append('school', String(school));
    return this.http.post<ImportPreviewResponse>('/api/import-export/preview/', form);
  }

  /** POST a CSV to upsert only the valid rows (atomic, server-side re-validation). */
  importExportCommit(kind: ImportKind, file: File, school?: number): Observable<ImportCommitResponse> {
    const form = new FormData();
    form.append('kind', kind);
    form.append('file', file);
    if (school) form.append('school', String(school));
    return this.http.post<ImportCommitResponse>('/api/import-export/commit/', form);
  }

  /** Download a CSV export as a blob; the caller triggers the browser download. */
  exportCsv(kind: ExportKind, school?: number, schoolYear?: number): Observable<Blob> {
    const params: Record<string, string> = { kind };
    if (school) params['school'] = String(school);
    if (schoolYear) params['school_year'] = String(schoolYear);
    return this.http.get('/api/import-export/export/', { params, responseType: 'blob' });
  }
}
