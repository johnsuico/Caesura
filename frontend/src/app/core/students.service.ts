import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable, map, mergeMap, of } from 'rxjs';

import type { PaginatedResponse } from './inventory.service';

export interface GuardianContact {
  id: number;
  student: number;
  student_full_name: string;
  user: number | null;
  name: string;
  relationship: string;
  email: string;
  phone: string;
  is_primary: boolean;
  created_at: string;
  updated_at: string;
}

export interface Student {
  id: number;
  user: number | null;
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
  date_of_birth: string | null;
  address: string;
  emergency_contact_name: string;
  emergency_contact_phone: string;
  notes: string;
  guardian_contacts: GuardianContact[];
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Section {
  id: number;
  school: number;
  name: string;
  description: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Ensemble {
  id: number;
  school: number;
  name: string;
  section: number | null;
  section_name: string | null;
  description: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface SchoolYear {
  id: number;
  school: number;
  start_year: number;
  is_current: boolean;
  start_date: string | null;
  end_date: string | null;
  label: string;
}

export interface StudentEnsemble {
  id: number;
  student: number;
  student_full_name: string;
  ensemble: number;
  ensemble_name: string;
  school_year: number;
  school_year_label: string;
  section: number | null;
  section_name: string | null;
  role: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface StudentPayload {
  school: number;
  first_name: string;
  last_name: string;
  grade: number;
  instrument: string;
  section: string;
  email?: string;
  phone?: string;
  date_of_birth?: string | null;
}

/** Thin client over the Phase 1B students/ensembles endpoints (auth via interceptor). */
@Injectable({ providedIn: 'root' })
export class StudentsService {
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

  listStudents(): Observable<Student[]> {
    return this.listAll<Student>('/api/students/');
  }

  createStudent(payload: StudentPayload): Observable<Student> {
    return this.http.post<Student>('/api/students/', payload);
  }

  listSections(): Observable<Section[]> {
    return this.listAll<Section>('/api/sections/');
  }

  listEnsembles(): Observable<Ensemble[]> {
    return this.listAll<Ensemble>('/api/ensembles/');
  }

  listSchoolYears(): Observable<SchoolYear[]> {
    return this.listAll<SchoolYear>('/api/school-years/');
  }

  listMemberships(): Observable<StudentEnsemble[]> {
    return this.listAll<StudentEnsemble>('/api/student-ensembles/');
  }

  createMembership(payload: {
    student: number; ensemble: number; school_year: number; section?: number | null; role?: string;
  }): Observable<StudentEnsemble> {
    return this.http.post<StudentEnsemble>('/api/student-ensembles/', payload);
  }
}
