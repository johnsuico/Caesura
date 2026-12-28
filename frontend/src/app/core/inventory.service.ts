import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable, map, mergeMap, of } from 'rxjs';

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface EquipmentItem {
  id: number;
  school: number;
  name: string;
  category: string;
  item_type: string;
  serial_number: string;
  condition: string;
  storage_location: string;
  value: string | null;
  notes: string;
  is_active: boolean;
  current_status: 'available' | 'checked_out' | 'overdue' | 'in_repair' | 'unavailable';
  is_available: boolean;
  is_overdue: boolean;
  active_checkout: Checkout | null;
  created_at: string;
  updated_at: string;
}

export interface Checkout {
  id: number;
  equipment_item: number;
  equipment_name: string;
  equipment_category: string;
  checked_out_to: number;
  student_full_name: string;
  checked_out_by: number;
  checked_out_by_name: string;
  checked_out_at: string;
  due_back: string | null;
  returned_at: string | null;
  checked_in_by: number | null;
  checked_in_by_name: string | null;
  condition_out: string;
  condition_in: string | null;
  notes: string;
  return_notes: string;
  is_open: boolean;
  is_overdue: boolean;
  created_at: string;
  updated_at: string;
}

export interface RepairTicket {
  id: number;
  equipment_item: number;
  equipment_name: string;
  reported_by: number | null;
  reported_by_name: string | null;
  issue: string;
  description: string;
  status: 'open' | 'in_progress' | 'resolved' | 'closed';
  priority: string;
  cost: string | null;
  reported_at: string;
  expected_return_date: string | null;
  resolved_at: string | null;
  is_open: boolean;
  created_at: string;
  updated_at: string;
}

export interface Student {
  id: number;
  school: number;
  first_name: string;
  last_name: string;
  full_name: string;
  grade: number;
  grade_display: string;
  instrument: string;
  section: string;
  email: string;
  phone: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface CheckoutPayload {
  equipment_item: number;
  checked_out_to: number;
  checked_out_at?: string;
  due_back?: string | null;
  condition_out?: string;
  notes?: string;
}

export interface EquipmentPayload {
  school: number;
  name: string;
  category: string;
  item_type?: string;
  serial_number?: string;
  condition?: string;
  storage_location?: string;
  value?: string | null;
  notes?: string;
  is_active?: boolean;
}

export interface RepairTicketPayload {
  equipment_item: number;
  issue: string;
  description?: string;
  priority?: string;
  expected_return_date?: string | null;
}

/** Thin client over the Phase 1A inventory endpoints (auth via interceptor). */
@Injectable({ providedIn: 'root' })
export class InventoryService {
  private readonly http = inject(HttpClient);

  /** Fetch every page of a list endpoint, following DRF's `next` links. */
  private listAll<T>(path: string): Observable<T[]> {
    const fetchAll = (url: string): Observable<T[]> =>
      this.http.get<PaginatedResponse<T>>(this.toRelative(url)).pipe(
        mergeMap((page) =>
          (page.next ? fetchAll(page.next) : of([] as T[])).pipe(map((rest) => [...page.results, ...rest])),
        ),
      );
    return fetchAll(path);
  }

  /** DRF returns absolute `next` URLs; rewrite to relative so the dev proxy applies. */
  private toRelative(url: string): string {
    if (url.startsWith('http://') || url.startsWith('https://')) {
      const parsed = new URL(url);
      return parsed.pathname + parsed.search;
    }
    return url;
  }

  listEquipment(): Observable<EquipmentItem[]> {
    return this.listAll<EquipmentItem>('/api/equipment-items/');
  }

  createEquipment(payload: EquipmentPayload): Observable<EquipmentItem> {
    return this.http.post<EquipmentItem>('/api/equipment-items/', payload);
  }

  listOpenCheckouts(): Observable<Checkout[]> {
    return this.listAll<Checkout>('/api/checkouts/?is_open=true');
  }

  createCheckout(payload: CheckoutPayload): Observable<Checkout> {
    return this.http.post<Checkout>('/api/checkouts/', payload);
  }

  returnCheckout(
    id: number,
    payload: { condition_in?: string; return_notes?: string },
  ): Observable<Checkout> {
    return this.http.post<Checkout>(`/api/checkouts/${id}/return/`, payload);
  }

  listOpenRepairTickets(): Observable<RepairTicket[]> {
    return this.listAll<RepairTicket>('/api/repair-tickets/?is_open=true');
  }

  createRepairTicket(payload: RepairTicketPayload): Observable<RepairTicket> {
    return this.http.post<RepairTicket>('/api/repair-tickets/', payload);
  }

  updateRepairTicket(id: number, payload: { status: RepairTicket['status'] }): Observable<RepairTicket> {
    return this.http.patch<RepairTicket>(`/api/repair-tickets/${id}/`, payload);
  }

  listStudents(): Observable<Student[]> {
    return this.listAll<Student>('/api/students/');
  }
}
