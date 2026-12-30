import { Component, computed, inject } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { ApiService } from './core/api.service';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterLink, RouterLinkActive, RouterOutlet],
  template: `
    <header class="sticky top-0 z-10 border-b border-white/[0.08] bg-[#0B0D10]/95 backdrop-blur">
      <nav class="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-3 px-6 py-3">
        <a routerLink="/" class="flex items-center gap-2 text-lg font-bold tracking-tight">
          <span class="grid h-8 w-8 place-items-center rounded-lg bg-gradient-to-br from-[#5B8CFF] to-[#EC4899] text-sm font-black text-white">C</span>
          Caesura Core
        </a>
        @if (api.isLoggedIn()) {
          <div class="order-3 w-full overflow-x-auto md:order-none md:w-auto md:flex-1" role="navigation" aria-label="Main">
            <div class="inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/5 p-1">
              <a routerLink="/" routerLinkActive="bg-white/10 text-[#F2F4F6]" [routerLinkActiveOptions]="{ exact: true }"
                 class="whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm font-medium text-[#9AA3AD] transition-colors hover:text-[#F2F4F6]">Dashboard</a>
              <a routerLink="/inventory" routerLinkActive="bg-white/10 text-[#F2F4F6]"
                 class="whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm font-medium text-[#9AA3AD] transition-colors hover:text-[#F2F4F6]">Inventory</a>
              <a routerLink="/students" routerLinkActive="bg-white/10 text-[#F2F4F6]"
                 class="whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm font-medium text-[#9AA3AD] transition-colors hover:text-[#F2F4F6]">Students</a>
              <a routerLink="/events" routerLinkActive="bg-white/10 text-[#F2F4F6]"
                 class="whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm font-medium text-[#9AA3AD] transition-colors hover:text-[#F2F4F6]">Events</a>
              <a routerLink="/fees" routerLinkActive="bg-white/10 text-[#F2F4F6]"
                 class="whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm font-medium text-[#9AA3AD] transition-colors hover:text-[#F2F4F6]">Fees</a>
              <a routerLink="/music" routerLinkActive="bg-white/10 text-[#F2F4F6]"
                 class="whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm font-medium text-[#9AA3AD] transition-colors hover:text-[#F2F4F6]">Music</a>
              <a routerLink="/announcements" routerLinkActive="bg-white/10 text-[#F2F4F6]"
                 class="whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm font-medium text-[#9AA3AD] transition-colors hover:text-[#F2F4F6]">Announcements</a>
              @if (api.isStaff()) {
                <a routerLink="/import-export" routerLinkActive="bg-white/10 text-[#F2F4F6]"
                   class="whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm font-medium text-[#9AA3AD] transition-colors hover:text-[#F2F4F6]">Import / Export</a>
              }
            </div>
          </div>
          <div class="ml-auto flex items-center gap-3">
            @if (api.currentUser(); as user) {
              <span class="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-gradient-to-br from-[#5B8CFF] to-[#7C5BFF] text-sm font-bold text-white" aria-hidden="true">{{ initials(user) }}</span>
              <span class="hidden text-sm sm:block">
                <span class="block font-medium leading-tight">{{ user.full_name || user.username || 'Signed in' }}</span>
                <span class="block text-xs leading-tight text-[#6B747E]">{{ user.role }}</span>
              </span>
            }
            <button type="button" (click)="logout()" class="btn-ghost !px-3 !py-1.5">Sign out</button>
          </div>
        } @else {
          <a routerLink="/login" class="ml-auto text-sm font-medium text-[#9AA3AD] transition-colors hover:text-[#F2F4F6]">Sign in</a>
        }
      </nav>
    </header>
    <router-outlet />
  `,
})
export class AppComponent {
  protected readonly api = inject(ApiService);
  private readonly router = inject(Router);

  protected initials(user: { username?: string; full_name?: string }): string {
    const source = (user.full_name || user.username || '').trim();
    if (!source) return '?';
    const parts = source.split(/\s+/).filter(Boolean);
    const letters = parts.length >= 2 ? parts[0][0] + parts[1][0] : source.slice(0, 2);
    return letters.toUpperCase();
  }

  logout(): void {
    this.api.logout();
    void this.router.navigate(['/login']);
  }
}