import { HttpClient } from '@angular/common/http';
import { inject, Injectable, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';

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
}
