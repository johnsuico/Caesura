import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { forkJoin } from 'rxjs';
import { ApiService } from '../../core/api.service';
import {
  Checkout,
  EquipmentItem,
  InventoryService,
  RepairTicket,
  Student,
} from '../../core/inventory.service';

const CONDITIONS = ['excellent', 'good', 'fair', 'poor', 'damaged'];
const CATEGORIES = ['instrument', 'uniform', 'prop', 'pit_equipment', 'other'];
const PRIORITIES = ['low', 'normal', 'high', 'urgent'];

@Component({
  selector: 'app-inventory',
  standalone: true,
  imports: [DatePipe, FormsModule],
  template: `
    <main class="mx-auto max-w-6xl px-6 py-10">
      <h1 class="text-3xl font-bold tracking-tight">Inventory</h1>
      <p class="mt-2 text-slate-600">Instruments, uniforms, props, and pit equipment — one checkout system.</p>

      @if (loading()) {
        <p class="mt-8 text-slate-500">Loading inventory…</p>
      } @else if (error()) {
        <p class="mt-8 rounded bg-red-50 px-4 py-3 text-red-700" role="alert">{{ error() }}</p>
      } @else {
        @if (notice()) {
          <p class="mt-6 rounded bg-emerald-50 px-4 py-3 text-emerald-800" role="status">{{ notice() }}</p>
        }

        <section class="mt-8 grid grid-cols-2 gap-4 sm:grid-cols-4" aria-label="Summary">
          <div class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
            <p class="text-2xl font-bold text-red-700">{{ overdueCheckouts().length }}</p>
            <p class="text-sm text-slate-600">Overdue</p>
          </div>
          <div class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
            <p class="text-2xl font-bold">{{ checkedOutCount() }}</p>
            <p class="text-sm text-slate-600">Checked out</p>
          </div>
          <div class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
            <p class="text-2xl font-bold">{{ inRepairCount() }}</p>
            <p class="text-sm text-slate-600">In repair</p>
          </div>
          <div class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
            <p class="text-2xl font-bold">{{ availableCount() }}</p>
            <p class="text-sm text-slate-600">Available</p>
          </div>
        </section>

        @if (overdueCheckouts().length) {
          <section class="mt-8 rounded-lg border border-red-200 bg-red-50 p-4" aria-label="Overdue checkouts">
            <h2 class="font-semibold text-red-800">Overdue ({{ overdueCheckouts().length }})</h2>
            <ul class="mt-2 space-y-1 text-sm text-red-800">
              @for (checkout of overdueCheckouts(); track checkout.id) {
                <li>{{ checkout.equipment_name }} → {{ checkout.student_full_name }} — due {{ checkout.due_back | date: 'mediumDate' }}</li>
              }
            </ul>
          </section>
        }

        <div class="mt-8 grid gap-8 lg:grid-cols-2">
          <section aria-label="Check out equipment">
            <h2 class="text-xl font-semibold">Check out equipment</h2>
            @if (!api.isStaff()) {
              <p class="mt-3 rounded-lg border border-slate-200 bg-white p-4 text-sm text-slate-600 shadow-sm">
                You are signed in as a read-only role. Directors and assistants can check items out and return them.
              </p>
            } @else {
              <form class="mt-3 space-y-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" (ngSubmit)="checkout()">
                <div>
                  <label class="block text-sm font-medium" for="co-item">Equipment (available only)</label>
                  <select id="co-item" name="equipmentItemId" required [(ngModel)]="checkoutForm.equipmentItemId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                    <option value="">Select equipment…</option>
                    @for (item of availableEquipment(); track item.id) {
                      <option [value]="item.id">{{ item.name }} @if (item.serial_number) {({{ item.serial_number }})}</option>
                    }
                  </select>
                </div>
                <div>
                  <label class="block text-sm font-medium" for="co-student">Student</label>
                  <select id="co-student" name="studentId" required [(ngModel)]="checkoutForm.studentId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                    <option value="">Select a student…</option>
                    @for (student of students(); track student.id) {
                      <option [value]="student.id">{{ student.full_name }} — {{ student.instrument }} ({{ student.grade_display }})</option>
                    }
                  </select>
                </div>
                <div class="grid grid-cols-2 gap-3">
                  <div>
                    <label class="block text-sm font-medium" for="co-due">Due back</label>
                    <input id="co-due" name="dueBack" type="date" [(ngModel)]="checkoutForm.dueBack" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" />
                  </div>
                  <div>
                    <label class="block text-sm font-medium" for="co-condition">Condition out</label>
                    <select id="co-condition" name="conditionOut" [(ngModel)]="checkoutForm.conditionOut" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                      @for (condition of conditions; track condition) { <option [value]="condition">{{ condition }}</option> }
                    </select>
                  </div>
                </div>
                <div>
                  <label class="block text-sm font-medium" for="co-notes">Notes</label>
                  <input id="co-notes" name="notes" type="text" [(ngModel)]="checkoutForm.notes" placeholder="Optional" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" />
                </div>
                <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Check out</button>
              </form>
            }
          </section>

          <section aria-label="Active checkouts">
            <h2 class="text-xl font-semibold">Active checkouts ({{ openCheckouts().length }})</h2>
            @if (!openCheckouts().length) {
              <p class="mt-3 text-sm text-slate-600">Nothing is checked out.</p>
            } @else {
              <ul class="mt-3 space-y-3">
                @for (checkout of openCheckouts(); track checkout.id) {
                  <li class="rounded-lg border p-4 shadow-sm {{ checkout.is_overdue ? 'border-red-200 bg-red-50' : 'border-slate-200 bg-white' }}">
                    <p class="font-medium">{{ checkout.equipment_name }} → {{ checkout.student_full_name }}
                      @if (checkout.is_overdue) { <span class="ml-2 rounded bg-red-600 px-2 py-0.5 text-xs font-semibold text-white">OVERDUE</span> }
                    </p>
                    <p class="mt-1 text-sm text-slate-600">
                      Out {{ checkout.checked_out_at | date: 'mediumDate' }} · due {{ checkout.due_back | date: 'mediumDate' }} · condition out: {{ checkout.condition_out }} · issued by {{ checkout.checked_out_by_name }}
                    </p>
                    @if (api.isStaff()) {
                      <form class="mt-3 flex flex-wrap items-end gap-2" (ngSubmit)="returnCheckout(checkout.id)">
                        <div>
                          <label class="block text-xs font-medium" [for]="'ret-cond-' + checkout.id">Condition in</label>
                          <select [id]="'ret-cond-' + checkout.id" name="conditionIn" [ngModel]="returnDraft(checkout.id).conditionIn" (ngModelChange)="updateReturnDraft(checkout.id, 'conditionIn', $event)" class="rounded border border-slate-300 px-2 py-1 text-sm">
                            @for (condition of conditions; track condition) { <option [value]="condition">{{ condition }}</option> }
                          </select>
                        </div>
                        <div class="flex-1 min-w-36">
                          <label class="block text-xs font-medium" [for]="'ret-notes-' + checkout.id">Return notes</label>
                          <input [id]="'ret-notes-' + checkout.id" name="returnNotes" type="text" [ngModel]="returnDraft(checkout.id).notes" (ngModelChange)="updateReturnDraft(checkout.id, 'notes', $event)" placeholder="Optional" class="w-full rounded border border-slate-300 px-2 py-1 text-sm" />
                        </div>
                        <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50">Return</button>
                      </form>
                    }
                  </li>
                }
              </ul>
            }
          </section>
        </div>

        <section class="mt-8" aria-label="Equipment">
          <h2 class="text-xl font-semibold">Equipment ({{ filteredEquipment().length }} of {{ equipment().length }})</h2>
          <div class="mt-3 flex flex-wrap gap-3">
            <input type="search" [(ngModel)]="searchTerm" placeholder="Search name, serial, type…" aria-label="Search equipment" class="rounded border border-slate-300 px-3 py-2" />
            <select [(ngModel)]="filterCategory" aria-label="Filter by category" class="rounded border border-slate-300 px-3 py-2">
              <option value="">All categories</option>
              @for (category of categories; track category) { <option [value]="category">{{ category }}</option> }
            </select>
            <select [(ngModel)]="filterStatus" aria-label="Filter by status" class="rounded border border-slate-300 px-3 py-2">
              <option value="">All statuses</option>
              <option value="available">Available</option>
              <option value="checked_out">Checked out</option>
              <option value="overdue">Overdue</option>
              <option value="in_repair">In repair</option>
              <option value="unavailable">Unavailable</option>
            </select>
          </div>
          <div class="mt-4 overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
            <table class="w-full text-left text-sm">
              <thead><tr class="border-b border-slate-200 text-slate-600"><th class="px-4 py-3">Name</th><th class="px-4 py-3">Category</th><th class="px-4 py-3">Type</th><th class="px-4 py-3">Serial</th><th class="px-4 py-3">Condition</th><th class="px-4 py-3">Location</th><th class="px-4 py-3">Status</th></tr></thead>
              <tbody>
                @for (item of filteredEquipment(); track item.id) {
                  <tr class="border-b border-slate-100 last:border-0">
                    <td class="px-4 py-3 font-medium">{{ item.name }}</td>
                    <td class="px-4 py-3">{{ item.category }}</td>
                    <td class="px-4 py-3">{{ item.item_type || '—' }}</td>
                    <td class="px-4 py-3">{{ item.serial_number || '—' }}</td>
                    <td class="px-4 py-3">{{ item.condition }}</td>
                    <td class="px-4 py-3">{{ item.storage_location || '—' }}</td>
                    <td class="px-4 py-3"><span class="rounded px-2 py-0.5 text-xs font-semibold {{ statusClass(item.current_status) }}">{{ item.current_status.replace('_', ' ') }}</span></td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        </section>

        <div class="mt-8 grid gap-8 lg:grid-cols-2">
          <section aria-label="Add equipment">
            <h2 class="text-xl font-semibold">Add equipment</h2>
            @if (!api.isStaff() || !api.currentUser()?.school) {
              <p class="mt-3 text-sm text-slate-600">Staff with a school assigned can add equipment.</p>
            } @else {
              <form class="mt-3 space-y-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" (ngSubmit)="addEquipment()">
                <div><label class="block text-sm font-medium" for="eq-name">Name</label>
                  <input id="eq-name" name="name" required [(ngModel)]="equipmentForm.name" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                <div class="grid grid-cols-2 gap-3">
                  <div><label class="block text-sm font-medium" for="eq-category">Category</label>
                    <select id="eq-category" name="category" [(ngModel)]="equipmentForm.category" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                      @for (category of categories; track category) { <option [value]="category">{{ category }}</option> }
                    </select></div>
                  <div><label class="block text-sm font-medium" for="eq-type">Type</label>
                    <input id="eq-type" name="itemType" [(ngModel)]="equipmentForm.itemType" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                </div>
                <div class="grid grid-cols-2 gap-3">
                  <div><label class="block text-sm font-medium" for="eq-serial">Serial</label>
                    <input id="eq-serial" name="serialNumber" [(ngModel)]="equipmentForm.serialNumber" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                  <div><label class="block text-sm font-medium" for="eq-condition">Condition</label>
                    <select id="eq-condition" name="condition" [(ngModel)]="equipmentForm.condition" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                      @for (condition of conditions; track condition) { <option [value]="condition">{{ condition }}</option> }
                    </select></div>
                </div>
                <div><label class="block text-sm font-medium" for="eq-location">Storage location</label>
                  <input id="eq-location" name="storageLocation" [(ngModel)]="equipmentForm.storageLocation" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Add equipment</button>
              </form>
            }
          </section>

          <section aria-label="Repair tickets">
            <h2 class="text-xl font-semibold">Repair tickets</h2>
            @if (repairTickets().length) {
              <ul class="mt-3 space-y-3">
                @for (ticket of repairTickets(); track ticket.id) {
                  <li class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
                    <p class="font-medium">{{ ticket.issue }} <span class="text-slate-500">— {{ ticket.equipment_name }}</span></p>
                    <p class="mt-1 text-sm text-slate-600">Reported {{ ticket.reported_at | date: 'mediumDate' }} by {{ ticket.reported_by_name || 'unknown' }} · priority: {{ ticket.priority }}@if (ticket.expected_return_date) { · expected back {{ ticket.expected_return_date | date: 'mediumDate' }} }</p>
                    @if (ticket.description) { <p class="mt-1 text-sm text-slate-600">{{ ticket.description }}</p> }
                    @if (api.isStaff()) {
                      <form class="mt-3 flex items-end gap-2" (ngSubmit)="updateTicketStatus(ticket.id)">
                        <div><label class="block text-xs font-medium" [for]="'ticket-status-' + ticket.id">Status</label>
                          <select [id]="'ticket-status-' + ticket.id" name="status" [ngModel]="ticketStatusDraft(ticket.id)" (ngModelChange)="updateTicketStatusDraft(ticket.id, $event)" class="rounded border border-slate-300 px-2 py-1 text-sm">
                            <option value="open">open</option>
                            <option value="in_progress">in_progress</option>
                            <option value="resolved">resolved</option>
                            <option value="closed">closed</option>
                          </select></div>
                        <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50">Save</button>
                      </form>
                    } @else {
                      <p class="mt-2 text-sm text-slate-600">Status: {{ ticket.status.replace('_', ' ') }}</p>
                    }
                  </li>
                }
              </ul>
            } @else {
              <p class="mt-3 text-sm text-slate-600">No open repair tickets.</p>
            }
            @if (api.isStaff()) {
              <form class="mt-4 space-y-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm" (ngSubmit)="createRepair()">
                <h3 class="font-medium">Report a repair</h3>
                <div><label class="block text-sm font-medium" for="rep-item">Equipment</label>
                  <select id="rep-item" name="equipmentItemId" required [(ngModel)]="repairForm.equipmentItemId" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                    <option value="">Select equipment…</option>
                    @for (item of equipment(); track item.id) { <option [value]="item.id">{{ item.name }}</option> }
                  </select></div>
                <div><label class="block text-sm font-medium" for="rep-issue">Issue</label>
                  <input id="rep-issue" name="issue" required [(ngModel)]="repairForm.issue" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                <div class="grid grid-cols-2 gap-3">
                  <div><label class="block text-sm font-medium" for="rep-priority">Priority</label>
                    <select id="rep-priority" name="priority" [(ngModel)]="repairForm.priority" class="mt-1 w-full rounded border border-slate-300 px-3 py-2">
                      @for (priority of priorities; track priority) { <option [value]="priority">{{ priority }}</option> }
                    </select></div>
                  <div><label class="block text-sm font-medium" for="rep-return">Expected return</label>
                    <input id="rep-return" name="expectedReturnDate" type="date" [(ngModel)]="repairForm.expectedReturnDate" class="mt-1 w-full rounded border border-slate-300 px-3 py-2" /></div>
                </div>
                <div><label class="block text-sm font-medium" for="rep-description">Description</label>
                  <textarea id="rep-description" name="description" rows="2" [(ngModel)]="repairForm.description" class="mt-1 w-full rounded border border-slate-300 px-3 py-2"></textarea></div>
                <button type="submit" [disabled]="submitting()" class="rounded bg-slate-900 px-4 py-2 font-medium text-white disabled:opacity-50">Create ticket</button>
              </form>
            }
          </section>
        </div>
      }
    </main>
  `,
})
export class InventoryComponent implements OnInit {
  private readonly inventory = inject(InventoryService);

  protected readonly conditions = CONDITIONS;
  protected readonly categories = CATEGORIES;
  protected readonly priorities = PRIORITIES;
  protected readonly api = inject(ApiService);

  readonly equipment = signal<EquipmentItem[]>([]);
  readonly openCheckouts = signal<Checkout[]>([]);
  readonly repairTickets = signal<RepairTicket[]>([]);
  readonly students = signal<Student[]>([]);
  readonly loading = signal(true);
  readonly submitting = signal(false);
  readonly error = signal<string | null>(null);
  readonly notice = signal<string | null>(null);
  readonly returnDrafts = signal<Record<number, { conditionIn: string; notes: string }>>({});
  readonly ticketStatusDrafts = signal<Record<number, RepairTicket['status']>>({});

  protected searchTerm = '';
  protected filterCategory = '';
  protected filterStatus = '';

  protected checkoutForm = {
    equipmentItemId: '' as number | string,
    studentId: '' as number | string,
    dueBack: '',
    conditionOut: 'good',
    notes: '',
  };
  protected equipmentForm = {
    name: '',
    category: 'instrument',
    itemType: '',
    serialNumber: '',
    condition: 'good',
    storageLocation: '',
  };
  protected repairForm = {
    equipmentItemId: '' as number | string,
    issue: '',
    description: '',
    priority: 'normal',
    expectedReturnDate: '',
  };

  readonly overdueCheckouts = computed(() =>
    this.openCheckouts().filter((c) => c.is_overdue).sort((a, b) => (a.due_back ?? '').localeCompare(b.due_back ?? '')),
  );
  readonly checkedOutCount = computed(() => this.openCheckouts().length);
  readonly inRepairCount = computed(() => this.repairTickets().length);
  readonly availableCount = computed(() => this.equipment().filter((e) => e.is_available).length);
  readonly availableEquipment = computed(() => this.equipment().filter((e) => e.is_available));

  ngOnInit(): void {
    this.checkoutForm.dueBack = this.isoDate(new Date(Date.now() + 14 * 86_400_000));
    this.api.loadCurrentUser().subscribe({ next: () => this.reload(), error: () => this.reload() });
  }

  reload(): void {
    this.loading.set(true);
    this.error.set(null);
    forkJoin({
      equipment: this.inventory.listEquipment(),
      checkouts: this.inventory.listOpenCheckouts(),
      tickets: this.inventory.listOpenRepairTickets(),
      students: this.inventory.listStudents(),
    }).subscribe({
      next: ({ equipment, checkouts, tickets, students }) => {
        this.equipment.set(equipment);
        this.openCheckouts.set(checkouts);
        this.repairTickets.set(tickets);
        this.students.set(students);
        this.loading.set(false);
      },
      error: (err: unknown) => {
        this.loading.set(false);
        this.error.set(this.describeError(err, 'Could not load inventory. Please sign in and try again.'));
      },
    });
  }

  filteredEquipment(): EquipmentItem[] {
    const term = this.searchTerm.trim().toLowerCase();
    return this.equipment().filter((item) => {
      if (this.filterCategory && item.category !== this.filterCategory) return false;
      if (this.filterStatus && item.current_status !== this.filterStatus) return false;
      if (term && !`${item.name} ${item.serial_number} ${item.item_type}`.toLowerCase().includes(term)) return false;
      return true;
    });
  }

  statusClass(status: EquipmentItem['current_status']): string {
    switch (status) {
      case 'available': return 'bg-emerald-100 text-emerald-800';
      case 'checked_out': return 'bg-sky-100 text-sky-800';
      case 'overdue': return 'bg-red-100 text-red-800';
      case 'in_repair': return 'bg-amber-100 text-amber-800';
      case 'unavailable': return 'bg-slate-200 text-slate-700';
    }
  }

  checkout(): void {
    if (!this.checkoutForm.equipmentItemId || !this.checkoutForm.studentId || this.submitting()) return;
    this.submitting.set(true);
    this.notice.set(null);
    this.inventory.createCheckout({
      equipment_item: Number(this.checkoutForm.equipmentItemId),
      checked_out_to: Number(this.checkoutForm.studentId),
      due_back: this.checkoutForm.dueBack ? `${this.checkoutForm.dueBack}T00:00:00Z` : null,
      condition_out: this.checkoutForm.conditionOut,
      notes: this.checkoutForm.notes || undefined,
    }).subscribe({
      next: (checkout) => {
        this.submitting.set(false);
        this.notice.set(`Checked out ${checkout.equipment_name} to ${checkout.student_full_name}.`);
        this.checkoutForm = { ...this.checkoutForm, equipmentItemId: '', studentId: '', notes: '' };
        this.reload();
      },
      error: (err: unknown) => { this.submitting.set(false); this.error.set(this.describeError(err, 'Checkout failed.')); },
    });
  }

  returnDraft(id: number): { conditionIn: string; notes: string } {
    return this.returnDrafts()[id] ?? { conditionIn: 'good', notes: '' };
  }

  updateReturnDraft(id: number, field: 'conditionIn' | 'notes', value: string): void {
    this.returnDrafts.update((drafts) => ({ ...drafts, [id]: { ...this.returnDraft(id), [field]: value } }));
  }

  returnCheckout(id: number): void {
    if (this.submitting()) return;
    const draft = this.returnDraft(id);
    this.submitting.set(true);
    this.notice.set(null);
    this.inventory.returnCheckout(id, { condition_in: draft.conditionIn, return_notes: draft.notes }).subscribe({
      next: (checkout) => {
        this.submitting.set(false);
        this.notice.set(`Returned ${checkout.equipment_name} (condition in: ${checkout.condition_in ?? 'not recorded'}).`);
        this.returnDrafts.update((drafts) => { const next = { ...drafts }; delete next[id]; return next; });
        this.reload();
      },
      error: (err: unknown) => { this.submitting.set(false); this.error.set(this.describeError(err, 'Return failed.')); },
    });
  }

  addEquipment(): void {
    const school = this.api.currentUser()?.school;
    if (!this.equipmentForm.name.trim() || !school || this.submitting()) return;
    this.submitting.set(true);
    this.notice.set(null);
    this.inventory.createEquipment({
      school,
      name: this.equipmentForm.name.trim(),
      category: this.equipmentForm.category,
      item_type: this.equipmentForm.itemType || undefined,
      serial_number: this.equipmentForm.serialNumber || undefined,
      condition: this.equipmentForm.condition,
      storage_location: this.equipmentForm.storageLocation || undefined,
    }).subscribe({
      next: (item) => {
        this.submitting.set(false);
        this.notice.set(`Added ${item.name}.`);
        this.equipmentForm = { name: '', category: 'instrument', itemType: '', serialNumber: '', condition: 'good', storageLocation: '' };
        this.reload();
      },
      error: (err: unknown) => { this.submitting.set(false); this.error.set(this.describeError(err, 'Could not add equipment.')); },
    });
  }

  createRepair(): void {
    if (!this.repairForm.equipmentItemId || !this.repairForm.issue.trim() || this.submitting()) return;
    this.submitting.set(true);
    this.notice.set(null);
    this.inventory.createRepairTicket({
      equipment_item: Number(this.repairForm.equipmentItemId),
      issue: this.repairForm.issue.trim(),
      description: this.repairForm.description || undefined,
      priority: this.repairForm.priority,
      expected_return_date: this.repairForm.expectedReturnDate || null,
    }).subscribe({
      next: (ticket) => {
        this.submitting.set(false);
        this.notice.set(`Repair ticket created for ${ticket.equipment_name}.`);
        this.repairForm = { equipmentItemId: '', issue: '', description: '', priority: 'normal', expectedReturnDate: '' };
        this.reload();
      },
      error: (err: unknown) => { this.submitting.set(false); this.error.set(this.describeError(err, 'Could not create repair ticket.')); },
    });
  }

  ticketStatusDraft(id: number): RepairTicket['status'] {
    return this.ticketStatusDrafts()[id] ?? this.repairTickets().find((t) => t.id === id)?.status ?? 'open';
  }

  updateTicketStatusDraft(id: number, value: RepairTicket['status']): void {
    this.ticketStatusDrafts.update((drafts) => ({ ...drafts, [id]: value }));
  }

  updateTicketStatus(id: number): void {
    if (this.submitting()) return;
    this.submitting.set(true);
    this.notice.set(null);
    this.inventory.updateRepairTicket(id, { status: this.ticketStatusDraft(id) }).subscribe({
      next: (ticket) => {
        this.submitting.set(false);
        this.notice.set(`Repair ticket for ${ticket.equipment_name} is now ${ticket.status.replace('_', ' ')}.`);
        this.reload();
      },
      error: (err: unknown) => { this.submitting.set(false); this.error.set(this.describeError(err, 'Could not update repair ticket.')); },
    });
  }

  private isoDate(date: Date): string {
    return date.toISOString().slice(0, 10);
  }

  private describeError(err: unknown, fallback: string): string {
    if (err && typeof err === 'object' && 'error' in err) {
      const body = (err as { error: unknown }).error;
      if (typeof body === 'string' && body) return body;
      if (body && typeof body === 'object') {
        const detail = (body as { detail?: unknown }).detail;
        if (typeof detail === 'string' && detail) return detail;
        const first = Object.values(body as Record<string, unknown>)[0];
        if (Array.isArray(first) && typeof first[0] === 'string') return first[0];
      }
    }
    return fallback;
  }
}
