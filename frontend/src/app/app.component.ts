import { Component, inject } from '@angular/core';
import { Router, RouterLink, RouterOutlet } from '@angular/router';
import { ApiService } from './core/api.service';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterLink, RouterOutlet],
  template: `
    <header class="border-b border-slate-200 bg-white">
      <nav class="mx-auto flex max-w-6xl items-center gap-6 px-6 py-3">
        <a routerLink="/" class="text-lg font-bold tracking-tight">Caesura Core</a>
        @if (api.isLoggedIn()) {
          <a routerLink="/" class="text-sm font-medium text-slate-700 hover:text-slate-900">Dashboard</a>
          <a routerLink="/inventory" class="text-sm font-medium text-slate-700 hover:text-slate-900">Inventory</a>
          <a routerLink="/students" class="text-sm font-medium text-slate-700 hover:text-slate-900">Students</a>
          <a routerLink="/events" class="text-sm font-medium text-slate-700 hover:text-slate-900">Events</a>
          <a routerLink="/fees" class="text-sm font-medium text-slate-700 hover:text-slate-900">Fees</a>
          <a routerLink="/music" class="text-sm font-medium text-slate-700 hover:text-slate-900">Music</a>
          <a routerLink="/announcements" class="text-sm font-medium text-slate-700 hover:text-slate-900">Announcements</a>
          @if (api.isStaff()) {
            <a routerLink="/import-export" class="text-sm font-medium text-slate-700 hover:text-slate-900">Import / Export</a>
          }
          <span class="ml-auto text-sm text-slate-600">
            {{ api.currentUser()?.full_name || api.currentUser()?.username || 'Signed in' }}
            @if (api.currentUser(); as user) { <span class="text-slate-400">({{ user.role }})</span> }
          </span>
          <button type="button" (click)="logout()" class="rounded border border-slate-300 px-3 py-1 text-sm font-medium hover:bg-slate-50">Sign out</button>
        } @else {
          <a routerLink="/login" class="ml-auto text-sm font-medium text-slate-700 hover:text-slate-900">Sign in</a>
        }
      </nav>
    </header>
    <router-outlet />
  `,
})
export class AppComponent {
  protected readonly api = inject(ApiService);
  private readonly router = inject(Router);

  logout(): void {
    this.api.logout();
    void this.router.navigate(['/login']);
  }
}
