import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { switchMap } from 'rxjs';
import { ApiService } from '../../core/api.service';

const DEMO_ACCOUNTS = [
  { username: 'director', role: 'Director' },
  { username: 'assistant', role: 'Assistant' },
  { username: 'parent', role: 'Parent' },
  { username: 'student', role: 'Student' },
];

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [FormsModule],
  template: `
    <main class="mx-auto max-w-md px-6 py-16">
      <h1 class="text-3xl font-bold tracking-tight">Sign in to Caesura Core</h1>
      <p class="mt-2 text-slate-600">Demo accounts use the password <code>caesura-core-demo</code>.</p>

      <form class="mt-8 space-y-4 rounded-lg border border-slate-200 bg-white p-6 shadow-sm" (ngSubmit)="login()">
        <div>
          <label class="block text-sm font-medium" for="username">Username</label>
          <input id="username" name="username" type="text" required autocomplete="username"
                 [(ngModel)]="username" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" />
        </div>
        <div>
          <label class="block text-sm font-medium" for="password">Password</label>
          <input id="password" name="password" type="password" required autocomplete="current-password"
                 [(ngModel)]="password" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" />
        </div>
        @if (error()) {
          <p class="rounded bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">{{ error() }}</p>
        }
        <button type="submit" [disabled]="submitting()"
                class="w-full rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">
          {{ submitting() ? 'Signing in…' : 'Sign in' }}
        </button>
      </form>

      <div class="mt-6 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
        <p class="text-sm font-medium">Demo accounts (password: <code>caesura-core-demo</code>)</p>
        <ul class="mt-2 space-y-1">
          @for (account of demoAccounts; track account.username) {
            <li>
              <button type="button" (click)="fillDemo(account.username)"
                      class="text-sm text-slate-700 hover:text-slate-900 hover:underline">
                {{ account.username }} — {{ account.role }}
              </button>
            </li>
          }
        </ul>
      </div>
    </main>
  `,
})
export class LoginComponent {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly demoAccounts = DEMO_ACCOUNTS;
  readonly submitting = signal(false);
  readonly error = signal<string | null>(null);
  username = '';
  password = '';

  fillDemo(username: string): void {
    this.username = username;
    this.password = 'caesura-core-demo';
    this.error.set(null);
  }

  login(): void {
    if (!this.username || !this.password || this.submitting()) {
      return;
    }
    this.submitting.set(true);
    this.error.set(null);
    this.api
      .login(this.username, this.password)
      .pipe(switchMap(() => this.api.loadCurrentUser()))
      .subscribe({
        next: () => {
          const returnUrl = this.route.snapshot.queryParamMap.get('returnUrl');
          void this.router.navigateByUrl(returnUrl && returnUrl.startsWith('/') ? returnUrl : '/inventory');
        },
        error: (err: unknown) => {
          this.submitting.set(false);
          this.error.set(
            err && typeof err === 'object' && 'status' in err && err.status === 401
              ? 'Invalid username or password.'
              : 'Could not reach the API. Is the backend running on :8000?',
          );
        },
      });
  }
}
