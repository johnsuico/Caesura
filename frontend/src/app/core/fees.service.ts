import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable, map, mergeMap, of } from 'rxjs';

import type { PaginatedResponse } from './inventory.service';

export type FeeStatus = 'paid' | 'partial' | 'unpaid';
export type PaymentMethod = 'cash' | 'check' | 'card' | 'other';

export interface FeeCategory {
  id: number;
  school: number;
  name: string;
  description: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface StudentFee {
  id: number;
  student: number;
  student_full_name: string;
  category: number;
  category_name: string;
  school_year: number;
  school_year_label: string;
  amount: string;
  due_date: string | null;
  notes: string;
  paid_amount: string;
  balance: string;
  status: FeeStatus;
  created_at: string;
  updated_at: string;
}

export interface Payment {
  id: number;
  student_fee: number;
  student_name: string;
  category_name: string;
  amount: string;
  method: PaymentMethod;
  paid_at: string;
  reference: string;
  recorded_by: number | null;
  note: string;
  created_at: string;
  updated_at: string;
}

export interface FeeSummaryRow {
  student: number;
  full_name: string;
  grade: number;
  section: string;
  assessed: string;
  paid: string;
  balance: string;
  fee_count: number;
  status: FeeStatus;
}

export interface FeeSummary {
  school_year: number;
  category: string | null;
  by_student: FeeSummaryRow[];
  totals: { assessed: string; paid: string; balance: string; fees: number; students: number };
}

export interface StudentFeePayload {
  student: number;
  category: number;
  school_year: number;
  amount: string;
  due_date?: string | null;
  notes?: string;
}

/** Thin client over the Phase 1B fees endpoints (auth via interceptor). */
@Injectable({ providedIn: 'root' })
export class FeesService {
  private readonly http = inject(HttpClient);

  private listAll<T>(path: string): Observable<T[]> {
    const fetchAll = (url: string): Observable<T[]> =>
      this.http.get<PaginatedResponse<T>>(this.toRelative(url)).pipe(
        mergeMap((page) =>
          (page.next ? fetchAll(page.next) : of([] as T[])).pipe(map((rest) => [...page.results, ...rest])),
        ),
      );
    return fetchAll(path);
  }

  private toRelative(url: string): string {
    if (url.startsWith('http://') || url.startsWith('https://')) {
      const parsed = new URL(url);
      return parsed.pathname + parsed.search;
    }
    return url;
  }

  listCategories(): Observable<FeeCategory[]> {
    return this.listAll<FeeCategory>('/api/fee-categories/');
  }

  createCategory(payload: { school: number; name: string; description?: string }): Observable<FeeCategory> {
    return this.http.post<FeeCategory>('/api/fee-categories/', payload);
  }

  listStudentFees(): Observable<StudentFee[]> {
    return this.listAll<StudentFee>('/api/student-fees/');
  }

  createStudentFee(payload: StudentFeePayload): Observable<StudentFee> {
    return this.http.post<StudentFee>('/api/student-fees/', payload);
  }

  listPayments(): Observable<Payment[]> {
    return this.listAll<Payment>('/api/payments/');
  }

  recordPayment(payload: {
    student_fee: number; amount: string; method: PaymentMethod; paid_at?: string;
    reference?: string; note?: string;
  }): Observable<Payment> {
    return this.http.post<Payment>('/api/payments/', payload);
  }

  getSummary(schoolYear: number): Observable<FeeSummary> {
    return this.http.get<FeeSummary>(`/api/student-fees/summary/?school_year=${schoolYear}`);
  }
}
