import { HttpErrorResponse, HttpInterceptorFn, HttpRequest } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, switchMap, throwError } from 'rxjs';
import { ApiService } from './api.service';

const PUBLIC_PATHS = [
  '/api/health/',
  '/api/auth/token/',
  '/api/auth/token/refresh/',
  '/api/auth/register/',
];

/**
 * Attaches the stored JWT as a Bearer header to every /api/ call, and on a
 * single 401 retries the request once after refreshing the access token.
 */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const api = inject(ApiService);
  if (!req.url.startsWith('/api/') || PUBLIC_PATHS.includes(req.url)) {
    return next(req);
  }
  const token = api.getAccessToken();
  const authed = token
    ? req.clone({ setHeaders: { Authorization: `Bearer ${token}` } })
    : req;
  return next(authed).pipe(
    catchError((error: HttpErrorResponse) => {
      if (error.status !== 401 || req.headers.has('X-Caesura-Core-Refreshed')) {
        if (error.status === 401 && token) {
          api.logout();
        }
        return throwError(() => error);
      }
      return api.refresh().pipe(
        switchMap((tokens) =>
          next(
            req.clone({
              setHeaders: {
                Authorization: `Bearer ${tokens.access}`,
                'X-Caesura-Core-Refreshed': 'true',
              },
            }),
          ),
        ),
        catchError((refreshError: unknown) => {
          api.logout();
          return throwError(() => refreshError);
        }),
      );
    }),
  );
};
