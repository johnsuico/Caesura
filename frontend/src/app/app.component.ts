import { Component, inject, signal } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { ApiService } from './core/api.service';

interface NavItem {
  label: string;
  path: string;
  role: 'all' | 'staff' | 'director';
  exact?: boolean;
}

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterLink, RouterLinkActive, RouterOutlet],
  template: `
    @if (api.isLoggedIn()) {
      <div class="flex min-h-screen">
        <aside class="sticky top-0 flex h-screen w-64 shrink-0 flex-col border-r border-white/[0.08] bg-[#0B0D10] transition-[width] duration-200"
               [style.width]="collapsed() ? '76px' : null">
          <div class="flex items-center gap-2 px-4 py-4" [class.px-3]="collapsed()">
            <a routerLink="/" title="Caesura Core"
               class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-[#5B8CFF] to-[#EC4899] text-base font-black text-white">C</a>
            @if (!collapsed()) {
              <span class="min-w-0 flex-1 truncate text-base font-bold tracking-tight">Caesura Core</span>
            }
            <button type="button" (click)="toggleCollapsed()" [title]="collapsed() ? 'Expand sidebar' : 'Collapse sidebar'"
                    [attr.aria-label]="collapsed() ? 'Expand sidebar' : 'Collapse sidebar'"
                    class="grid h-8 w-8 shrink-0 place-items-center rounded-lg text-[#9AA3AD] transition-colors hover:bg-white/5 hover:text-[#F2F4F6]"
                    [class.mx-auto]="collapsed()">
              <svg class="h-5 w-5 transition-transform duration-200" [class.rotate-180]="collapsed()" viewBox="0 0 24 24" fill="none"
                   stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M15.75 19.5 8.25 12l7.5-7.5" />
              </svg>
            </button>
          </div>

          <nav aria-label="Main" class="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto px-3 py-2">
            @for (item of nav; track item.path) {
              @if (item.role === 'all' || (item.role === 'staff' && api.isStaff()) || (item.role === 'director' && api.isDirector())) {
                <a [routerLink]="item.path"
                   routerLinkActive="!bg-white !text-[#0B0D10] !font-semibold shadow-sm"
                   [routerLinkActiveOptions]="item.exact ? { exact: true } : { exact: false }"
                   [title]="item.label" [attr.aria-label]="item.label"
                   class="flex items-center gap-3 whitespace-nowrap rounded-xl px-3 py-2.5 text-sm font-medium text-[#9AA3AD] transition-colors hover:bg-white/5 hover:text-[#F2F4F6]"
                   [class.justify-center]="collapsed()">
                  @switch (item.label) {
                    @case ('Dashboard') {
                      <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <rect x="3.75" y="3.75" width="7" height="7" rx="1.5" /><rect x="13.25" y="3.75" width="7" height="7" rx="1.5" />
                        <rect x="3.75" y="13.25" width="7" height="7" rx="1.5" /><rect x="13.25" y="13.25" width="7" height="7" rx="1.5" />
                      </svg>
                    }
                    @case ('Inventory') {
                      <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <path d="m21 7.5-9-5.25L3 7.5m18 0-9 5.25m9-5.25v9l-9 5.25M3 7.5l9 5.25M3 7.5v9l9 5.25m0-9v9" />
                      </svg>
                    }
                    @case ('Students') {
                      <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <circle cx="9" cy="8" r="3.25" /><path d="M2.75 19.5c0-3.1 2.8-5.25 6.25-5.25s6.25 2.15 6.25 5.25" />
                        <circle cx="17" cy="9" r="2.5" /><path d="M17.75 14.6c2.3.55 3.75 2.2 3.75 4.65" />
                      </svg>
                    }
                    @case ('Events') {
                      <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <rect x="3.5" y="5" width="17" height="15.5" rx="2.5" /><path d="M3.5 9.75h17M8 3v4M16 3v4" />
                        <path d="M8 13.5h.01M12 13.5h.01M16 13.5h.01M8 17h.01M12 17h.01" />
                      </svg>
                    }
                    @case ('Fees') {
                      <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <circle cx="12" cy="12" r="8.75" />
                        <path d="M12 7v10m2.643-7.818c-.56-.727-1.53-1.182-2.643-1.182-1.517 0-2.75.9-2.75 2s1.233 2 2.75 2 2.75.9 2.75 2-1.233 2-2.75 2c-1.113 0-2.083-.455-2.643-1.182" />
                      </svg>
                    }
                    @case ('Music') {
                      <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <path d="m9 9 10.5-3m0 6.5v3.75a2.25 2.25 0 1 1-1.5-2.122V9.75L9 12.75v6.5a2.25 2.25 0 1 1-1.5-2.122V9.375L9 9Z" />
                      </svg>
                    }
                    @case ('Announcements') {
                      <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <path d="M18.5 4.5v13L7.5 13.75V7.75l11-3.25Z" />
                        <path d="M7.5 7.75h-2a2 2 0 0 0-2 2v1a2 2 0 0 0 2 2h2" />
                        <path d="M9.75 14.4v3.85a1.85 1.85 0 0 0 3.7 0v-2.6" />
                      </svg>
                    }
                    @case ('Import / Export') {
                      <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <path d="M7.5 3.75v13.5m0 0 3-3m-3 3-3-3" />
                        <path d="M16.5 20.25V6.75m0 0-3 3m3-3 3 3" />
                      </svg>
                    }
                    @case ('Team') {
                      <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <circle cx="12" cy="7" r="3" /><path d="M5.75 19.75c0-3.2 2.8-5.4 6.25-5.4s6.25 2.2 6.25 5.4" />
                        <circle cx="4.5" cy="9.5" r="2.25" /><path d="M1.5 17c0-2.2 1.4-3.7 3.4-4.15" />
                        <circle cx="19.5" cy="9.5" r="2.25" /><path d="M22.5 17c0-2.2-1.4-3.7-3.4-4.15" />
                      </svg>
                    }
                  }
                  @if (!collapsed()) {
                    <span class="min-w-0 truncate">{{ item.label }}</span>
                  }
                </a>
              }
            }
          </nav>

          <div class="mt-auto border-t border-white/[0.08] px-3 py-3">
            @if (api.currentUser(); as user) {
              <div class="mb-2 flex items-center gap-3 rounded-xl px-1 py-1" [class.justify-center]="collapsed()">
                <span class="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-gradient-to-br from-[#5B8CFF] to-[#7C5BFF] text-sm font-bold text-white" aria-hidden="true">{{ initials(user) }}</span>
                @if (!collapsed()) {
                  <span class="min-w-0 flex-1 text-sm">
                    <span class="block truncate font-medium leading-tight">{{ user.full_name || user.username || 'Signed in' }}</span>
                    <span class="block truncate text-xs leading-tight text-[#6B747E]">{{ user.role }}</span>
                  </span>
                }
              </div>
            }
            <button type="button" (click)="logout()" title="Sign out" [attr.aria-label]="'Sign out'"
                    class="flex w-full items-center gap-3 whitespace-nowrap rounded-xl px-3 py-2.5 text-sm font-medium text-[#9AA3AD] transition-colors hover:bg-white/5 hover:text-[#F2F4F6]"
                    [class.justify-center]="collapsed()">
              <svg class="h-5 w-5 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M15.75 9V5.25A2.25 2.25 0 0 0 13.5 3h-6A2.25 2.25 0 0 0 5.25 5.25v13.5A2.25 2.25 0 0 0 7.5 21h6a2.25 2.25 0 0 0 2.25-2.25V15" />
                <path d="M12.75 12h8.25m0 0-3-3m3 3-3 3" />
              </svg>
              @if (!collapsed()) {
                <span>Sign out</span>
              }
            </button>
          </div>
        </aside>
        <main class="min-w-0 flex-1">
          <router-outlet />
        </main>
      </div>
    } @else {
      <header class="sticky top-0 z-10 border-b border-white/[0.08] bg-[#0B0D10]/95 backdrop-blur">
        <nav class="mx-auto flex max-w-7xl items-center px-6 py-3">
          <a routerLink="/" class="flex items-center gap-2 text-lg font-bold tracking-tight">
            <span class="grid h-8 w-8 place-items-center rounded-lg bg-gradient-to-br from-[#5B8CFF] to-[#EC4899] text-sm font-black text-white">C</span>
            Caesura Core
          </a>
          <a routerLink="/login" class="ml-auto text-sm font-medium text-[#9AA3AD] transition-colors hover:text-[#F2F4F6]">Sign in</a>
        </nav>
      </header>
      <main class="min-w-0">
        <router-outlet />
      </main>
    }
  `,
})
export class AppComponent {
  protected readonly api = inject(ApiService);
  private readonly router = inject(Router);

  protected readonly collapsed = signal<boolean>(
    typeof window !== 'undefined' && typeof window.innerWidth === 'number'
      ? window.innerWidth < 640
      : false,
  );

  protected readonly nav: NavItem[] = [
    { label: 'Dashboard', path: '/', role: 'all', exact: true },
    { label: 'Inventory', path: '/inventory', role: 'all' },
    { label: 'Students', path: '/students', role: 'all' },
    { label: 'Events', path: '/events', role: 'all' },
    { label: 'Fees', path: '/fees', role: 'all' },
    { label: 'Music', path: '/music', role: 'all' },
    { label: 'Announcements', path: '/announcements', role: 'all' },
    { label: 'Import / Export', path: '/import-export', role: 'staff' },
    { label: 'Team', path: '/team', role: 'director' },
  ];

  protected toggleCollapsed(): void {
    this.collapsed.update((value) => !value);
  }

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