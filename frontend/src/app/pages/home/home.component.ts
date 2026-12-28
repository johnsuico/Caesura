import { Component, inject, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';

/** Phase 0 placeholder home: proves the frontend talks to the API. */
@Component({
  selector: 'app-home',
  standalone: true,
  imports: [RouterLink],
  template: `
    <main class="mx-auto max-w-3xl px-6 py-16">
      <h1 class="text-4xl font-bold tracking-tight">Caesura</h1>
      <p class="mt-3 text-lg text-slate-600">
        Open source marching band management. One place for students, rehearsals,
        games, instruments, uniforms, music, fees, and announcements.
      </p>

      <div class="mt-8 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
        <p class="font-medium">Backend status</p>
        @if (loading()) {
          <p class="text-slate-500">Checking /api/health/ ...</p>
        } @else if (apiUp()) {
          <p class="text-emerald-700">API is up: {{ service() }}</p>
        } @else {
          <p class="text-red-700">API unreachable. Is the backend running on :8000?</p>
        }
      </div>

      <p class="mt-6 text-sm text-slate-500">
        Phase 1A: inventory checkout is live —
        <a class="font-medium text-slate-700 underline" routerLink="/inventory">open Inventory</a>
        (sign in first if needed).
      </p>
    </main>
  `,
})
export class HomeComponent implements OnInit {
  private readonly api = inject(ApiService);
  readonly loading = signal(true);
  readonly apiUp = signal(false);
  readonly service = signal('');

  ngOnInit(): void {
    this.api.health().subscribe({
      next: (res) => {
        this.apiUp.set(res.status === 'ok');
        this.service.set(res.service);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
  }
}
