import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService, UserProfile } from '../../core/api.service';

/** Raw role values accepted by the API (POST /api/auth/users/). */
const ROLES = ['director', 'assistant', 'parent', 'student'] as const;

/** Display-value -> badge class map (UserProfileSerializer returns get_role_display()). */
const BADGE: Record<string, string> = {
  Director: 'badge-blue',
  Assistant: 'badge-green',
  Parent: 'badge-amber',
  Student: 'badge-grey',
};

@Component({
  selector: 'app-team',
  standalone: true,
  imports: [FormsModule],
  template: `
    <main class="mx-auto max-w-6xl px-6 py-10">
      <h1 class="text-3xl font-bold tracking-tight">Team</h1>
      <p class="mt-2 muted">Staff accounts for your school. New users are created inside your school — the school cannot be changed from this page.</p>

      @if (loading()) {
        <p class="mt-8 text-[#6B747E]">Loading team…</p>
      } @else if (error()) {
        <p class="mt-8 rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-red-400" role="alert">{{ error() }}</p>
      } @else {
        <div class="mt-8 grid gap-6 lg:grid-cols-[1fr_380px]">
          <section class="panel">
            <h2 class="panel-title">Members ({{ users().length }})</h2>
            @if (users().length === 0) {
              <p class="mt-4 muted">No users in your school yet.</p>
            } @else {
              <ul class="mt-4 divide-y divide-white/[0.06]">
                @for (user of users(); track user.id) {
                  <li class="flex items-center justify-between gap-4 py-3">
                    <div class="min-w-0">
                      <p class="truncate text-sm font-medium">
                        {{ user.full_name || user.username }}
                        <span class="muted font-normal">· {{ user.username }}</span>
                      </p>
                      <p class="truncate text-xs text-[#6B747E]">{{ user.email }}</p>
                    </div>
                    <span class="badge" [class]="badgeClass(user.role)">{{ user.role }}</span>
                  </li>
                }
              </ul>
            }
          </section>

          <section class="panel h-fit">
            <h2 class="panel-title">Add member</h2>
            @if (notice()) {
              <p class="mt-4 rounded-xl border border-emerald-500/20 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-400" role="status">{{ notice() }}</p>
            }
            @if (formError()) {
              <p class="mt-4 rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-400" role="alert">{{ formError() }}</p>
            }
            <form class="mt-4 space-y-3" (ngSubmit)="createUser()">
              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="mb-1 block text-xs font-medium muted" for="first_name">First name</label>
                  <input id="first_name" name="first_name" class="input w-full" type="text" required [(ngModel)]="form.first_name" autocomplete="given-name" />
                </div>
                <div>
                  <label class="mb-1 block text-xs font-medium muted" for="last_name">Last name</label>
                  <input id="last_name" name="last_name" class="input w-full" type="text" required [(ngModel)]="form.last_name" autocomplete="family-name" />
                </div>
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium muted" for="username">Username</label>
                <input id="username" name="username" class="input w-full" type="text" required [(ngModel)]="form.username" autocomplete="off" />
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium muted" for="email">Email</label>
                <input id="email" name="email" class="input w-full" type="email" required [(ngModel)]="form.email" autocomplete="email" />
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium muted" for="phone">Phone</label>
                <input id="phone" name="phone" class="input w-full" type="text" [(ngModel)]="form.phone" autocomplete="tel" />
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium muted" for="role">Role</label>
                <select id="role" name="role" class="input w-full" required [(ngModel)]="form.role">
                  @for (role of roles; track role) {
                    <option [value]="role">{{ role }}</option>
                  }
                </select>
              </div>
              <div>
                <label class="mb-1 block text-xs font-medium muted" for="password">Password</label>
                <input id="password" name="password" class="input w-full" type="password" required minlength="8" [(ngModel)]="form.password" autocomplete="new-password" />
                <p class="mt-1 text-xs text-[#6B747E]">At least 8 characters.</p>
              </div>
              <button type="submit" class="btn-primary w-full" [disabled]="submitting() || !formValid()">
                {{ submitting() ? 'Creating…' : 'Create user' }}
              </button>
            </form>
          </section>
        </div>
      }
    </main>
  `,
})
export class TeamComponent implements OnInit {
  protected readonly api = inject(ApiService);
  protected readonly roles = ROLES;

  protected readonly users = signal<UserProfile[]>([]);
  protected readonly loading = signal(true);
  protected readonly error = signal<string | null>(null);
  protected readonly submitting = signal(false);
  protected readonly notice = signal<string | null>(null);
  protected readonly formError = signal<string | null>(null);

  protected readonly form = {
    first_name: '',
    last_name: '',
    username: '',
    email: '',
    phone: '',
    password: '',
    role: 'assistant' as string,
  };

  ngOnInit(): void {
    this.loadUsers();
  }

  protected badgeClass(role: string): string {
    return BADGE[role] ?? 'badge-grey';
  }

  protected formValid(): boolean {
    const f = this.form;
    return Boolean(
      f.first_name.trim() &&
        f.last_name.trim() &&
        f.username.trim() &&
        f.email.trim() &&
        f.password.length >= 8 &&
        ROLES.includes(f.role as (typeof ROLES)[number]),
    );
  }

  private loadUsers(): void {
    this.api.listUsers().subscribe({
      next: (users) => { this.users.set(users); this.loading.set(false); },
      error: () => { this.error.set('Could not load team members.'); this.loading.set(false); },
    });
  }

  protected createUser(): void {
    if (!this.formValid()) return;
    this.submitting.set(true);
    this.notice.set(null);
    this.formError.set(null);
    this.api
      .createUser({
        username: this.form.username.trim(),
        email: this.form.email.trim(),
        first_name: this.form.first_name.trim(),
        last_name: this.form.last_name.trim(),
        phone: this.form.phone.trim(),
        password: this.form.password,
        role: this.form.role,
      })
      .subscribe({
        next: (created) => {
          this.users.update((all) => [...all, created]);
          this.form.first_name = '';
          this.form.last_name = '';
          this.form.username = '';
          this.form.email = '';
          this.form.phone = '';
          this.form.password = '';
          this.form.role = 'assistant';
          this.submitting.set(false);
          this.notice.set(`Created ${created.username} (${created.role}).`);
        },
        error: (err: { error?: unknown }) => {
          this.submitting.set(false);
          this.formError.set(`Could not create user: ${this.describeError(err.error)}`);
        },
      });
  }

  /** Flatten DRF validation errors ({field: [msgs] | "msg"} or {detail: ...}). */
  private describeError(error: unknown): string {
    if (!error || typeof error !== 'object') return 'unknown error';
    const parts: string[] = [];
    for (const [field, messages] of Object.entries(error as Record<string, unknown>)) {
      if (field === 'detail') { parts.push(String(messages)); continue; }
      const list = Array.isArray(messages) ? messages : [messages];
      parts.push(`${field}: ${list.join(' ')}`);
    }
    return parts.join(' · ') || 'unknown error';
  }
}